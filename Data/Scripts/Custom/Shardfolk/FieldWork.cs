using System;
using System.Collections.Generic;
using System.Threading;
using Server.Engines.Harvest;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed partial class ResidentMobile
    {
        // Resource pools also start fresh on a cold load.
        internal List<FieldWork.EmptyPatch> EmptyPatches;
    }

    internal static class FieldWork
    {
        internal sealed class EmptyPatch
        {
            internal Map Facet;
            internal HarvestDefinition Definition;
            internal int X, Y;
            internal DateTime Revisit;
        }

        // Only a failed resource check at our own target reveals an empty patch.
        // The usual first refill interval is an estimate, not the bank's clock.
        internal static void WorkedOut(ResidentMobile body, Item tool, HarvestDefinition definition,
            Map map, Point3D point)
        {
            Attempt job;
            if (!Pending.TryGetValue(body, out job) || job.Tool != tool || job.Site.Facet != map ||
                job.Site.Focus.X != point.X || job.Site.Focus.Y != point.Y ||
                job.Epoch != job.Person.IntentEpoch || body.Map != map || !body.InRange(point, job.Site.Reach) ||
                definition != (job.System == Mining.System ? Mining.System.OreAndStone : Lumberjacking.System.Definition))
                return;

            if (body.EmptyPatches == null)
                body.EmptyPatches = new List<EmptyPatch>();
            if (WorthVisiting(body, job.Site))
                body.EmptyPatches.Add(new EmptyPatch { Facet = map, Definition = definition,
                    X = point.X / definition.BankWidth, Y = point.Y / definition.BankHeight,
                    Revisit = DateTime.UtcNow + definition.MinRespawn });
        }

        internal static bool WorthVisiting(ResidentMobile body, Waypoint site)
        {
            List<EmptyPatch> patches = body.EmptyPatches;
            if (patches == null || patches.Count == 0)
                return true;
            HarvestDefinition def = site.Purpose == SiteUse.Mountain ?
                Mining.System.OreAndStone : Lumberjacking.System.Definition;
            int x = site.Focus.X / def.BankWidth, y = site.Focus.Y / def.BankHeight;
            DateTime now = DateTime.UtcNow;
            for (int i = patches.Count - 1; i >= 0; --i)
            {
                EmptyPatch patch = patches[i];
                if (patch.Revisit <= now)
                    patches.RemoveAt(i);
                else if (patch.Facet == site.Facet && patch.Definition == def && patch.X == x && patch.Y == y)
                    return false;
            }
            return true;
        }

        private sealed class Attempt
        {
            internal ResidentRecord Person;
            internal Item Tool;
            internal object Target;
            internal HarvestSystem System;
            internal Waypoint Site;
            internal Point3D Start;
            internal long Epoch;
            internal DateTime Expires;
            internal string Job, Trade;
            internal bool Started, Delivered, Harvested;
            internal Container Pack;
        }

        private static readonly Dictionary<ResidentMobile, Attempt> Pending =
            new Dictionary<ResidentMobile, Attempt>();

        internal static bool Busy(ResidentMobile body)
        {
            return body != null && (Pending.ContainsKey(body) || !body.CanBeginAction(typeof(HarvestSystem)) ||
                TextileWork.Busy(body));
        }

        internal static bool Metalworker(ResidentRecord person)
        {
            return person.Job == "Crafter" && (person.Trade == "Blacksmith" || person.Trade == "Tinkering");
        }

        // Keep the original job key for profiles, regional openings, caps and grants.
        // No specialty on earlier saves means mining. Only a new admission makes a choice.
        internal const string TimberTrade = "Lumberjacking";

        internal static string Requested(string job)
        {
            if (String.Equals(job, "Gatherer", StringComparison.OrdinalIgnoreCase))
                return "Gatherer";
            if (String.Equals(job, "Miner", StringComparison.OrdinalIgnoreCase) ||
                String.Equals(job, "Mining", StringComparison.OrdinalIgnoreCase))
                return "Miner";
            if (String.Equals(job, "Woodcutter", StringComparison.OrdinalIgnoreCase) ||
                String.Equals(job, TimberTrade, StringComparison.OrdinalIgnoreCase))
                return "Woodcutter";
            return null;
        }

        internal static bool Logger(ResidentRecord person)
        {
            return person.Job == "Miner" && person.Trade == TimberTrade;
        }

        internal static bool Miner(ResidentRecord person)
        {
            return person.Job == "Miner" && String.IsNullOrEmpty(person.Trade);
        }

        internal static string Occupation(ResidentRecord person)
        {
            return Logger(person) ? "Woodcutter" : person.Job;
        }

        private static bool Stand(ResidentMobile body, Map map, Point3D home, SiteUse use)
        {
            SiteScan scan = new SiteScan(map, home, use, DailyLife.WorkRadius);
            while (!scan.Finished)
            {
                Waypoint site = scan.Advance(body, 256);
                if (site == null)
                    continue;
                foreach (Point3D spot in site.Approaches())
                    if (RoadGraph.PublicFloor(map, spot) && RoadGraph.CanVisit(body, map, spot) &&
                        (use == SiteUse.Forge || site.HarvestSight(spot)))
                        return true;
            }
            return false;
        }

        // Public supply and demand guide the first occupation. A lead never
        // reserves a tool or a resource. Real travel and checkout still follow.
        internal static string Choose(ResidentMobile body, ResidentRecord person, List<ResidentRecord> people)
        {
            Map map = Map.Maps[person.MapIndex];
            Point3D home = new Point3D(person.X, person.Y, person.Z);
            CraftChoice.Market shops = CraftChoice.Survey(map, home, 25);
            if (!shops.HasAxe || !shops.BuysLogs || !Stand(body, map, home, SiteUse.Tree))
                return null;
            if (shops.Pick && shops.BuysIron && Stand(body, map, home, SiteUse.Mountain) &&
                Stand(body, map, home, SiteUse.Forge))
            {
                int miners = 0, cutters = 0;
                foreach (ResidentRecord other in people)
                {
                    if (other == person || other.Retired || other.MapIndex != person.MapIndex ||
                        other.Territory != person.Territory)
                        continue;
                    if (Miner(other))
                        ++miners;
                    else if (Logger(other))
                        ++cutters;
                }
                if (miners < cutters || (miners == cutters && DailyLife.Trait(person, 61, 2) == 0))
                    return null;
            }
            return TimberTrade;
        }

        internal static bool Digger(ResidentRecord person)
        {
            return Miner(person) || Metalworker(person);
        }

        internal static bool Woodworker(ResidentRecord person)
        {
            return Logger(person) || (person.Job == "Crafter" && (person.Trade == "Carpentry" || person.Trade == "Bowcraft"));
        }

        // Extra tools already owned. Buying and making stock use the ordinary
        // list in Errands. Named relics and encounter-triggering tools stay out.
        private static readonly Type[] SpareDigging =
            { typeof(SturdyPickaxe), typeof(SturdyShovel), typeof(OreShovel) };
        private static readonly Type[] SpareTimber =
        {
            typeof(LumberAxe), typeof(BattleAxe), typeof(DoubleAxe), typeof(ExecutionersAxe),
            typeof(LargeBattleAxe), typeof(OrnateAxe), typeof(TwoHandedAxe), typeof(Bardiche), typeof(Halberd)
        };

        internal static Item Tool(ResidentMobile body, bool mining)
        {
            Item ordinary = WorkGear.FindTool(body, Errands.FieldTools(mining), mining);
            return ordinary ?? WorkGear.FindTool(body, mining ? SpareDigging : SpareTimber, mining);
        }

        private static bool Space(ResidentMobile body)
        {
            Container pack = body.Backpack;
            return pack != null && !pack.Deleted && pack.Parent == body &&
                (pack.MaxItems == 0 || pack.TotalItems + 2 <= pack.MaxItems) &&
                Mobile.BodyWeight + body.TotalWeight + 4 <= WeightOverloading.GetMaxWeight(body);
        }

        internal static bool Allowed(ResidentMobile body, Item tool, HarvestSystem system, object target)
        {
            Attempt job;
            return Pending.TryGetValue(body, out job) && job.Tool == tool && job.Target == target &&
                !body.Deleted && job.System == system && job.Start == body.Location && job.Epoch == job.Person.IntentEpoch &&
                job.Person.Job == job.Job && job.Person.Trade == job.Trade &&
                job.Expires > DateTime.UtcNow && ResidentRegistry.ActiveProfile(body) == job.Person &&
                DailyLife.Started(job.Person, DateTime.UtcNow) && ResidentEconomy.Terms.Enabled &&
                !ResidentEconomy.Busy && !World.Saving && !World.Loading && Thread.CurrentThread == Core.Thread &&
                ResidentTravel.CanTravel(body, job.Person) && !ResidentTravel.Busy(body) &&
                Tool(body, system == Mining.System) == tool &&
                body.Holding == null && tool.IsAccessibleTo(body) &&
                (job.Pack == null ? tool.Parent == body :
                    system == Mining.System && job.Pack == body.Backpack && tool.Parent == job.Pack) &&
                Space(body) && DailyLife.Eligible(body, job.Site) &&
                body.InRange(job.Site.Focus, job.Site.Reach) && body.CanSee(target) && body.InLOS(target);
        }

        internal static void Started(ResidentMobile body)
        {
            Pending[body].Started = true;
        }

        // The native loop owns this target until it stops. Renew only the
        // next swing's delivery and expiry, never the trip, permissions or tool.
        internal static bool Retry(ResidentMobile body, Item tool, HarvestSystem system, object target)
        {
            if (!Allowed(body, tool, system, target))
                return false;
            Attempt job = Pending[body];
            if (!job.Started || Loaded(body, job.Person) ||
                RoadDanger.Avoid(job.Person, body.Map, job.Site.Focus, DateTime.UtcNow))
                return false;
            job.Delivered = false;
            job.Expires = DateTime.UtcNow.AddSeconds(15);
            return true;
        }

        internal static void End(ResidentMobile body, object target)
        {
            Attempt job;
            if (!Pending.TryGetValue(body, out job) || job.Target != target)
                return;
            Pending.Remove(body);
            if (ResidentRegistry.ActiveProfile(body) != job.Person || !body.Alive || !job.Started ||
                job.Epoch != job.Person.IntentEpoch || job.Site.Facet != body.Map)
                return;
            ActorRoutine.Wake(body);
            string words = job.Harvested ? job.System == Mining.System ?
                "I brought ore out of the mine." : "I cut some timber." :
                "I came away empty-handed that time.";
            Neighborhood.Outcome(job.Person, job.Site, DateTime.UtcNow, words);
        }

        internal static bool Accept(ResidentMobile body, Item resource)
        {
            Attempt job;
            if (!Pending.TryGetValue(body, out job) || job.Delivered)
                return false;

            if (!ResidentEconomy.CanCarry(body, resource) || job.Person.Lots.Count + 2 > WorkLots.Limit ||
                (body.Backpack.MaxItems > 0 && body.Backpack.TotalItems + resource.TotalItems + 2 > body.Backpack.MaxItems) ||
                (body.Backpack.MaxWeight > 0 && body.Backpack.TotalWeight + resource.TotalWeight + resource.PileWeight + 2 >
                    body.Backpack.MaxWeight) ||
                Mobile.BodyWeight + body.TotalWeight + resource.TotalWeight + resource.PileWeight + 2 >
                    WeightOverloading.GetMaxWeight(body))
            {
                return false;
            }
            body.Backpack.DropItem(resource);
            WorkLots.Record(body, job.Person, resource, "Gather", 0);
            job.Harvested = job.Delivered = true;
            if (job.Person.Experience < Int32.MaxValue)
                ++job.Person.Experience;
            return true;
        }

        internal static bool Bonus(ResidentMobile body, Item extra)
        {
            Attempt job;
            if (!Pending.TryGetValue(body, out job) || !job.Delivered || extra == null || extra.Deleted ||
                extra.Parent != null || job.Person.Lots.Count >= WorkLots.Limit || !ResidentEconomy.CanCarry(body, extra))
                return false;

            body.Backpack.DropItem(extra);
            WorkLots.Record(body, job.Person, extra, "Gather", 0);
            return true;
        }

        // Keep space for the tool, a bonus and the replacement stack created
        // before the ore is consumed. Each delivery still needs its own record.
        internal static bool Loaded(ResidentMobile body, ResidentRecord person)
        {
            Container pack = body.Backpack;
            int records = Digger(person) ? 3 : 2;
            return !Space(body) || person.Lots.Count + records > WorkLots.Limit ||
                (pack.MaxItems > 0 && pack.TotalItems + records + 1 > pack.MaxItems);
        }

        internal static int Ingots(ResidentMobile body, ResidentRecord person)
        {
            int count = 0;
            foreach (WorkLot lot in person.Lots)
                if (lot.Source == "Smelt" && WorkLots.Held(body, lot))
                    ++count;
            return count;
        }

        internal static string Gather(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            bool mining = site.Purpose == SiteUse.Mountain;
            if (!(mining ? Digger(person) : site.Purpose == SiteUse.Tree && Woodworker(person)) ||
                Busy(body) || CraftWork.Busy(body) || !ResidentEconomy.Ready(body, person) || !DailyLife.Eligible(body, site) ||
                !body.InRange(site.Focus, site.Reach) || !body.CanBeginAction(typeof(HarvestSystem)))
                return null;

            Item tool = Tool(body, mining);
            if (tool == null)
                return mining ? "I need a digging tool before I can get to work." : "I need an axe for this timber.";
            WorkLots.Reconcile(body, person);
            if (Logger(person) || Miner(person))
            {
                Item pending = WorkRoute.SaleItem(body, person);
                if (pending != null && !WorkRoute.KeepGathering(body, person, pending))
                    return mining ? "I need to finish this delivery before I dig again." : "I still have timber to sell.";
            }
            if (Loaded(body, person))
                return "I need to lighten my pack before I gather more.";
            if (body.Target != null || !MyServerSettings.AllowMacroResources() || !WorkGear.ReadyTool(body, tool, mining))
                return "I couldn't get my tools ready.";

            object target = site.HarvestTarget();
            if (target == null || !body.CanSee(target) || !body.InLOS(target))
                return "I couldn't reach the spot I wanted to work.";
            HarvestSystem system = mining ? (HarvestSystem)Mining.System : Lumberjacking.System;
            HarvestDefinition definition = mining ? Mining.System.OreAndStone : Lumberjacking.System.Definition;
            Attempt job = new Attempt { Person = person, Tool = tool, Target = target,
                Pack = tool.Parent == body.Backpack ? body.Backpack : null,
                System = system, Site = site, Start = body.Location, Epoch = person.IntentEpoch,
                Job = person.Job, Trade = person.Trade,
                Expires = DateTime.UtcNow.AddSeconds(15) };
            Pending.Add(body, job);
            try
            {
                if (!system.CheckResources(body, tool, definition, site.Facet, site.Focus, false))
                    return mining ? "The seam I tried was worked out." : "There was no timber left to cut.";
                // Begin once. HarvestLoopController owns retries and cancellation.
                tool.OnDoubleClick(body);
                HarvestTarget cursor = body.Target as HarvestTarget;
                if (cursor != null)
                    cursor.Invoke(body, target);
            }
            finally
            {
                if (!job.Started)
                    Pending.Remove(body);
            }
            return job.Started ? null : "I couldn't start work there.";
        }

        internal static bool Skilled(ResidentMobile body, BaseOre ore)
        {
            return ore.SmeltingDifficulty <= 50.0 || body.Skills.Mining.Value >= ore.SmeltingDifficulty;
        }

        // A single small fragment cannot produce an ingot. Keep it until a
        // second worked fragment of the same metal can be combined with it.
        private static BaseOre SelectOre(ResidentMobile body, ResidentRecord person, out BaseOre piece)
        {
            piece = null;
            foreach (WorkLot lot in person.Lots)
            {
                if (lot.Source != "Gather" || !WorkLots.Held(body, lot))
                    continue;
                BaseOre ore = World.FindItem(lot.Serial) as BaseOre;
                if (ore == null || !Skilled(body, ore) || !ore.Movable || !ore.IsAccessibleTo(body))
                    continue;
                if (ore.ItemID != 0x19B7 || ore.Amount > 1)
                    return ore;
                foreach (WorkLot other in person.Lots)
                {
                    if (other == lot || other.Source != "Gather" || other.Type != lot.Type ||
                        other.Units != 1 || !WorkLots.Held(body, other))
                        continue;
                    BaseOre extra = World.FindItem(other.Serial) as BaseOre;
                    if (extra != null && extra.Resource == ore.Resource && extra.ItemID == ore.ItemID &&
                        extra.Amount == 1 && extra.Movable && extra.IsAccessibleTo(body))
                    {
                        piece = extra;
                        return ore;
                    }
                }
            }
            return null;
        }

        internal static BaseOre Ore(ResidentMobile body, ResidentRecord person)
        {
            BaseOre piece;
            return SelectOre(body, person, out piece);
        }

        internal static string Smelt(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            if (!Digger(person) || site.Purpose != SiteUse.Forge || Busy(body) ||
                !ResidentEconomy.Ready(body, person))
                return null;
            BaseOre piece;
            BaseOre ore = SelectOre(body, person, out piece);
            if (ore == null)
                return null;
            if (!DailyLife.Eligible(body, site) || !body.InRange(site.Focus, 2) || !ore.Movable ||
                !ore.IsAccessibleTo(body) || !WorkGear.ClearHands(body, null))
                return "I still need a clear spot at a forge.";

            object furnace = site.Entity as Item;
            if (furnace == null && site.Static && Waypoint.Forge(site.Art))
                furnace = new StaticTarget(site.Focus, site.Art);
            if (furnace == null || !body.CanSee(furnace) || !body.InLOS(furnace))
                return "I couldn't reach the forge.";

            BaseIngot example = ore.GetIngot();
            try
            {
                example.Amount = ore.ItemID == 0x19B7 ? (ore.Amount + (piece == null ? 0 : 1)) / 2 :
                    Math.Min(ore.Amount, 30000) * (ore.ItemID == 0x19B9 ? 2 : 1);
                if (ore.Amount > 30000 || !ResidentEconomy.CanCarry(body, example) ||
                    person.Lots.Count >= WorkLots.Limit)
                    return "I need room for the ingots.";
            }
            finally
            {
                example.Delete();
            }

            if (piece != null)
            {
                piece.OnDoubleClick(body);
                Target combine = body.Target;
                if (combine != null)
                    combine.Invoke(body, ore);
                if (!piece.Deleted || ore.Deleted || ore.Parent != body.Backpack || ore.Amount != 2)
                    return "I couldn't combine my ore.";
                // This is a verified two-serial combination, not a gift.
                person.Lots.Find(l => l.Serial == ore.Serial).Units = 2;
                WorkLots.Reconcile(body, person);
                // Combining and smelting are separate uses. Recheck the forge and custody on the next turn.
                DailyLife.UsedStation(body, person);
                return "I combined two pieces of ore for the forge.";
            }
            int ingots = Ingots(body, person);
            int count = ore.Amount;
            int art = ore.ItemID;
            ore.OnDoubleClick(body);
            Target hammer = body.Target;
            if (hammer != null)
                hammer.Invoke(body, furnace);
            WorkLots.Reconcile(body, person);
            // An unsuccessful native smelt can shrink a single piece without changing the stack count.
            if (ore.Deleted || ore.Amount < count || ore.ItemID != art)
                DailyLife.UsedStation(body, person);
            return Ingots(body, person) > ingots ?
                "I smelted some ore into ingots." : "I tried the forge, but made no ingots.";
        }

        internal static BaseLog Logs(ResidentMobile body, ResidentRecord person)
        {
            return WorkLots.First(body, person, "Gather", typeof(BaseLog)) as BaseLog;
        }

        internal static string Mill(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            Item saw = site.Entity as Item;
            BaseLog logs = Logs(body, person);
            if (!Woodworker(person) || logs == null || Busy(body) || CraftWork.Busy(body) ||
                !ResidentEconomy.Ready(body, person) || site.Purpose != SiteUse.Mill ||
                !DailyLife.Eligible(body, site) || !BaseLog.IsMill(saw) || saw.Movable ||
                !body.InRange(site.Focus, site.Reach) || !body.CanSee(saw) || !body.InLOS(saw) ||
                !logs.Movable || !logs.IsAccessibleTo(body))
                return null;

            int count = logs.Amount;
            BaseWoodBoard sample = logs.GetLog();
            Type material = sample.GetType();
            try
            {
                sample.Amount = count;
                if (!ResidentEconomy.CanCarry(body, sample) || !WorkGear.ClearHands(body, null) ||
                    !ResidentEconomy.CanCarry(body, sample))
                    return "I need space before I can saw my timber.";
            }
            finally
            {
                sample.Delete();
            }

            int previous = body.Backpack.GetAmount(material);
            // The mill may add to a stack. Only extend a record for the same
            // boards, still in the pack, with every earlier unit accounted for.
            bool plain = material == typeof(Board) && logs.GetType() == typeof(Log) &&
                WorkshopOrders.PlainMaterial(logs) && !IssuedPiece.Recorded(person, logs);
            Board prior = plain && previous > 0 ? body.Backpack.FindItemByType(material) as Board : null;
            WorkLot held = prior == null ? null : person.Lots.Find(l => l.Serial == prior.Serial &&
                l.Source == "Gather" && l.Cost == 0 && l.Units == previous && prior.Amount == previous &&
                WorkLots.Held(body, l));
            logs.OnDoubleClick(body);
            Target target = body.Target;
            if (target != null)
                target.Invoke(body, saw);
            bool cut = logs.Deleted && body.Backpack.GetAmount(material) - previous == count;
            Board boards = cut && plain ? body.Backpack.FindItemByType(material) as Board : null;
            bool verified = boards != null && boards.Amount == previous + count &&
                TextileWork.Plain(body, boards, typeof(Board)) && WorkshopOrders.PlainMaterial(boards) &&
                !IssuedPiece.Recorded(person, boards);
            if (verified && boards == prior && held != null)
                held.Units = boards.Amount;
            WorkLots.Reconcile(body, person);
            if (verified && previous == 0)
                WorkLots.Record(body, person, boards, "Gather", 0);
            if (logs.Deleted || logs.Amount < count)
                DailyLife.UsedStation(body, person);
            if (cut)
                return "I sawed some logs into boards.";
            if (logs.Deleted || logs.Amount < count)
                return "I lost some timber at the mill.";
            return "I couldn't cut that timber here.";
        }

        internal static void ReceiveIngots(ResidentMobile body, BaseIngot product)
        {
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person == null || !ActorRoutine.OwnsStep(body) || !ResidentEconomy.CanCarry(body, product))
                throw new InvalidOperationException("Unmatched resident smelting result.");

            body.Backpack.DropItem(product);
            WorkLots.Record(body, person, product, "Smelt", 0);
        }
    }
}
