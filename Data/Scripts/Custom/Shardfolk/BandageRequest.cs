// Remember a public meeting place without reserving stock or payment.
using System;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class ResidentEconomy
    {
        internal static int HeardRequest(ResidentMobile maker, ResidentRecord person, DateTime now)
        {
            if (!ActorRoutine.OwnsStep(maker) || person.Job != "Crafter" || person.Trade != "Tailoring" ||
                !Available(maker, person, now) || StopHere(maker) == null)
                return 0;

            int best = 0;
            IPooledEnumerable local = maker.GetMobilesInRange(2);
            try
            {
                foreach (Mobile visitor in local)
                {
                    ResidentMobile other = visitor as ResidentMobile;
                    if (other == null || other == maker || !Together(maker, other))
                        continue;

                    // Asking about supplies is allowed before the minute is up.
                    // MatchOffers still requires a mature standing instruction.
                    StreetOffer bid = OpenOffer(other, now);
                    if (bid != null && bid.Buying && bid.Units == 10 && bid.Price > best)
                        best = bid.Price;
                }
            }
            finally { local.Free(); }
            return best;
        }
    }

    internal static partial class DailyLife
    {
        private sealed class DressingLead
        {
            internal Map Facet;
            internal Point3D Stop;
            internal bool Returning, Missed;
        }

        private static bool NeedScissorsOnly(ResidentMobile body, ResidentRecord person)
        {
            if (person.Job != "Crafter" || person.Trade != "Tailoring" ||
                body.Backpack == null || body.Backpack.GetAmount(typeof(Bandage)) != 0 ||
                body.Backpack.GetAmount(typeof(UncutCloth)) != 0)
                return false;
            WorkshopOrders.Order order = WorkshopOrders.Select(body, person);
            return order != null && order.Material == typeof(Cloth) && order.Tool == null;
        }

        // The ordinary shears purchase checks the price again during settlement.
        // For this extra route, require a current visible opportunity even at the till.
        internal static bool CanBuyForDressings(ResidentMobile body, ResidentRecord person, int price)
        {
            if (WorkGear.Tool(body, typeof(SewingKit)) != null)
                return true;
            if (!NeedScissorsOnly(body, person))
                return false;

            Outing trip;
            int period;
            Current(person, out period);
            return price > 0 && Days.TryGetValue(body, out trip) && trip.Period == period &&
                trip.Dressings != null && !trip.Dressings.Missed && trip.Dressings.Facet == body.Map &&
                ResidentEconomy.HeardRequest(body, person, DateTime.UtcNow) > price;
        }

        internal static void MissedScissors(ResidentMobile body)
        {
            Outing trip;
            if (Days.TryGetValue(body, out trip) &&
                trip.Dressings != null && !trip.Dressings.Missed)
            {
                trip.Dressings.Missed = true;
                Notice(body, "dressings", "declined");
            }
        }

        private static bool ConsiderDressings(ResidentMobile body, ResidentRecord person, Outing trip,
            DateTime now, ref bool atStop)
        {
            if (trip.AskedAboutDressings || !NeedScissorsOnly(body, person) ||
                !ResidentEconomy.Ready(body, person) || !CraftWork.TimeLeft(person, now) ||
                !ActorRoutine.OwnsStep(body) || body.Hunger < 6 || body.HitsMax - body.Hits >= 8 ||
                body.Poisoned || BleedAttack.IsBleeding(body) || body.Combatant != null ||
                FieldWork.Busy(body) || CraftWork.Busy(body) || TextileWork.Busy(body))
                return false;

            Cloth made = TextileWork.Input(body, person, 10);
            if (made == null && body.Backpack.GetAmount(typeof(Cloth)) != 0)
                return false;
            if (trip.Dressings == null)
            {
                if (ResidentEconomy.HeardRequest(body, person, now) <= 0)
                    return false;
                trip.Dressings = new DressingLead { Facet = body.Map, Stop = body.Location };
                Notice(body, "dressings", "heard");
            }
            DressingLead lead = trip.Dressings;
            if (lead.Missed || made == null)
                return false;
            if (lead.Facet != body.Map || !RoadGraph.PublicFloor(lead.Facet, lead.Stop) ||
                !body.InRange(lead.Stop, WorkRadius))
            {
                lead.Missed = true;
                return false;
            }
            if (body.Location == lead.Stop)
            {
                atStop = true;
                return false;
            }
            if (!lead.Returning && ResidentTravel.StartLocal(body, lead.Stop, 0, true))
            {
                lead.Returning = true;
                trip.Target = null;
                trip.Scan = null;
                trip.Walking = false;
                trip.Epoch = person.IntentEpoch;
                Notice(body, "dressings", "return");
                return true;
            }
            lead.Missed = true;
            Notice(body, "dressings", "missed");
            return false;
        }
    }
}
