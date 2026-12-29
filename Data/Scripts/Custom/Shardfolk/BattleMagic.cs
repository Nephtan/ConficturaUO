using System;
using Server.Items;
using Server.Mobiles;
using Server.Spells;
using Server.Spells.First;
using Server.Spells.Second;
using Server.Spells.Third;
using Server.Spells.Fourth;
using Server.Spells.Sixth;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    // A cast belongs to one actor, one plan and one opponent. Never select a
    // replacement target after the cursor or a delayed spell has been issued.
    internal sealed class BattleMagic
    {
        private readonly ResidentMobile m_Caster;
        private readonly ResidentRecord m_Profile;
        private readonly long m_Epoch;
        private readonly Map m_Map;
        private readonly Mobile m_Foe;
        private readonly Spell m_Spell;
        private readonly int m_Page;
        private Timer m_Damage;
        private Mobile m_Recipient;
        private Action m_Apply;
        private DateTime m_Due;
        private Timer m_Wait;

        private BattleMagic(ResidentMobile caster, ResidentRecord profile, Mobile foe, Spell spell, int page)
        {
            m_Caster = caster;
            m_Profile = profile;
            m_Epoch = profile.IntentEpoch;
            m_Map = caster.Map;
            m_Foe = foe;
            m_Spell = spell;
            m_Page = page;
        }

        private bool Engaged()
        {
            return m_Profile == ResidentRegistry.ActiveProfile(m_Caster) && m_Profile.IntentEpoch == m_Epoch &&
                m_Map == m_Caster.Map && m_Caster.Combatant == m_Foe &&
                m_Caster.CanBeHarmful(m_Foe, false) && ActorRoutine.Perceives(m_Caster, m_Foe, 10);
        }

        private static bool Prepared(ResidentMobile body, Spellbook book, Spell spell, int page)
        {
            if (book == null || !book.HasSpell(page) || body.Skills.Magery.Value < Minimum(page) ||
                body.Mana - spell.ScaleMana(spell.GetMana()) < (body.ManaMax + 4) / 5)
                return false;

            foreach (Type type in spell.Reagents)
                if (body.Backpack.GetAmount(type) < 1)
                    return false;
            return true;
        }

        private static int Minimum(int page)
        {
            switch (page)
            {
                case 41: return 80;
                case 29: return 65;
                case 17: return 50;
                default: return 30;
            }
        }

        private static Spell AttackSpell(ResidentMobile body, int page)
        {
            switch (page)
            {
                case 41: return new EnergyBoltSpell(body, null);
                case 29: return new LightningSpell(body, null);
                case 17: return new FireballSpell(body, null);
                case 11: return new HarmSpell(body, null);
                default: return new MagicArrowSpell(body, null);
            }
        }

        // Search and checkout share the same first usable attack. A reagent
        // stall is useful only after the book and a matching lesson are owned.
        internal static Type FirstLesson(ResidentMobile body, Predicate<Type> available, out bool supplied)
        {
            Spell ignored;
            return FirstLesson(body, available, out supplied, out ignored);
        }

        internal static Type FirstLesson(ResidentMobile body, Predicate<Type> available, out bool supplied,
            out Spell attack)
        {
            attack = null;
            supplied = false;
            Spellbook book = MageCare.Book(body);
            if (book == null)
                return available(typeof(Spellbook)) ? typeof(Spellbook) : null;

            Type best = null;
            int fewest = Int32.MaxValue;
            foreach (int page in Preference)
            {
                if (body.Skills.Magery.Value < Minimum(page))
                    continue;
                bool learned = book.HasSpell(page);
                Type product = learned ? null : MageCare.Lesson(body, page);
                if (!learned && (product == null || !available(product)))
                    continue;
                Spell spell = AttackSpell(body, page);
                if (body.ManaMax - spell.ScaleMana(spell.GetMana()) < (body.ManaMax + 4) / 5)
                    continue;
                int missing = learned ? 0 : 1;
                foreach (Type ingredient in spell.Reagents)
                {
                    if (body.Backpack.GetAmount(ingredient) != 0)
                        continue;
                    ++missing;
                    if (learned && product == null && available(ingredient))
                        product = ingredient;
                }
                if (missing == 0)
                {
                    supplied = true;
                    attack = null;
                    return null;
                }
                if (product != null && missing < fewest)
                {
                    fewest = missing;
                    best = product;
                    attack = learned ? spell : null;
                }
            }
            return best;
        }

        private static BattleMagic Choose(ResidentMobile body, ResidentRecord person, Mobile foe)
        {
            Spellbook book = MageCare.Book(body);
            if (book == null)
                return null;

            foreach (int page in Preference)
            {
                if (!book.HasSpell(page) || body.Skills.Magery.Value < Minimum(page))
                    continue;
                Spell spell = AttackSpell(body, page);
                if (Prepared(body, book, spell, page))
                    return new BattleMagic(body, person, foe, spell, page);
            }
            return null;
        }

        internal static bool ReadyForHunt(ResidentMobile body, ResidentRecord profile)
        {
            return body.Backpack != null && Choose(body, profile, null) != null;
        }

        private static readonly int[] Preference = { 41, 29, 17, 11, 4 };

        internal static string Fight(ResidentMobile body, Mobile foe, ref DateTime next)
        {
            if (body.Skills.Magery.Value < 30 || !ActorRoutine.Perceives(body, foe, 10) ||
                body.Spell != null || body.Target != null)
                return null;

            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (!ResidentDefense.Supplied(body, person))
                return null;

            DateTime now = TurnBasedCombatBridge.GetTime(body);
            bool pure = body.Skills.Magery.Value > ResidentDefense.Martial(body);
            if (body.Impact != null || now < next || now < body.NextSpellTime)
                return pure && !body.InRange(foe, 1) ? "focus" : null;

            BattleMagic attempt = Choose(body, person, foe);
            if (attempt == null || !attempt.Engaged())
                return null;

            body.Direction = body.GetDirectionTo(foe);
            body.Attempt = attempt;
            if (!attempt.m_Spell.Cast())
            {
                body.Attempt = null;
                return null;
            }
            next = now.AddMilliseconds(pure ? 1500 : 6000);
            if (TurnBasedCombatBridge.IsParticipant(body))
                Resolve(body);
            return "cast";
        }

        private bool Matches(Target cursor)
        {
            return m_Caster.Spell == m_Spell && cursor != null &&
                cursor.GetType().DeclaringType == m_Spell.GetType() && cursor.GetType().Name == "InternalTarget" &&
                (cursor.Flags & TargetFlags.Harmful) != 0;
        }

        internal void Prompt(Target cursor)
        {
            if (!Matches(cursor) || TurnBasedCombatBridge.IsParticipant(m_Caster))
                return;
            Timer.DelayCall(TimeSpan.Zero, delegate
            {
                if (m_Caster.Attempt == this && m_Caster.Target == cursor &&
                    !TurnBasedCombatBridge.IsParticipant(m_Caster))
                    Resolve(m_Caster);
            });
        }

        internal static bool Resolve(ResidentMobile body)
        {
            BattleMagic attempt = body.Attempt;
            Target cursor = body.Target;
            if (attempt == null || !attempt.Matches(cursor) || !ActorRoutine.OwnsClock(body))
                return false;
            try
            {
                if (!attempt.Engaged() || !ResidentDefense.Supplied(body, attempt.m_Profile) ||
                    !Prepared(body, MageCare.Book(body), attempt.m_Spell, attempt.m_Page))
                    cursor.Cancel(body, TargetCancelType.Canceled);
                else
                {
                    using (CompanionParty.ContactWith(body, attempt.m_Foe, null))
                        cursor.Invoke(body, attempt.m_Foe);
                }
            }
            finally
            {
                if (body.Attempt == attempt)
                    body.Attempt = null;
            }
            return true;
        }

        // The ordinary spell timer still computes the damage, resistance,
        // leech and callback sequence. Only its due time changes clocks.
        internal bool Launch(Spell spell, Mobile recipient, Timer damage, Action apply)
        {
            if (spell != m_Spell)
                return false;
            if (m_Caster.Impact != null || (recipient != m_Foe && recipient != m_Caster))
            {
                if (!spell.DelayedDamageStacking && spell.CurrentDamage(recipient, damage))
                    spell.RemoveDelayedDamageContext(recipient);
                return true;
            }

            m_Damage = damage;
            m_Recipient = recipient;
            m_Apply = apply;
            m_Caster.Impact = this;
            m_Due = TurnBasedCombatBridge.GetTime(m_Caster) + damage.Delay;
            if (!TurnBasedCombatBridge.IsParticipant(m_Caster))
                Start();
            return true;
        }

        private void Start()
        {
            TimeSpan left = m_Due - DateTime.Now;
            Timer wait = null;
            wait = Timer.DelayCall(left < TimeSpan.Zero ? TimeSpan.Zero : left, delegate
            {
                if (m_Wait == wait && m_Caster.Impact == this && !TurnBasedCombatBridge.IsParticipant(m_Caster))
                    Land(null);
            });
            m_Wait = wait;
        }

        internal void Capture()
        {
            if (m_Wait != null)
                m_Wait.Stop();
            m_Wait = null;
        }

        internal void Release(DateTime logical, DateTime wall)
        {
            m_Due = TurnBasedCombatManager.ComputeRebasedCooldown(m_Due, logical, wall);
            Start();
        }

        private void Land(TurnParticipant participant)
        {
            Capture();
            m_Caster.Impact = null;
            if (!m_Spell.DelayedDamageStacking && !m_Spell.CurrentDamage(m_Recipient, m_Damage))
                return;

            IDisposable scope = null;
            try
            {
                if (!Engaged())
                    return;
                if (participant != null)
                {
                    scope = TurnBasedCombatManager.Instance.BeginResidentImpact(participant, m_Recipient);
                    if (scope == null)
                        return;
                }
                else if (TurnBasedCombatBridge.IsParticipant(m_Recipient))
                    return;
                using (CompanionParty.ContactWith(m_Caster, m_Recipient, null))
                    m_Apply();
            }
            finally
            {
                if (scope != null)
                    scope.Dispose();
                if (!m_Spell.DelayedDamageStacking && m_Spell.CurrentDamage(m_Recipient, m_Damage))
                    m_Spell.RemoveDelayedDamageContext(m_Recipient);
            }
        }

        internal static void Advance(TurnParticipant participant)
        {
            ResidentMobile body = participant.Mobile as ResidentMobile;
            if (body != null && body.Impact != null && body.Impact.m_Due <= participant.LogicalTime)
                body.Impact.Land(participant);
        }

        internal static void Reconcile(ResidentMobile body)
        {
            if (body.Attempt != null && body.Spell != body.Attempt.m_Spell)
                body.Attempt = null;
            if (body.Treatment != null && body.Spell != body.Treatment)
            {
                body.Treatment = null;
                body.Assistance = null;
            }
        }
    }
}
