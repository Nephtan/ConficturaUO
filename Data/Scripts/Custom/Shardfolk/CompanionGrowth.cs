using System;
using System.Globalization;
using System.IO;
using System.Runtime.CompilerServices;
using Server.Engines.PartySystem;
using Server.Items;
using Server.Misc;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class CompanionParty
    {
        // An entry belongs to one damage list and one membership. A reset to full
        // health, rehire, fresh invitation or restart cannot carry a lesson over.
        private sealed class Lesson
        {
            internal SkillName Weapon;
            internal int SoloDamage;
            internal DateTime Strike, Spell;
        }

        private sealed class Contact : IDisposable
        {
            internal CompanionParty Seat;
            internal PlayerMobile Player;
            internal BaseCreature Foe;
            internal SkillName Skill;
            internal bool Spell;
            internal DamageEntry Strike;
            internal Contact Previous;

            public void Dispose()
            {
                m_Contact = Previous;
            }
        }

        [ThreadStatic]
        private static Contact m_Contact;
        private ConditionalWeakTable<DamageEntry, Lesson> m_Lessons;

        private sealed class PartyHit
        {
            internal PartyMemberInfo Member;
            internal DateTime At;
        }

        private ConditionalWeakTable<DamageEntry, PartyHit> m_PartyHits;

        private sealed class PartyOrder
        {
            internal Mobile Target;
            internal DateTime When;
        }

        private ConditionalWeakTable<PartyMemberInfo, PartyOrder> m_Orders;
        private static readonly TimeSpan AssistanceWindow = TimeSpan.FromSeconds(15);

        // A combatant may be assigned automatically when attacked. Record only
        // explicit real-time requests and authorized turn-based swing attempts.
        internal static void OrderedAttack(Mobile actor, Mobile target)
        {
            if (Seats.Count == 0 || target == null || actor == null || actor.NetState == null ||
                !(target is BaseCreature) || ResidentRegistry.AsOriginal(actor) == null)
                return;
            Party group = Party.Get(actor);
            PartyMemberInfo human = group == null ? null : group[actor];
            if (human == null)
                return;

            foreach (PartyMemberInfo m in group.Members)
            {
                CompanionParty seat;
                if (!Seats.TryGetValue(m.Mobile, out seat) || !seat.m_Double ||
                    !seat.m_Joined || seat.m_Group != group)
                    continue;
                if (seat.m_Orders == null)
                    seat.m_Orders = new ConditionalWeakTable<PartyMemberInfo, PartyOrder>();
                PartyOrder order;
                if (!seat.m_Orders.TryGetValue(human, out order))
                {
                    order = new PartyOrder();
                    seat.m_Orders.Add(human, order);
                }
                order.Target = target;
                order.When = DateTime.UtcNow;
            }
        }

        // An incoming blow can refresh both an aggression pair and the human's
        // damage entry (physical reflection). Only mark an actual outbound hit.
        private static IDisposable HumanContact(Mobile from, BaseCreature foe, bool cast)
        {
            PlayerMobile player = ResidentRegistry.AsOriginal(from);
            if (player == null || player.NetState == null || foe == null || Seats.Count == 0 ||
                !(player.Party is Party))
                return null;
            Contact mark = new Contact();
            mark.Player = player;
            mark.Spell = cast;
            mark.Foe = foe;
            mark.Previous = m_Contact;
            m_Contact = mark;
            return mark;
        }

        internal static IDisposable CastingAt(Spells.Spell spell, Mobile from, Mobile defender)
        {
            return spell != null && spell.Caster == from ? HumanContact(from, defender as BaseCreature, true) : null;
        }

        private static void Outgoing(Contact mark, DamageEntry entry)
        {
            Party party = Party.Get(mark.Player);
            PartyMemberInfo human = party == null ? null : party[mark.Player];
            if (entry.Damager != mark.Player || human == null)
                return;
            DateTime now = DateTime.UtcNow;
            foreach (PartyMemberInfo member in party.Members)
            {
                CompanionParty seat;
                if (!Seats.TryGetValue(member.Mobile, out seat) || !seat.m_Double ||
                    !seat.m_Joined || seat.m_Group != party)
                    continue;
                DateTime at = now;
                if (!mark.Spell)
                {
                    PartyOrder order;
                    if (seat.m_Orders == null || !seat.m_Orders.TryGetValue(human, out order) ||
                        order.Target != mark.Foe || now < order.When || now - order.When > AssistanceWindow)
                        continue;
                    // Hitting again on the automatic swing timer never extends the request.
                    at = order.When;
                }
                if (seat.m_PartyHits == null)
                    seat.m_PartyHits = new ConditionalWeakTable<DamageEntry, PartyHit>();
                PartyHit hit;
                if (!seat.m_PartyHits.TryGetValue(entry, out hit))
                {
                    hit = new PartyHit();
                    seat.m_PartyHits.Add(entry, hit);
                }
                // A later auto-swing can still belong to an older request than a fresh spell.
                if (hit.Member != human || hit.At < at)
                {
                    hit.Member = human;
                    hit.At = at;
                }
            }
        }
        private DateTime m_LastWrap, m_LastRemedy, m_LowMana;
        private static double m_Growth = 1.0;
        internal static event Action<ResidentMobile, BaseCreature, int> Learned;

        internal static void LoadGrowth()
        {
            const string file = "Data/Shardfolk/PartyGrowth.cfg";
            double rate;
            if (!File.Exists(file))
                rate = 1.0;
            else if (!Double.TryParse(File.ReadAllText(file).Trim(), NumberStyles.AllowDecimalPoint,
                CultureInfo.InvariantCulture, out rate) || Double.IsNaN(rate) || rate < 0 || rate > 10)
                throw new InvalidDataException("PartyGrowth.cfg requires a multiplier between 0 and 10.");
            m_Growth = rate;
        }

        private static bool Teaches(BaseCreature foe)
        {
            return foe != null && !foe.Deleted && !foe.NoKillAwards && !foe.IsBonded && !foe.IsDeadPet &&
                !ResidentDefense.EncounterTarget(foe) && !foe.Controlled && !foe.Summoned && !foe.IsStabled && !foe.IsPrisoner && foe.Party == null &&
                foe.ControlMaster == null && foe.SummonMaster == null && (foe.Owners == null || foe.Owners.Count == 0);
        }

        // Covers the actual damage call only, including instant and delayed spells.
        // A fizzle, reflected shot or fully absorbed hit earns no participation.
        internal static IDisposable ContactWith(Mobile from, Mobile defender, BaseWeapon weapon)
        {
            BaseCreature foe = defender as BaseCreature;
            if (weapon != null && ResidentRegistry.AsOriginal(from) != null)
                return HumanContact(from, foe, false);
            CompanionParty seat;
            if (!(from is ResidentMobile) || !Teaches(foe) ||
                !Seats.TryGetValue(from, out seat) || !seat.LiveOrder(foe))
                return null;
            Contact mark = new Contact();
            mark.Seat = seat;
            mark.Foe = foe;
            mark.Spell = weapon == null;
            mark.Skill = mark.Spell ? SkillName.Magery : weapon.GetUsedSkill(from, true);
            mark.Previous = m_Contact;
            m_Contact = mark;
            return mark;
        }

        internal static void Contribution(BaseCreature foe, DamageEntry entry, int amount)
        {
            Contact mark = m_Contact;
            if (mark == null || mark.Foe != foe || entry == null || amount <= 0)
                return;
            if (mark.Player != null)
            {
                Outgoing(mark, entry);
                return;
            }
            if (entry.Damager != mark.Seat.m_Body)
                return;
            CompanionParty seat = mark.Seat;
            if (seat.m_Lessons == null)
                seat.m_Lessons = new ConditionalWeakTable<DamageEntry, Lesson>();
            Lesson lesson;
            if (!seat.m_Lessons.TryGetValue(entry, out lesson))
            {
                lesson = new Lesson();
                seat.m_Lessons.Add(entry, lesson);
            }
            // Count only actual damage inside this membership's lawful attacks.
            // Rejoining cannot inherit the same body's earlier damage.
            if (entry.DamageGiven - amount == lesson.SoloDamage &&
                (lesson.SoloDamage > 0 || foe.Hits == foe.HitsMax) &&
                foe.DamageEntries.Count == 1 && HuntChoice.Ordinary(foe))
            {
                lesson.SoloDamage = entry.DamageGiven;
                mark.Strike = entry;
            }
            if (m_Growth == 0)
                return;

            DateTime now = DateTime.UtcNow;
            if (mark.Spell)
                lesson.Spell = now;
            else
            {
                lesson.Strike = now;
                lesson.Weapon = mark.Skill;
            }
            seat.ManaUsed(now);
        }

        // Only the corpse uses this right. The native damage list, kill
        // attribution, quest credit, luck, fame and special rewards stay intact.
        internal static void ShareRemains(Mobile owner, Corpse remains)
        {
            Contact mark = m_Contact;
            if (mark == null || mark.Foe != owner || mark.Strike == null || remains.Deleted ||
                remains.Aggressors.Count != 0 || remains.Owner != owner || owner.Corpse != remains ||
                owner.Map != remains.Map || owner.Location != remains.Location)
                return;

            BaseCreature foe = mark.Foe;
            CompanionParty seat = mark.Seat;
            DamageEntry hit = mark.Strike;
            Lesson lesson;
            if (foe.DamageEntries.Count != 1 || foe.DamageEntries[0] != hit ||
                hit.Damager != seat.m_Body || foe.LastKiller != seat.m_Body || hit.HasExpired ||
                hit.DamageGiven <= 0 || (hit.Responsible != null && hit.Responsible.Count != 0) ||
                !seat.m_Lessons.TryGetValue(hit, out lesson) || lesson.SoloDamage != hit.DamageGiven ||
                World.Loading || World.Saving || !seat.Bound() || seat.m_OrderedFoe != foe ||
                seat.m_Owner.Map != foe.Map || seat.m_Body.Map != foe.Map ||
                !seat.m_Owner.InRange(foe, 24) || !seat.m_Body.InRange(foe, 24) ||
                !seat.Uncontested(foe) || !Teaches(foe) || !HuntChoice.Ordinary(foe))
                return;

            remains.Aggressors.Add(seat.m_Owner);
        }

        private void ManaUsed(DateTime now)
        {
            if (m_Body.Mana * 10L < m_Body.ManaMax * 3L)
                m_LowMana = now;
        }

        internal static void Practiced(Mobile healer, bool bandaged)
        {
            CompanionParty seat;
            if (!(healer is ResidentMobile) || !Seats.TryGetValue(healer, out seat) || !seat.Bound())
                return;
            DateTime now = DateTime.UtcNow;
            if (bandaged)
                seat.m_LastWrap = now;
            else
                seat.m_LastRemedy = now;
            seat.ManaUsed(now);
        }

        private static int Raise(ResidentMobile body, SkillName name, int amount)
        {
            Skill skill = body.Skills[name];
            if (amount < 1 || skill.Lock != SkillLock.Up)
                return 0;
            amount = Math.Min(amount, skill.CapFixedPoint - skill.BaseFixedPoint);
            amount = Math.Min(amount, body.Skills.Cap - body.Skills.GetBaseTotal());
            return amount > 0 && body.Skills.TryGrant(skill, amount, null) ? amount : 0;
        }

        private static void TrainStat(ResidentMobile body, SkillName skill, double danger)
        {
            if (body.RawStatTotal >= body.StatCap ||
                Utility.RandomDouble() >= Math.Min(0.5, 0.1 * danger) * m_Growth)
                return;
            SkillInfo info = body.Skills[skill].Info;
            SkillCheck.Stat stat = info.IntGain > Math.Max(info.DexGain, info.StrGain) ? SkillCheck.Stat.Int :
                info.DexGain > info.StrGain ? SkillCheck.Stat.Dex : SkillCheck.Stat.Str;
            if (SkillCheck.CanRaise(body, stat))
                SkillCheck.GainStat(body, stat);
        }

        private static bool Recent(DateTime when, DateTime now)
        {
            return when <= now && now - when < TimeSpan.FromMinutes(2);
        }

        private void Learn(ResidentMobile body, BaseCreature foe, Lesson lesson)
        {
            if (!Bound() || body.Map != foe.Map || body.Map != m_Owner.Map ||
                !body.InRange(foe, 24) || !m_Owner.InRange(foe, 24))
                return;
            DateTime now = DateTime.UtcNow;
            bool strike = Recent(lesson.Strike, now);
            bool spell = Recent(lesson.Spell, now);
            double danger = ResidentDefense.Danger(body, foe);
            if ((!strike && !spell) || danger < 0.25)
                return;
            int gain = (int)Math.Round(Math.Min(2.0, 0.5 * danger * danger) * m_Growth * 10);
            int added = 0;
            if (strike)
            {
                added += Raise(body, lesson.Weapon, gain);
                added += Raise(body, SkillName.Tactics, gain);
            }
            if ((spell || Recent(m_LastRemedy, now)) && (!strike || lesson.Weapon != SkillName.Magery))
                added += Raise(body, SkillName.Magery, gain);
            if (spell)
                added += Raise(body, SkillName.Psychology, gain);
            if (Recent(m_LastWrap, now))
                added += Raise(body, SkillName.Healing, gain);
            if (gain > 0 && Recent(m_LowMana, now))
                added += Raise(body, SkillName.Meditation, Math.Max(1, gain / 2));

            TrainStat(body, strike ? lesson.Weapon : SkillName.Magery, danger);
            if (m_Profile.Experience < Int32.MaxValue)
                ++m_Profile.Experience;
            if (danger >= 1.0)
                Acquaintance.Battle(m_Profile, m_Owner, foe, now);
            Action<ResidentMobile, BaseCreature, int> sink = Learned;
            if (sink != null)
                sink(body, foe, added);
        }

        private static ObeliskTip PersonalTip(PlayerMobile person)
        {
            if (person.Backpack == null)
                return null;
            ObeliskTip tip = person.Backpack.FindItemByType(typeof(ObeliskTip)) as ObeliskTip;
            return tip != null && !tip.Deleted && tip.ObeliskOwner == person ? tip : null;
        }

        private PlayerMobile EtherLeader()
        {
            if (m_Profile == null || !m_Joined || m_Owner != m_Leader || m_Body.Blessed ||
                m_Leader.Blessed || !m_Leader.Player || m_Leader.Map != m_Body.Map || !Current())
                return null;
            return m_Leader as PlayerMobile;
        }

        private static bool CompleteTip(ObeliskTip tip)
        {
            return tip != null && tip.HasAir > 0 && tip.HasFire > 0 && tip.HasEarth > 0 && tip.HasWater > 0 &&
                tip.WonAir > 0 && tip.WonFire > 0 && tip.WonEarth > 0 && tip.WonWater > 0;
        }

        internal static bool MayFinishEther(ResidentMobile body, ObeliskTip tip)
        {
            CompanionParty seat;
            if (World.Saving || World.Loading || !Seats.TryGetValue(body, out seat) ||
                !CompleteTip(tip) || PersonalTip(body) != tip)
                return false;
            PlayerMobile leader = seat.EtherLeader();
            return leader != null && leader.InRange(body, 4) && leader.CanSee(body) &&
                (leader.StatCap >= 300 || CompleteTip(PersonalTip(leader)));
        }

        // Only the adjacent formation step can choose this otherwise forbidden
        // trigger. The native floor still owns completion and all cap checks.
        internal static bool CanFollowThroughObsidian(ResidentMobile body, Mobile owner)
        {
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat) || seat.m_Leader != owner)
                return false;
            if (body.SkillEther == 0 && body.StatCap <= 250)
                return MayFinishEther(body, PersonalTip(body));

            // A completed Titan must also be able to walk back out.
            return body.SkillEther == 5000 && body.StatCap >= 300 && seat.EtherLeader() == owner &&
                owner.InRange(body, 4) && owner.CanSee(body);
        }

        // The ordinary Titan already accepted the kill and settled the human prizes.
        // Match its personal range and element, without entering the player reward path.
        private static void CreditTitan(BaseCreature foe, ResidentMobile body, PlayerMobile leader)
        {
            if (body.SkillEther != 0 || body.StatCap > 250 || body.Map != foe.Map || leader.Map != foe.Map ||
                !body.InRange(foe, 30) || !leader.InRange(foe, 30))
                return;
            ObeliskTip mine = PersonalTip(body);
            if (mine == null)
                return;
            ObeliskTip theirs = PersonalTip(leader);
            bool titan = leader.StatCap >= 300;
            if (foe is TitanStratos && mine.HasAir > 0 && mine.WonAir == 0 &&
                (titan || (theirs != null && theirs.HasAir > 0 && theirs.WonAir > 0)))
                mine.WonAir = 1;
            else if (foe is TitanPyros && mine.HasFire > 0 && mine.WonFire == 0 &&
                (titan || (theirs != null && theirs.HasFire > 0 && theirs.WonFire > 0)))
                mine.WonFire = 1;
            else if (foe is TitanLithos && mine.HasEarth > 0 && mine.WonEarth == 0 &&
                (titan || (theirs != null && theirs.HasEarth > 0 && theirs.WonEarth > 0)))
                mine.WonEarth = 1;
            else if (foe is TitanHydros && mine.HasWater > 0 && mine.WonWater == 0 &&
                (titan || (theirs != null && theirs.HasWater > 0 && theirs.WonWater > 0)))
                mine.WonWater = 1;
        }

        internal static void Defeated(BaseCreature foe)
        {
            if (Seats.Count == 0 || World.Saving || World.Loading)
                return;
            if (foe is TitanStratos || foe is TitanPyros || foe is TitanLithos || foe is TitanHydros)
            {
                foreach (CompanionParty seat in View())
                {
                    PlayerMobile leader = seat.EtherLeader();
                    if (leader != null)
                        CreditTitan(foe, (ResidentMobile)seat.m_Body, leader);
                }
                return;
            }
            if (m_Growth == 0 || !Teaches(foe))
                return;
            foreach (DamageEntry entry in foe.DamageEntries.ToArray())
            {
                ResidentMobile body = entry.Damager as ResidentMobile;
                CompanionParty seat;
                Lesson lesson;
                if (body == null || entry.HasExpired || entry.DamageGiven <= 0 ||
                    !Seats.TryGetValue(body, out seat) || seat.m_Lessons == null ||
                    !seat.m_Lessons.TryGetValue(entry, out lesson))
                    continue;
                seat.m_Lessons.Remove(entry);
                seat.Learn(body, foe, lesson);
            }
        }
    }
}
