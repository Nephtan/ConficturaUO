using System;
using System.Collections.Generic;
using System.Threading;
using Server.Engines.Craft;
using Server.Items;
using Server.Misc;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class CraftWork
    {
        internal const int AttemptLimit = 12;
        private sealed class Attempt
        {
            internal ResidentRecord Person;
            internal WorkshopOrders.Order Order;
            internal Waypoint Site;
            internal Point3D Origin;
            internal DateTime Until;
            internal long Epoch;
            internal string Report;
            internal bool Exceptional, AtCounter;
            internal Board Wood;
            internal List<Item> Lessons;
            internal int Before, Used, Cost;
        }

        private static readonly Dictionary<ResidentMobile, Attempt> Pending =
            new Dictionary<ResidentMobile, Attempt>();

        internal static void Boards(ResidentMobile body, Board boards, int count, int price)
        {
            if (boards == null || boards.Amount != count || boards.Parent != body.Backpack ||
                !WorkshopOrders.PlainMaterial(boards) || price < 0)
                return;
            body.BowBoards = boards;
            body.BoardUnits = count;
            body.BoardLeft = count;
            body.BoardPrice = price;
        }

        // Snapshot one known, unmixed input just before the ordinary craft system
        // consumes it. Unknown costs leave the normal workshop and NPC route intact.
        private static void BowCost(ResidentMobile body, Attempt attempt)
        {
            WorkshopOrders.Order order = attempt.Order;
            if (order.Recipe.ItemType != typeof(Bow) || order.Material != typeof(Board))
                return;
            attempt.Wood = null;
            Board boards = body.Backpack.FindItemByType(typeof(Board)) as Board;
            if (!TextileWork.Plain(body, boards, typeof(Board)) || !WorkshopOrders.PlainMaterial(boards) ||
                body.Backpack.GetAmount(typeof(Board)) != boards.Amount || IssuedPiece.Recorded(attempt.Person, boards))
                return;
            int units = order.Recipe.Resources.GetAt(0).Amount;
            if (units <= 0 || boards.Amount < units || order.Tool.UsesRemaining <= 0)
                return;
            int price, original;
            if (boards == body.BowBoards && boards.Amount == body.BoardLeft)
            {
                price = body.BoardPrice;
                original = body.BoardUnits;
            }
            else
            {
                WorkLot lot = attempt.Person.Lots.Find(l => l.Serial == boards.Serial &&
                    (l.Source == "Listing" || l.Source == "Lesson" || l.Source == "Gather"));
                if (lot == null || lot.Units != boards.Amount || !WorkLots.Held(body, lot))
                    return;
                price = lot.Cost;
                if (lot.Source == "Gather")
                {
                    // Milled boards have no purchase price. Account for the axe below.
                    if (price != 0)
                        return;
                    original = lot.Units;
                }
                else
                {
                    SettlementRecord payment = attempt.Person.Transactions.FindLast(r => r.Item == boards.Serial);
                    string purchase = lot.Source == "Lesson" ? "Training" : "Listing";
                    if (payment == null || payment.Kind != purchase || payment.State != "Settled" || price <= 0 ||
                        payment.Gold != price || payment.CreatedUtc > lot.MadeUtc || payment.Quantity < lot.Units)
                        return;
                    original = payment.Quantity;
                }
            }
            int replacement = WorkGear.Replacement(attempt.Person, order.Tool);
            if (replacement <= 0 || price > 60000 || original < boards.Amount)
                return;
            double wear = (double)replacement / order.Tool.UsesRemaining;
            if (price == 0)
            {
                Item axe = FieldWork.Tool(body, false);
                int value = axe == null ? 0 : WorkGear.Replacement(attempt.Person, axe);
                int remaining = WorkGear.Uses(axe);
                if (value <= 0 || remaining <= 0)
                    return;
                wear += (double)value / remaining;
            }
            attempt.Wood = boards;
            attempt.Before = boards.Amount;
            attempt.Used = units;
            attempt.Cost = (int)Math.Ceiling((double)price * units / original + wear);
        }

        // Quote from the same single lot and tool wear as actual production.
        // Nothing is reserved or consumed while the customer considers the price.
        internal static int BowEstimate(ResidentMobile body, ResidentRecord person, int retail)
        {
            if (person.Job != "Crafter" || person.Trade != "Bowcraft" || !Space(body, person) ||
                !TimeLeft(person, DateTime.UtcNow) || !body.CanBeginAction(typeof(CraftSystem)) ||
                WorkRoute.SaleItem(body, person) != null)
                return 0;
            WorkshopOrders.Order order = WorkshopOrders.Select(body, person);
            if (order == null || order.Recipe.ItemType != typeof(Bow) || order.Short != 0 ||
                order.Tool == null || order.Tool.CraftSystem != order.System)
                return 0;
            Attempt estimate = new Attempt { Person = person, Order = order };
            BowCost(body, estimate);
            if (estimate.Wood == null || estimate.Cost <= 0)
                return 0;
            int price = ResidentEconomy.BowAsk(body, null, estimate.Cost, retail);
            bool qualified = true;
            double chance = order.Recipe.GetSuccessChance(body, order.Material, order.System, false, ref qualified);
            return qualified && Math.Min(1.0, chance) * price > estimate.Cost ? price : 0;
        }

        internal static bool Busy(ResidentMobile body)
        {
            return body != null && Pending.ContainsKey(body);
        }

        // A free supply of gathered wood cannot extend a work day indefinitely.
        // An interrupted order counts, including one interrupted by a restart.
        internal static bool TimeLeft(ResidentRecord person, DateTime now)
        {
            long cutoff = now.AddHours(-2).Ticks;
            int count = person.WorkStarts.Count;
            return (count == 0 || person.WorkStarts[count - 1] <= now.Ticks) &&
                (count < AttemptLimit || person.WorkStarts[0] <= cutoff);
        }

        internal static bool Space(ResidentMobile body, ResidentRecord person)
        {
            Container pack = body.Backpack;
            return pack != null && pack.Parent == body && !pack.Deleted && person.Lots.Count < WorkLots.Limit &&
                (pack.MaxItems == 0 || pack.TotalItems < pack.MaxItems) &&
                (pack.MaxWeight == 0 || pack.TotalWeight + 12 <= pack.MaxWeight) &&
                Mobile.BodyWeight + body.TotalWeight + 12 <= WeightOverloading.GetMaxWeight(body);
        }

        // The space beside a counter or doorway must stay clear throughout the craft.
        private static bool Clear(ResidentMobile body, ResidentRecord person, Point3D spot, DateTime now)
        {
            if (!StandingSpots.Available(body.Map, spot, body, now) ||
                StandingSpots.Traffic(body.Map, spot) != 0 || RoadDanger.Avoid(person, body.Map, spot, now))
                return false;

            IPooledEnumerable nearby = body.Map.GetMobilesInRange(spot, 1);
            try
            {
                foreach (Mobile other in nearby)
                    if (other != body && (other is Server.Mobiles.BaseVendor || other is Server.Mobiles.PlayerVendor) &&
                        Math.Abs(other.Z - spot.Z) < 16 && body.CanSee(other))
                        return false;
            }
            finally
            {
                nearby.Free();
            }
            return true;
        }

        private static bool CanWorkNearby(ResidentMobile body, ResidentRecord person)
        {
            return person.Job == "Crafter" && person.Trade != "Blacksmith" &&
                body.Map.MapIndex == person.MapIndex && body.CharacterPublicDoor == null;
        }

        internal static Waypoint Nearby(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (!CanWorkNearby(body, person))
                return null;
            Point3D here = body.Location;
            if (Clear(body, person, here, now))
                return new Waypoint(SiteUse.Handwork, body.Map, here, 0, 0, false);

            // Consider only a reversible step within the same region.
            for (int i = 0; i < 8; ++i)
            {
                RoadGraph.Link step = ResidentTravel.SideStep(body, (Direction)i, now);
                if (step != null && Region.Find(step.End, body.Map) == Region.Find(here, body.Map) &&
                    Clear(body, person, step.End, now))
                    return new Waypoint(SiteUse.Handwork, body.Map, step.End, 0, 0, false);
            }
            return null;
        }

        internal static bool Portable(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            return CanWorkNearby(body, person) && site.Purpose == SiteUse.Handwork &&
                site.Facet == body.Map && site.Reach == 0 &&
                body.InRange(site.Focus, 1) && Clear(body, person, site.Focus, DateTime.UtcNow);
        }

        private static bool AtBench(ResidentMobile body, ResidentRecord person, Waypoint site, bool counter)
        {
            if (!DailyLife.Eligible(body, site) || !body.InRange(site.Focus, site.Reach) ||
                Math.Abs(site.Focus.Z - body.Z) > 16)
                return false;
            if (counter)
                return person.Trade == "Bowcraft" && ResidentEconomy.PublicStop(body, site.Entity as Server.Mobiles.BaseVendor);
            if (person.Trade == "Blacksmith")
                return (site.Purpose == SiteUse.Forge || site.Purpose == SiteUse.Anvil) &&
                    Waypoint.Workshop(body.Map, body.Location);
            if (site.Purpose == SiteUse.Handwork)
                return body.Location == site.Focus && Portable(body, person, site);
            return site.Purpose == SiteUse.Residence && site.Focus == HomeLife.Primary(body, person) &&
                body.Map.MapIndex == person.MapIndex;
        }

        private static string Refused(ResidentRecord person, string reason)
        {
            ResidentStats.Craft(person, CraftEvent.Refused);
            return reason;
        }

        internal static string Start(ResidentMobile body, ResidentRecord person, Waypoint site, bool counter = false)
        {
            if (person.Job != "Crafter" || Busy(body) || FieldWork.Busy(body) ||
                !ResidentEconomy.Ready(body, person) || !body.CanBeginAction(typeof(CraftSystem)) ||
                !TimeLeft(person, DateTime.UtcNow))
                return null;
            WorkshopOrders.Order order = WorkshopOrders.Select(body, person);
            if (order != null && order.Inventory != null)
            {
                if (counter || order.Tool == null || !WorkshopOrders.ReadyStock(body, person, order))
                {
                    body.ToolBatch = null;
                    return null;
                }
            }
            else if (WorkRoute.SaleItem(body, person) != null)
                return null;
            if (order == null || order.Tool == null || order.Short != 0)
                return Refused(person, "I still need supplies before I can work.");
            if ((counter && order.Recipe.ItemType != typeof(Bow)) || !AtBench(body, person, site, counter))
                return Refused(person, "I couldn't get into position to work.");
            WorkLots.Reconcile(body, person);
            if (!Space(body, person))
            {
                ResidentStats.Add(ResidentEvent.NoRoom);
                return Refused(person, "I need to make room in my pack first.");
            }
            if (order.Tool.CraftSystem != order.System || !WorkGear.ReadyTool(body, order.Tool) ||
                order.System.CanCraft(body, order.Tool, order.Recipe.ItemType) > 0)
                return Refused(person, "I couldn't get my tools ready.");

            CraftContext context = order.System.GetContext(body);
            if (context == null || context.CraftQueueRunning || context.HasMakeAmountBatch)
                return null;
            context.MarkOption = CraftMarkOption.DoNotMark;
            context.SourceContainer = context.DestinationContainer = body.Backpack;
            DateTime now = DateTime.UtcNow;
            Pending.Add(body, new Attempt { Person = person, Order = order, Site = site, Origin = body.Location, AtCounter = counter,
                Epoch = person.IntentEpoch, Until = now.AddSeconds(15) });
            bool started = false;
            try
            {
                order.System.CreateItem(body, order.Recipe.ItemType, order.Material, order.Tool, order.Recipe);
                started = !body.CanBeginAction(typeof(CraftSystem));
                if (!started)
                    return Refused(person, "I couldn't begin that order.");
                person.WorkStarts.RemoveAll(t => t <= now.AddHours(-2).Ticks);
                person.WorkStarts.Add(now.Ticks);
                if (order.Stocking)
                    person.Tools.LastAttempt = order.Recipe.ItemType.FullName;
                return null;
            }
            finally
            {
                if (!started)
                {
                    body.EndAction(typeof(CraftSystem));
                    Pending.Remove(body);
                    order.System.ReleaseWorkshop(body);
                }
            }
        }

        internal static bool Continue(ResidentMobile body, CraftSystem system, CraftItem recipe,
            Type material, BaseTool tool)
        {
            Attempt attempt;
            if (!Pending.TryGetValue(body, out attempt) || attempt.Order.System != system ||
                attempt.Order.Recipe != recipe || attempt.Order.Tool != tool || attempt.Order.Material != material ||
                Thread.CurrentThread != Core.Thread || World.Loading || World.Saving ||
                !ResidentEconomy.Terms.Enabled || ResidentEconomy.Busy || body.Deleted ||
                attempt.Person != ResidentRegistry.ActiveProfile(body) || attempt.Origin != body.Location ||
                attempt.Epoch != attempt.Person.IntentEpoch || DateTime.UtcNow >= attempt.Until ||
                !DailyLife.Started(attempt.Person, DateTime.UtcNow) || !ResidentTravel.CanTravel(body, attempt.Person) ||
                ResidentTravel.Busy(body) || !RoadGraph.PublicFloor(body.Map, body.Location) ||
                !AtBench(body, attempt.Person, attempt.Site, attempt.AtCounter) || !Space(body, attempt.Person))
                return false;

            WorkshopOrders.Order order = WorkshopOrders.Select(body, attempt.Person);
            if (attempt.Order.Stocking && (order == null || !WorkshopOrders.StockReady(body, attempt.Person, order)))
                return false;
            if (attempt.Order.Inventory != null && (order == null || order.Inventory != attempt.Order.Inventory ||
                order.Stock != attempt.Order.Stock || !attempt.Person.Lots.Contains(order.Inventory) ||
                order.Inventory.Cost != order.Outlay || !WorkLots.Held(body, order.Inventory)))
                return false;
            if (order != null && order.Recipe == recipe && order.Material == material && order.Short == 0)
            {
                WorkshopOrders.MatchPaidInput(body, attempt.Person, order);
                if (attempt.Order.Remainder != null &&
                    (attempt.Order.Stock != order.Stock || order.Remainder == null ||
                    !attempt.Order.Remainder.Current(body, attempt.Person, order.Stock,
                        attempt.Order.StockUnits, attempt.Order.Outlay)))
                    return false;
                attempt.Order = order;
            }
            BowCost(body, attempt);
            // Keep references through normal consumption. A different stack in the
            // pack must not turn this item into a training result.
            attempt.Lessons = null;
            foreach (WorkLot lot in attempt.Person.Lots)
            {
                if (lot.Source != "Lesson" || !WorkLots.Held(body, lot))
                    continue;
                if (attempt.Lessons == null)
                    attempt.Lessons = new List<Item>();
                Item input = World.FindItem(lot.Serial);
                lot.Units = input.Amount;
                attempt.Lessons.Add(input);
            }
            CraftContext context = system.GetContext(body);
            return order != null && order.Tool == tool && order.System == system && order.Short == 0 &&
                order.Material == material && order.Recipe == recipe && context != null &&
                context.MarkOption == CraftMarkOption.DoNotMark && !context.CraftQueueRunning &&
                context.SourceContainer == body.Backpack && context.DestinationContainer == body.Backpack &&
                (tool.Parent == body || (tool.Parent == body.Backpack &&
                    tool.Layer != Layer.OneHanded && tool.Layer != Layer.TwoHanded)) &&
                system.CanCraft(body, tool, recipe.ItemType) <= 0;
        }

        internal static void Accept(ResidentMobile body, Item product, int quality)
        {
            Attempt attempt = Pending[body];
            if (product == null || product.Deleted || product.Parent != null)
                throw new InvalidOperationException("Unexpected resident craft result.");
            attempt.Exceptional = quality == 2;
            // Recipes have already consumed inputs. Even an unexpected overweight
            // result stays in the maker's custody rather than falling on the ground.
            BankBox bank = body.FindBankNoCreate();
            bool overflow = !ResidentEconomy.CanCarry(body, product) && bank != null && bank.Parent == body &&
                bank.Owner == body && bank.CheckHold(body, product, false);
            if (overflow)
                bank.DropItem(product);
            else
                body.Backpack.DropItem(product);
            int cost = 0;
            if (product is Bow && attempt.Wood != null &&
                (attempt.Wood.Deleted ? attempt.Before == attempt.Used :
                    attempt.Wood.Parent == body.Backpack && attempt.Before - attempt.Wood.Amount == attempt.Used))
                cost = attempt.Cost;
            WorkshopOrders.Order order = attempt.Order;
            Item stock = order.Stock;
            ToolShare debit = null;
            if (order.Stocking)
            {
                if (product.GetType() == order.Recipe.ItemType)
                    debit = WorkshopOrders.DebitSupplies(body, order, true);
                if (debit != null)
                    cost = debit.Value;
            }
            else if (cost == 0 && stock != null && product.GetType() == order.Recipe.ItemType)
            {
                int used = order.Recipe.Resources.GetAt(0).Amount;
                if (order.Remainder != null)
                    cost = order.Remainder.Allocate(body, attempt.Person, order);
                else if (stock.Deleted && used == order.StockUnits)
                    cost = order.Outlay;
                else if (!stock.Deleted && stock.Parent == body.Backpack && stock.Amount == order.StockUnits - used)
                {
                    // Charge the first piece once. Keep the paid receipt and
                    // remaining units without assigning the same cost twice.
                    WorkLot lot = attempt.Person.Lots.Find(l => l.Serial == stock.Serial &&
                        l.Source == "Listing" && l.Cost == order.Outlay && WorkLots.Held(body, l));
                    if (lot != null)
                    {
                        cost = lot.Cost;
                        lot.Cost = 0;
                    }
                }
            }
            bool training = attempt.Lessons != null && attempt.Lessons.Exists(item =>
                item.Deleted || attempt.Person.Lots.Exists(l => l.Serial == item.Serial && item.Amount < l.Units));
            if (order.Stocking && debit == null)
                training = true;
            WorkLots.Record(body, attempt.Person, product, training ? "Sample" : "Craft", cost, 0, debit);
            if (order.Stocking)
                WorkshopOrders.PrepareTools(body, attempt.Person);
            if (overflow)
            {
                ResidentStats.Add(ResidentEvent.Overflow);
                attempt.Report = "I finished an order and had to store it at the bank.";
                return;
            }
            if (attempt.Person.Experience < Int32.MaxValue)
                ++attempt.Person.Experience;
            attempt.Report = quality == 2 ? "I made an exceptional piece today." : "I finished a piece in the workshop.";
        }

        internal static void End(ResidentMobile body, bool interrupted)
        {
            Attempt attempt;
            if (!Pending.TryGetValue(body, out attempt))
                return;
            Pending.Remove(body);
            Item stock = attempt.Order.Stock;
            if (attempt.Order.Stocking && attempt.Report == null)
            {
                WorkshopOrders.DebitSupplies(body, attempt.Order, false);
                WorkLots.Reconcile(body, attempt.Person);
            }
            if (stock != null && body.ToolBatch != null && body.ToolBatch.Stock == stock &&
                (stock.Deleted || stock.Amount != attempt.Order.StockUnits))
                body.ToolBatch = null;
            // The same stack can supply several attempts. Preserve its original
            // unit price, accepting only consumption during this native recipe.
            Board wood = attempt.Wood;
            if (wood != null && wood == body.BowBoards && wood.Parent == body.Backpack &&
                attempt.Before == body.BoardLeft && wood.Amount > 0 && wood.Amount <= attempt.Before &&
                attempt.Before - wood.Amount <= attempt.Used)
                body.BoardLeft = wood.Amount;
            attempt.Order.System.ReleaseWorkshop(body);
            if (attempt.Report != null)
            {
                ResidentStats.Craft(attempt.Person, CraftEvent.Made);
                if (attempt.Exceptional)
                    ResidentStats.Craft(attempt.Person, CraftEvent.Exceptional);
            }
            else
                ResidentStats.Craft(attempt.Person, interrupted ? CraftEvent.Interrupted : CraftEvent.Failed);
            if (ResidentRegistry.ActiveProfile(body) != attempt.Person || !body.Alive ||
                attempt.Epoch != attempt.Person.IntentEpoch || body.Map != attempt.Site.Facet)
                return;
            WorkLots.Reconcile(body, attempt.Person);
            if (!interrupted)
                ActorRoutine.Wake(body);
            string words = attempt.Report ?? (interrupted ? "I had to stop work." : "My last piece didn't turn out.");
            Neighborhood.Outcome(attempt.Person, attempt.Site, DateTime.UtcNow, words);
        }
    }
}
