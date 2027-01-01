// Compare one paying job before starting a destination search.
// The offer service owns discovery, route, protection, revalidation and payment.
using System;
using Server.Items;
using Server.Mobiles;
using Server.Misc;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class DailyLife
    {
        private static bool CompareAtWork(ResidentMobile body, ResidentRecord person, Outing trip)
        {
            return person.Job == "Crafter" && person.Trade == "Blacksmith" &&
                trip.Choice == 0 && trip.Appointment == null && trip.Target == null && trip.Scan == null &&
                !trip.Walking && trip.ShopTool == WorkRoute.Need.None && trip.ToolSearch == WorkRoute.Need.None &&
                !SeekingMaterials(body) && (body.ToolBatch == null || body.ToolBatch.Inventory != null);
        }

        private static bool BeforeDestination(ResidentMobile body, ResidentRecord person, Outing trip,
            DateTime now, WorkRoute.Need work)
        {
            if (!ResidentEconomy.HasNotices || now < trip.CheckOffersAfter ||
                (work != WorkRoute.Need.Smithy && work != WorkRoute.Need.Forge &&
                work != WorkRoute.Need.Factor && work != WorkRoute.Need.WorkshopSupply) ||
                (body.ToolBatch != null && body.ToolBatch.Inventory == null))
                return false;
            trip.ShopInputs = true;
            try
            {
                Notice(body, "work-compare", work.ToString());
                return ConsiderMarketTrip(body, person, trip, now);
            }
            finally
            {
                if (trip.Appointment == null)
                    trip.EndComparison();
            }
        }
    }

    internal static partial class WorkshopOrders
    {
        // A public lot takes one place and at most one stone for ten regular ingots.
        // Keep a separate slot and the normal 12-stone working margin for the product.
        private static bool BatchRoom(ResidentMobile body, ResidentRecord person, int available)
        {
            Container pack = body.Backpack;
            return available > 0 && available <= TradeBook.DirectLimit && CraftWork.Space(body, person) &&
                person.Lots.Count < WorkLots.Limit - 1 && (pack.MaxItems == 0 || pack.TotalItems + 1 < pack.MaxItems) &&
                (pack.MaxWeight == 0 || pack.TotalWeight + 13 <= pack.MaxWeight) &&
                Mobile.BodyWeight + body.TotalWeight + 13 <= WeightOverloading.GetMaxWeight(body);
        }

        // Compare just the output that can be made now. An offer must bear its entire
        // price, with no forecast for leftovers. Historical debits remain on physical lots.
        private static double LocalGain(ResidentMobile body, Order basic, Type product, int required, int held,
            GenericBuyInfo shelf, long spendable, double expected, double wear)
        {
            if (expected <= wear)
                return 0;
            int missing = Math.Max(0, required - held);
            int price = MerchantWork.Ask(typeof(IronIngot));
            if (missing != 0)
            {
                if (shelf == null || shelf.Hue != 0 || shelf.Price <= 0 || shelf.Amount < missing ||
                    (long)missing * shelf.Price > spendable)
                    return 0;
                price = shelf.Price;
            }
            // The ordinary shop buys a shortfall only for the current recipe when stock
            // is mixed. Other shelf batches are evaluated by the existing ShelfGain.
            if (price <= 0 || (missing != 0 && (held == 0 || basic.Recipe.ItemType != product)))
                return 0;
            double gain = expected - (long)price * required - wear;
            if (gain <= 0)
                return 0;
            Order ready = Plan(body, basic.System, basic.Tools, product);
            return ready != null && ready.Material == typeof(IronIngot) && ready.Short == missing ? gain : 0;
        }
    }
}
