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
        internal const int DressingTarget = 10;
        private static readonly Type[] Fare = { typeof(Apple), typeof(Pear), typeof(BreadLoaf),
            typeof(FrenchBread), typeof(Grapes), typeof(Peach), typeof(Muffins), typeof(CheeseSlice) };
        private static readonly TownTrade.ShoppingList Studies = new TownTrade.ShoppingList(
            typeof(Spellbook), typeof(HealScroll), typeof(CureScroll),
            typeof(Garlic), typeof(Ginseng), typeof(SpidersSilk), typeof(MandrakeRoot),
            typeof(Bloodmoss), typeof(SulfurousAsh), typeof(BlackPearl), typeof(Nightshade),
            typeof(MagicArrowScroll), typeof(HarmScroll), typeof(FireballScroll));
        private static readonly Type[] Reagents = { typeof(Garlic), typeof(Ginseng), typeof(Bloodmoss),
            typeof(SpidersSilk), typeof(SulfurousAsh), typeof(BlackPearl), typeof(MandrakeRoot), typeof(Nightshade) };
        private static readonly int[] ReagentArt = { 0xF84, 0xF85, 0xF7B, 0xF8D, 0xF8C, 0x266F, 0xF86, 0xF88 };
        private static readonly TownTrade.ShoppingList Remedies = new TownTrade.ShoppingList(
            typeof(Bandage), typeof(CurePotion), typeof(HealPotion));
        private static readonly TownTrade.ShoppingList Timber = new TownTrade.ShoppingList(
            typeof(Hatchet), typeof(Axe));
        private static readonly TownTrade.ShoppingList Digging = new TownTrade.ShoppingList(
            typeof(Pickaxe), typeof(Shovel));
        private static readonly TownTrade.ShoppingList FoodList = new TownTrade.ShoppingList(Fare);
        private static readonly Dictionary<ResidentMobile, DateTime> Appetites =
            new Dictionary<ResidentMobile, DateTime>();

        internal static bool FoodKind(Type type)
        {
            return Array.IndexOf(Fare, type) >= 0;
        }

        internal static bool IsReagent(Type type)
        {
            return Array.IndexOf(Reagents, type) >= 0;
        }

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

        internal static bool Hungry(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (body.Hunger > 10 || WorkLots.First(body, person, "Supper", typeof(Food)) != null)
                return false;
            long cutoff = now.AddMinutes(-3).Ticks;
            return !person.Transactions.Exists(r => r.Kind == "Meal" && r.CreatedUtc > cutoff);
        }

        internal static bool ServesFood(ResidentMobile body, BaseVendor shop)
        {
            if (shop == null)
                return false;
            foreach (GenericBuyInfo line in FoodList.Check(shop))
                if (line != null && line.Price <= 25 && body.Backpack.GetAmount(line.Type) == 0)
                    return true;
            return false;
        }

        private static string Lunch(ResidentMobile body, ResidentRecord person, Waypoint site,
            BaseVendor shop, DateTime now)
        {
            if (body.Hunger >= 20 || WorkLots.First(body, person, "Supper", typeof(Food)) != null ||
                (RecentMeal(person, now) && !Hungry(body, person, now)))
                return null;
            GenericBuyInfo[] menu = FoodList.Check(shop);
            int favorite = DailyLife.Trait(person, 520, Fare.Length);
            for (int i = 0; i < Fare.Length; ++i)
            {
                int index = (favorite + i) % Fare.Length;
                Type kind = Fare[index];
                GenericBuyInfo line = menu[index];
                if (line == null || line.Price > 25 || body.Backpack.GetAmount(kind) > 0)
                    continue;

                Food food = TownTrade.Buy(body, person, site, line, 1, Deal.Meal) as Food;
                if (food == null)
                    return "I looked at the food, but left it on the shelf.";
                if (HomeLife.PackSupper(body, person, food, line.Price))
                    return "I bought something for supper at home.";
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
            if (Array.IndexOf(Digging.Types, product) >= 0)
                return FieldWork.Tool(body, true) == null ? 1 : 0;
            if (Array.IndexOf(Timber.Types, product) >= 0)
                return FieldWork.Tool(body, false) == null ? 1 : 0;
            if (product == typeof(Spellbook) || typeof(SpellScroll).IsAssignableFrom(product))
                return MageCare.Need(body, product);
            int goal = Array.IndexOf(Reagents, product) >= 0 ? 20 : product == typeof(Bandage) ? DressingTarget :
                product == typeof(CurePotion) || product == typeof(HealPotion) ? 2 : 0;
            return Math.Max(0, goal - pack.GetAmount(product));
        }

        // A stall sells a whole parcel. Only count supplies the ordinary
        // errand would use, including ammunition for the weapon in hand.
        internal static int PersonalNeed(ResidentMobile body, ResidentRecord person, Item item)
        {
            Type kind = item.GetType();
            if (person.Job == "Adventurer")
            {
                if (kind == typeof(Bandage) && item.ItemID == 0xE21 && item.Name == null)
                    return Need(body, kind);
                if ((kind == typeof(Arrow) && item.ItemID == 0xF3F && item.Name == "arrow") ||
                    (kind == typeof(Bolt) && item.ItemID == 0x1BFB && item.Name == "bolt"))
                    return ExpeditionKit.Shortage(body, person, kind);
            }
            int index = Array.IndexOf(Reagents, kind);
            if (person.Job == "Mage" && index >= 0 && item.ItemID == ReagentArt[index] &&
                item.Name == (kind == typeof(BlackPearl) ? "black pearl" : null))
            {
                bool supplied;
                Type first = BattleMagic.FirstLesson(body, t => t == kind, out supplied);
                return supplied || first == kind ? Need(body, kind) : 0;
            }
            return 0;
        }

        internal static Type[] FieldTools(bool mining)
        {
            return mining ? Digging.Types : Timber.Types;
        }

        private static TownTrade.ShoppingList ListFor(ResidentRecord person)
        {
            return person.Job == "Mage" ? Studies : person.Job == "Adventurer" ? Remedies :
                FieldWork.Digger(person) ? Digging : FieldWork.Woodworker(person) ? Timber : null;
        }

        // Each attack ingredient costs one unit per cast. Only missing lines
        // will be ordered before departure. Leave room and funds for them all.
        private static int LessonUnits(ResidentMobile body, long spare, GenericBuyInfo[] rows,
            GenericBuyInfo first, Server.Spells.Spell attack)
        {
            if (attack == null || !IsReagent(first.Type) || Array.IndexOf(attack.Reagents, first.Type) < 0)
                return 1;

            Container pack = body.Backpack;
            // Plan up to two follow-up attempts without drawing on the mana reserve.
            int roomForMagic = body.Mana - (body.ManaMax + 4) / 5;
            int mana = Math.Max(1, attack.ScaleMana(attack.GetMana()));
            int sets = Math.Min(3, roomForMagic / mana);
            if (sets <= 1)
                return 1;
            int stacks = 0;
            long cost = 0;
            foreach (Type type in attack.Reagents)
            {
                int held = pack.GetAmount(type);
                if (held > 0)
                {
                    sets = Math.Min(sets, held);
                    continue;
                }

                GenericBuyInfo line = Array.Find(rows, r => r != null && r.Type == type);
                if (line == null || line.Amount < 1 || line.Price < 1 || !IsReagent(type))
                    return 1;
                sets = Math.Min(sets, Math.Min(line.Amount, Need(body, type)));
                cost += line.Price;
                ++stacks;
            }

            if (stacks == 0 || (pack.MaxItems > 0 && pack.TotalItems + stacks > pack.MaxItems))
                return 1;

            long purse = Math.Min(spare, pack.GetAmount(typeof(Gold)));
            int room = WeightOverloading.GetMaxWeight(body) - Mobile.BodyWeight - body.TotalWeight - 4;
            if (pack.MaxWeight > 0)
                room = Math.Min(room, pack.MaxWeight - pack.TotalWeight);
            for (; sets > 1; --sets)
            {
                // BaseReagent weighs 0.1 and PileWeight rounds up per stack.
                if (cost * sets <= purse && ((sets + 9) / 10) * stacks <= room)
                    return sets;
            }
            return 1;
        }

        private static GenericBuyInfo StudyLine(ResidentMobile body, ResidentRecord person,
            GenericBuyInfo[] rows, out int units)
        {
            long spare = TownTrade.Balance(body) - TradeBook.Reserve(person);
            bool supplied;
            Server.Spells.Spell attack;
            Type next = BattleMagic.FirstLesson(body, delegate(Type kind)
            {
                foreach (GenericBuyInfo row in rows)
                    if (row != null && row.Type == kind && row.Amount > 0 && row.Price <= spare &&
                        ShopOrder.Funds(body, row.Price) != null)
                        return true;
                return false;
            }, out supplied, out attack);
            units = 0;
            GenericBuyInfo result = null;
            foreach (GenericBuyInfo row in rows)
                if (row != null && (supplied || row.Type == next) && Need(body, row.Type) > 0)
                {
                    result = row;
                    if (!supplied)
                        units = LessonUnits(body, spare, rows, row, attack);
                    break;
                }
            return result;
        }

        internal static bool Shopping(ResidentMobile body, ResidentRecord person, BaseVendor shop)
        {
            TownTrade.ShoppingList choices = ListFor(person);
            if (choices == null)
                return false;
            GenericBuyInfo[] rows = shop == null ? null : choices.Check(shop);
            if (choices == Timber && rows != null)
                return FieldWork.Tool(body, false) == null && WorkGear.Lowest(rows, body) != null;
            if (choices == Studies && rows != null)
            {
                int first;
                return StudyLine(body, person, rows, out first) != null;
            }
            for (int i = 0; i < choices.Types.Length; ++i)
                if ((rows == null || rows[i] != null) && Need(body, choices.Types[i]) > 0)
                    return true;
            return false;
        }

        // The ordinary shopping and public offer searches get the first chance.
        // This cloth is for the adventurer's own use and creates no sale lot.
        private static Cloth PersonalCloth(ResidentMobile body, ResidentRecord person)
        {
            foreach (Item item in body.Backpack.Items)
                if (item is Cloth && TextileWork.Plain(body, item, typeof(Cloth)) &&
                    WorkshopOrders.PlainMaterial(item) && !item.Nontransferable && item.BlessedFor == null &&
                    !item.QuestItem && item.Spawner == null && item.HeldBy == null &&
                    !SkillHandlers.StolenItem.IsStolen(item) && !IssuedPiece.Recorded(person, item) &&
                    !((IIndividualListings)body).HasListing(item) && !person.Lots.Exists(l => l.Serial == item.Serial))
                    return (Cloth)item;
            return null;
        }

        private static GenericBuyInfo FirstAidLine(ResidentMobile body, ResidentRecord person, BaseVendor shop, out int units)
        {
            units = 0;
            int missing = Need(body, typeof(Bandage));
            if (person.Job != "Adventurer" || missing == 0 || shop == null)
                return null;

            GenericBuyInfo line = TownTrade.Find(shop, typeof(Bandage));
            if (line == null || line.Hue != 0)
            {
                if (WorkGear.Tool(body, typeof(Scissors)) == null)
                {
                    line = TownTrade.Find(shop, typeof(Scissors));
                    missing = 1;
                }
                else
                {
                    if (PersonalCloth(body, person) != null)
                        return null;
                    line = TownTrade.Find(shop, typeof(Cloth));
                }
            }
            // The tailor's displayed hue varies. GenericBuyInfo.GetEntity creates ordinary cut cloth.
            if (line == null || (line.Hue != 0 && line.Type != typeof(Cloth)) || line.Price <= 0)
                return null;
            long available = Math.Min(body.Backpack.GetAmount(typeof(Gold)), TownTrade.Balance(body) - TradeBook.Reserve(person));
            units = (int)Math.Min(Math.Min(line.Amount, missing), available / line.Price);
            return units > 0 ? line : null;
        }

        internal static bool FirstAidShop(ResidentMobile body, ResidentRecord person, BaseVendor shop)
        {
            int units;
            return FirstAidLine(body, person, shop, out units) != null;
        }

        internal static bool CutForTravel(ResidentMobile body, ResidentRecord person)
        {
            if (person.Job != "Adventurer" || !ResidentEconomy.Ready(body, person) ||
                FieldWork.Busy(body) || CraftWork.Busy(body) || TextileWork.Busy(body) ||
                ResidentEconomy.OpenOffer(body, DateTime.UtcNow) != null || body.Target != null || body.Holding != null)
                return false;
            int missing = Need(body, typeof(Bandage));
            if (missing <= 0)
                return false;
            Scissors scissors = WorkGear.Tool(body, typeof(Scissors)) as Scissors;
            Cloth cloth = PersonalCloth(body, person);
            if (cloth == null || scissors == null || scissors.Parent != body.Backpack ||
                !scissors.IsAccessibleTo(body) || scissors.GetBounce() != null || !body.CanSee(scissors) ||
                !body.CanSee(cloth) || !ResidentEconomy.CanCarry(body, cloth))
                return false;

            int units = Math.Min(missing, cloth.Amount);
            if (cloth.Amount > units)
            {
                int remaining = cloth.Amount - units;
                Item rest = Mobile.LiftItemDupe(cloth, units);
                if (!TextileWork.Plain(body, rest, typeof(Cloth)) || rest.Amount != remaining ||
                    rest == cloth || cloth.Amount != units || cloth.Parent != body.Backpack)
                    return false;
            }
            TextileWork.Use(body, scissors, cloth);
            return cloth.Deleted && Need(body, typeof(Bandage)) == missing - units;
        }

        private static string FirstAid(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            int units;
            GenericBuyInfo line = FirstAidLine(body, person, shop, out units);
            if (line == null || ResidentEconomy.OpenOffer(body, DateTime.UtcNow) != null)
                return null;
            Item purchase = TownTrade.Buy(body, person, site, line, units, Deal.Purchase);
            if (purchase is Scissors)
                return "I bought scissors to make my own bandages.";
            if (purchase is Bandage)
                return "I found bandages for the road.";
            if (purchase is Cloth)
                return CutForTravel(body, person) ? "I cut my cloth into bandages." : "I bought cloth for bandages.";
            return null;
        }

        private static string Supplies(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            TownTrade.ShoppingList choices = ListFor(person);
            if (choices == null)
                return null;
            GenericBuyInfo[] offers = choices.Check(shop);
            if (choices == Digging || choices == Timber)
                offers = new GenericBuyInfo[] { WorkGear.Lowest(offers, body) };
            int lesson = 0;
            if (choices == Studies)
            {
                GenericBuyInfo first = StudyLine(body, person, offers, out lesson);
                if (first == null)
                    return null;
                offers = new GenericBuyInfo[] { first };
            }
            foreach (GenericBuyInfo line in offers)
            {
                if (line == null)
                    continue;
                Type type = line.Type;
                int need = Need(body, type);
                if (need <= 0)
                    continue;
                Deal reason = choices == Digging && FieldWork.Metalworker(person) ? Deal.Practice : Deal.Purchase;
                int units = lesson > 0 ? lesson : Math.Min(line.Amount, need);
                Item bought = TownTrade.Buy(body, person, site, line, units, reason);
                if (bought == null)
                    return "I found some supplies, but I couldn't bring them back.";
                if (choices == Timber)
                    return "I bought an axe for cutting timber.";
                if (choices == Digging)
                    return type == typeof(Pickaxe) ? "I bought a pick for my next trip." : "I've paid for a shovel.";
                if (choices == Remedies)
                    return type == typeof(Bandage) ? "I've bought bandages for the road." : "I bought medicine for the road.";
                if (type == typeof(Spellbook))
                    return "I've bought a spellbook for my travels.";
                if (typeof(SpellScroll).IsAssignableFrom(type))
                    return MageCare.Learn(body, person) ? "I've added a spell to my book." : "I bought a scroll.";
                return "I bought reagents for my spellbook.";
            }
            return null;
        }

        private static string Visit(ResidentMobile body, ResidentRecord person, Waypoint site, DateTime now, bool leisure, WorkRoute.Need work)
        {
            if (!leisure && TextileWork.Task(work))
                return TextileWork.Visit(body, person, site, work);
            bool handwork = site.Purpose == SiteUse.Residence || site.Purpose == SiteUse.Handwork;
            if (!leisure && handwork && person.Trade == "Tailoring")
            {
                if (site.Purpose == SiteUse.Handwork && (body.Location != site.Focus || !CraftWork.Portable(body, person, site)))
                    return null;
                string cut = TextileWork.Cut(body, person);
                if (cut != null)
                    return cut;
            }
            if (!leisure && site.Purpose == SiteUse.Plot)
                return BuilderWork.Visit(body, person, site);
            if (!leisure && site.Purpose == SiteUse.PlayerShop)
                return MerchantWork.Visit(body, person, site);
            if (!leisure && work == WorkRoute.Need.Forge && FieldWork.Metalworker(person))
                return FieldWork.Smelt(body, person, site);
            if (!leisure && person.Job == "Crafter" && (handwork ||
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
                if (body.OwesBackTaxes && TownTrade.AtBank(body, person, site))
                    CityHomes.Collect(body, person);
                if (!leisure && work == WorkRoute.Need.Store)
                {
                    if (TownTrade.StoreOutput(body, person, site))
                        return "I put some of my work away at the bank.";
                    if (TownTrade.CollectOutput(body, person, site))
                        return "I picked up a piece of my work to take to a buyer.";
                }
                int exchanged = ExpeditionCash.Exchange(body, person, site);
                bool movedMoney = TownTrade.Bank(body, person, site);
                if (exchanged > 0)
                    return "I exchanged valuables at the bank.";
                if (!movedMoney)
                    return null;
                return person.Transactions[person.Transactions.Count - 1].Kind == "Deposit" ?
                    "I put some of my earnings in the bank." : "I took some coins out for my errands.";
            }
            if (site.Purpose != SiteUse.Shop && site.Purpose != SiteUse.Hangout)
                return null;
            bool food = work == WorkRoute.Need.Meal || work == WorkRoute.Need.Inn;
            if (!leisure && (work == WorkRoute.Need.HomeStore || work == WorkRoute.Need.InnPermit))
                return HomeShop.Purchase(body, person, site, TownTrade.Browse(body, person, site));
            if (!leisure && !food && site.Purpose == SiteUse.Shop && !(site.Entity is BaseHealer))
            {
                string delivery = WorkRoute.Deliver(body, person, site);
                if (delivery != null)
                    return delivery;
            }
            BaseVendor shop = TownTrade.Browse(body, person, site);
            if (shop == null)
                return null;
            if (food)
                return Lunch(body, person, site, shop, now);
            // A single seller can stock tools, materials and food. Use the
            // purpose rechecked at arrival before considering other goods.
            if (!leisure && work == WorkRoute.Need.FirstAid)
                return FirstAid(body, person, site, shop);
            if (!leisure && work == WorkRoute.Need.Music)
                return ResidentMusic.Shop(body, person, site, shop);
            if (!leisure && work == WorkRoute.Need.Furnish)
                return HomeLife.Shop(body, person, site, shop);
            if (!leisure && work == WorkRoute.Need.Expedition)
                return ExpeditionKit.Visit(body, person, site, shop);
            if (!leisure && (work == WorkRoute.Need.TimberTool || work == WorkRoute.Need.DiggingTool ||
                work == WorkRoute.Need.Supplies))
                return Supplies(body, person, site, shop);
            if (work == WorkRoute.Need.None && Hungry(body, person, now) && ServesFood(body, shop))
                return Lunch(body, person, site, shop, now);
            if (!leisure && work == WorkRoute.Need.Deed)
                return BuilderWork.Buy(body, person, site, shop);
            if (!leisure && person.Job == "Crafter")
            {
                string stock = WorkshopOrders.Buy(body, person, site, shop);
                if (stock != null)
                    return stock;
            }
            // A casual stop must not bypass the work planner's site check.
            if (!leisure && FieldWork.Digger(person))
                return null;
            string result = leisure || person.Job == "Socialite" ?
                Lunch(body, person, site, shop, now) : Supplies(body, person, site, shop);
            if (result != null)
                return result;
            if (!leisure && (person.Job == "Adventurer" || person.Job == "Mage"))
                return Outfitter.Visit(body, person, site, shop);
            if (person.Job == "Socialite" || leisure)
                return "I had a look around the shop and kept my coins.";
            return null;
        }

        internal static void Arrive(ResidentMobile body, ResidentRecord person, Waypoint site, DateTime now,
            bool leisure, WorkRoute.Need work = WorkRoute.Need.None)
        {
            if (person.Transactions.Count == 0 || !ResidentEconomy.Terms.Enabled)
                return;
            string news = Visit(body, person, site, now, leisure, work);
            if (news != null)
                Neighborhood.Outcome(person, site, now, news);
        }
    }
}
