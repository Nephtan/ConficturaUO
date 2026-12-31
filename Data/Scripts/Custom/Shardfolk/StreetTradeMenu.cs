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
        private static string ToolLabel(Item item)
        {
            string label = System.Text.RegularExpressions.Regex.Replace(item.GetType().Name, "([a-z])([A-Z])", "$1 $2");
            IUsesRemaining tool = item as IUsesRemaining;
            BaseWeapon weapon = item as BaseWeapon;
            if (tool == null && weapon == null)
                return label;

            // Timber axes wear through durability. A pickaxe also has mining charges.
            // The same description is compared again before accepting the purchase.
            string condition = "";
            if (tool != null)
                condition = tool.UsesRemaining + (tool.UsesRemaining == 1 ? " use left" : " uses left");
            if (weapon != null)
                condition += (tool == null ? "" : ", ") + weapon.HitPoints + "/" + weapon.MaxHitPoints + " durability";
            return label + " (" + condition + ")";
        }

        private static string StackLabel(StreetOffer offer)
        {
            string name = offer.Parcel == null ? null : SupplyName(offer.Parcel.GetType());
            return offer.Units + " " + (name ?? "plain bandage") + (offer.Units == 1 ? "" : "s");
        }

        private sealed class Reply
        {
            private readonly Mobile Viewer;
            private readonly NetState Connection;
            private readonly Point3D Position;
            private readonly StreetOffer Offer;
            private readonly string Name;
            private Item Parcel;
            private readonly string Tool;
            private bool Closed;

            internal Reply(Mobile viewer, StreetOffer offer)
            {
                Viewer = viewer;
                Connection = viewer.NetState;
                Position = viewer.Location;
                Offer = offer;
                Name = offer.Body.Name;
                Parcel = offer.Parcel;
                if (Parcel != null && WorkshopOrders.WorkTool(Parcel.GetType()))
                    Tool = ToolLabel(Parcel);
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
                if (Tool != null)
                    return !Offer.Buying && parcel == Offer.Parcel && BandageDelivery.Plain(Offer.Body, parcel) &&
                        Tool == ToolLabel(parcel);
                if (parcel != null && SupplyName(parcel.GetType()) != null)
                    return !Offer.Buying && parcel == Offer.Parcel && parcel.Amount == Offer.Units &&
                        BandageDelivery.Plain(Offer.Body, parcel);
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
                    End(Tool != null ? "That tool is no longer available." : Offer.Parcel is Bow ? "The bow is no longer available." :
                        !Offer.Buying ? "That stack is no longer available." :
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
                    AddLabel(20, 45, 1152, request.Tool != null ? request.Tool : bow == null ? StackLabel(offer) :
                        "One regular bow, full condition, uses arrows");
                    AddLabel(20, 69, 1152, (request.Tool != null ? "Tool " : bow == null ? "Stack " : "Bow ") + request.Parcel.Serial.ToString());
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
                    End((selling ? "Sold " : "Bought ") + (Tool != null ? Tool : Parcel is Bow ? "a bow" : StackLabel(Offer)) +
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
            if (offer == null)
            {
                BowEnquiry enquiry = BowVisit(from, worker);
                if (enquiry != null)
                    entries.Add(enquiry);
            }
        }

        // An answer describes the same public visit as the context menu.
        // A request or sale still requires a separate, confirmed response.
        internal static string TradeReply(Mobile from, ResidentMobile worker, out bool personal)
        {
            personal = false;
            StreetOffer offer = OpenOffer(worker, DateTime.UtcNow);
            if (offer != null)
            {
                if (!Visitor(from, offer))
                {
                    personal = true;
                    return "I can't trade with you here just now.";
                }
                if (offer.Parcel != null && WorkshopOrders.WorkTool(offer.Parcel.GetType()))
                    return "I have a " + ToolLabel(offer.Parcel) + " for " + offer.Price + " gold. Choose Buy to inspect it.";
                if (offer.Parcel is Bow)
                    return "I've a plain bow in full condition for " + offer.Price + " gold. Choose Buy to inspect it.";
                string goods = StackLabel(offer);
                if (offer.Buying)
                    return "I'll pay " + offer.Price + " gold for " + goods + ". Choose Sell and show me that exact stack.";
                return "I have " + goods + " for " + offer.Price + " gold in all. Choose Buy to see the offer.";
            }
            BowEnquiry pending;
            if (Requests.TryGetValue(worker, out pending) && pending.Buyer == from && pending.Valid(DateTime.UtcNow))
            {
                personal = true;
                return "I'm considering your bow request. Stay nearby. You haven't paid anything yet.";
            }
            int retail;
            StreetOffer estimate = BowTerms(worker, DateTime.UtcNow, out retail);
            if (estimate != null)
                return "A plain bow would be about " + estimate.Price + " gold. Check Buy at my counter for requests. No deposit.";
            return "I'm not selling anything just now.";
        }

        // An audible estimate cannot depend on a particular customer's funds or permissions.
        private static StreetOffer BowTerms(ResidentMobile worker, DateTime now, out int retail)
        {
            retail = 0;
            if (worker.OnBreak)
                return null;
            ResidentRecord person = ResidentRegistry.ActiveProfile(worker);
            if (person == null || person.Trade != "Bowcraft" || !DailyLife.CanHearBow(worker) ||
                !Available(worker, person, now))
                return null;
            Server.Mobiles.BaseVendor shop = StopHere(worker);
            if (shop == null || !worker.InRange(shop, 2) || Math.Abs(shop.Z - worker.Z) > 16)
                return null;
            retail = MerchantWork.Ask(typeof(Bow));
            int price = CraftWork.BowEstimate(worker, person, retail);
            return price > 0 ? new StreetOffer(worker, person, shop, null, 1, price, retail, now) : null;
        }

        private static BowEnquiry BowVisit(Mobile from, ResidentMobile worker)
        {
            DateTime now = DateTime.UtcNow;
            if (!AtMarket(from, worker))
                return null;
            int retail;
            StreetOffer visit = BowTerms(worker, now, out retail);
            if (visit != null && !Requested(worker, from, now) && from.Backpack != null &&
                from.Backpack.GetAmount(typeof(Gold)) >= visit.Price && visit.CustomerAllowed(from))
                return new BowEnquiry(from, visit, visit.Price, retail);
            return null;
        }
    }
}
