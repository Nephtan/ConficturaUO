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
            internal bool Exceptional;
        }

        private static readonly Dictionary<ResidentMobile, Attempt> Pending =
            new Dictionary<ResidentMobile, Attempt>();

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

        private static bool Space(ResidentMobile body, ResidentRecord person)
        {
            Container pack = body.Backpack;
            return pack != null && pack.Parent == body && !pack.Deleted && person.Lots.Count < WorkLots.Limit &&
                (pack.MaxItems == 0 || pack.TotalItems < pack.MaxItems) &&
                (pack.MaxWeight == 0 || pack.TotalWeight + 12 <= pack.MaxWeight) &&
                Mobile.BodyWeight + body.TotalWeight + 12 <= WeightOverloading.GetMaxWeight(body);
        }

        private static bool AtBench(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!DailyLife.Eligible(body, site) || !body.InRange(site.Focus, site.Reach) ||
                Math.Abs(site.Focus.Z - body.Z) > 16)
                return false;
            if (person.Trade == "Blacksmith")
                return (site.Purpose == SiteUse.Forge || site.Purpose == SiteUse.Anvil) &&
                    Waypoint.Workshop(body.Map, body.Location);
            return site.Purpose == SiteUse.Residence && site.Focus == new Point3D(person.X, person.Y, person.Z) &&
                body.Map.MapIndex == person.MapIndex;
        }

        private static string Refused(ResidentRecord person, string reason)
        {
            ResidentStats.Craft(person, CraftEvent.Refused);
            return reason;
        }

        internal static string Start(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (person.Job != "Crafter" || Busy(body) || FieldWork.Busy(body) ||
                !ResidentEconomy.Ready(body, person) || !body.CanBeginAction(typeof(CraftSystem)) ||
                !TimeLeft(person, DateTime.UtcNow) || WorkRoute.SaleItem(body, person) != null)
                return null;
            WorkshopOrders.Order order = WorkshopOrders.Select(body, person);
            if (order == null || order.Tool == null || order.Short != 0)
                return Refused(person, "I still need supplies before I can work.");
            if (!AtBench(body, person, site))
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
            Pending.Add(body, new Attempt { Person = person, Order = order, Site = site, Origin = body.Location,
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
                !AtBench(body, attempt.Person, attempt.Site) || !Space(body, attempt.Person))
                return false;

            WorkshopOrders.Order order = WorkshopOrders.Select(body, attempt.Person);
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
            if (!ResidentEconomy.CanCarry(body, product))
            {
                BankBox bank = body.FindBankNoCreate();
                if (bank != null && bank.Owner == body && bank.CheckHold(body, product, false))
                {
                    bank.DropItem(product);
                    if (product.Parent == bank)
                        ResidentStats.Add(ResidentEvent.Overflow);
                    attempt.Report = "I finished an order and had to store it at the bank.";
                    return;
                }
            }
            body.Backpack.DropItem(product);
            WorkLots.Record(body, attempt.Person, product, "Craft", 0);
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
            string words = attempt.Report ?? (interrupted ? "I had to stop work." : "My last piece didn't turn out.");
            Neighborhood.Outcome(attempt.Person, attempt.Site, DateTime.UtcNow, words);
        }
    }
}
