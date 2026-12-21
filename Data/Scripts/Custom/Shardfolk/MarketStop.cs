// Use the resident's ordinary work turn to attend a public counter.
using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed partial class ResidentMobile
    {
        protected override void OnLocationChange(Point3D oldLocation)
        {
            ResidentEconomy.Leave(this);
            base.OnLocationChange(oldLocation);
        }

        protected override void OnMapChange(Map oldMap)
        {
            ResidentEconomy.Leave(this);
            base.OnMapChange(oldMap);
        }

        public override void OnCombatantChange()
        {
            ResidentEconomy.Leave(this);
            base.OnCombatantChange();
        }

        public override void OnDamage(int amount, Mobile from, bool willKill)
        {
            ResidentEconomy.Leave(this);
            base.OnDamage(amount, from, willKill);
        }

        public override void OnDelete()
        {
            ResidentEconomy.Leave(this);
            base.OnDelete();
        }
    }

    internal static partial class ResidentEconomy
    {
        // Only visible, accessible ordinary counters at the current stop. Never restock to get a quote.
        private static BaseVendor StopHere(ResidentMobile body)
        {
            BaseVendor closest = null;
            IPooledEnumerable nearby = body.GetMobilesInRange(5);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    BaseVendor shop = mobile as BaseVendor;
                    if (!PublicStop(body, shop))
                        continue;
                    double distance = body.GetDistanceToSqrt(shop);
                    if (closest == null || distance < body.GetDistanceToSqrt(closest) ||
                        (distance == body.GetDistanceToSqrt(closest) && (int)shop.Serial < (int)closest.Serial))
                        closest = shop;
                }
            }
            finally { nearby.Free(); }
            return closest;
        }

        private static StreetOffer Opposite(ResidentMobile actor, bool buying, int units, DateTime now)
        {
            StreetOffer best = null;
            IPooledEnumerable nearby = actor.GetMobilesInRange(2);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    ResidentMobile other = mobile as ResidentMobile;
                    if (other == null || other == actor || !Together(actor, other))
                        continue;
                    StreetOffer quote = OpenOffer(other, now);
                    if (quote == null || quote.Buying == buying || quote.Units != units || !quote.Mature(now))
                        continue;
                    if (best == null || (buying ? quote.Price < best.Price : quote.Price > best.Price) ||
                        (quote.Price == best.Price && quote.Opened < best.Opened))
                        best = quote;
                }
            }
            finally { nearby.Free(); }
            return best;
        }

        private static Bandage Supply(ResidentMobile body, ResidentRecord person, int units)
        {
            foreach (Item item in body.Backpack.Items)
                if (TextileWork.Parcel(body, person, item, units))
                    return (Bandage)item;
            Cloth input = TextileWork.Input(body, person, units);
            if (input == null || MerchantWork.Ask(typeof(Bandage)) <= 0)
                return null;
            return TextileWork.Dressings(body, person, input, units);
        }

        // Open at most one offer per work trip. If nobody accepts it,
        // resume the ordinary itinerary, including shops that do not have the item.
        internal static bool Attend(ResidentMobile body, ResidentRecord person, DateTime now,
            bool checkedSupply, ref bool visited)
        {
            if (person.Job != "Adventurer" && (person.Job != "Crafter" || person.Trade != "Tailoring"))
                return false;
            if (!Ready(body, person) || !Available(body, person, now))
            {
                Leave(body);
                return false;
            }
            StreetOffer mine = OpenOffer(body, now);
            if (mine == null)
            {
                if (visited)
                    return false;
                bool buying = person.Job == "Adventurer";
                int units = buying ? Errands.Need(body, typeof(Bandage)) : 10;
                if ((buying && !checkedSupply) || units <= 0)
                    return false;
                if (!buying && TextileWork.Input(body, person, units) == null &&
                    body.Backpack.GetAmount(typeof(Bandage)) == 0)
                    return false;
                BaseVendor stop = StopHere(body);
                if (stop == null)
                    return false;
                Bandage parcel = null;
                if (!buying)
                {
                    parcel = Supply(body, person, units);
                    if (parcel == null)
                        return false;
                }
                visited = true;
                mine = Post(body, person, stop, parcel);
                if (mine == null)
                    return false;
                MarketEvent(body, "posted", mine);
            }
            StreetOffer other = Opposite(body, mine.Buying, mine.Units, DateTime.UtcNow);
            if (other != null)
            {
                if (MatchOffers(body, mine.Buying ? mine : other, mine.Buying ? other : mine))
                {
                    MarketEvent(body, "settled", other);
                    DailyLife.Wait(person, now, 3);
                    return true;
                }
                MarketEvent(body, "refused", other);
            }
            DailyLife.Wait(person, now, 5);
            return true;
        }

        internal static event Action<ResidentMobile, string, StreetOffer> ObservedOffer;

        private static void MarketEvent(ResidentMobile body, string action, StreetOffer offer)
        {
            Action<ResidentMobile, string, StreetOffer> handler = ObservedOffer;
            if (handler != null)
                handler(body, action, offer);
        }
    }
}
