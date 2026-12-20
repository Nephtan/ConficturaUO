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
        private static readonly Type[] Pages = { typeof(HealScroll), typeof(CureScroll), typeof(GreaterHealScroll) };
        private static readonly int[] Numbers = { Heal, Cure, Greater };

        private static Spellbook Book(ResidentMobile mage)
        {
            Item worn = mage.FindItemOnLayer(Layer.Talisman);
            if (worn != null && worn.GetType() == typeof(Spellbook))
                return (Spellbook)worn;
            foreach (Item item in mage.Backpack.Items)
                if (item.GetType() == typeof(Spellbook) && !item.Deleted && item.GetBounce() == null)
                    return (Spellbook)item;
            return null;
        }

        internal static int Need(ResidentMobile mage, Type product)
        {
            Spellbook book = Book(mage);
            if (product == typeof(Spellbook))
                return book == null ? 1 : 0;
            // The ordinary mage stops at third circle. Fourth-circle scrolls
            // may be learned from a find, never assumed to be in retail stock.
            int i = Array.IndexOf(Pages, product);
            if (i < 0 || book == null || book.HasSpell(Numbers[i]) || mage.Backpack.GetAmount(product) != 0 ||
                Numbers[i] == Greater)
                return 0;
            return 1;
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

        private static bool Ready(ResidentMobile body, Spell spell)
        {
            Spellbook book = Book(body);
            Container pack = body.Backpack;
            int needed = spell.ScaleMana(spell.GetMana());
            int garlic = pack.GetAmount(typeof(Garlic)), ginseng = pack.GetAmount(typeof(Ginseng));
            if (book == null || garlic < 1 || ginseng < 1 || body.Mana < needed)
                return false;
            if (spell is CureSpell)
                return body.Poisoned && book.HasSpell(Cure);

            // Leave one complete cure even if no supplier is open at the next stop.
            if (body.Poisoned || body.HitsMax - body.Hits < 8 || MortalStrike.IsWounded(body) ||
                garlic < 2 || ginseng < 2 || pack.GetAmount(typeof(SpidersSilk)) == 0 ||
                body.Mana - needed < spell.ScaleMana(new CureSpell(body, null).GetMana()))
                return false;
            if (spell is GreaterHealSpell)
                return book.HasSpell(Greater) && pack.GetAmount(typeof(MandrakeRoot)) > 0;
            return spell is HealSpell && book.HasSpell(Heal);
        }

        internal static bool Treat(ResidentMobile body, ResidentRecord person)
        {
            if (person.Job != "Mage" || (!body.Poisoned && body.HitsMax - body.Hits < 8) ||
                !ResidentEconomy.Ready(body, person) || body.TargetLocked)
                return false;
            Spell spell;
            if (body.Poisoned)
                spell = new CureSpell(body, null);
            else
            {
                spell = new HealSpell(body, null);
                if (body.HitsMax - body.Hits >= 25 && body.Skills.Magery.Base >= 55)
                {
                    Spell greater = new GreaterHealSpell(body, null);
                    if (Ready(body, greater))
                        spell = greater;
                }
            }
            if (!Ready(body, spell))
                return false;
            body.Treatment = spell;
            body.TreatmentEpoch = person.IntentEpoch;
            body.TreatmentMap = body.Map;
            if (spell.Cast())
                return true;
            body.Treatment = null;
            return false;
        }

        // A non-client caster has no cursor owner. Complete only the matching
        // native cursor after OnCast returns. No pre-save cursor survives a boot.
        internal static void Prompt(ResidentMobile body)
        {
            Spell spell = body.Treatment;
            Target cursor = body.Target;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (spell == null || body.Spell != spell || cursor == null || person == null ||
                !((spell is HealSpell && cursor is HealSpell.InternalTarget) ||
                  (spell is CureSpell && cursor is CureSpell.InternalTarget) ||
                  (spell is GreaterHealSpell && cursor is GreaterHealSpell.InternalTarget)))
                return;
            long epoch = body.TreatmentEpoch;
            Map map = body.TreatmentMap;
            Timer.DelayCall(TimeSpan.Zero, delegate
            {
                if (body.Treatment != spell)
                    return;
                body.Treatment = null;
                if (body.Target != cursor)
                    return;
                if (body.Spell != spell || World.Saving || World.Loading || ResidentRegistry.Paused ||
                    person.IntentEpoch != epoch || ResidentRegistry.ActiveProfile(body) != person ||
                    !DailyLife.Started(person, DateTime.UtcNow) || !ResidentEconomy.Terms.Enabled ||
                    body.Deleted || !body.Alive || body.Map != map || !WorldActors.Playable(map) ||
                    body.Frozen || body.Paralyzed || body.TargetLocked || body.Backpack == null || !Ready(body, spell))
                {
                    cursor.Cancel(body, TargetCancelType.Canceled);
                    return;
                }
                cursor.Invoke(body, body);
            });
        }
    }
}
