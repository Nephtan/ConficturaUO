using System;
using Server.Items;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class RoadCare
    {
        private static Item Carried(ResidentMobile body, Type kind)
        {
            foreach (Item item in body.Backpack.Items)
                if (!item.Deleted && item.GetType() == kind && item.Amount > 0 && item.Movable &&
                    item.GetBounce() == null && item.IsAccessibleTo(body) && item.VerifyMove(body))
                    return item;
            return null;
        }

        private static bool Drink(ResidentMobile body, Type kind)
        {
            BasePotion dose = Carried(body, kind) as BasePotion;
            if (dose == null || !BasePotion.HasFreeHand(body) ||
                (dose is HealPotion && !body.CanBeginAction(typeof(BaseHealPotion))))
                return false;
            int before = dose.Amount;
            dose.OnDoubleClick(body);
            return dose.Deleted || dose.Amount < before;
        }

        internal static bool Treat(ResidentMobile body, ResidentRecord person)
        {
            if (person.Job != "Adventurer" || body.Blessed || body.TargetLocked ||
                !ResidentEconomy.Ready(body, person) || BandageContext.GetContext(body) != null)
                return false;

            bool bleed = BleedAttack.IsBleeding(body);
            bool poison = body.Poisoned;
            int deficit = body.HitsMax - body.Hits;
            if (!poison && !bleed && deficit < 8)
                return false;
            if (poison && Drink(body, typeof(CurePotion)))
                return true;

            if (body.Hunger >= 6 && (bleed || body.Skills.Healing.Value >= 30) &&
                (!poison || (body.Skills.Healing.Value >= 60 && body.Skills.Anatomy.Value >= 60)))
            {
                Bandage cloth = Carried(body, typeof(Bandage)) as Bandage;
                if (cloth != null)
                {
                    cloth.OnDoubleClick(body);
                    Target target = body.Target;
                    if (target != null)
                    {
                        target.Invoke(body, body);
                        if (BandageContext.GetContext(body) != null)
                            return true;
                    }
                }
            }
            return !bleed && !poison && !MortalStrike.IsWounded(body) && Drink(body, typeof(HealPotion));
        }
    }
}
