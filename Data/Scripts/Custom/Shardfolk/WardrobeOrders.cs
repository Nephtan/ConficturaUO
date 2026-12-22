using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // A quote is short-lived. Never save a vendor object, a second purse or a right to an item.
    internal static partial class Outfitter
    {
        private static readonly string[] Levels = { "Novice", "Journeyman", "Veteran", "Master" };
        private static DateTime ResetBatch;
        private static int Refits;

        internal sealed class Quote
        {
            internal Waypoint Counter;
            internal int Index, Price;
            internal long Epoch;
            internal DateTime Until;

            internal string Description()
            {
                BaseVendor shop = (BaseVendor)Counter.Entity;
                return String.Format("{0}    {1} gp    {2} at {3}", Catalogue[Index].Kind.Name,
                    Price, shop.GetType().Name, Counter.Focus);
            }

            internal bool Current(ResidentMobile body, ResidentRecord person, DateTime utc)
            {
                return person != null && person.IntentEpoch == Epoch && utc < Until &&
                    body.Map == Counter.Facet && Counter.Exists();
            }
        }

        internal static string Level(ResidentMobile body, ResidentRecord person)
        {
            int rank = Wardrobe.Tier(body, person);
            if (rank < 0)
                return (person.Job == "Crafter" ? person.Trade : FieldWork.Occupation(person)) + " clothes";
            Skills s = body.Skills;
            if (person.Job == "Mage")
                return String.Format("{0}    Magery {1:0.#}    Str {2}", Levels[rank], s.Magery.Base, body.Str);
            Skill best = s.Swords;
            foreach (Skill skill in new Skill[] { s.Fencing, s.Bludgeoning, s.Marksmanship })
                if (skill.Base > best.Base)
                    best = skill;
            return String.Format("{0}    {1} {2:0.#}    Tactics {3:0.#}    Str {4}",
                Levels[rank], best.Name, best.Base, s.Tactics.Base, body.Str);
        }

        internal static List<string> Distribution()
        {
            int[] fighters = new int[4], mages = new int[4], trades = new int[5];
            int workers = 0, pending = 0;
            foreach (ResidentMobile body in ResidentRegistry.DirectoryBodies())
            {
                ResidentRecord r = ResidentRegistry.ActiveProfile(body);
                int tier = Wardrobe.Tier(body, r);
                if (body.RefitPending)
                    ++pending;
                if (tier >= 0)
                    ++(r.Job == "Mage" ? mages : fighters)[tier];
                else
                {
                    ++workers;
                    int trade = Array.IndexOf(ResidentStats.Window.Trades, r.Trade);
                    if (r.Job == "Crafter" && trade >= 0)
                        ++trades[trade];
                }
            }
            List<string> result = new List<string>();
            result.Add("Current skills determine level. Redressing never rolls skills.");
            for (int i = 0; i < Levels.Length; ++i)
                result.Add(String.Format("{0}    Adventurers {1}    Mages {2}", Levels[i], fighters[i], mages[i]));
            result.Add(String.Format("Other professions {0}    Waiting for a refit {1}", workers, pending));
            result.Add(String.Format("Smith {0}    Tailor {1}    Carpenter {2}    Tinker {3}    Bowyer {4}",
                trades[0], trades[1], trades[2], trades[3], trades[4]));
            return result;
        }

        private static string Block(ResidentMobile body, ResidentRecord person)
        {
            if (person == null || ResidentRegistry.ActiveProfile(body) != person || !body.Alive)
                return "A living active resident is required.";
            if (ResidentRegistry.Paused || World.Saving || World.Loading || Core.Closing ||
                ResidentEconomy.Busy || StallOrder.Busy || BuilderWork.Busy)
                return "Population paused or world busy.";
            if (!ResidentTravel.CanTravel(body, person) || ResidentTravel.Busy(body) ||
                FieldWork.Busy(body) || CraftWork.Busy(body) || ResidentPortal.Waiting(body) ||
                CompanionParty.HasSeat(body) || body.Hunt != null || body.Unseen != null ||
                BankVisit.Inside(body) || HuntingTrip.Underway(person) || person.HeldItem != 0 ||
                body.Backpack == null || body.Backpack.Parent != body || body.Backpack.Serial != person.Gear[0] ||
                body.FindBankNoCreate() == null || body.FindBankNoCreate().Owner != body ||
                !RoadGraph.PublicFloor(body.Map, body.Location))
                return "Busy, controlled or away from a public floor.";
            return null;
        }

        internal static string Refit(ResidentMobile body, ResidentRecord person)
        {
            string reason = Block(body, person);
            if (reason != null)
                return reason;
            if (Pending(body, person, DateTime.UtcNow))
                return "A shopping trip is pending.";
            int before = Worn(body, person);
            Wardrobe.Finish(body, person);
            IssuedPiece.Restore(body, person);
            body.RefitPending = false;
            int after = Worn(body, person);
            return String.Format("Refit complete. {0} put on, {1} of {2} issued pieces worn.",
                after - before, after, person.Outfit.Count);
        }

        private static int Worn(ResidentMobile body, ResidentRecord person)
        {
            int count = 0;
            foreach (IssuedPiece line in person.Outfit)
            {
                Item piece = body.FindItemOnLayer((Layer)line.Slot);
                if (piece != null && piece.Serial == line.Serial && piece.GetType().FullName == line.Pattern && !piece.Movable)
                    ++count;
            }
            return count;
        }

        internal static string QueueAll(long version)
        {
            if (ResidentRegistry.Paused || World.Saving || World.Loading || Core.Closing ||
                ResidentRegistry.Revision != version)
                return "Population changed or paused. Review again.";
            int count = 0;
            foreach (ResidentMobile body in ResidentRegistry.DirectoryBodies())
            {
                body.RefitPending = true;
                ++count;
            }
            return String.Format("{0} queued. Each waits until free and out of sight.", count);
        }

        private static bool DeferredRefit(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (!body.RefitPending || DailyLife.Nearby(body) || Block(body, person) != null)
                return false;
            DateTime utc = now.ToUniversalTime();
            if (utc >= ResetBatch)
            {
                ResetBatch = utc.AddSeconds(1);
                Refits = 0;
            }
            if (Refits >= 25)
                return false;
            ++Refits;
            Refit(body, person);
            return true;
        }

        // Mirror the work route's bounded shop search. Reading a quote never restocks a shelf.
        internal static List<string> Review(ResidentMobile body, ResidentRecord person, out Quote choice)
        {
            choice = null;
            List<string> lines = new List<string>();
            lines.Add(body.Name + "    " + Level(body, person));
            lines.Add(String.Format("Issued clothing {0} of {1} worn. {2}", Worn(body, person),
                person.Outfit.Count, body.RefitPending ? "Awaiting refit." : ""));
            if (Pending(body, person, DateTime.UtcNow))
            {
                lines.Add("Shopping for " + body.Fitting.Description());
                return lines;
            }
            string blocked = Block(body, person);
            int tier = Wardrobe.Tier(body, person);
            if (blocked != null || tier < 0 || !ResidentEconomy.Terms.Enabled || person.Transactions.Count == 0)
            {
                lines.Add(blocked ?? (tier < 0 ? "Only adventurers and mages shop for armour." :
                    "Trading disabled or waiting for starting funds."));
                return lines;
            }

            long balance = TownTrade.Balance(body);
            int reserve = TradeBook.Reserve(person);
            int cash = body.Backpack.GetAmount(typeof(Gold));
            lines.Add(String.Format("Pack {0} gp    Bank {1} gp    Reserve {2} gp", cash, balance - cash, reserve));
            bool[] wants = new bool[Catalogue.Length];
            int wanted = 0;
            for (int i = 0; i < wants.Length; ++i)
                if (Wanted(body, person, tier, Catalogue[i]))
                {
                    wants[i] = true;
                    ++wanted;
                }
            if (wanted == 0)
            {
                lines.Add("No armour upgrades needed at this level.");
                return lines;
            }
            Point3D home = DailyLife.WorkCenter(body, person);
            SiteScan scan = new SiteScan(body.Map, home, SiteUse.Shop, DailyLife.WorkRadius);
            Quote[] best = new Quote[wants.Length];
            for (int step = 0; step < 64 && !scan.Finished; ++step)
            {
                Waypoint site = scan.Advance(body, 4);
                if (site == null || !DailyLife.Eligible(body, site) || DailyLife.BusyCounter(body, site) ||
                    RoadDanger.Avoid(person, site.Facet, site.Focus, DateTime.UtcNow))
                    continue;
                GenericBuyInfo[] linesAtShop = Patterns.Check(site.Entity as BaseVendor);
                for (int i = 0; i < wants.Length; ++i)
                    if (wants[i] && linesAtShop[i] != null &&
                        (best[i] == null || linesAtShop[i].Price < best[i].Price))
                        best[i] = new Quote { Counter = site, Index = i, Price = linesAtShop[i].Price };
            }
            int stocked = 0;
            foreach (Quote offer in best)
            {
                if (offer == null)
                    continue;
                ++stocked;
                if (choice == null && offer.Price <= balance - reserve)
                    choice = offer;
            }
            lines.Add(String.Format("{0} of {1} options priced within {2} tiles. {3}", stocked, wanted,
                DailyLife.WorkRadius, scan.Finished ? "Survey complete." : "Survey limit reached."));
            lines.Add(choice != null ? "Next fitting    " + choice.Description() :
                stocked == 0 ? "No eligible local offer found." : "No offer fits the gold above reserve.");
            if (choice != null)
            {
                double delay = (person.FitAfterUtc - DateTime.UtcNow.Ticks) / (double)TimeSpan.TicksPerSecond;
                lines.Add(delay > 0 ? String.Format("Next regular check in {0:0}s. Shop now skips this wait.", Math.Ceiling(delay)) :
                    "Regular shopping follows work hours and immediate needs.");
                lines.Add("The counter checks fit, pack space, price and spending limits.");
            }
            for (int i = 0; i < wants.Length; ++i)
                if (wants[i])
                    lines.Add(best[i] == null ? Catalogue[i].Kind.Name + "    No local quote" : best[i].Description());
            return lines;
        }

        internal static string SendShopping(ResidentMobile body, ResidentRecord person, Quote shown)
        {
            if (shown == null)
                return "No eligible offer.";
            Quote next;
            Review(body, person, out next);
            if (next == null || next.Counter.Entity != shown.Counter.Entity || next.Index != shown.Index ||
                next.Price != shown.Price || next.Counter.Focus != shown.Counter.Focus ||
                next.Counter.Generation != shown.Counter.Generation || next.Counter.Facet != shown.Counter.Facet)
                return "Offer or eligibility changed. Review again.";
            if (!TownTrade.Present(body, next.Counter) &&
                !ResidentTravel.StartLocal(body, next.Counter.Focus, Math.Min(2, next.Counter.Reach), false))
                return "The counter cannot be reached now.";
            DailyLife.InterruptTrip(body);
            next.Epoch = person.IntentEpoch;
            next.Until = DateTime.UtcNow.AddMinutes(3);
            body.Fitting = next;
            ActorRoutine.Wake(body);
            return "Trip requested. Payment requires a successful fitting.";
        }

        private static bool Pending(ResidentMobile body, ResidentRecord person, DateTime utc)
        {
            return body.Fitting != null && body.Fitting.Current(body, person, utc);
        }

        internal static bool Plan(ResidentMobile body, ResidentRecord person, DateTime utc)
        {
            if (body.Fitting == null && !body.RefitPending)
                return false;
            if (!Pending(body, person, utc))
                body.Fitting = null;
            if (Block(body, person) != null)
                return false;
            if (body.Fitting != null)
                return ActorRoutine.Offer(body, ActorRoutine.Activity.Work, AtCounter);
            return body.RefitPending && !DailyLife.Nearby(body) && (utc >= ResetBatch || Refits < 25) &&
                ActorRoutine.Offer(body, ActorRoutine.Activity.Work, DeferredRefit);
        }

        private static bool AtCounter(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            Quote ticket = body.Fitting;
            body.Fitting = null;
            if (ticket == null || !ticket.Current(body, person, now.ToUniversalTime()) ||
                Block(body, person) != null || !ResidentEconomy.Ready(body, person) ||
                !ResidentEconomy.Terms.Enabled || person.Transactions.Count == 0 ||
                DailyLife.BusyCounter(body, ticket.Counter) ||
                RoadDanger.Avoid(person, body.Map, ticket.Counter.Focus, DateTime.UtcNow))
                return false;
            BaseVendor shop = TownTrade.Browse(body, person, ticket.Counter);
            if (shop == null || !Wanted(body, person, Wardrobe.Tier(body, person), Catalogue[ticket.Index]))
                return false;
            GenericBuyInfo row = Patterns.Check(shop)[ticket.Index];
            if (row == null || row.Price != ticket.Price)
                return false;
            string news = Purchase(body, person, ticket.Counter, row);
            if (news == null)
                return false;
            Neighborhood.Outcome(person, ticket.Counter, now.ToUniversalTime(), news);
            return true;
        }
    }
}
