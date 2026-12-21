// An ordinary player can respond immediately. Only the final confirmation may settle.
using System;
using System.Collections.Generic;
using Server.ContextMenus;
using Server.Engines.XmlSpawner2;
using Server.Gumps;
using Server.Items;
using Server.Network;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed partial class ResidentMobile
    {
        public override void GetContextMenuEntries(Mobile from, List<ContextMenuEntry> list)
        {
            base.GetContextMenuEntries(from, list);
            ResidentEconomy.ShowStreetTrade(from, this, list);
        }
    }

    internal static partial class ResidentEconomy
    {
        private sealed class Reply
        {
            private readonly Mobile Viewer;
            private readonly NetState Connection;
            private readonly Point3D Position;
            private readonly StreetOffer Offer;
            private readonly string Name;
            private Item Parcel;
            private bool Closed;

            internal Reply(Mobile viewer, StreetOffer offer)
            {
                Viewer = viewer;
                Connection = viewer.NetState;
                Position = viewer.Location;
                Offer = offer;
                Name = offer.Body.Name;
                Parcel = offer.Parcel;
            }

            private bool Current()
            {
                return !Closed && Connection != null && Viewer.NetState == Connection && Connection.Mobile == Viewer &&
                    Position == Viewer.Location && Name == Offer.Body.Name && Visitor(Viewer, Offer);
            }

            private void End(string reason)
            {
                if (Closed)
                    return;
                Closed = true;
                if (Viewer.NetState == Connection && Connection.Mobile == Viewer)
                    Viewer.SendMessage(reason);
            }

            internal void Begin()
            {
                if (!Current())
                {
                    End("That offer is no longer available here.");
                    return;
                }
                if (!Offer.Buying)
                    Review(Parcel);
                else
                {
                    Viewer.SendMessage("Choose a single stack of {0} plain bandages in your backpack.", Offer.Units);
                    Viewer.Target = new Choose(this);
                }
            }

            private sealed class Choose : Target
            {
                private readonly Reply Request;
                internal Choose(Reply request) : base(2, false, TargetFlags.None)
                {
                    Request = request;
                }

                protected override void OnTarget(Mobile from, object targeted)
                {
                    if (from == Request.Viewer)
                        Request.Review(targeted as Bandage);
                }
            }

            private bool Eligible(Item parcel)
            {
                if (parcel is Bow)
                    return !Offer.Buying && parcel == Offer.Parcel && BandageDelivery.Plain(Offer.Body, parcel);
                Mobile seller = Offer.Buying ? Viewer : Offer.Body;
                return TextileWork.Plain(seller, parcel, typeof(Bandage)) && parcel.ItemID == 0xE21 &&
                    parcel.Amount == Offer.Units && !SkillHandlers.StolenItem.IsStolen(parcel) &&
                    (Offer.Buying || parcel == Offer.Parcel);
            }

            private void Review(Item selected)
            {
                if (!Current() || !Eligible(selected))
                {
                    End(Offer.Parcel is Bow ? "The bow is no longer available." :
                        "I need the exact stack of plain bandages. Nothing changed hands.");
                    return;
                }
                Parcel = selected;
                Viewer.CloseGump(typeof(Confirm));
                Viewer.SendGump(new Confirm(this));
            }

            private sealed class Confirm : Gump
            {
                private Reply Request;
                internal Confirm(Reply request) : base(54, 62)
                {
                    Request = request;
                    StreetOffer offer = request.Offer;
                    int seconds = (int)Math.Max(0, Math.Floor((offer.Opened.AddMinutes(5) - DateTime.UtcNow).TotalSeconds));
                    string verb = offer.Buying ? "Sell to " : "Buy from ";
                    AddPage(0);
                    AddBackground(0, 0, 418, 246, 5054);
                    AddLabel(20, 15, 1152, verb + request.Name);
                    Bow bow = request.Parcel as Bow;
                    AddLabel(20, 45, 1152, bow == null ? offer.Units + " plain bandages, unused" :
                        "One regular bow, full condition, uses arrows");
                    AddLabel(20, 69, 1152, (bow == null ? "Stack " : "Bow ") + request.Parcel.Serial.ToString());
                    AddLabel(20, 93, 1152, (offer.Buying ? "Receive " : "Pay ") + offer.Price + " backpack gold in total.");
                    AddLabel(20, 117, 1152, "Direct trade. No additional fee.");
                    AddLabel(20, 141, 1152, "Up to " + seconds + " seconds left when opened.");
                    AddLabel(20, 165, 1152, "Stay here. Another customer may trade first.");
                    AddButton(20, 201, 4005, 4007, 1, GumpButtonType.Reply, 0);
                    AddLabel(60, 201, 1152, offer.Buying ? "Sell" : "Buy");
                    AddButton(210, 201, 4017, 4019, 0, GumpButtonType.Reply, 0);
                    AddLabel(250, 201, 1152, "Decline");
                }

                public override void OnResponse(NetState sender, RelayInfo info)
                {
                    Reply reply = Request;
                    Request = null;
                    if (reply == null || sender != reply.Connection || sender.Mobile != reply.Viewer)
                        return;
                    if (info == null || info.ButtonID != 1)
                        reply.End("You keep your belongings.");
                    else
                        reply.Accept();
                }
            }

            private void Accept()
            {
                if (!Current() || !Eligible(Parcel))
                {
                    End("The offer or goods changed. Nothing changed hands.");
                    return;
                }
                bool selling = Offer.Buying;
                bool done = PayParcel(selling ? Offer : null, selling ? null : Offer,
                    selling ? Offer.Body : Viewer, selling ? Viewer : Offer.Body,
                    Parcel, Offer.Units, Offer.Price, DateTime.UtcNow);
                if (done)
                {
                    End((selling ? "Sold " : "Bought ") + (Parcel is Bow ? "a bow" : Offer.Units + " bandages") +
                        " for " + Offer.Price + " gold.");
                    MarketEvent(Offer.Body, selling ? "human-sold" : "human-bought", Offer);
                }
                else
                    End("We couldn't complete the trade. Check funds and pack space. Nothing changed hands.");
            }
        }

        private static bool Visitor(Mobile from, StreetOffer offer)
        {
            return offer != null && AtMarket(from, offer.Body) && offer.Current(DateTime.UtcNow) && offer.CustomerAllowed(from);
        }

        private static bool AtMarket(Mobile from, ResidentMobile body)
        {
            return from != null && from.AccessLevel == AccessLevel.Player &&
                ResidentRegistry.IsHumanOnline(from) && !from.Deleted && from.Alive &&
                !from.Blessed && !from.Criminal && !from.Hidden && !from.Frozen && !from.Paralyzed &&
                !from.Warmode && !from.HasTrade && from.Spell == null && from.Target == null &&
                from.Holding == null && from.Combatant == null && from.Aggressed.Count == 0 &&
                from.Aggressors.Count == 0 && !TurnBasedCombatBridge.IsParticipant(from) &&
                !XmlPoints.AreInAnyGame(from) && Together(from, body);
        }

        // A maximum is a signal to make one piece. It is never a deposit or a private sale.
        private static readonly Dictionary<ResidentMobile, BowEnquiry> Requests =
            new Dictionary<ResidentMobile, BowEnquiry>();

        private sealed class BowEnquiry : ContextMenuEntry
        {
            internal readonly Mobile Buyer;
            internal readonly StreetOffer Visit;
            internal readonly int Estimate, Retail;
            private readonly NetState Connection;
            private readonly Point3D Position;
            private readonly DateTime LastStep;

            internal BowEnquiry(Mobile buyer, StreetOffer visit, int estimate, int retail) : base(6103, 2)
            {
                Buyer = buyer;
                Visit = visit;
                Estimate = estimate;
                Retail = retail;
                Connection = buyer.NetState;
                Position = buyer.Location;
                LastStep = buyer.LastMoveTime;
            }

            internal bool Valid(DateTime now)
            {
                return Connection != null && Buyer.NetState == Connection && Connection.Mobile == Buyer &&
                    Buyer.Location == Position && Buyer.LastMoveTime == LastStep && !Visit.Body.OnBreak &&
                    Visit.Present(now) && AtMarket(Buyer, Visit.Body) && Visit.CustomerAllowed(Buyer) &&
                    !Offers.ContainsKey(Visit.Body) && Buyer.Backpack != null &&
                    Buyer.Backpack.GetAmount(typeof(Gold)) >= Visit.Price && Retail == MerchantWork.Ask(typeof(Bow)) &&
                    CraftWork.BowEstimate(Visit.Body, Visit.Person, Retail) == Estimate;
            }

            public override void OnClick()
            {
                if (Valid(DateTime.UtcNow) && DailyLife.CanHearBow(Visit.Body))
                {
                    Buyer.CloseGump(typeof(RequestBow));
                    Buyer.SendGump(new RequestBow(this));
                }
                else
                    Buyer.SendMessage("I can't take a bow request here any longer.");
            }
        }

        private sealed class RequestBow : Gump
        {
            private readonly BowEnquiry Enquiry;

            internal RequestBow(BowEnquiry enquiry) : base(55, 55)
            {
                Enquiry = enquiry;
                AddPage(0);
                AddBackground(0, 0, 432, 275, 5054);
                AddLabel(20, 14, 1152, "Ask " + enquiry.Visit.Body.Name + " to make one plain bow");
                AddLabel(20, 43, 1152, "Full condition. Uses arrows. No extra fee.");
                AddLabel(20, 69, 1152, "Estimate is " + enquiry.Estimate + " gold. No deposit.");
                AddLabel(20, 98, 1152, "Your maximum in gold");
                AddBackground(209, 95, 98, 29, 9350);
                AddTextEntry(214, 98, 84, 23, 0, 0, enquiry.Estimate.ToString(), 5);
                AddLabel(20, 132, 1152, "Stay here. Work can start after one minute.");
                AddLabel(20, 157, 1152, "The request expires in five minutes. Crafting can fail.");
                AddLabel(20, 182, 1152, "Anyone may buy it. Confirm the final price with Buy.");
                AddButton(20, 224, 4005, 4007, 1, GumpButtonType.Reply, 0);
                AddLabel(60, 224, 1152, "Request");
                AddButton(220, 224, 4017, 4019, 0, GumpButtonType.Reply, 0);
                AddLabel(260, 224, 1152, "Cancel");
            }

            public override void OnResponse(NetState sender, RelayInfo info)
            {
                Mobile from = sender.Mobile;
                if (from == null || from != Enquiry.Buyer || info.ButtonID != 1)
                    return;
                DateTime now = DateTime.UtcNow;
                StreetOffer visit = Enquiry.Visit;
                if (!Enquiry.Valid(now) || !DailyLife.CanHearBow(visit.Body) || Requested(visit.Body, from, now))
                {
                    from.SendMessage("That request is no longer available.");
                    return;
                }
                TextRelay input = info.GetTextEntry(0);
                int limit;
                if (input == null || !Int32.TryParse(input.Text, out limit) || limit < Enquiry.Estimate ||
                    limit > 60000 || from.Backpack.GetAmount(typeof(Gold)) < limit)
                {
                    from.SendMessage("Offer at least the estimate and no more than the gold in your pack.");
                    return;
                }
                StreetOffer start = new StreetOffer(visit.Body, visit.Person, visit.Stop, null, 1, limit, Enquiry.Retail, now);
                BowEnquiry order = new BowEnquiry(from, start, Enquiry.Estimate, Enquiry.Retail);
                Requests.Add(visit.Body, order);
                from.SendMessage("Request heard. Stay here while I consider it. You have paid nothing.");
            }
        }

        private static bool Requested(ResidentMobile worker, Mobile buyer, DateTime now)
        {
            BowEnquiry old;
            if (Requests.TryGetValue(worker, out old))
            {
                if (old.Valid(now))
                    return true;
                Requests.Remove(worker);
            }
            foreach (BowEnquiry other in Requests.Values)
                if (other.Buyer == buyer && other.Valid(now))
                    return true;
            return false;
        }

        internal static bool ConsiderBow(ResidentMobile body, ResidentRecord person, DateTime now, ref bool heard)
        {
            BowEnquiry order;
            if (!Requests.TryGetValue(body, out order))
                return false;
            heard = true;
            if (!Ready(body, person) || !order.Valid(now))
            {
                Requests.Remove(body);
                return false;
            }
            if (!order.Visit.Mature(now))
            {
                DailyLife.Wait(person, now, 5);
                return true;
            }

            Requests.Remove(body);
            CraftWork.Start(body, person, Waypoint.For(order.Visit.Stop), true);
            if (!CraftWork.Busy(body))
            {
                order.Buyer.SendMessage("I couldn't start the bow. You have paid nothing.");
                return false;
            }
            order.Buyer.SendMessage("I've started the bow. Check Buy when it's ready.");
            DailyLife.Wait(person, now, 5);
            return true;
        }

        private sealed class StreetEntry : ContextMenuEntry
        {
            private readonly Reply Request;
            internal StreetEntry(Mobile from, StreetOffer offer) : base(offer.Buying ? 6104 : 6103, 2)
            {
                Request = new Reply(from, offer);
            }

            public override void OnClick()
            {
                Request.Begin();
            }
        }

        internal static void ShowStreetTrade(Mobile from, ResidentMobile worker, List<ContextMenuEntry> entries)
        {
            StreetOffer offer = OpenOffer(worker, DateTime.UtcNow);
            if (Visitor(from, offer))
                entries.Add(new StreetEntry(from, offer));
            if (offer != null || worker.OnBreak)
                return;
            ResidentRecord person = ResidentRegistry.ActiveProfile(worker);
            DateTime now = DateTime.UtcNow;
            if (person == null || person.Trade != "Bowcraft" || !DailyLife.CanHearBow(worker) ||
                !Available(worker, person, now) || !AtMarket(from, worker) || Requested(worker, from, now))
                return;
            Server.Mobiles.BaseVendor shop = StopHere(worker);
            if (shop == null || !worker.InRange(shop, 2) || Math.Abs(shop.Z - worker.Z) > 16)
                return;
            int retail = MerchantWork.Ask(typeof(Bow));
            int price = CraftWork.BowEstimate(worker, person, retail);
            if (price <= 0)
                return;
            StreetOffer visit = new StreetOffer(worker, person, shop, null, 1, price, retail, now);
            if (from.Backpack != null && from.Backpack.GetAmount(typeof(Gold)) >= price && visit.CustomerAllowed(from))
                entries.Add(new BowEnquiry(from, visit, price, retail));
        }
    }
}
