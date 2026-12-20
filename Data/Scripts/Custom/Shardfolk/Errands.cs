using System;
using System.Collections.Generic;
using Server.Items;
using Server.Misc;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // One small purchase or bank visit on arrival. A planned stop is never a receipt.
    internal static class Errands
    {
        private static readonly Type[] Fare = { typeof(Apple), typeof(Pear), typeof(BreadLoaf),
            typeof(FrenchBread), typeof(Grapes), typeof(Peach), typeof(Muffins), typeof(CheeseSlice) };
        private static readonly Type[] Reagents = { typeof(Garlic), typeof(Ginseng), typeof(Bloodmoss),
            typeof(SpidersSilk), typeof(SulfurousAsh), typeof(BlackPearl), typeof(MandrakeRoot), typeof(Nightshade) };
        private static readonly Type[] Remedies = { typeof(Bandage), typeof(CurePotion), typeof(HealPotion) };
        private static readonly Type[] Timber = { typeof(Hatchet), typeof(Axe) };
        private static readonly Type[] Digging = { typeof(Pickaxe), typeof(Shovel) };
        private static readonly Dictionary<ResidentMobile, DateTime> Appetites =
            new Dictionary<ResidentMobile, DateTime>();

        internal static void Forget(ResidentMobile body)
        {
            Appetites.Remove(body);
        }

        internal static void Sleep()
        {
            Appetites.Clear();
        }

        // FoodDecay's player loop only visits network sessions. Take at most
        // one normal hunger tick per five minutes of populated, active life.
        internal static bool Appetite(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (person.Transactions.Count == 0 || body.Hunger < 1 || !ResidentEconomy.Terms.Enabled)
                return false;
            DateTime due;
            bool tick = Appetites.TryGetValue(body, out due);
            if (tick && now < due)
                return false;
            Appetites[body] = now.AddMinutes(5);
            if (!tick)
                return false;
            FoodDecayTimer.HungerDecay(body);
            return true;
        }

        internal static bool RecentMeal(ResidentRecord person, DateTime now)
        {
            long cutoff = now.AddMinutes(-20).Ticks;
            return person.Transactions.Exists(r => r.Kind == "Meal" && r.CreatedUtc > cutoff);
        }

        private static string Lunch(ResidentMobile body, ResidentRecord person, Waypoint site,
            BaseVendor shop, DateTime now)
        {
            if (body.Hunger >= 20 || RecentMeal(person, now))
                return null;
            int favorite = DailyLife.Trait(person, 520, Fare.Length);
            for (int i = 0; i < Fare.Length; ++i)
            {
                Type kind = Fare[(favorite + i) % Fare.Length];
                GenericBuyInfo line = TownTrade.Find(shop, kind);
                if (line == null || line.Price > 25 || body.Backpack.GetAmount(kind) > 0)
                    continue;

                Food food = TownTrade.Buy(body, person, site, line, 1, Deal.Meal) as Food;
                if (food == null)
                    return "I looked at the food, but left it on the shelf.";
                bool ate = food.Parent == body.Backpack && food.Poison == null && food.Eat(body);
                if (!ate)
                    return "I bought a little food to take with me.";
                if (kind == typeof(Apple))
                    return "I bought an apple and ate it on the spot.";
                if (kind == typeof(BreadLoaf) || kind == typeof(FrenchBread))
                    return "I bought some bread for my break.";
                return "I stopped for a bite to eat and paid for it at the counter.";
            }
            return null;
        }

        internal static int Need(ResidentMobile body, Type product)
        {
            Container pack = body.Backpack;
            if (Array.IndexOf(Digging, product) >= 0)
                return WorkGear.Tool(body, Digging) == null ? 1 : 0;
            if (Array.IndexOf(Timber, product) >= 0)
                return WorkGear.Tool(body, Timber) == null ? 1 : 0;
            int goal = Array.IndexOf(Reagents, product) >= 0 ? 8 : product == typeof(Bandage) ? 10 :
                product == typeof(CurePotion) || product == typeof(HealPotion) ? 2 : 0;
            return Math.Max(0, goal - pack.GetAmount(product));
        }

        private static Type[] ListFor(ResidentRecord person)
        {
            return person.Job == "Mage" ? Reagents : person.Job == "Adventurer" ? Remedies :
                person.Job == "Miner" ? Digging : FieldWork.Woodworker(person) ? Timber : null;
        }

        internal static bool Shopping(ResidentMobile body, ResidentRecord person, BaseVendor shop)
        {
            Type[] choices = ListFor(person);
            if (choices != null)
                foreach (Type type in choices)
                    if (Need(body, type) > 0 && (shop == null || TownTrade.Find(shop, type) != null))
                        return true;
            return false;
        }

        private static string Supplies(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            Type[] choices = ListFor(person);
            if (choices == null)
                return null;
            foreach (Type type in choices)
            {
                int need = Need(body, type);
                if (need <= 0)
                    continue;
                GenericBuyInfo line = TownTrade.Find(shop, type);
                if (line == null)
                    continue;
                if (TownTrade.Buy(body, person, site, line, Math.Min(line.Amount, need), Deal.Purchase) == null)
                    return "I found some supplies, but I couldn't bring them back.";
                if (choices == Timber)
                    return "I bought an axe for cutting timber.";
                if (choices == Digging)
                    return type == typeof(Pickaxe) ? "I bought a pick for my next trip." : "I've paid for a shovel.";
                if (choices == Remedies)
                    return type == typeof(Bandage) ? "I've bought bandages for the road." : "I bought medicine for the road.";
                return "I bought reagents for my spellbook.";
            }
            return null;
        }

        private static string Visit(ResidentMobile body, ResidentRecord person, Waypoint site, DateTime now, bool leisure)
        {
            if (!leisure && person.Job == "Crafter" && (site.Purpose == SiteUse.Residence ||
                site.Purpose == SiteUse.Forge || site.Purpose == SiteUse.Anvil))
                return CraftWork.Start(body, person, site);
            if (!leisure && site.Purpose == SiteUse.Mill)
                return FieldWork.Mill(body, person, site);
            if (site.Purpose == SiteUse.Mountain || site.Purpose == SiteUse.Tree)
                return FieldWork.Gather(body, person, site);
            if (site.Purpose == SiteUse.Forge)
                return FieldWork.Smelt(body, person, site);
            if (site.Purpose == SiteUse.Bank)
            {
                if (!leisure && TownTrade.StoreOutput(body, person, site))
                    return "I put some of my work away at the bank.";
                if (!TownTrade.Bank(body, person, site))
                    return null;
                return person.Transactions[person.Transactions.Count - 1].Kind == "Deposit" ?
                    "I put some of my earnings in the bank." : "I took some coins out for my errands.";
            }
            if (site.Purpose != SiteUse.Shop && site.Purpose != SiteUse.Hangout)
                return null;
            if (!leisure && site.Purpose == SiteUse.Shop)
            {
                string delivery = WorkRoute.Deliver(body, person, site);
                if (delivery != null)
                    return delivery;
            }
            BaseVendor shop = TownTrade.Browse(body, person, site);
            if (shop == null)
                return null;
            if (!leisure && person.Job == "Crafter")
            {
                string stock = WorkshopOrders.Buy(body, person, site, shop);
                if (stock != null)
                    return stock;
            }
            string result = leisure || person.Job == "Socialite" ?
                Lunch(body, person, site, shop, now) : Supplies(body, person, site, shop);
            if (result != null)
                return result;
            if (person.Job == "Socialite" || leisure)
                return "I had a look around the shop and kept my coins.";
            return null;
        }

        internal static void Arrive(ResidentMobile body, ResidentRecord person, Waypoint site, DateTime now, bool leisure)
        {
            if (person.Transactions.Count == 0 || !ResidentEconomy.Terms.Enabled)
                return;
            string news = Visit(body, person, site, now, leisure);
            if (news != null)
                Neighborhood.Outcome(person, site, now, news);
        }
    }
}
