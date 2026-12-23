using System;
using Server.Items;
using Server.Mobiles;
using Server.Multis;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed partial class ResidentMobile
    {
        // Only a reason to visit a bank. Never persist stock, a reservation or a payment.
        internal HomeShop.Quote ShopVisit;
        internal Item ShopSign;
        internal int SalesOuting;
        internal long SalesVisitUtc;
    }

    internal static partial class ResidentEconomy
    {
        internal static bool ShopTrading { get { return m_Book != null && Terms.Enabled && !Busy; } }

        internal static bool Merchandise(ResidentMobile body, ResidentRecord person, Item item)
        {
            if (item == null || item.Deleted || item.Parent != body.Backpack || body.Backpack == null ||
                !item.Visible || !item.Movable || item.Nontransferable || item.Insured || item.QuestItem ||
                item.LootType != LootType.Regular || !item.IsStandardLoot() || item.HeldBy != null ||
                item.InSecureTrade || item.BlessedFor != null || item.Spawner != null || item.GetBounce() != null ||
                item.IsLockedDown || item.IsSecure || item.Items.Count != 0 || SkillHandlers.StolenItem.IsStolen(item) ||
                IssuedPiece.Recorded(person, item) || !WorkLots.SaleQuantity(item, item.Amount) ||
                ((IIndividualListings)body).HasListing(item) || !item.IsAccessibleTo(body) || !item.VerifyMove(body))
                return false;
            WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
            return lot != null && lot.Units == item.Amount && lot.MadeUtc <= DateTime.UtcNow.Ticks &&
                WorkLots.Held(body, lot) && (lot.Source == "Craft" || lot.Source == "Listing" ||
                lot.Source == "Gather" || lot.Source == "Smelt" || (lot.Source == "Spoils" &&
                lot.Hunt != null && lot.Hunt.Known && HuntLoot.Gem(item.GetType())));
        }

        private static bool ShelfLabel(ResidentRecord person, Item item)
        {
            // Ordinary materials carry a resource label. A different metal or
            // a renamed stack must not inherit the quote for plain stock.
            if (item is BaseIngot || item is BaseWoodBoard || item is BaseLeather ||
                item is BaseLog || item is Cloth || item is UncutCloth)
                return WorkshopOrders.PlainMaterial(item);

            if (item.Name == null)
                return true;
            // Some ordinary equipment constructors set the item name. Accept
            // that label only for the maker's own tracked, crafted equipment.
            if (person.Job != "Crafter" || !person.Lots.Exists(l => l.Serial == item.Serial && l.Source == "Craft") ||
                !String.Equals(item.Name, Server.Misc.MorphingItem.AddSpacesToSentence(item.GetType().Name),
                    StringComparison.OrdinalIgnoreCase))
                return false;
            BaseWeapon weapon = item as BaseWeapon;
            BaseArmor armor = item as BaseArmor;
            BaseClothing clothing = item as BaseClothing;
            return (weapon != null && weapon.PlayerConstructed) || (armor != null && armor.PlayerConstructed) ||
                (clothing != null && clothing.PlayerConstructed);
        }

        internal static int ShelfPrice(ResidentMobile body, ResidentRecord person, Item item)
        {
            if (!Merchandise(body, person, item))
                return 0;
            Type type = item.GetType();
            if (person.Job == "Crafter")
            {
                if (type == typeof(Bow))
                    return BowPrice(body, person, (Bow)item, MerchantWork.Ask(type));
                if (WorkshopOrders.WorkTool(type))
                    return ToolPrice(body, person, item, WorkshopOrders.ToolReference(type));
            }
            if (person.Job == "Miner" && SupplyName(type) != null)
                return SupplyPrice(body, person, item, MerchantWork.Ask(type));
            // Match only a known ordinary retail line. Do not guess at the
            // value of a special variant, a damaged item or a container.
            int unit = MerchantWork.Ask(type);
            long ask = (long)unit * item.Amount;
            if (item.Hue != 0 || !ShelfLabel(person, item) || item is Container || unit <= 0 || ask > 60000 ||
                (item is IUsesRemaining && ((IUsesRemaining)item).UsesRemaining <= 0) ||
                (item is BaseWeapon && ((BaseWeapon)item).HitPoints <= 0) ||
                (item is BaseArmor && ((BaseArmor)item).HitPoints <= 0) ||
                !Terms.Acceptable((int)ask, item.Amount, unit) ||
                !WorkLots.ForSale(body, person, item, item.Amount, (int)ask))
                return 0;
            return (int)ask;
        }

        // A customer can shop while the proprietor is away. The vendor holds
        // the proceeds. A later collection is only a transfer into the bank.
        internal static bool ShopReceipt(ResidentRecord person, PlayerVendor shop, Deal kind,
            int item, int units, int amount, Func<bool> transfer, ResidentRecord buyer = null, int tax = 0)
        {
            ResidentMobile owner = shop.Owner as ResidentMobile;
            if (owner == null || person == null || m_Book == null || Busy || World.Loading || World.Saving ||
                System.Threading.Thread.CurrentThread != Core.Thread || ResidentRegistry.ActiveProfile(owner) != person ||
                !BuilderWork.Title(owner, person) || HomeShop.Seller(owner, BuilderWork.Home(owner, person)) != shop)
                return false;
            if (kind == Deal.Sale)
            {
                WorkLot lot = person.Lots.Find(l => l.Serial == item);
                if (!StallOrder.Busy || lot == null || lot.Units != units || lot.Source == "Sample" ||
                    !HomeShop.OnShelf(owner, person, lot) || (lot.Source == "Spoils" &&
                    (lot.Hunt == null || !lot.Hunt.Known || !HuntLoot.Gem(World.FindItem(item).GetType()))))
                    return false;
                // The ordinary stall receipt still records a sale taxed in full.
                if (buyer == null && amount == 0)
                {
                    if (!transfer())
                        return false;
                    person.Lots.Remove(lot);
                    return true;
                }
            }
            else if (kind != Deal.Deposit || !ActorRoutine.OwnsStep(owner))
                return false;
            try
            {
                if (buyer != null)
                {
                    if (kind != Deal.Sale || amount < 0 || tax < 0 || tax > Int32.MaxValue - amount ||
                        !m_Book.Direct(buyer, buyer.Serial, Next(buyer), person, person.Serial, Next(person),
                            item, units, amount + tax, DateTime.UtcNow.Ticks, transfer, shop.Serial, tax))
                        return false;
                    ResidentStats.Payment(buyer, Deal.Listing, amount + tax, tax);
                }
                else if (!m_Book.Apply(person, Next(person), kind, shop.Serial, item, units, amount, 0,
                    DateTime.UtcNow.Ticks, transfer))
                    return false;
                if (kind == Deal.Sale)
                    person.Lots.RemoveAll(l => l.Serial == item);
                if (amount > 0)
                    ResidentStats.Payment(person, kind, amount, 0);
                return true;
            }
            catch (Exception)
            {
                ResidentRegistry.Quarantine("Unconfirmed cottage payment. Inspect the last matched save.");
                throw;
            }
        }
    }

    internal static class HomeShop
    {
        internal const string Demand = "customer/";

        // Only confirmed customer checkouts get here. Sales totals also include
        // town vendors and lose product detail, so never reconstruct a visit from them.
        internal static void Purchased(ResidentMobile owner, Mobile buyer, Item item, int price)
        {
            if (owner == null || buyer == null || owner == buyer || item == null || price <= 0 ||
                buyer.AccessLevel != AccessLevel.Player)
                return;
            ResidentRecord person = ResidentRegistry.ActiveProfile(owner);
            ResidentMobile worker = buyer as ResidentMobile;
            if (person == null || (worker == null ? !ResidentRegistry.IsHumanOnline(buyer) :
                ResidentRegistry.ActiveProfile(worker) == null))
                return;

            // Several lots on one outing are one occasion. An offer never survives
            // a restart. A new visit still needs a new payment after loading.
            DateTime now = DateTime.UtcNow;
            if (owner.SalesVisitUtc == 0 || owner.SalesOuting != owner.OutingNumber)
            {
                owner.SalesOuting = owner.OutingNumber;
                owner.SalesVisitUtc = now.Ticks;
            }
            string key = Demand + item.GetType().FullName;
            ExperienceRecord prior = Acquaintance.Find(person, key, now);
            if (prior != null && prior.SeenUtc >= owner.SalesVisitUtc)
                return;
            bool repeat = prior != null && prior.Subject == person.Serial && prior.Fact == "paid" &&
                prior.SeenUtc > 0 && (prior.Value == 1 || prior.Value == 2);
            Acquaintance.Store(person, new ExperienceRecord { Key = key, Subject = person.Serial, Fact = "paid",
                Value = repeat ? 2 : 1, SeenUtc = owner.SalesVisitUtc, ExpiresUtc = DateTime.MaxValue.Ticks });
        }

        internal static bool RepeatSales(ResidentRecord person, Item item)
        {
            ExperienceRecord note = Acquaintance.Find(person, Demand + item.GetType().FullName, DateTime.UtcNow);
            return note != null && note.Fact == "paid" && note.Subject == person.Serial &&
                note.SeenUtc > 0 && note.Value == 2;
        }

        internal sealed class Quote
        {
            internal SmallOldHouse House;
            internal Type Paper;
            internal int Amount;
            internal DateTime Until;
        }

        private static Type Permit(ResidentMobile body, SmallOldHouse home)
        {
            if (body.City == null)
                return typeof(ContractOfEmployment);
            if (!CityContractOfEmployment.CanCheckProperty(body.City, home))
                return null;
            return PlayerGovernmentSystem.CheckIfSpecificHouseInCity(home, body.City.PCRegion) ?
                typeof(CityContractOfEmployment) : typeof(ContractOfEmployment);
        }

        private static bool Vacant(SmallOldHouse home)
        {
            return home != null && home.IsActive && !home.Public && home.CanPlaceNewVendor() &&
                home.PlayerVendors.Count == 0 && home.VendorRentalContracts.Count == 0 &&
                home.InternalizedVendors.Count == 0 && home.VendorInventories.Count == 0 &&
                home.PlayerBarkeepers.Count == 0;
        }

        private static bool HasPaper(Container bag)
        {
            return bag != null && (bag.FindItemByType(typeof(ContractOfEmployment)) != null ||
                bag.FindItemByType(typeof(CityContractOfEmployment)) != null);
        }

        private static Item Surplus(ResidentMobile body, ResidentRecord person, PlayerVendor seller)
        {
            if (body.Backpack == null || ResidentEconomy.OpenOffer(body, DateTime.UtcNow) != null)
                return null;
            foreach (WorkLot lot in person.Lots)
            {
                if (!WorkLots.Held(body, lot))
                    continue;
                Item item = World.FindItem(lot.Serial);
                if (seller == null && (item == null || !RepeatSales(person, item)))
                    continue;
                int ask = ResidentEconomy.ShelfPrice(body, person, item);
                int tax = 0;
                if (ask > 0 && (seller == null || StallOrder.Tax(seller, ask, out tax)) &&
                    ask - tax > lot.Cost && WorkLots.ForSale(body, person, item, item.Amount, ask - tax))
                    return item;
            }
            return null;
        }

        // An established seller can keep a private cottage by preference.
        // A shop already open still needs care regardless of later income.
        internal static bool Interested(ResidentMobile body, ResidentRecord person)
        {
            return person.House != 0 && !person.Retired && BaseHouse.NewVendorSystem &&
                CityHomes.Pending(person) == null && !body.OwesBackTaxes && body.BackTaxesAmount <= 0 &&
                Neighborhood.Disposition(person) != Neighborhood.Manner.Reserved &&
                BuilderWork.Title(body, person) && ResidentEconomy.ShopTrading &&
                Surplus(body, person, null) != null;
        }

        private static Item InPack(ResidentMobile body, ResidentRecord person, Type type)
        {
            foreach (Item item in body.Backpack.Items)
                if (item.GetType() == type && HomeLife.Purchased(person, item))
                    return item;
            return null;
        }

        private static bool Funds(ResidentMobile body, ResidentRecord person, long cost)
        {
            return cost >= 0 && ResidentEconomy.HomeSavings(body, person) >= cost &&
                TownTrade.Balance(body) - cost >= TradeBook.Reserve(person);
        }

        private static Type ShoppingFor(ResidentMobile body, ResidentRecord person, SmallOldHouse home)
        {
            if (!Vacant(home) || !Interested(body, person) || HasPaper(body.Backpack) ||
                HasPaper(body.FindBankNoCreate()) || home.GetItems().Count != 0 ||
                home.Addons.Count != 0 || home.Access.Count != 0 || home.Friends.Count != 0)
                return null;
            Type permit = Permit(body, home);
            if (permit == null)
                return null;
            if (HomeLife.ProtectedPiece(body, person) != null)
                return permit;
            WorkLot piece = person.Lots.Find(l => l.Source == "Home");
            BankBox bank = body.FindBankNoCreate();
            return piece != null && HomeLife.Display(body, person, piece) != null &&
                home.Secures.Count == 0 && home.LockDowns.Count == 1 && home.CoOwners.Count == 0 &&
                home.MovingCrate == null && home.RelocatedEntities.Count == 0 &&
                body.Backpack.FindItemByType(typeof(WoodenBox)) == null && bank != null &&
                bank.FindItemByType(typeof(WoodenBox)) == null ? typeof(WoodenBox) : null;
        }

        internal static bool Supplies(ResidentMobile body, ResidentRecord person, int choice)
        {
            if (person.House == 0 || person.BuildAfterUtc > DateTime.UtcNow.Ticks)
                return false;
            SmallOldHouse home = BuilderWork.Home(body, person);
            Type type = ShoppingFor(body, person, home);
            if (type == null || (choice == 1 && type != typeof(ContractOfEmployment)))
                return false;
            int price = MerchantWork.Ask(type);
            int permit = type == typeof(WoodenBox) ? MerchantWork.Ask(Permit(body, home)) : 0;
            return (type != typeof(WoodenBox) || permit > 0) && Funds(body, person, (long)price + permit);
        }

        internal static GenericBuyInfo Offer(ResidentMobile body, ResidentRecord person, BaseVendor seller)
        {
            if (seller == null || person.House == 0)
                return null;
            SmallOldHouse home = BuilderWork.Home(body, person);
            Type type = ShoppingFor(body, person, home);
            if (type == null)
                return null;
            GenericBuyInfo line = TownTrade.Find(seller, type);
            int permit = type == typeof(WoodenBox) ? MerchantWork.Ask(Permit(body, home)) : 0;
            return line != null && line.Price > 0 && line.Amount > 0 && (type != typeof(WoodenBox) || permit > 0) &&
                Funds(body, person, (long)line.Price + permit) ? line : null;
        }

        internal static string Purchase(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor seller)
        {
            if (site.Entity != seller || !TownTrade.AtCounter(body, person, site))
                return null;
            GenericBuyInfo line = Offer(body, person, seller);
            if (line == null)
                return null;
            if (line.Type != typeof(WoodenBox))
                return BuyPermit(body, person, site, seller);
            if (ShopOrder.Funds(body, line.Price) == null)
            {
                body.ShopVisit = new Quote { House = BuilderWork.Home(body, person), Paper = line.Type,
                    Amount = line.Price, Until = DateTime.UtcNow.AddMinutes(5) };
                return "I need to visit the bank before I buy that box.";
            }
            if (TownTrade.Buy(body, person, site, line, 1, Deal.Purchase) == null)
                return null;
            body.ShopVisit = null;
            return "I bought a box for my personal things.";
        }

        // Work out the next ordinary action from the title, actual item and
        // current position. A saved intention is never permission to open.
        internal static bool Visit(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (person.BuildAfterUtc > now.Ticks || World.Loading || World.Saving ||
                !ActorRoutine.OwnsStep(body) || !ResidentTravel.CanTravel(body, person) ||
                ResidentTravel.Busy(body) || person.MapIndex != body.Map.MapIndex ||
                !BuilderWork.Title(body, person) || body.Backpack == null || body.HasTrade)
                return false;
            SmallOldHouse home = BuilderWork.Home(body, person);
            if (home == null || !home.IsActive || !home.HasAccess(body) || home.IsBanned(body))
                return false;
            ExperienceRecord due = ReturnDue(person);
            if (due != null)
            {
                if (due.Fact != home.Serial.Value.ToString() || ResidentEconomy.Busy || StallOrder.Busy)
                    return false;
                if (!AtCounter(body, home))
                    return GoInside(body, person, home, now);
                if (!Unpack(body, person, home, due))
                {
                    person.BuildAfterUtc = now.AddMinutes(3).Ticks;
                    return false;
                }
                person.Intent = "Recovering shop goods";
                person.ResumeUtc = now.AddSeconds(1).Ticks;
                return true;
            }
            if (CityHomes.Pending(person) != null)
                return false;
            PlayerVendor shop = Seller(body, home);
            bool collect = shop != null && shop.HoldGold > 4;
            Item goods = shop == null ? null : Surplus(body, person, shop);
            Item paper = null;
            WoodenBox box = null;
            if (shop == null)
            {
                if (!Vacant(home) || !Interested(body, person) || !Funds(body, person, 0))
                    return false;
                if (HomeLife.ProtectedPiece(body, person) == null)
                    box = InPack(body, person, typeof(WoodenBox)) as WoodenBox;
                else
                    paper = InPack(body, person, Permit(body, home));
                if (paper == null && box == null)
                    return false;
            }
            else if (!collect && goods == null)
                return false;

            if (paper != null && body.ShopSign != home.Sign)
            {
                Point3D front = BuilderWork.Front(home.Map, home.Location);
                if (body.Location != front)
                {
                    // A restart forgets a sign visit. Leave through the door and
                    // read it again, without buying another contract.
                    if (home.IsInside(body) || body.Region == home.Region)
                        return HomeLife.Advance(body, person, now, false);
                    if (HomeLife.Primary(body, person) == front && ResidentTravel.WalkHomeRoad(body, front, 0))
                        return true;
                    person.BuildAfterUtc = now.AddMinutes(3).Ticks;
                    return false;
                }
                if (!ReadSign(body, person, paper))
                {
                    person.BuildAfterUtc = now.AddMinutes(3).Ticks;
                    return false;
                }
            }
            bool acted;
            if (paper != null && body.X == home.X + 1 && body.Y == home.Y + 1 && Inside(body, home))
                acted = Open(body, person, paper) != null;
            else if (!AtCounter(body, home))
                return GoInside(body, person, home, now);
            else if (paper != null)
                acted = HomeLife.WalkToCounter(body, person, now);
            else if (box != null)
                acted = HomeLife.StoreForShop(body, person, box);
            else
                acted = collect ? Collect(body, person, shop) : List(body, person, shop, goods);
            if (!acted)
            {
                person.BuildAfterUtc = now.AddMinutes(3).Ticks;
                return false;
            }
            person.ResumeUtc = now.AddSeconds(1).Ticks;
            person.Intent = "Tending my shop";
            return true;
        }

        // A public quote justifies carrying more than the ordinary float.
        // Only a teller or a bank chest may release the missing money.
        internal static int CashTarget(ResidentMobile body, ResidentRecord person)
        {
            Quote quote = body.ShopVisit;
            if (quote == null)
                return 0;
            if (quote.Until <= DateTime.UtcNow || person.House == 0 || quote.House != BuilderWork.Home(body, person) ||
                ShoppingFor(body, person, quote.House) != quote.Paper ||
                quote.Amount > ResidentEconomy.HomeSavings(body, person) ||
                TownTrade.Balance(body) - quote.Amount < TradeBook.Reserve(person))
            {
                body.ShopVisit = null;
                return 0;
            }
            return quote.Amount;
        }

        internal static bool ReadSign(ResidentMobile body, ResidentRecord person, Item paper)
        {
            body.ShopSign = null;
            SmallOldHouse home = BuilderWork.Home(body, person);
            if (World.Loading || World.Saving || !ActorRoutine.OwnsStep(body) ||
                !ResidentTravel.CanTravel(body, person) || ResidentTravel.Busy(body) ||
                !Vacant(home) || HomeLife.ProtectedPiece(body, person) == null ||
                !HomeLife.Purchased(person, paper) || paper.Parent != body.Backpack ||
                Permit(body, home) != paper.GetType() || body.Map != home.Map ||
                !body.InRange(home.Sign, 2) || !body.CanSee(home.Sign) || !body.InLOS(home.Sign))
                return false;
            home.Sign.OnDoubleClick(body);
            body.ShopSign = home.Sign;
            person.TendedUtc = DateTime.UtcNow.Ticks;
            return true;
        }

        private static bool Inside(ResidentMobile body, SmallOldHouse home)
        {
            return home != null && home.Map == body.Map && home.IsInside(body) && BaseHouse.FindHouseAt(body) == home &&
                body.AccessLevel == AccessLevel.Player && body.Account == null && home.Owner == body &&
                body.CanSee(home.Sign) && body.InRange(home.Sign.GetWorldLocation(), 18) &&
                !home.IsCombatRestricted(body);
        }

        // Once on the vendor's shelf a lot still belongs to this worker.
        // Never treat a price, a pending prompt or a missing item as a sale.
        internal static bool OnShelf(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (person.House == 0 || lot.Source == "Home")
                return false;
            Item goods = World.FindItem(lot.Serial);
            PlayerVendor shop = goods == null ? null : goods.RootParent as PlayerVendor;
            return shop != null && goods.Parent == shop.Backpack && goods.Amount == lot.Units &&
                goods.GetType().FullName == lot.Type && shop.Owner == body && !shop.Deleted &&
                shop.GetVendorItem(goods) != null;
        }

        private static bool AtShop(ResidentMobile body, ResidentRecord person, PlayerVendor shop)
        {
            SmallOldHouse home = BuilderWork.Home(body, person);
            return !World.Loading && !World.Saving && !StallOrder.Busy && !ResidentEconomy.Busy &&
                ActorRoutine.OwnsStep(body) && ResidentTravel.CanTravel(body, person) &&
                !ResidentTravel.Busy(body) && Inside(body, home) && HomeLife.OwnerStorage(body, person) &&
                shop != null && shop == Seller(body, home) && shop.CanInteractWith(body, true) &&
                body.InRange(shop, 2) && body.CanSee(shop) && body.InLOS(shop);
        }

        // Ordinary drops pick random coordinates. Keep each new listing visible
        // without rearranging existing stock or changing a full pack's rules.
        private static void ArrangeListing(Container pack, Item item)
        {
            Rectangle2D area = pack.Bounds;
            Rectangle2D art = item.GetGraphicBounds();
            if (art.Width <= 0 || art.Height <= 0)
                return;

            for (int y = area.Y; y + art.Height <= area.End.Y; ++y)
            {
                int x = area.X;
                while (x + art.Width <= area.End.X)
                {
                    int next = x;
                    foreach (Item other in pack.Items)
                    {
                        if (other == item)
                            continue;
                        Rectangle2D occupied = other.GetGraphicBounds();
                        int left = other.X + occupied.X;
                        int top = other.Y + occupied.Y;
                        if (x < left + occupied.Width && x + art.Width > left &&
                            y < top + occupied.Height && y + art.Height > top)
                            next = Math.Max(next, left + occupied.Width);
                    }
                    if (next == x)
                    {
                        item.Location = new Point3D(x - art.X, y - art.Y, 0);
                        return;
                    }
                    x = next;
                }
            }
        }

        internal static bool List(ResidentMobile body, ResidentRecord person, PlayerVendor shop, Item item)
        {
            if (!AtShop(body, person, shop) || CityHomes.Pending(person) != null ||
                body.Prompt != null || body.Holding != null ||
                !ResidentEconomy.Merchandise(body, person, item))
                return false;
            WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
            if (lot == null || lot.Units != item.Amount || lot.Source == "Sample")
                return false;
            int ask = ResidentEconomy.ShelfPrice(body, person, item);
            int tax;
            if (ask <= 0 || !StallOrder.Tax(shop, ask, out tax) || ask - tax <= lot.Cost ||
                !WorkLots.ForSale(body, person, item, item.Amount, ask - tax) || body.MovingStock != null)
                return false;

            // As with bank storage, leaving the backpack here does not change the owner.
            body.MovingStock = item;
            try
            {
                if (!shop.OnDragDrop(body, item))
                    return false;
            }
            finally { body.MovingStock = null; }

            VendorItem offer = shop.GetVendorItem(item);
            if (body.Prompt != null && offer != null && !offer.IsForSale && OnShelf(body, person, lot))
            {
                Server.Prompts.Prompt prompt = body.Prompt;
                body.Prompt = null;
                prompt.OnResponse(body, ask.ToString(System.Globalization.CultureInfo.InvariantCulture));
                offer = shop.GetVendorItem(item);
                if (offer != null && offer.IsForSale && offer.Price == ask && !StallOrder.Mature(offer) &&
                    person.Lots.Contains(lot) && OnShelf(body, person, lot))
                {
                    ArrangeListing(shop.Backpack, item);
                    return true;
                }
            }
            ResidentRegistry.Quarantine("Check the last matched save for an unfinished cottage listing.");
            return false;
        }

        // Keep the ordinary initial operating float. Collect at most one native
        // bank deposit at a time, so a full bank can refuse the entire transfer.
        internal static bool Collect(ResidentMobile body, ResidentRecord person, PlayerVendor shop)
        {
            if (!AtShop(body, person, shop) || !BaseHouse.NewVendorSystem || shop.HoldGold <= 4 ||
                body.FindBankNoCreate() == null || body.FindBankNoCreate().Owner != body)
                return false;
            return Deposit(body, person, shop, shop.HoldGold - 4);
        }

        private static bool Deposit(ResidentMobile body, ResidentRecord person, PlayerVendor shop, int available)
        {
            int amount = Math.Min(1000000, available);
            return ResidentEconomy.ShopReceipt(person, shop, Deal.Deposit, 0, 1, amount, delegate
            {
                int held = shop.HoldGold;
                int paid = shop.GiveGold(body, amount);
                if (paid == 0 && held == shop.HoldGold)
                    return false;
                if (paid != amount || shop.HoldGold != held - amount)
                    throw new InvalidOperationException("Unconfirmed cottage deposit.");
                return true;
            });
        }

        internal static bool AtCounter(ResidentMobile body, SmallOldHouse home)
        {
            return body.X == home.X && body.Y == home.Y + 1 && Inside(body, home);
        }

        internal static bool GoInside(ResidentMobile body, ResidentRecord person, SmallOldHouse home, DateTime now)
        {
            Point3D front = BuilderWork.Front(home.Map, home.Location);
            if (body.Location == front || HomeLife.Passage(body, person) ||
                (body.Y == home.Y + 5 && body.X >= home.X && body.X <= home.X + 2 &&
                Math.Abs(body.Z - home.Z) <= 16))
                return HomeLife.Advance(body, person, now, true);
            if (HomeLife.Primary(body, person) == front && ResidentTravel.WalkHomeRoad(body, front, 0))
                return true;
            person.BuildAfterUtc = now.AddMinutes(3).Ticks;
            return false;
        }

        internal const string ReturnKey = "home/packed-shop";

        internal static ExperienceRecord ReturnDue(ResidentRecord person)
        {
            return person.House == 0 ? null : person.Memories.Find(note => note.Key == ReturnKey);
        }

        // Only a missed wage on the owner's ordinary vendor can start this errand.
        // Do not claim a pre-existing crate or use a new owner's title.
        internal static void Expired(Mobile owner, BaseHouse home, Serial vendor)
        {
            ResidentMobile body = owner as ResidentMobile;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person == null || home != BuilderWork.Home(body, person) || ReturnDue(person) != null)
                return;
            Acquaintance.Store(person, new ExperienceRecord { Key = ReturnKey, Subject = vendor,
                Fact = home.Serial.Value.ToString(), Value = home.MovingCrate == null ? 0 : home.MovingCrate.Serial.Value,
                SeenUtc = DateTime.UtcNow.Ticks, ExpiresUtc = DateTime.MaxValue.Ticks });
        }

        internal static bool Packed(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (person.House == 0 || lot.Source == "Home")
                return false;
            Item item = World.FindItem(lot.Serial);
            PackingBox box = item == null ? null : item.Parent as PackingBox;
            MovingCrate crate = box == null ? null : box.Parent as MovingCrate;
            return crate != null && !crate.Deleted && crate.House != null && crate.House.MovingCrate == crate &&
                crate.House == BuilderWork.Home(body, person) && item.Amount == lot.Units &&
                item.GetType().FullName == lot.Type;
        }

        private static bool Take(ResidentMobile body, Item item, PlayerVendor shop)
        {
            object before = item.Parent;
            if (!ResidentEconomy.CanCarry(body, item) || (shop != null && !shop.CheckNonlocalLift(body, item)) ||
                !item.Visible || item.Items.Count > 0 || item.HeldBy != null || item.InSecureTrade ||
                item.GetBounce() != null || !body.CanSee(item))
                return false;
            bool rejected;
            Server.Network.LRReason reason;
            int amount = item.Amount;
            body.Lift(item, amount, out rejected, out reason);
            if (rejected)
                return false;
            if (body.Holding == item && body.Drop(body.Backpack, new Point3D(38, 65, 0)) &&
                body.Holding == null && !item.Deleted && item.Amount == amount &&
                item.Parent == body.Backpack && (shop == null || shop.GetVendorItem(item) == null))
                return true;
            if (body.Holding == item)
                body.DropHolding();
            if (body.Holding != null || item.Deleted || item.Parent != before || item.Amount != amount)
                ResidentRegistry.Quarantine("Unconfirmed stock return. Inspect the last matching world.");
            return false;
        }

        // Same sign range, inside, ownership and combat checks as the house menu.
        // Empty the crate one normal lift at a time. Refused goods stay in custody.
        private static bool Unpack(ResidentMobile body, ResidentRecord person, SmallOldHouse home, ExperienceRecord note)
        {
            if (!Inside(body, home) || !home.Public || home.PlayerVendors.Count != 0 ||
                home.InternalizedVendors.Count != 0 || home.VendorRentalContracts.Count != 0 ||
                home.VendorInventories.Count != 0 || home.PlayerBarkeepers.Count != 0 ||
                home.GetItems().Count != 0 || home.Addons.Count != 0 || !HomeLife.OwnerStorage(body, person) ||
                body.Holding != null || body.MovingStock != null || body.Prompt != null ||
                !home.GetMobiles().TrueForAll(m => m == body))
                return false;
            MovingCrate crate = home.MovingCrate;
            if (crate != null)
            {
                if (crate.Deleted || crate.House != home || crate.Serial != note.Value || crate.Items.Count == 0)
                    return false;
                PackingBox box = crate.Items[0] as PackingBox;
                if (box == null || box.Items.Count == 0)
                    return false;
                Item item = box.Items[0];
                WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
                if (lot == null ? !(item is BaseClothing || item is BaseArmor) : !Packed(body, person, lot))
                    return false;
                if (crate.Map != home.Map || crate.Location != body.Location)
                {
                    crate.MoveToWorld(body.Location, body.Map);
                    crate.RestartTimer();
                    return true;
                }
                if (!crate.CheckItemUse(body, box) || !item.IsAccessibleTo(body) || !body.InLOS(item) ||
                    !Take(body, item, null))
                    return false;
                if (home.MovingCrate != null)
                    return true;
            }
            else if (note.Value != 0)
                return false;
            home.Public = false;
            home.ChangeLocks(body);
            person.Memories.Remove(note);
            CityHomes.Recovered(body, person, note.Subject);
            return true;
        }

        // Do not dismiss a vendor with someone else's claim, pending goods,
        // or belongings we cannot account for. Return one whole listing per visit.
        internal static bool WindDown(ResidentMobile body, ResidentRecord person, SmallOldHouse home, PlayerVendor shop)
        {
            if (!AtShop(body, person, shop) || shop.GetType() != typeof(PlayerVendor) ||
                shop.Placeholder != null || shop.House != home || home.PlayerVendors.Count != 1 ||
                home.VendorInventories.Count != 0 || home.VendorRentalContracts.Count != 0 ||
                home.InternalizedVendors.Count != 0 || home.PlayerBarkeepers.Count != 0 ||
                home.GetItems().Count != 0 || home.Addons.Count != 0 || shop.BankAccount != 0 ||
                shop.HoldGold < 0 || !BaseHouse.NewVendorSystem || body.FindBankNoCreate() == null ||
                body.FindBankNoCreate().Owner != body || shop.Backpack == null || shop.Holding != null ||
                body.Holding != null || body.MovingStock != null || body.Prompt != null ||
                !home.GetMobiles().TrueForAll(m => m == body || m == shop))
                return false;

            foreach (Item item in shop.Backpack.Items)
            {
                WorkLot lot = person.Lots.Find(l => l.Serial == item.Serial);
                if (lot == null || !OnShelf(body, person, lot) || !shop.GetVendorItem(item).IsForSale ||
                    !item.Movable || !item.Visible || item.HeldBy != null || item.GetBounce() != null ||
                    item.InSecureTrade || item.Items.Count != 0 || !shop.CheckNonlocalLift(body, item))
                    return false;
            }
            // Dismiss normally drops movable apparel in a bag on the floor.
            // Bring it back by the same owner lift as remaining merchandise.
            Item next = shop.Backpack.Items.Count > 0 ? shop.Backpack.Items[0] : null;
            if (next == null)
                foreach (Item garment in shop.Items)
                    if (garment.Movable && garment != shop.Backpack && garment.Layer != Layer.Hair &&
                        garment.Layer != Layer.FacialHair)
                    {
                        next = garment;
                        break;
                    }
            if (next != null)
                return Take(body, next, shop);
            if (shop.HoldGold > 0)
                return Deposit(body, person, shop, shop.HoldGold);

            shop.Dismiss(body);
            if (!shop.Deleted || home.PlayerVendors.Count != 0)
                return false;
            home.Public = false;
            home.ChangeLocks(body);
            return true;
        }

        internal static PlayerVendor Seller(ResidentMobile body, SmallOldHouse home)
        {
            if (home == null || !home.Public || home.Owner != body || home.Deleted)
                return null;
            PlayerVendor owned = null;
            foreach (Mobile occupant in home.GetMobiles())
            {
                PlayerVendor vendor = occupant as PlayerVendor;
                if (vendor == null || vendor.Deleted || vendor.Owner != body || !vendor.IsOwner(body))
                    continue;
                CityPlayerVendor local = vendor as CityPlayerVendor;
                if (owned != null || (local == null ? vendor.House != home || !home.PlayerVendors.Contains(vendor) :
                    local.City == null || local.City != body.City || local.City.Deleted ||
                    local.City.Vendors == null || !local.City.Vendors.Contains(local)))
                    return null;
                owned = vendor;
            }
            return owned;
        }

        // The eastern tile leaves the doorway, rest spot and owner-only storage clear.
        // Open only after checking the exact title, security and paid permit in person.
        internal static PlayerVendor Open(ResidentMobile body, ResidentRecord person, Item paper)
        {
            SmallOldHouse home = BuilderWork.Home(body, person);
            if (World.Loading || World.Saving || !ActorRoutine.OwnsStep(body) ||
                !ResidentTravel.CanTravel(body, person) || ResidentTravel.Busy(body) ||
                !Vacant(home) || !Inside(body, home) || body.ShopSign != home.Sign || !HomeLife.OwnerStorage(body, person) ||
                home.GetItems().Count != 0 || home.Addons.Count != 0 || home.Access.Count != 0 || home.Friends.Count != 0 ||
                !home.GetMobiles().TrueForAll(m => m == body) || !HomeLife.Purchased(person, paper) ||
                paper.Parent != body.Backpack || !body.CanSee(paper) || !paper.IsAccessibleTo(body) ||
                Permit(body, home) != paper.GetType() || body.X != home.X + 1 || body.Y != home.Y + 1 ||
                !BaseHouse.NewVendorSystem)
                return null;
            if (paper is CityContractOfEmployment && (body.Region != home.Region || body.City == null ||
                body.City.Vendors == null || body.City.Citizens == null || !body.City.Citizens.Contains(body)))
                return null;
            bool vendor, contract;
            BaseHouse.IsThereVendor(body.Location, body.Map, out vendor, out contract);
            if (vendor || contract)
                return null;

            // An ordinary refusal keeps the original locks and paper. No other actor
            // can take a turn between these operations on the game thread.
            body.ShopSign = null;
            home.Public = true;
            body.Use(paper);
            PlayerVendor shop = Seller(body, home);
            if (shop == null && !paper.Deleted)
            {
                home.Public = false;
                return null;
            }
            if (shop == null || !paper.Deleted || shop.Location != body.Location ||
                !HomeLife.OwnerStorage(body, person))
            {
                ResidentRegistry.Quarantine("Unconfirmed cottage vendor. Check the last matched save.");
                return null;
            }
            home.RemoveKeys(body);
            home.RemoveLocks();
            return shop;
        }

        internal static string BuyPermit(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor seller)
        {
            SmallOldHouse home = BuilderWork.Home(body, person);
            if (!Vacant(home) || HomeLife.ProtectedPiece(body, person) == null ||
                HasPaper(body.Backpack) || HasPaper(body.FindBankNoCreate()) ||
                seller == null || site == null || site.Entity != seller || !TownTrade.AtCounter(body, person, site))
                return null;
            Type paper = Permit(body, home);
            GenericBuyInfo offer = paper == null ? null : TownTrade.Find(seller, paper);
            if (offer == null || offer.Amount < 1 || offer.Price <= 0 ||
                ResidentEconomy.HomeSavings(body, person) < offer.Price ||
                TownTrade.Balance(body) - offer.Price < TradeBook.Reserve(person))
                return null;
            if (ShopOrder.Funds(body, offer.Price) == null)
            {
                body.ShopVisit = new Quote { House = home, Paper = paper, Amount = offer.Price,
                    Until = DateTime.UtcNow.AddMinutes(5) };
                return "I'll need to take some gold out of the bank for that permit.";
            }
            Item bought = TownTrade.Buy(body, person, site, offer, 1, Deal.Purchase);
            if (bought == null)
                return null;
            body.ShopVisit = null;
            return "I bought a contract for my shop.";
        }
    }

    // The public route ends at the sign. Only this owner takes the last few
    // steps, derived from the current position so a restart needs no walk queue.
    internal static class HomeLife
    {
        private static SmallOldHouse AccessibleHome(ResidentMobile body, ResidentRecord person)
        {
            if (person.House == 0 || person.PaidDeed == 0 || body.Map == null || body.Map.MapIndex != person.MapIndex ||
                ResidentRegistry.ActiveProfile(body) != person)
                return null;
            SmallOldHouse home = BuilderWork.Home(body, person);
            if (home == null || !home.IsActive || !home.IsOwner(body) ||
                home.Doors.Count != 1 || !home.HasAccess(body) || home.IsBanned(body))
                return null;
            return home;
        }

        private static SmallOldHouse Dwelling(ResidentMobile body, ResidentRecord person)
        {
            SmallOldHouse home = AccessibleHome(body, person);
            if (home == null || !home.Public)
                return home;
            // A customer in the room may block a step. Never displace them.
            // Let an owner already indoors leave even if storage later changes.
            return home.IsInside(body) || ProtectedPiece(body, person) != null ? home : null;
        }

        private static SmallOldHouse PrivateHome(ResidentMobile body, ResidentRecord person)
        {
            SmallOldHouse home = AccessibleHome(body, person);
            return home == null || home.Public ? null : home;
        }

        // The town and its accounting district stay on the profile. Recheck
        // title and the public approach before using a cottage as a base.
        internal static Point3D Primary(ResidentMobile body, ResidentRecord person)
        {
            SmallOldHouse home = AccessibleHome(body, person);
            if (home != null)
            {
                Point3D front = BuilderWork.Front(home.Map, home.Location);
                if (RoadGraph.Standing(home.Map, front) && RoadGraph.CanVisit(body, home.Map, front))
                    return front;
            }
            return new Point3D(person.X, person.Y, person.Z);
        }

        // A failed local search can justify a trip for supplies, services or
        // company. Never move the worker or settle an order from a distance.
        internal static bool VisitTown(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            Point3D town = new Point3D(person.X, person.Y, person.Z);
            if (person.House == 0 || person.BuildAfterUtc > now.Ticks || body.OnBreak ||
                person.MapIndex != body.Map.MapIndex || body.InRange(town, DailyLife.WorkRadius))
                return false;
            Point3D home = Primary(body, person);
            return home != town && body.InRange(home, 72) && ResidentTravel.WalkHomeRoad(body, town, 2);
        }

        internal static bool ReturnTonight(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            return person.House != 0 && person.BuildAfterUtc <= now.Ticks &&
                (person.Intent == ResidentTravel.CottageRoad ||
                body.InRange(new Point3D(person.PlotX, person.PlotY, person.PlotZ), 96) ||
                body.InRange(new Point3D(person.X, person.Y, person.Z), 72)) &&
                Dwelling(body, person) != null;
        }

        internal static bool ResumeRoad(ResidentMobile body, ResidentRecord person, DateTime now, DailyLife.Shift shift)
        {
            Point3D town = new Point3D(person.X, person.Y, person.Z);
            if (body.Map.MapIndex != person.MapIndex || (person.PaidDeed == 0 && BuilderWork.Contract(body) == null))
                return false;
            bool homeward = person.Intent == ResidentTravel.CottageRoad;
            bool townward = person.Intent == ResidentTravel.TownRoad;
            if (!homeward && !townward && !body.InRange(new Point3D(person.PlotX, person.PlotY, person.PlotZ), 12))
                return false;
            if (person.House == 0)
            {
                // A paid deed alone does not change the worker's home.
                if (body.InRange(town, DailyLife.WorkRadius) ||
                    WorkRoute.Next(body, person, shift, 0) == WorkRoute.Need.Build)
                    return false;
            }
            else
            {
                Point3D home = Primary(body, person);
                if (home != town)
                {
                    if (homeward && person.BuildAfterUtc <= now.Ticks && !body.InRange(home, 2))
                        return ResidentTravel.WalkHomeRoad(body, home, 0);
                }
                if (body.InRange(town, 2) || (home != town && !townward))
                    return false;
            }
            if (ResidentTravel.WalkHomeRoad(body, town, 2))
                return true;
            person.BuildAfterUtc = now.AddMinutes(3).Ticks;
            return false;
        }

        internal static bool Passage(ResidentMobile body, ResidentRecord person)
        {
            if (person.House == 0 || body.Map.MapIndex != person.MapIndex ||
                Math.Abs(body.Z - person.PlotZ) > 16)
                return false;
            int dx = body.X - person.PlotX, dy = body.Y - person.PlotY;
            if (dx < -2 || dx > 2 || dy < -2 || dy > 6)
                return false;
            SmallOldHouse home = Dwelling(body, person);
            if (home == null)
                return false;
            if (home.IsInside(body) || body.Region == home.Region)
                return true;
            int period;
            return ((dy == 6 || dy == 5) && dx >= 0) &&
                person.BuildAfterUtc <= DateTime.UtcNow.Ticks && DailyLife.Current(person, out period) == DailyLife.Shift.Night;
        }

        internal static bool WalkToCounter(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            SmallOldHouse home = PrivateHome(body, person);
            return home != null && body.ShopSign == home.Sign && body.X == home.X && body.Y == home.Y + 1 &&
                ActorRoutine.OwnsStep(body) && ResidentTravel.CanTravel(body, person) && !ResidentTravel.Busy(body) &&
                OwnerStorage(body, person) && Step(body, home, (BaseHouseDoor)home.Doors[0], 1, 1, now);
        }

        private static bool Step(ResidentMobile body, SmallOldHouse home, BaseHouseDoor door, int x, int y, DateTime now)
        {
            Direction heading = body.GetDirectionTo(home.X + x, home.Y + y);
            int z;
            if (!body.CheckMovement(heading, out z) || Math.Abs(z - home.Z) > 12)
                return false;
            Point3D point = new Point3D(home.X + x, home.Y + y, z);
            Map map = home.Map;
            BaseHouse other = BaseHouse.FindHouseAt(point, map, 16);
            if ((other != null && other != home) || !RoadGraph.CanVisit(body, map, point) ||
                (!RoadGraph.PublicFloor(map, point) && Region.Find(point, map) != home.Region) ||
                RoadGraph.Occupied(map, point, body) || StandingSpots.Reserved(map, point, body, now))
                return false;
            foreach (Item item in map.GetSector(point).Items)
                if (item != home && item != door && !item.Deleted && item.X == point.X && item.Y == point.Y &&
                    Math.Abs(item.Z - z) < 16 && RoadGraph.Trigger(item))
                    return false;
            body.Direction = heading;
            return body.Move(heading) && body.Map == map && body.Location == point;
        }

        private static bool Use(ResidentMobile body, BaseHouseDoor door, bool open)
        {
            if (door.Open == open)
                return true;
            if (!body.InRange(door, 2) || !body.CanSee(door) || !door.IsAccessibleTo(body) || !door.CheckAccess(body))
                return false;
            body.Use(door);
            return door.Open == open;
        }

        internal static bool Advance(ResidentMobile body, ResidentRecord person, DateTime now, bool night)
        {
            SmallOldHouse home = Dwelling(body, person);
            if (home == null || !ResidentTravel.CanTravel(body, person) || ResidentTravel.Busy(body))
                return false;
            BaseHouseDoor door = home.Doors[0] as BaseHouseDoor;
            if (door == null || door.Deleted || door.FindHouse() != home)
                return false;

            int dx = body.X - home.X, dy = body.Y - home.Y;
            bool inward = night && person.BuildAfterUtc <= now.Ticks;
            person.ResumeUtc = now.AddSeconds(1).Ticks;
            person.Intent = inward ? "Going indoors" : "Leaving home";

            // Close only from a clear landing. Native closing and access checks
            // still apply when another person is using the doorway.
            if (dx == 0 && door.Open && ((inward && dy == 2) || (!inward && dy == 4)))
            {
                if (Use(body, door, false))
                    return true;
            }
            if (inward && dx == 0 && dy == 1 && home.IsInside(body))
            {
                if (PutAway(body, person, home))
                {
                    person.Intent = "Putting things away";
                    return true;
                }
                if (Supper(body, person, now))
                {
                    person.Intent = "Eating at home";
                    return true;
                }
                person.Intent = "Resting at home";
                DailyLife.Wait(person, now, 90);
                DailyLife.FinishOuting(body, person, "home-rest");
                return true;
            }
            bool moved;
            if (inward && dy == 6)
                moved = Step(body, home, door, dx, dy - 1, now);
            else if (dx != 0)
                moved = Step(body, home, door, dx - Math.Sign(dx), dy, now);
            else
            {
                int next = dy + (inward ? Math.Sign(1 - dy) : 1);
                if (next == 3 && !door.Open)
                    moved = Use(body, door, true);
                else
                    moved = Step(body, home, door, 0, next, now);
            }
            if (!moved)
            {
                // No forced opening, displacement or relocation. Back out if the
                // interior is blocked, and let the ordinary routine resume outside.
                if (inward)
                    person.BuildAfterUtc = now.AddMinutes(3).Ticks;
                person.Intent = "Waiting by the door";
                person.ResumeUtc = now.AddSeconds(4).Ticks;
            }
            return moved;
        }

        // Buy a personal piece through an ordinary shop. The worker's tools,
        // weapons, issued clothing and sale parcels remain available for work.
        internal static Type Piece(ResidentRecord person)
        {
            switch (person.Job)
            {
                case "Miner": return FieldWork.Logger(person) ? typeof(Hatchet) : typeof(Pickaxe);
                case "Merchant": return typeof(Sextant);
                case "Socialite": return typeof(Tambourine);
                case "Mage": return typeof(ScribesPen);
                case "Adventurer": return typeof(Dagger);
                case "Crafter":
                    switch (person.Trade)
                    {
                        case "Tailoring": return typeof(SewingKit);
                        case "Carpentry": return typeof(Saw);
                        case "Tinkering": return typeof(TinkersTools);
                        case "Blacksmith": return typeof(SmithHammer);
                        case "Bowcraft": return typeof(FletcherTools);
                    }
                    break;
            }
            return null;
        }

        // The guild and ordinary NPC counters sell TinkersTools. Keep the
        // older TinkerTools display valid under its own item and receipt.
        internal static GenericBuyInfo FurnishingLine(ResidentRecord person, BaseVendor shop)
        {
            Type type = Piece(person);
            GenericBuyInfo line = TownTrade.Find(shop, type);
            return line == null && type == typeof(TinkersTools) ? TownTrade.Find(shop, typeof(TinkerTools)) : line;
        }

        private static bool MatchesPiece(ResidentRecord person, Item item)
        {
            Type type = Piece(person);
            return item.GetType() == type || (type == typeof(TinkersTools) && item.GetType() == typeof(TinkerTools));
        }

        internal static bool Furnishing(ResidentMobile body, ResidentRecord person)
        {
            if (person.House == 0 || person.BuildAfterUtc > DateTime.UtcNow.Ticks ||
                person.Lots.Count >= WorkLots.Limit || person.Lots.Exists(l => l.Source == "Home") ||
                Piece(person) == null || body.Backpack.GetAmount(typeof(Gold)) <= 0)
                return false;
            SmallOldHouse home = PrivateHome(body, person);
            return home != null && home.LockDowns.Count == 0;
        }

        internal static string Shop(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            if (!Furnishing(body, person))
                return null;
            GenericBuyInfo line = FurnishingLine(person, shop);
            if (line == null)
                return null;
            Item piece = TownTrade.Buy(body, person, site, line, 1, Deal.Purchase, true);
            if (piece == null)
            {
                person.BuildAfterUtc = DateTime.UtcNow.AddMinutes(3).Ticks;
                return null;
            }
            return "I bought something to keep in my cottage.";
        }

        // A secured piece keeps the same paid lot. Custody and permission to
        // open the house are separate checks. A change of access never proves a sale.
        internal static Item StoredPiece(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (lot.Source != "Home" || person.House == 0 || lot.Cost <= 0 || lot.Units != 1)
                return null;
            SmallOldHouse home = BuilderWork.Home(body, person);
            Item piece = World.FindItem(lot.Serial);
            WoodenBox box = piece == null ? null : piece.Parent as WoodenBox;
            if (home == null || piece == null || piece.Deleted || !MatchesPiece(person, piece) ||
                piece.GetType().FullName != lot.Type || piece.Amount != 1 || piece.Items.Count != 0 ||
                piece.HeldBy != null || piece.GetBounce() != null || piece.InSecureTrade ||
                box == null || box.GetType() != typeof(WoodenBox) || box.Deleted || box.Parent != null ||
                box.Map != home.Map || !home.IsInside(box) || !home.IsSecure(box) ||
                !box.IsSecure || box.Movable || box.HeldBy != null || !box.Items.Contains(piece))
                return null;
            return piece;
        }

        // A shopper can remember the owner's security setting. Physical
        // access requires returning to the house, even for the owner.
        internal static Item ProtectedPiece(ResidentMobile body, ResidentRecord person)
        {
            return SecuredFurnishing(body, person, AccessibleHome(body, person));
        }

        // A retired owner has no active itinerary. A confirmed estate review
        // can still verify title and custody without opening or using the box.
        internal static Item ClosedShopFurnishing(ResidentMobile body, ResidentRecord person)
        {
            SmallOldHouse home = BuilderWork.Home(body, person);
            if (home == null || home.Public || !home.IsActive || home.MovingCrate != null ||
                HomeShop.ReturnDue(person) != null || !home.HasSecureAccess(body, SecureLevel.Owner))
                return null;
            Item piece = SecuredFurnishing(body, person, home);
            WoodenBox box = piece == null ? null : piece.Parent as WoodenBox;
            if (box == null || box.BlessedFor != null || !OrdinaryItem(person, box))
                return null;

            OwnerBoxRecord proof = person.OwnerBox;
            if (proof == null)
                return PaidFor(person, box) ? piece : null;
            return proof.Version == 1 && proof.Owner == body.Serial && proof.House == home.Serial &&
                proof.Box == box.Serial && proof.Furnishing == piece.Serial ? piece : null;
        }

        private static Item SecuredFurnishing(ResidentMobile body, ResidentRecord person, SmallOldHouse home)
        {
            if (home == null || body.Account != null || body.AccessLevel != AccessLevel.Player ||
                !BuilderWork.Title(body, person) || home.CoOwners.Count != 0 ||
                home.Secures.Count != 1 || home.LockDowns.Count != 0 ||
                (home.MovingCrate != null && (HomeShop.ReturnDue(person) == null ||
                HomeShop.ReturnDue(person).Value != home.MovingCrate.Serial)) || home.RelocatedEntities.Count != 0 ||
                (!home.Public && home.GetItems().Count != 0))
                return null;
            SecureInfo info = home.Secures[0] as SecureInfo;
            if (info == null || info.Level != SecureLevel.Owner || info.Item == null ||
                info.Item.Items.Count != 1 ||
                info.Item.X != home.X - 1 || info.Item.Y != home.Y + 1)
                return null;
            WorkLot furnishing = person.Lots.Find(l => l.Source == "Home");
            Item item = furnishing == null ? null : StoredPiece(body, person, furnishing);
            return item != null && item.Parent == info.Item &&
                !item.IsSecure && !item.IsLockedDown && item.Spawner == null && item.BlessedFor == null &&
                !item.Nontransferable && home.CheckSecureAccess(body, info.Item) == SecureAccessResult.Accessible ? item : null;
        }

        internal static bool OwnerStorage(ResidentMobile body, ResidentRecord person)
        {
            Item item = ProtectedPiece(body, person);
            return item != null && item.IsAccessibleTo(body) && ((WoodenBox)item.Parent).IsAccessibleTo(body);
        }

        internal static bool Purchased(ResidentRecord person, Item item)
        {
            return item != null && item.Movable && OrdinaryItem(person, item) && PaidFor(person, item);
        }

        private static bool OrdinaryItem(ResidentRecord person, Item item)
        {
            return !item.Deleted && item.Amount == 1 && !item.Nontransferable &&
                item.IsStandardLoot() && item.GetBounce() == null && item.HeldBy == null && !item.InSecureTrade &&
                item.Spawner == null && !IssuedPiece.Recorded(person, item);
        }

        private static bool PaidFor(ResidentRecord person, Item item)
        {
            return person.Transactions.Exists(r => r.Item == item.Serial && r.Kind == "Purchase" &&
                    r.Quantity == 1 && r.State == "Settled" && r.Gold > 0);
        }

        // The furnishing stays locked down while the box is installed. If
        // storage fails, keep the cottage private and restore the original piece.
        internal static bool StoreForShop(ResidentMobile body, ResidentRecord person, WoodenBox box)
        {
            SmallOldHouse home = PrivateHome(body, person);
            if (home == null || !ActorRoutine.OwnsStep(body) || !ResidentTravel.CanTravel(body, person) ||
                ResidentTravel.Busy(body) || body.Account != null || body.AccessLevel != AccessLevel.Player ||
                World.Saving || World.Loading || !BuilderWork.Title(body, person) ||
                !home.IsInside(body) || BaseHouse.FindHouseAt(body) != home ||
                home.Secures.Count != 0 || home.LockDowns.Count != 1 || home.CoOwners.Count != 0 ||
                home.MovingCrate != null || home.RelocatedEntities.Count != 0 || home.GetItems().Count != 0 ||
                person.OwnerBox != null || !Purchased(person, box) || box.GetType() != typeof(WoodenBox) ||
                box.Parent != body.Backpack ||
                box.Items.Count != 0 || !box.CheckLift(body) || !box.VerifyMove(body))
                return false;
            WorkLot lot = person.Lots.Find(l => l.Source == "Home");
            Item piece = lot == null ? null : Display(body, person, lot);
            if (piece == null || !body.InRange(piece, 1) || !body.CanSee(piece) || !body.InLOS(piece) ||
                !piece.IsAccessibleTo(body) || RoadGraph.Occupied(home.Map, piece.Location, body))
                return false;
            Point3D spot = piece.Location;
            if (!box.DropToWorld(body, spot))
                return false;
            if (box.Map == home.Map && box.X == spot.X && box.Y == spot.Y && home.IsInside(box) &&
                body.CanSee(box) && body.InLOS(box))
                home.AddSecure(body, box);
            if (home.IsSecure(box) && box.IsAccessibleTo(body))
            {
                home.Release(body, piece);
                if (piece.Movable && piece.CheckLift(body) && piece.VerifyMove(body) &&
                    !home.IsLockedDown(piece) && box.TryDropItem(body, piece, false) && piece.Parent == box)
                {
                    if (!OwnerStorage(body, person))
                        return false;
                    person.OwnerBox = new OwnerBoxRecord { Version = 1, Owner = body.Serial,
                        House = home.Serial, Box = box.Serial, Furnishing = piece.Serial };
                    return true;
                }
                if (!piece.Deleted && piece.Parent == null && piece.Location == spot && !home.IsLockedDown(piece))
                    home.LockDown(body, piece);
            }
            if (home.IsSecure(box) && box.Items.Count == 0)
                home.ReleaseSecure(body, box);
            if (!box.Deleted && box.Movable && box.Parent == null && box.Map == body.Map && body.InRange(box, 2))
                body.Backpack.TryDropItem(body, box, false);
            return false;
        }

        internal static Item Display(ResidentMobile body, ResidentRecord person, WorkLot lot)
        {
            if (person.House == 0 || lot.Source != "Home" || lot.Cost <= 0 || lot.Units != 1)
                return null;
            SmallOldHouse home = BuilderWork.Home(body, person);
            Item item = World.FindItem(lot.Serial);
            if (home == null || item == null || item.Deleted || !MatchesPiece(person, item) ||
                item.GetType().FullName != lot.Type || item.Parent != null || item.Map != home.Map ||
                item.X != home.X - 1 || item.Y != home.Y + 1 || !home.IsInside(item) ||
                !home.IsLockedDown(item) || !item.IsLockedDown || item.Movable || item.IsSecure ||
                item.Spawner != null || item.Amount != 1 || item.Items.Count != 0 ||
                item.GetBounce() != null || item.HeldBy != null || item.InSecureTrade ||
                item.BlessedFor != null || item.Nontransferable)
                return null;
            return item;
        }

        private static bool PutAway(ResidentMobile body, ResidentRecord person, SmallOldHouse home)
        {
            WorkLot lot = person.Lots.Find(l => l.Source == "Home");
            if (lot == null || !WorkLots.Held(body, lot) || home.LockDowns.Count != 0)
                return false;
            Item item = World.FindItem(lot.Serial);
            Point3D spot = new Point3D(home.X - 1, home.Y + 1, body.Z);
            if (!MatchesPiece(person, item) || !item.Movable || !item.VerifyMove(body) ||
                item.GetBounce() != null || !item.CheckLift(body) || item.Amount != 1 || !item.IsStandardLoot() ||
                !body.InLOS(spot) || !home.IsInside(spot, 16) || RoadGraph.Occupied(home.Map, spot, body))
                return false;
            if (!item.DropToWorld(body, spot))
                return false;
            if (item.Map == home.Map && item.Location == spot && home.LockDown(body, item) &&
                Display(body, person, lot) == item)
                return true;
            if (home.IsLockedDown(item))
                home.Release(body, item);
            if (!item.Deleted && item.Movable && item.Parent == null && item.Map == home.Map && body.InRange(item, 2))
                body.Backpack.DropItem(item);
            return false;
        }

        internal static bool PackSupper(ResidentMobile body, ResidentRecord person, Food food, int price)
        {
            if (body.Hunger < 5 || food.Poison != null || food.Parent != body.Backpack ||
                person.Lots.Count >= WorkLots.Limit || person.Lots.Exists(l => l.Source == "Supper") ||
                !ReturnTonight(body, person, DateTime.UtcNow))
                return false;
            WorkLots.Record(body, person, food, "Supper", price);
            return true;
        }

        internal static bool Supper(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (person.House == 0 || !ResidentEconomy.Terms.Enabled || body.Hunger >= 20)
                return false;
            Food food = WorkLots.First(body, person, "Supper", typeof(Food)) as Food;
            if (food == null || food.Poison != null || !food.Movable || food.GetBounce() != null ||
                !food.Eat(body))
                return false;
            WorkLots.Reconcile(body, person);
            SmallOldHouse home = Dwelling(body, person);
            if (home != null && home.IsInside(body))
                Neighborhood.Outcome(person, new Waypoint(SiteUse.Plot, body.Map, body.Location, 0, 0, false),
                    now, "I brought supper home and ate it in my cottage.");
            return true;
        }
    }
}
