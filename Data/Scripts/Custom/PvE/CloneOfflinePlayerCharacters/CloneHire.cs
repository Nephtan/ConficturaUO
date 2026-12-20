using System;
using System.Collections.Generic;
using System.IO;
using Server.Custom.Confictura.Shardfolk;
using Server.Items;
using Server.Mobiles;
using Server.Spells;
using Server.Targeting;

namespace Server.Custom.Confictura.CloneOfflinePlayerCharacters
{
    public partial class CharacterClone
    {
        private const string HireKind = "OfflineHire1";
        private const string NoticeKind = "OfflineNotice1";
        private static readonly List<ServiceRecord> Notices = new List<ServiceRecord>();
        private PlayerMobile m_Hirer;
        private long m_Unused;
        private long m_Started;
        private int m_Received;
        private string m_Lease;

        internal bool Paid { get { return m_Hirer != null; } }
        internal string PartyLease { get { return m_Lease; } }

        internal CompanionLife Outing;

        internal bool InService
        {
            get { return ActiveHire && ResidentRegistry.IsHumanOnline(m_Hirer); }
        }

        private bool ActiveHire
        {
            get
            {
                return Paid && IsHired && Controlled && ControlMaster == m_Hirer && m_HireTable[m_Hirer] == this
                    && m_Started != 0 && PaidTicks > 0
                    && m_Hirer.Map == Map && m_Hirer.InRange(this, 30);
            }
        }

        internal void FinishIdleCast()
        {
            Target cursor = Target;
            Spell cast = Spell as Spell;
            if (cursor == null || cast == null || cast.Caster != this || cast.State != SpellState.Sequencing
                || ControlOrder == OrderType.Attack || (ControlOrder == OrderType.Guard ? Warmode : Combatant != null)
                || !ActiveHire || !CloneOfflinePlayerCharacters.IsCurrent(this) || TurnBasedCombatBridge.IsParticipant(this))
                return;

            // OmniAI directs beneficial magic at itself. An ended fight supplies no
            // destination, corpse or enemy for any other unfinished spell.
            if ((cursor.Flags & TargetFlags.Beneficial) != 0)
                cursor.Invoke(this, this);
            else
                cursor.Cancel(this, TargetCancelType.Canceled);
        }

        private void CancelPendingCast()
        {
            Spell cast = Spell as Spell;
            if (cast == null || cast.Caster != this || TurnBasedCombatBridge.IsParticipant(this))
                return;

            if (cast.State == SpellState.Sequencing && Target != null)
                Target.Cancel(this, TargetCancelType.Canceled);
            if (Spell == cast)
                cast.FinishSequence();
        }

        internal bool HeldForHirer
        {
            get
            {
                return Paid && m_Started == 0 && m_Unused > 0 && !m_Hirer.Deleted && Controlled
                    && ControlMaster == m_Hirer && m_HireTable[m_Hirer] == this
                    && Original != null && !Original.Deleted && Map == Map.Internal;
            }
        }

        private long Remaining(long now)
        {
            if (m_Started == 0)
                return m_Unused;
            return Math.Max(0, m_Unused - Math.Max(0, now - m_Started));
        }

        internal long PaidTicks { get { return Remaining(DateTime.UtcNow.Ticks); } }

        private static void Notify(PlayerMobile hirer, string reason)
        {
            if (hirer == null || hirer.Deleted)
                return;

            if (hirer.NetState != null && hirer.NetState.Running)
                hirer.SendMessage(Message(reason));
            else
            {
                foreach (ServiceRecord existing in Notices)
                    if (existing.Hirer == hirer.Serial && existing.Status == reason)
                        return;
                Notices.Add(new ServiceRecord { Id = Guid.NewGuid().ToString("N"), Kind = NoticeKind,
                    Status = reason, Hirer = hirer.Serial });
            }
        }

        private static string Message(string reason)
        {
            switch (reason)
            {
                case "legacy": return "An old hire had no record of paid time. Your hireling was released without another charge.";
                case "return": return "The adventurer you hired has returned to this world. Your hire has ended.";
                case "death": return "Your hireling has fallen. The agreement has ended.";
                case "distance": return "Your hireling is too far away and has left your service.";
                case "expired": return "Your hireling's paid time has ended.";
                default: return "Your hireling has left your service.";
            }
        }

        private bool Payment(PlayerMobile from, Gold gold)
        {
            if (from == null || !from.Player || ResidentRegistry.IsBody(from) || !from.Alive || from.Deleted
                || from == Original || from.Account == null || !Alive || Deleted || from.Map == Map.Internal
                || from.Map != Map || !from.InRange(this, 3) || !from.InLOS(this) || gold.Deleted
                || Original == null || Original.Deleted || ResidentRegistry.Reason != null)
                return false;

            if (Controlled || Paid)
            {
                Say(1042495);
                return false;
            }

            if (m_HireTable[from] != null)
            {
                SayTo(from, 500896);
                return false;
            }

            Payday(this);
            if (Pay <= 0 || gold.Amount < Pay)
            {
                SayHireCost();
                return false;
            }

            int hours = gold.Amount / Pay;
            int total = hours * Pay;
            int remainder = gold.Amount - total;
            BankBox bank = Original.BankBox;
            if (bank == null || bank.Deleted || bank.Owner != Original || bank.Parent != Original)
                return false;

            Gold change = remainder == 0 ? null : new Gold(remainder);
            if (change != null && (from.Backpack == null || !from.Backpack.CheckHold(from, change, true)))
            {
                change.Delete();
                from.SendMessage("Make room for your change before hiring.");
                return false;
            }

            if (!AddHire(from))
            {
                if (change != null)
                    change.Delete();
                return false;
            }

            // No timer, credit or receipt on refusal. Preserve the existing direct original-bank deposit.
            gold.Amount = total;
            bank.DropItem(gold);
            if (change != null)
            {
                from.Backpack.DropItem(change);
                from.SendMessage("You receive {0} gold in change.", remainder);
            }

            m_Unused = hours * TimeSpan.TicksPerHour;
            m_Hirer = from;
            m_Received = total;
            m_HoldGold = total;
            m_Lease = Guid.NewGuid().ToString("N");
            m_HireTable[from] = this;
            StartClock();
            SayTo(from, String.Format("I thank thee for paying me. I will work for thee for {0} {1}.",
                hours, hours == 1 ? "hour" : "hours"));
            return true;
        }

        private void StartClock()
        {
            if (m_Started != 0 || m_Hirer == null)
                return;

            m_Started = DateTime.UtcNow.Ticks;
            m_PayTimer = Timer.DelayCall(TimeSpan.FromSeconds(1), TimeSpan.FromSeconds(1), CheckLease);
        }

        private void PauseClock()
        {
            m_Unused = PaidTicks;
            m_Started = 0;
            if (m_PayTimer != null)
                m_PayTimer.Stop();
            m_PayTimer = null;
        }

        private void CheckLease()
        {
            if (m_Hirer == null || m_Started == 0)
                return;

            long remaining = PaidTicks;
            if (remaining == 0)
                EndHire("expired", true);
            else if (Deleted || !Controlled || ControlMaster != m_Hirer || m_Hirer.Deleted)
                EndHire("released", false);
            else if (m_Hirer.NetState == null || !m_Hirer.NetState.Running)
                Suspend();
            else if (m_Hirer.Map != Map || !m_Hirer.InRange(this, 30))
                EndHire("distance", true);
            else
                m_HoldGold = (int)((remaining + TimeSpan.TicksPerHour - 1) / TimeSpan.TicksPerHour) * Pay;
        }

        private void EndHire(string reason, bool release)
        {
            PlayerMobile hirer = m_Hirer;
            CompanionParty.Dismiss(this);
            CancelPendingCast();
            PauseClock();
            m_Unused = m_Received = m_HoldGold = 0;
            m_IsHired = false;
            if (Friends != null)
                Friends.Clear();
            m_Lease = null;
            m_Hirer = null;
            if (hirer == null)
                return;

            if (m_HireTable[hirer] == this)
                m_HireTable.Remove(hirer);
            if (release && ControlMaster == hirer)
                SetControlMaster(null);
            if (release && !Deleted)
                CloneOfflinePlayerCharacters.ReturnFree(this);
            Notify(hirer, reason);
        }

        internal void ControlChanging(Mobile next)
        {
            Outing = null;
            if (!Paid && next != null)
                CancelPendingCast();
            if (Paid && m_Hirer != next)
                EndHire("released", false);
        }

        private void Suspend()
        {
            if (!Paid || Deleted || Map == Map.Internal)
                return;

            if (ControlMaster != m_Hirer || !Controlled)
            {
                EndHire("released", false);
                return;
            }

            if (m_Hirer.Map != Map.Internal && (m_Hirer.Map != Map || !m_Hirer.InRange(this, 30)))
            {
                EndHire("distance", true);
                return;
            }

            CancelPendingCast();
            PauseClock();
            LogoutLocation = Location;
            LogoutMap = Map;
            Combatant = null;
            ControlTarget = null;
            ControlOrder = OrderType.Stay;
            Internalize();
        }

        internal static void HirerDeleted(PlayerMobile player)
        {
            CharacterClone hire = m_HireTable[player] as CharacterClone;
            if (hire != null && hire.m_Hirer == player)
                hire.EndHire("released", true);

            for (int i = Notices.Count - 1; i >= 0; --i)
                if (Notices[i].Hirer == player.Serial)
                    Notices.RemoveAt(i);
        }

        internal static void Disconnect(Mobile mobile)
        {
            CharacterClone hire = m_HireTable[mobile] as CharacterClone;
            if (hire != null && hire.m_Hirer == mobile)
                hire.Suspend();
        }

        internal static void ReturnToService(Mobile mobile)
        {
            PlayerMobile player = mobile as PlayerMobile;
            if (player == null || player.Deleted || player.NetState == null || player.Map == Map.Internal)
                return;

            for (int i = Notices.Count - 1; i >= 0; --i)
            {
                if (Notices[i].Hirer != player.Serial)
                    continue;
                player.SendMessage(Message(Notices[i].Status));
                Notices.RemoveAt(i);
            }

            CharacterClone hire = m_HireTable[player] as CharacterClone;
            if (hire == null || hire.m_Hirer != player || hire.m_Started != 0)
                return;

            if (hire.Map == Map.Internal && hire.LogoutMap != null && hire.LogoutMap != Map.Internal)
                hire.MoveToWorld(hire.LogoutLocation, hire.LogoutMap);
            if (hire.Map != player.Map || !player.InRange(hire, 30))
            {
                hire.EndHire("distance", true);
                return;
            }

            hire.ControlTarget = player;
            hire.ControlOrder = OrderType.Follow;
            hire.StartClock();
            hire.CheckLease();
            if (hire.Paid)
                player.SendMessage("Your hireling has returned to your service.");
        }

        // The pair already has a service section. Original remains the only CharacterClone v0 field.
        // Store a measured interval, so no time elapses in a stopped world.
        internal static void Capture(List<ServiceRecord> services, long now)
        {
            foreach (ServiceRecord notice in Notices)
                if (World.FindMobile(notice.Hirer) is PlayerMobile)
                    services.Add(notice.Snapshot());

            foreach (CharacterClone body in m_HireTable.Values)
            {
                if (!body.Paid || !body.Controlled || body.ControlMaster != body.m_Hirer
                    || body.Deleted || body.Original == null || body.Original.Deleted || body.m_Hirer.Deleted)
                    throw new InvalidDataException("Inconsistent clone agreement.");

                services.Add(new ServiceRecord { Kind = HireKind, Id = body.m_Lease, Original = body.Original.Serial,
                    Body = body.Serial, Hirer = body.m_Hirer.Serial, Contract = body.Pay, Earned = body.m_Received,
                    Status = body.m_Started == 0 ? "paused" : "active", ResumeUtc = now,
                    ExpiresUtc = checked(now + body.Remaining(now)) });
            }
        }

        internal static void ReadServices(ResidentState state)
        {
            Dictionary<int, bool> hirers = new Dictionary<int, bool>();
            Dictionary<int, bool> bodies = new Dictionary<int, bool>();
            Dictionary<Guid, bool> ids = new Dictionary<Guid, bool>();
            foreach (ServiceRecord s in state.Services)
            {
                if (s.Kind != NoticeKind && s.Kind != HireKind)
                    continue;

                Guid id;
                PlayerMobile hirer = ResidentRegistry.AsOriginal(World.FindMobile(s.Hirer));
                if (hirer == null || hirer.Deleted || !hirer.Player || !Guid.TryParseExact(s.Id, "N", out id)
                    || id == Guid.Empty || ids.ContainsKey(id))
                    throw new InvalidDataException("Invalid clone hirer or service identity.");
                ids.Add(id, true);

                if (s.Kind == NoticeKind)
                    continue;

                CharacterClone body = World.FindMobile(s.Body) as CharacterClone;
                if (body == null || body.Deleted || body.Original == null || body.Original.Serial != s.Original
                    || body.Original == hirer || body.ControlMaster != hirer || !body.Controlled
                    || hirers.ContainsKey(s.Hirer) || bodies.ContainsKey(s.Body) || body.ControlSlots != 4
                    || (s.Status != "paused" && s.Status != "active") || s.Contract < 1 || s.Earned < s.Contract
                    || s.Earned > 60000 || s.Earned % s.Contract != 0 || s.ResumeUtc != state.SavedUtc
                    || s.ExpiresUtc < s.ResumeUtc || s.ExpiresUtc - s.ResumeUtc > s.Earned / s.Contract * TimeSpan.TicksPerHour)
                    throw new InvalidDataException("Invalid clone agreement.");
                hirers.Add(s.Hirer, true);
                bodies.Add(s.Body, true);
            }

            foreach (ServiceRecord s in state.Services)
            {
                if (s.Kind == NoticeKind)
                    Notices.Add(s);
                if (s.Kind != HireKind)
                    continue;

                CharacterClone body = (CharacterClone)World.FindMobile(s.Body);
                body.m_Hirer = (PlayerMobile)World.FindMobile(s.Hirer);
                body.m_Lease = s.Id;
                body.m_Received = s.Earned;
                body.m_Pay = s.Contract;
                body.m_Unused = s.ExpiresUtc - s.ResumeUtc;
                body.m_HoldGold = (int)((body.m_Unused + TimeSpan.TicksPerHour - 1) / TimeSpan.TicksPerHour) * s.Contract;
                body.m_IsHired = true;
                m_HireTable.Add(body.m_Hirer, body);
            }
            state.Services.RemoveAll(s => s.Kind == NoticeKind || s.Kind == HireKind);
        }

        // Automatic stabling used to clear ControlMaster. Retire just the old double's
        // storage links before the normal startup sweep loses the evidence of its hirer.
        private static void ReleaseStoredHires(PlayerMobile owner)
        {
            if (owner == null || !owner.Player || owner.Deleted || owner.Stabled.Count == 0)
                return;

            for (int i = owner.Stabled.Count - 1; i >= 0; --i)
            {
                CharacterClone body = owner.Stabled[i] as CharacterClone;
                if (body == null || body.Deleted || body.Paid || body.Original == null
                    || !body.Original.Player || body.Original.AccessLevel != AccessLevel.Player
                    || body.Map != Map.Internal || (body.ControlMaster != null && body.ControlMaster != owner))
                    continue;

                owner.Stabled.RemoveAt(i);
                while (owner.AutoStabled.Remove(body)) { }
                for (int j = owner.StableAccounts.Count - 1; j >= 0; --j)
                    if (owner.StableAccounts[j].Pet == body)
                        owner.StableAccounts.RemoveAt(j);

                body.IsStabled = false;
                if (body.StableCustodian == owner)
                    body.StableCustodian = null;
                if (body.ControlMaster == owner || body.Controlled)
                    body.SetControlMaster(null);
                Notify(owner, "legacy");
                CloneOfflinePlayerCharacters.ReturnFree(body);
            }
        }

        internal static void LoadedHires()
        {
            if (ResidentRegistry.Reason != null)
                return;

            List<Mobile> population = new List<Mobile>(World.Mobiles.Values);
            foreach (Mobile m in population)
                ReleaseStoredHires(ResidentRegistry.AsOriginal(m));

            foreach (Mobile m in population)
            {
                CharacterClone body = m as CharacterClone;
                if (body == null || body.Deleted)
                    continue;

                MountClone copy = body.Mount as MountClone;
                if (copy != null)
                    copy.RestoreAppearance(body);

                if (body.Paid)
                {
                    if (body.PaidTicks == 0)
                        body.EndHire("expired", true);
                    else
                        body.Suspend();
                    continue;
                }

                body.Payday(body);
                if (body.Original == null || body.Original.AccessLevel != AccessLevel.Player)
                    continue;

                body.StopDeleteTimer();
                if (body.Friends != null)
                    body.Friends.Clear();
                PlayerMobile prior = body.ControlMaster as PlayerMobile;
                if (prior != null)
                {
                    body.SetControlMaster(null);
                    Notify(prior, "legacy");
                    CloneOfflinePlayerCharacters.ReturnFree(body);
                }
            }
        }
    }
}
