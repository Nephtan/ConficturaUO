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
            return offer != null && from != null && from.AccessLevel == AccessLevel.Player &&
                ResidentRegistry.IsHumanOnline(from) && !from.Deleted && from.Alive &&
                !from.Blessed && !from.Criminal && !from.Hidden && !from.Frozen && !from.Paralyzed &&
                !from.Warmode && !from.HasTrade && from.Spell == null && from.Target == null &&
                from.Holding == null && from.Combatant == null && from.Aggressed.Count == 0 &&
                from.Aggressors.Count == 0 && !TurnBasedCombatBridge.IsParticipant(from) &&
                !XmlPoints.AreInAnyGame(from) && Together(from, offer.Body) &&
                offer.Current(DateTime.UtcNow) && offer.CustomerAllowed(from);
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
        }
    }
}
