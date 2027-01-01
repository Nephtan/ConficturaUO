using System;
using Server.Items;
using Server.Mobiles;
using Server.Spells;
using Server.Spells.First;
using Server.Spells.Second;
using Server.Spells.Fourth;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class MageCare
    {
        private const int Heal = 3, Cure = 10, Greater = 28;
        private static readonly Type[] Pages = { typeof(HealScroll), typeof(CureScroll), typeof(GreaterHealScroll),
            typeof(MagicArrowScroll), typeof(HarmScroll), typeof(FireballScroll), typeof(LightningScroll), typeof(EnergyBoltScroll) };
        private static readonly int[] Numbers = { Heal, Cure, Greater, 4, 11, 17, 29, 41 };

        internal static Spellbook Book(ResidentMobile mage)
        {
            Item worn = mage.FindItemOnLayer(Layer.Talisman);
            if (worn != null && worn.GetType() == typeof(Spellbook))
                return (Spellbook)worn;
            foreach (Item item in mage.Backpack.Items)
                if (item.GetType() == typeof(Spellbook) && !item.Deleted && item.GetBounce() == null)
                    return (Spellbook)item;
            return null;
        }

        internal static Type Lesson(ResidentMobile mage, int page)
        {
            int i = Array.IndexOf(Numbers, page);
            return i >= 0 && Need(mage, Pages[i]) > 0 ? Pages[i] : null;
        }

        internal static int Need(ResidentMobile mage, Type product)
        {
            Spellbook book = Book(mage);
            if (product == typeof(Spellbook))
                return book == null ? 1 : 0;
            // The ordinary mage stops at third circle. Higher-circle scrolls
            // may be learned from a find, never assumed to be in retail stock.
            int i = Array.IndexOf(Pages, product);
            if (i < 0 || book == null || book.HasSpell(Numbers[i]) || mage.Backpack.GetAmount(product) != 0 ||
                Numbers[i] >= 24)
                return 0;
            return 1;
        }

        internal static bool StudyPage(Type kind)
        {
            return Array.IndexOf(Pages, kind) >= 0;
        }

        internal static bool StudyFind(ResidentMobile body, SpellScroll scroll)
        {
            int i = Array.IndexOf(Pages, scroll.GetType());
            Spellbook book = Book(body);
            return i >= 0 && book != null && scroll.Amount == 1 && scroll.SpellID == Numbers[i] &&
                !book.HasSpell(Numbers[i]) && body.Backpack.GetAmount(scroll.GetType()) == 0;
        }

        internal static bool Learn(ResidentMobile body, ResidentRecord person)
        {
            if (person.Job != "Mage" || !ResidentEconomy.Ready(body, person))
                return false;
            Spellbook book = Book(body);
            if (book == null)
                return false;
            foreach (Item item in body.Backpack.Items)
            {
                SpellScroll scroll = item as SpellScroll;
                if (scroll == null || !scroll.Movable || scroll.Deleted || scroll.Amount != 1 ||
                    scroll.GetBounce() != null || !scroll.VerifyMove(body) || !scroll.CheckLift(body))
                    continue;
                int i = Array.IndexOf(Pages, item.GetType());
                if (i < 0 || scroll.SpellID != Numbers[i] || book.HasSpell(Numbers[i]))
                    continue;
                return book.OnDragDrop(body, scroll) && scroll.Deleted && book.HasSpell(Numbers[i]);
            }
            return false;
        }

        private static bool Ready(ResidentMobile body, Spell spell, Mobile patient)
        {
            Spellbook book = Book(body);
            Container pack = body.Backpack;
            int needed = spell.ScaleMana(spell.GetMana());
            int garlic = pack.GetAmount(typeof(Garlic)), ginseng = pack.GetAmount(typeof(Ginseng));
            if (book == null || garlic < 1 || ginseng < 1 || body.Mana < needed)
                return false;
            if (spell is CureSpell)
                return patient.Poisoned && book.HasSpell(Cure);

            // Leave one complete cure even if no supplier is open at the next stop.
            if (patient.Poisoned || patient.HitsMax - patient.Hits < (patient == body ? 8 : 1) ||
                MortalStrike.IsWounded(patient) ||
                garlic < 2 || ginseng < 2 || pack.GetAmount(typeof(SpidersSilk)) == 0 ||
                body.Mana - needed < spell.ScaleMana(new CureSpell(body, null).GetMana()))
                return false;
            if (spell is GreaterHealSpell)
                return book.HasSpell(Greater) && pack.GetAmount(typeof(MandrakeRoot)) > 0;
            return spell is HealSpell && book.HasSpell(Heal);
        }

        internal static bool Treat(ResidentMobile body, ResidentRecord person)
        {
            return Treat(body, person, false);
        }

        internal static bool Treat(ResidentMobile body, ResidentRecord person, bool urgent)
        {
            if (person.Job != "Mage" || (!body.Poisoned && body.HitsMax - body.Hits < 8) ||
                body.TargetLocked || (urgent ? !ResidentDefense.Supplied(body, person) :
                    !ResidentEconomy.Ready(body, person)))
                return false;
            return Start(body, person, urgent, null);
        }

        internal static Spell Choice(ResidentMobile body, Mobile patient)
        {
            Spell spell;
            if (patient.Poisoned)
                spell = new CureSpell(body, null);
            else
            {
                if (patient.HitsMax - patient.Hits >= 25 && body.Skills.Magery.Base >= 55)
                {
                    Spell greater = new GreaterHealSpell(body, null);
                    if (Ready(body, greater, patient))
                        return greater;
                }
                spell = new HealSpell(body, null);
            }
            return Ready(body, spell, patient) ? spell : null;
        }

        internal static bool Treat(ResidentMobile body, ResidentRecord person, CompanionParty.Care care)
        {
            return care.Valid() && ResidentDefense.Supplied(body, person) && Start(body, person, true, care);
        }

        private static bool Start(ResidentMobile body, ResidentRecord person, bool urgent, CompanionParty.Care care)
        {
            Spell spell = Choice(body, care == null ? body : care.Patient);
            if (spell == null)
                return false;
            body.Assistance = care;
            body.UrgentTreatment = urgent;
            body.Treatment = spell;
            body.TreatmentEpoch = person.IntentEpoch;
            body.TreatmentMap = body.Map;
            if (spell.Cast())
            {
                if (TurnBasedCombatBridge.IsParticipant(body))
                    Resolve(body);
                return true;
            }
            body.Treatment = null;
            body.Assistance = null;
            return false;
        }

        // Finish only the cursor that this cast created. An active turn must
        // settle before its scheduler can spend another action or end the turn.
        private static bool Matching(ResidentMobile body, Spell spell, Target cursor)
        {
            return spell != null && body.Spell == spell && cursor != null &&
                ((spell is HealSpell && cursor is HealSpell.InternalTarget) ||
                 (spell is CureSpell && cursor is CureSpell.InternalTarget) ||
                 (spell is GreaterHealSpell && cursor is GreaterHealSpell.InternalTarget));
        }

        internal static void Prompt(ResidentMobile body)
        {
            Spell spell = body.Treatment;
            Target cursor = body.Target;
            if (!Matching(body, spell, cursor) || TurnBasedCombatBridge.IsParticipant(body))
                return;
            Timer.DelayCall(TimeSpan.Zero, delegate
            {
                if (body.Treatment == spell && body.Target == cursor && !TurnBasedCombatBridge.IsParticipant(body))
                    Resolve(body);
            });
        }

        internal static bool Resolve(ResidentMobile body)
        {
            Spell spell = body.Treatment;
            Target cursor = body.Target;
            if (!Matching(body, spell, cursor) || !ActorRoutine.OwnsClock(body))
                return false;

            CompanionParty.Care care = body.Assistance;
            Mobile patient = care == null ? body : care.Patient;
            body.Treatment = null;
            body.Assistance = null;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (World.Saving || World.Loading || ResidentRegistry.Paused || person == null ||
                person.IntentEpoch != body.TreatmentEpoch || body.Deleted || !body.Alive ||
                body.Map != body.TreatmentMap || !WorldActors.Playable(body.Map) || body.Blessed ||
                body.Frozen || body.Paralyzed || body.TargetLocked || body.Backpack == null ||
                (body.UrgentTreatment ? !ResidentDefense.Supplied(body, person) :
                    !DailyLife.Started(person, DateTime.UtcNow) || !ResidentEconomy.Terms.Enabled) ||
                (care != null && !care.Valid()) || !Ready(body, spell, patient))
                cursor.Cancel(body, TargetCancelType.Canceled);
            else
            {
                int before = body.Mana;
                cursor.Invoke(body, patient);
                if (body.Mana < before)
                    CompanionParty.Practiced(body, false);
            }
            return true;
        }
    }
}
