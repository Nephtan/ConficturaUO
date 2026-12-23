using System;
using System.Collections.Generic;
using System.Threading;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class TextileWork
    {
        private static readonly Dictionary<ResidentMobile, Item> Spinning = new Dictionary<ResidentMobile, Item>();

        internal static bool Busy(ResidentMobile body)
        {
            return body != null && Spinning.ContainsKey(body);
        }

        internal static bool Task(WorkRoute.Need need)
        {
            return need == WorkRoute.Need.PickFibre || need == WorkRoute.Need.Spin ||
                need == WorkRoute.Need.Weave || need == WorkRoute.Need.Shears;
        }

        private static Item Stock(ResidentMobile body, ResidentRecord person, Type kind)
        {
            Item item = WorkLots.First(body, person, "Gather", kind);
            return item != null && item.GetType() == kind && item.Movable && item.Hue == 0 &&
                item.IsStandardLoot() && item.IsAccessibleTo(body) ? item : null;
        }

        private static Item Fibre(ResidentMobile body, ResidentRecord person)
        {
            return Stock(body, person, typeof(Cotton)) ?? Stock(body, person, typeof(Flax));
        }

        internal static bool InProgress(ResidentMobile body, ResidentRecord person)
        {
            Item thread = Stock(body, person, typeof(SpoolOfThread));
            return Fibre(body, person) != null || (thread != null && thread.Amount >= 5) ||
                Stock(body, person, typeof(BoltOfCloth)) != null;
        }

        internal static int Workload(ResidentMobile body, ResidentRecord person, WorkRoute.Need work)
        {
            if (person.Trade != "Tailoring" || !Space(body, person) ||
                WorkGear.Tool(body, typeof(Scissors)) == null || !Clear(body, person, typeof(SpoolOfThread)) ||
                body.Backpack.GetAmount(typeof(BoltOfCloth)) != 0)
                return 0;
            Item thread = Stock(body, person, typeof(SpoolOfThread));
            if (work == WorkRoute.Need.Weave)
                return thread != null && thread.Amount >= 5 ? 5 : 0;
            Item fibre = Fibre(body, person);
            return work == WorkRoute.Need.Spin && fibre != null && fibre.Amount == 1 ? 1 : 0;
        }

        private static bool Clear(ResidentMobile body, ResidentRecord person, Type type)
        {
            Item item = Stock(body, person, type);
            return body.Backpack.GetAmount(type) == (item == null ? 0 : item.Amount);
        }

        private static bool Space(ResidentMobile body, ResidentRecord person)
        {
            Container pack = body.Backpack;
            return pack != null && pack.Parent == body && !pack.Deleted && person.Lots.Count + 2 <= WorkLots.Limit &&
                (pack.MaxItems == 0 || pack.TotalItems + 2 <= pack.MaxItems) &&
                (pack.MaxWeight == 0 || pack.TotalWeight + 6 <= pack.MaxWeight) &&
                Mobile.BodyWeight + body.TotalWeight + 6 <= WeightOverloading.GetMaxWeight(body);
        }

        private static bool Station(Waypoint site)
        {
            Item item = site.Entity as Item;
            if (item == null || item.Movable || item.IsLockedDown || item.IsSecure || item.Parent != null ||
                item.Deleted || !item.Visible || !RoadGraph.PublicFloor(item.Map, item.Location))
                return false;
            if (site.Purpose == SiteUse.Fibre)
                return (item.GetType() == typeof(FarmableCotton) || item.GetType() == typeof(FarmableFlax)) &&
                    item.ItemID != ((FarmableCrop)item).GetPickedID();

            AddonComponent part = item as AddonComponent;
            BaseAddon station = part == null ? null : part.Addon;
            if (station == null || station.Deleted || station.Parent != null || station.Map != item.Map ||
                station.Movable || !station.Components.Contains(part) || !RoadGraph.PublicFloor(station.Map, station.Location))
                return false;
            if (site.Purpose == SiteUse.Wheel)
                return station is ISpinningWheel && !((ISpinningWheel)station).Spinning;
            return site.Purpose == SiteUse.Loom && station is ILoom && ((ILoom)station).Phase == 0;
        }

        internal static bool Matches(ResidentMobile body, ResidentRecord person, Waypoint site, WorkRoute.Need work)
        {
            if (person.Job != "Crafter" || person.Trade != "Tailoring" || !Space(body, person) ||
                !CraftWork.TimeLeft(person, DateTime.UtcNow) || !DailyLife.Eligible(body, site))
                return false;
            if (work == WorkRoute.Need.Shears)
                return site.Purpose == SiteUse.Shop && site.Entity is BaseVendor && WorkGear.Tool(body, typeof(Scissors)) == null &&
                    TownTrade.Find(site.Entity as BaseVendor, typeof(Scissors)) != null;
            return site.Purpose == WorkRoute.Purpose(work) && Station(site);
        }

        // Verify the district offers a complete route before taking a public plant.
        // Only scan four sectors per decision. Recheck availability on arrival.
        internal sealed class Supply
        {
            internal bool Exhausted;
            private SiteScan Scan;
            internal SiteScan Pending { get { return Exhausted ? null : Scan; } }
            private WorkRoute.Need Surveying;
            private int Slices;
            private bool Crop, Wheel, Loom;

            internal bool Inspect(ResidentMobile body, ResidentRecord person, Point3D origin, ref WorkRoute.Need work)
            {
                if (Exhausted || !Space(body, person) || !Clear(body, person, typeof(SpoolOfThread)) ||
                    !Clear(body, person, typeof(Cotton)) || !Clear(body, person, typeof(Flax)) ||
                    !Clear(body, person, typeof(BoltOfCloth)))
                    return true;
                if (Stock(body, person, typeof(BoltOfCloth)) != null)
                {
                    work = WorkGear.Tool(body, typeof(Scissors)) == null ? WorkRoute.Need.Shears : WorkRoute.Need.Handwork;
                    return true;
                }
                Item thread = Stock(body, person, typeof(SpoolOfThread));
                bool weave = thread != null && thread.Amount >= 5;
                bool spin = !weave && Fibre(body, person) != null;
                // Already carrying the input. Let the ordinary search try a
                // public workshop before giving up on this step. Never pick a
                // new crop on the assumption that a distant station will work.
                if (weave || spin)
                {
                    work = WorkGear.Tool(body, typeof(Scissors)) == null ? WorkRoute.Need.Shears :
                        weave ? WorkRoute.Need.Weave : WorkRoute.Need.Spin;
                    return true;
                }
                WorkRoute.Need need = !Crop ? WorkRoute.Need.PickFibre :
                    !Wheel ? WorkRoute.Need.Spin : !Loom ? WorkRoute.Need.Weave : WorkRoute.Need.None;
                if (need != WorkRoute.Need.None)
                {
                    if (Scan == null || need != Surveying)
                    {
                        Scan = new SiteScan(body.Map, origin, WorkRoute.Purpose(need), DailyLife.WorkRadius);
                        Surveying = need;
                        Slices = 0;
                    }
                    Waypoint site = Scan.Advance(body, 4);
                    if (site != null && Matches(body, person, site, need))
                    {
                        if (need == WorkRoute.Need.PickFibre)
                            Crop = true;
                        else if (need == WorkRoute.Need.Spin)
                            Wheel = true;
                        else
                            Loom = true;
                        Scan = null;
                    }
                    else if (Scan.Finished || ++Slices >= 64)
                    {
                        Exhausted = true;
                        return true;
                    }
                    return false;
                }
                work = WorkGear.Tool(body, typeof(Scissors)) == null ? WorkRoute.Need.Shears :
                    WorkRoute.Need.PickFibre;
                return true;
            }
        }

        // A native stack merge can retain the serial of an earlier remainder.
        private static Item Identify(ResidentMobile body, ResidentRecord person, Type type, int amount)
        {
            WorkLots.Reconcile(body, person);
            Item item = body.Backpack.FindItemByType(type);
            if (item == null || item.GetType() != type || item.Parent != body.Backpack || item.Amount != amount ||
                body.Backpack.GetAmount(type) != amount || item.Hue != 0)
                return null;
            if (!person.Lots.Exists(lot => lot.Serial == item.Serial))
                WorkLots.Record(body, person, item, "Gather", 0);
            return Stock(body, person, type);
        }

        internal static void Use(ResidentMobile body, Item tool, Item target)
        {
            tool.OnDoubleClick(body);
            Target cursor = body.Target;
            if (cursor != null)
                cursor.Invoke(body, target);
        }

        private static bool Here(ResidentMobile body, ResidentRecord person, Waypoint site)
        {
            return !body.Deleted && ResidentRegistry.ActiveProfile(body) == person &&
                DailyLife.Started(person, DateTime.UtcNow) && ResidentEconomy.Terms.Enabled &&
                !ResidentEconomy.Busy && !World.Saving && !World.Loading && Thread.CurrentThread == Core.Thread &&
                ResidentTravel.CanTravel(body, person) && !ResidentTravel.Busy(body) && !CraftWork.Busy(body) &&
                RoadGraph.PublicFloor(body.Map, body.Location) && DailyLife.Eligible(body, site) && Station(site) &&
                body.InRange(site.Focus, site.Reach) && body.CanSee(site.Entity) && body.InLOS(site.Entity) &&
                Space(body, person);
        }

        private static void Spin(ResidentMobile body, ResidentRecord person, Waypoint site, Item input)
        {
            ISpinningWheel wheel = (ISpinningWheel)((AddonComponent)site.Entity).Addon;
            long epoch = person.IntentEpoch;
            Point3D start = body.Location;
            int prior = body.Backpack.GetAmount(typeof(SpoolOfThread));
            Spinning.Add(body, input);
            try
            {
                wheel.BeginSpin(delegate(ISpinningWheel sender, Mobile worker, Item yarn)
                {
                    Item pending;
                    if (!Spinning.TryGetValue(body, out pending) || pending != input)
                        return;
                    Spinning.Remove(body);
                    if (sender != wheel || worker != body || yarn != input || input.Deleted || input.Amount != 1 ||
                        epoch != person.IntentEpoch || start != body.Location || !Here(body, person, site) ||
                        (ISpinningWheel)((AddonComponent)site.Entity).Addon != wheel || Fibre(body, person) != input ||
                        !Clear(body, person, typeof(SpoolOfThread)) ||
                        body.Backpack.GetAmount(typeof(SpoolOfThread)) != prior)
                        return;
                    if (input is Cotton)
                        Cotton.OnSpun(sender, body, input);
                    else
                        Flax.OnSpun(sender, body, input);
                    if (Identify(body, person, typeof(SpoolOfThread), prior + 6) != null)
                    {
                        ActorRoutine.Wake(body);
                        Neighborhood.Outcome(person, site, DateTime.UtcNow, "I spun thread for my next bolt of cloth.");
                    }
                }, body, input);
            }
            catch
            {
                Spinning.Remove(body);
                throw;
            }
        }

        internal static string Visit(ResidentMobile body, ResidentRecord person, Waypoint site, WorkRoute.Need work)
        {
            if (!ResidentEconomy.Ready(body, person) || FieldWork.Busy(body) || CraftWork.Busy(body) ||
                !Matches(body, person, site, work))
                return null;
            if (work == WorkRoute.Need.Shears)
            {
                BaseVendor shop = TownTrade.Browse(body, person, site);
                if (shop == null)
                {
                    DailyLife.MissedScissors(body);
                    return null;
                }
                GenericBuyInfo line = TownTrade.Find(shop, typeof(Scissors));
                bool bought = line != null && DailyLife.CanBuyForDressings(body, person, line.Price) &&
                    TownTrade.Buy(body, person, site, line, 1, Deal.Practice) != null;
                if (!bought)
                    DailyLife.MissedScissors(body);
                return bought ?
                    "I bought scissors for cutting cloth." : "I left the scissors in the shop.";
            }

            Scissors scissors = WorkGear.Tool(body, typeof(Scissors)) as Scissors;
            if (scissors == null || !Here(body, person, site) || !WorkGear.ClearHands(body, null) ||
                !Clear(body, person, typeof(SpoolOfThread)) || !Clear(body, person, typeof(BoltOfCloth)))
                return null;
            Item item = (Item)site.Entity;
            Item fibre = Fibre(body, person);
            if (work == WorkRoute.Need.PickFibre)
            {
                Type type = item is FarmableCotton ? typeof(Cotton) : typeof(Flax);
                if (fibre != null || body.Backpack.GetAmount(type) != 0)
                    return null;
                item.OnDoubleClick(body);
                if (Identify(body, person, type, 1) == null)
                    return null;
                ActorRoutine.AfterUse(body, person);
                return item is FarmableCotton ? "I picked cotton for thread." : "I gathered flax for thread.";
            }
            if (work == WorkRoute.Need.Spin)
            {
                if (fibre == null || fibre.Amount != 1)
                    return null;
                Spin(body, person, site, fibre);
                return "I started spinning at the wheel.";
            }

            Item thread = Stock(body, person, typeof(SpoolOfThread));
            if (thread == null || thread.Amount < 5 || body.Backpack.GetAmount(typeof(BoltOfCloth)) != 0)
                return null;
            // The ordinary loom consumes the full stack. Separate exactly one
            // bolt's worth and leave no shared progress for another customer.
            Item extra = null;
            if (thread.Amount > 5)
            {
                extra = Mobile.LiftItemDupe(thread, 5);
                if (extra == null)
                    return null;
                WorkLots.Record(body, person, extra, "Gather", 0);
            }
            Use(body, thread, item);
            if (!thread.Deleted)
            {
                if (extra != null && thread.StackWith(body, extra, false))
                    Identify(body, person, typeof(SpoolOfThread), thread.Amount);
                return null;
            }
            Item bolt = Identify(body, person, typeof(BoltOfCloth), 1);
            if (bolt == null)
                return null;
            ActorRoutine.AfterUse(body, person);
            return "I wove a bolt of cloth.";
        }

        internal static string Cut(ResidentMobile body, ResidentRecord person)
        {
            if (person.Trade != "Tailoring" || !ResidentEconomy.Ready(body, person) || !Space(body, person))
                return null;
            Item bolt = Stock(body, person, typeof(BoltOfCloth));
            Scissors scissors = WorkGear.Tool(body, typeof(Scissors)) as Scissors;
            if (bolt == null || bolt.Amount != 1 || scissors == null || scissors.Parent != body.Backpack)
                return null;
            int cloth = body.Backpack.GetAmount(typeof(Cloth));
            Unroll(body, person, bolt, scissors);
            ActorRoutine.AfterUse(body, person);
            WorkLots.Reconcile(body, person);
            return bolt.Deleted && body.Backpack.GetAmount(typeof(Cloth)) == cloth + 50 ?
                "I cut my woven bolt into cloth." : "I kept my woven bolt.";
        }
    }
}
