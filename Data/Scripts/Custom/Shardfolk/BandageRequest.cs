// Remember a public meeting place without reserving stock or payment.
using System;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class ResidentEconomy
    {
        internal static StreetOffer DressingRequest(ResidentMobile maker, ResidentRecord person, DateTime now)
        {
            if (!ActorRoutine.OwnsStep(maker) || person.Job != "Crafter" || person.Trade != "Tailoring" ||
                !Available(maker, person, now) || StopHere(maker) == null)
                return null;

            // Hearing a request does not remove the standing offer's protected minute.
            return Opposite(maker, false, null, now, true);
        }

        internal static int HeardRequest(ResidentMobile maker, ResidentRecord person, DateTime now)
        {
            StreetOffer bid = DressingRequest(maker, person, now);
            return bid == null ? 0 : bid.Price;
        }
    }

    internal static partial class DailyLife
    {
        private sealed class DressingLead
        {
            internal Map Facet;
            internal Point3D Stop;
            internal bool Returning, Missed;
            internal int Units;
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

            if (trip.Dressings == null)
            {
                ResidentEconomy.StreetOffer bid = ResidentEconomy.DressingRequest(body, person, now);
                if (bid == null || (body.Backpack.GetAmount(typeof(Cloth)) != 0 &&
                    TextileWork.Input(body, person, bid.Units) == null))
                    return false;
                trip.Dressings = new DressingLead { Facet = body.Map, Stop = body.Location, Units = bid.Units };
                Notice(body, "dressings", "heard");
            }
            DressingLead lead = trip.Dressings;
            if (lead.Missed || TextileWork.Input(body, person, lead.Units) == null)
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
