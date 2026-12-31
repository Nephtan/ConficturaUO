// Offers are temporary. Goods and settled payments belong to the normal save.
using System;
using System.Collections.Generic;
using Server.Engines.XmlSpawner2;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class ResidentEconomy
    {
        internal sealed class StreetOffer
        {
            internal readonly ResidentMobile Body;
            internal readonly ResidentRecord Person;
            internal readonly bool Buying;
            internal readonly Item Parcel;
            internal readonly int Units, Price;
            internal readonly string Ticket;
            internal readonly DateTime Opened;
            private readonly long Epoch;
            private readonly int Period;
            private readonly Point3D Origin;
            private readonly Map Facet;
            private readonly Region Area;
            internal readonly BaseVendor Stop;
            private readonly int Reference;
            internal PublicOffer Notice { get; private set; }
            internal DateTime Expires { get { return Opened.AddMinutes(5); } }

            internal void Publish(Type product)
            {
                Notice = new PublicOffer(Body.Serial, product, Buying, Units, Price, Facet, Origin, Opened, Expires);
                Offers.Add(Body, this);
            }

            internal StreetOffer(ResidentMobile body, ResidentRecord person, BaseVendor stop, Item item,
                int units, int price, int reference, DateTime now)
            {
                Body = body;
                Person = person;
                Buying = item == null;
                Parcel = item;
                Units = units;
                Price = price;
                Reference = reference;
                Ticket = Next(person);
                Stop = stop;
                Epoch = person.IntentEpoch;
                DailyLife.Current(person, out Period);
                Origin = body.Location;
                Area = body.Region;
                Facet = body.Map;
                Opened = now;
            }

            internal bool CustomerAllowed(Mobile visitor)
            {
                return Stop != null && !Stop.Deleted && Stop.AtCounter(visitor) && Stop.CheckVendorAccess(visitor) &&
                    visitor.CanSee(Stop) && visitor.InLOS(Stop);
            }

            internal bool Mature(DateTime now)
            {
                return now >= Opened.AddMinutes(1) && now < Expires;
            }

            internal bool Current(DateTime now)
            {
                StreetOffer registered;
                return Offers.TryGetValue(Body, out registered) && registered == this && Present(now) && TermsUnchanged();
            }

            internal bool Present(DateTime now)
            {
                int period;
                return now >= Opened && now < Expires && Body.Map == Facet && Body.Region == Area &&
                    Body.Location == Origin && Person.IntentEpoch == Epoch && Available(Body, Person, now) &&
                    Ticket == Next(Person) && DailyLife.Current(Person, out period) != DailyLife.Shift.Night &&
                    period == Period && PublicStop(Body, Stop);
            }

            private bool TermsUnchanged()
            {
                if (Parcel != null && SupplyName(Parcel.GetType()) != null)
                    return Units == Parcel.Amount && Reference == MerchantWork.Ask(Parcel.GetType()) &&
                        Price == SupplyPrice(Body, Person, Parcel, Reference);
                if (Parcel is Bow)
                    return Units == 1 && Reference == MerchantWork.Ask(typeof(Bow)) &&
                        Price == BowPrice(Body, Person, (Bow)Parcel, Reference);
                if (Parcel != null && WorkshopOrders.WorkTool(Parcel.GetType()))
                    return Units == 1 && Reference == WorkshopOrders.ToolReference(Parcel.GetType()) &&
                        Price == ToolPrice(Body, Person, Parcel, Reference);
                return Reference == UnitAsk(Body, Stop, Units) &&
                    (Buying ? Wants(Body, Person, Units, Price, Reference) :
                        Parcel != null && Parcel.Amount == Units && Price == Asking(Body, Person, Parcel as Bandage, Stop, Reference));
            }
        }

        private static readonly Dictionary<ResidentMobile, StreetOffer> Offers =
            new Dictionary<ResidentMobile, StreetOffer>();

        internal static void Leave(ResidentMobile body)
        {
            if (body != null)
            {
                Offers.Remove(body);
                Requests.Remove(body);
            }
        }

        internal static StreetOffer OpenOffer(ResidentMobile body, DateTime now)
        {
            StreetOffer offer;
            if (body == null || !Offers.TryGetValue(body, out offer))
                return null;
            if (offer.Current(now))
                return offer;
            Leave(body);
            return null;
        }

        private static bool Available(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            return !Core.Closing && !StallOrder.Busy && !BuilderWork.Busy && !ResidentRegistry.Paused &&
                Ready(body, person, true) && !body.Player && body.Account == null && body.NetState == null &&
                body.AccessLevel == AccessLevel.Player && person.Transactions.Count > 0 &&
                !person.Retired && !body.HasTrade && !body.Blessed && !body.Criminal && !body.TargetLocked &&
                body.Performance == null && ActorRoutine.OwnsRoutine(body) && !ResidentPortal.Waiting(body) &&
                !FieldWork.Busy(body) && !CraftWork.Busy(body) && !TextileWork.Busy(body) &&
                !BankVisit.Inside(body) && !HuntingTrip.Underway(person) && !CompanionParty.HasSeat(body) &&
                !XmlPoints.AreInAnyGame(body) && !body.Poisoned && !BleedAttack.IsBleeding(body) &&
                body.HitsMax - body.Hits < 8 && DailyLife.Started(person, now);
        }

        internal static bool PublicStop(ResidentMobile body, BaseVendor stop)
        {
            if (!TownTrade.Regular(stop) || !stop.AtCounter(body) || !stop.CheckVendorAccess(body) ||
                !stop.InRange(body, 5) || !ActorRoutine.Perceives(body, stop, 5) || !stop.InLOS(body) ||
                !stop.CanSee(body) || !RoadGraph.PublicFloor(stop.Map, stop.Location))
                return false;
            Waypoint site = Waypoint.For(stop);
            return site != null && (site.Purpose == SiteUse.Shop || site.Purpose == SiteUse.Hangout) &&
                DailyLife.Eligible(body, site);
        }

        // The running shard already observes standard catalogue prices. An observed reference
        // alone is never treated as a currently available purchase.
        internal static int UnitAsk(ResidentMobile body, BaseVendor stop, int units)
        {
            int reference = MerchantWork.Ask(typeof(Bandage));
            if (reference < 1 || units < 1 || units > TradeBook.DirectLimit)
                return 0;
            GenericBuyInfo shelf = TownTrade.Find(stop, typeof(Bandage));
            if (shelf != null && shelf.Amount >= units && shelf.Hue == 0)
                reference = Math.Min(reference, shelf.Price);
            return reference;
        }

        private static bool Wants(ResidentMobile body, ResidentRecord person, int units, int price, int reference)
        {
            return person.Job == "Adventurer" && Errands.Need(body, typeof(Bandage)) == units &&
                reference > 0 && units > 0 && units <= TradeBook.DirectLimit && price > 0 && price <= (long)units * reference &&
                body.Backpack.GetAmount(typeof(Gold)) >= price &&
                TownTrade.Balance(body) - price >= TradeBook.Reserve(person) && Terms.Acceptable(price, units, reference);
        }

        private static long ScissorsDue(ResidentMobile body, ResidentRecord person)
        {
            Item shears = WorkGear.Tool(body, typeof(Scissors));
            if (shears == null || shears.Parent != body.Backpack)
                return Int32.MaxValue;
            int basis = PersonalKit.Price(person, shears);
            // These shears precede every transaction, including folded sales.
            if (basis > 0)
                return m_Book == null ? Int32.MaxValue : m_Book.PersonalCostDue(person, basis);
            SettlementRecord purchase = WorkGear.Payment(person, shears);
            if (purchase == null)
                return Int32.MaxValue;

            long remaining = purchase.Gold;
            foreach (SettlementRecord row in person.Transactions)
                if ((row.Kind == "Sale" || row.Kind == "Recovery") && row.State == "Settled" && row.CreatedUtc > purchase.CreatedUtc)
                    remaining -= row.Gold;
            return Math.Max(0, remaining);
        }

        // Gathered cloth has no paid input cost. Charge only the unrecovered cash cost
        // of the actual cutting tool, and beat a reachable buyer by at least one gold.
        internal static int Asking(ResidentMobile body, ResidentRecord person, Bandage parcel, BaseVendor stop, int reference)
        {
            if (parcel == null || !WorkLots.SaleQuantity(parcel, parcel.Amount))
                return 0;
            if (person.Job == "Merchant")
            {
                if (parcel.Amount > TradeBook.DirectLimit || !BandageDelivery.Plain(body, parcel) ||
                    IssuedPiece.Recorded(person, parcel))
                    return 0;
                WorkLot lot = person.Lots.Find(l => l.Serial == parcel.Serial && l.Source == "Listing");
                if (lot == null || lot.Cost <= 0 || lot.Cost >= 60000 || lot.MadeUtc > DateTime.UtcNow.Ticks)
                    return 0;
                int alternative = Math.Max(lot.Cost, TownTrade.Estimate(stop, body, parcel));
                if (alternative >= 60000 || alternative >= (long)reference * parcel.Amount ||
                    !Terms.Acceptable(alternative + 1, parcel.Amount, reference) ||
                    !WorkLots.ForSale(body, person, parcel, parcel.Amount, alternative + 1))
                    return 0;
                return alternative + 1;
            }
            if (reference <= 0 || parcel == null || !TextileWork.Parcel(body, person, parcel, parcel.Amount))
                return 0;
            long remaining = ScissorsDue(body, person);
            int floor = 1 + TownTrade.Estimate(stop, body, parcel);
            long price = Math.Max(floor, remaining);
            if (price > (long)parcel.Amount * reference || price > 60000 ||
                !Terms.Acceptable((int)price, parcel.Amount, reference))
                return 0;
            return (int)price;
        }

        // Only the resident's scheduled action can open an offer. No reservation.
        internal static StreetOffer Post(ResidentMobile body, ResidentRecord person, BaseVendor stop, Bandage parcel)
        {
            DateTime now = DateTime.UtcNow;
            int period;
            if (!Ready(body, person) || !Available(body, person, now) || !PublicStop(body, stop) ||
                OpenOffer(body, now) != null || DailyLife.Current(person, out period) == DailyLife.Shift.Night)
                return null;

            int units = parcel == null ? Errands.Need(body, typeof(Bandage)) : parcel.Amount;
            int unit = UnitAsk(body, stop, units);
            if (unit <= 0 || (long)unit * units > 60000)
                return null;
            int price = parcel == null ? unit * units : Asking(body, person, parcel, stop, unit);
            if (price <= 0 || (parcel == null && !Wants(body, person, units, price, unit)))
                return null;
            StreetOffer offer = new StreetOffer(body, person, stop, parcel, units, price, unit, now);
            offer.Publish(typeof(Bandage));
            return offer;
        }

        private static bool Together(Mobile left, Mobile right)
        {
            return left != right && left.Region == right.Region && Math.Abs(left.Z - right.Z) <= 16 &&
                ActorRoutine.Perceives(left, right, 2) && ActorRoutine.Perceives(right, left, 2) &&
                RoadGraph.PublicFloor(left.Map, left.Location) && RoadGraph.PublicFloor(right.Map, right.Location);
        }

        internal static bool MatchOffers(ResidentMobile acting, StreetOffer bid, StreetOffer ask)
        {
            DateTime now = DateTime.UtcNow;
            if (bid == null || ask == null || !bid.Buying || ask.Buying || !bid.Current(now) || !ask.Current(now) ||
                !(ask.Parcel is Bandage) || bid.Units != ask.Units || ask.Price > bid.Price || !Together(bid.Body, ask.Body))
                return false;

            // Whoever responds must own this turn. The standing instruction on the other
            // side must have been posted on its owner's turn at least one minute ago.
            StreetOffer standing = acting == bid.Body ? ask : acting == ask.Body ? bid : null;
            if (standing == null || !ActorRoutine.OwnsStep(acting) || !standing.Mature(now))
                return false;

            return PayParcel(bid, ask, bid.Body, ask.Body, ask.Parcel, bid.Units, standing.Price, now);
        }

        private static bool PayParcel(StreetOffer bid, StreetOffer ask, Mobile buyer, Mobile seller,
            Item parcel, int units, int price, DateTime now)
        {
            if (bid == null && ask == null || !seller.CheckTrade(buyer, parcel, null, false, true, 0, 0))
                return false;
            ResidentRecord customer = bid == null ? null : bid.Person;
            WorkshopOrders.Order batch = null;
            if (parcel != null && (WorkshopOrders.WorkTool(parcel.GetType()) || SupplyName(parcel.GetType()) != null))
            {
                if (bid != null || ask == null || units != ask.Units || ask.Body != seller || ask.Parcel != parcel ||
                    ask.Price != price || !ask.Current(now) || !ask.CustomerAllowed(buyer) || !Together(buyer, seller))
                    return false;
                if (buyer is ResidentMobile)
                {
                    customer = ResidentRegistry.ActiveProfile((ResidentMobile)buyer);
                    ResidentMobile worker = (ResidentMobile)buyer;
                    if (customer == null)
                        return false;
                    if (SupplyName(parcel.GetType()) != null)
                    {
                        if (!ask.Mature(now) || !Ready(worker, customer) || !Available(worker, customer, now) ||
                            OpenOffer(worker, now) != null || !CanCarry(worker, parcel))
                            return false;
                        batch = SupplyOrder(worker, customer, ask.Notice, ask.Stop);
                        if (batch == null)
                            return false;
                    }
                    else if (!TakeTool(worker, customer, ask, now))
                        return false;
                }
            }
            if (parcel is Bow && buyer is ResidentMobile)
            {
                customer = ResidentRegistry.ActiveProfile((ResidentMobile)buyer);
                if (ask == null || ask.Body != seller || ask.Parcel != parcel || ask.Price != price ||
                    customer == null || !TakeBow((ResidentMobile)buyer, customer, ask, now))
                    return false;
            }
            if (bid == null && parcel is Bandage && buyer is ResidentMobile)
            {
                ResidentMobile carrier = (ResidentMobile)buyer;
                customer = ResidentRegistry.ActiveProfile(carrier);
                if (customer == null || customer.Job != "Merchant" || !Ready(carrier, customer) ||
                    !Available(carrier, customer, now) || ask == null || !ask.Current(now) || !ask.Mature(now) ||
                    ask.Person.Job != "Crafter" || ask.Body != seller || ask.Parcel != parcel || ask.Price != price ||
                    ask.Units != units || units < 1 || units > TradeBook.DirectLimit || !Together(carrier, ask.Body) || !ask.CustomerAllowed(carrier) ||
                    WorkRoute.SaleItem(carrier, customer) != null || price > MerchantWork.Limit(carrier, customer))
                    return false;
            }
            BandageDelivery goods = BandageDelivery.Plan(buyer, seller, parcel, units, price);
            if (goods == null)
                return false;
            try
            {
                if (!m_Book.Direct(customer, buyer.Serial, customer == null ? null : bid == null ? Next(customer) : bid.Ticket,
                    ask == null ? null : ask.Person, seller.Serial, ask == null ? null : ask.Ticket,
                    parcel.Serial, units, price, now.Ticks, goods.Move))
                    return false;
                if (customer != null)
                {
                    if (batch != null)
                        WorkshopOrders.Received((ResidentMobile)buyer, batch, parcel);
                    Leave((ResidentMobile)buyer);
                    ResidentStats.Add(ResidentEvent.DirectSpent, price);
                }
                if (ask != null)
                {
                    Leave(ask.Body);
                    ResidentStats.Add(ResidentEvent.DirectEarned, price);
                    SettlementRecord credit = ask.Person.Transactions[ask.Person.Transactions.Count - 1];
                    if (credit.Kind == "Recovery")
                        ResidentStats.Add(ResidentEvent.Recovery, price);
                    else
                    {
                        if (credit.Kind == "Sale" && credit.State == "Settled" && credit.Id == ask.Ticket &&
                            SupplyName(parcel.GetType()) != null)
                            DailyLife.SoldStock(ask.Body, ask.Notice);
                        if (credit.Kind == "Sale" && credit.State == "Settled" && credit.Id == ask.Ticket &&
                            credit.Item == parcel.Serial && credit.Quantity == 1 && WorkshopOrders.WorkTool(parcel.GetType()))
                            ToolStock.Sold(ask.Person, parcel);
                        HomeShop.Purchased(ask.Body, buyer, parcel, price);
                        if (ask.Person.Job == "Crafter")
                            ResidentStats.Craft(ask.Person, CraftEvent.Income, price);
                    }
                }
                return true;
            }
            catch (Exception)
            {
                ResidentRegistry.Quarantine("Interrupted parcel exchange. Check the last complete generation.");
                throw;
            }
        }
    }
}
