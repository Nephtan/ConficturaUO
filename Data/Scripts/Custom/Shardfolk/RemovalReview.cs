using System;
using System.Collections;
using System.Collections.Generic;
using Server.Commands;
using Server.Gumps;
using Server.Items;
using Server.Mobiles;
using Server.Multis;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed class RemovalReview : Gump
    {
        private enum Step { Choose, Inventory, Custody, Erase }
        private const int Keep = 1, All = 2, View = 3, Back = 4, Confirm = 5, Cancel = 6;
        private const int Previous = 7, Next = 8, Earlier = 9, Later = 10;
        private const int Gold = 0x35, Paper = 0x480, Amber = 0x36;
        private readonly Mobile Owner;
        private readonly NetState Session;
        private readonly ResidentRegistry.Removal Plan;
        private readonly Step Drawn;
        private readonly int Person, Page;
        private readonly List<int> Offered = new List<int>();
        private bool Closed;

        private static bool Allowed(Mobile staff)
        {
            return ResidentDesk.Allowed(staff) && staff.AccessLevel >= AccessLevel.Administrator;
        }

        internal static void Retire(Mobile staff, ResidentRegistry.FacetChange change)
        {
            if (change != null && change.CanRetire(staff))
                Start(staff, null, change.Land, true, change.OldPoints + change.OldMarks == 0 ? null : change);
            else if (Allowed(staff))
                staff.SendMessage("Busy or expired. Review the facet again.");
        }

        private static void Start(Mobile staff, List<ResidentMobile> list, Map map, bool homes,
            ResidentRegistry.FacetChange change = null)
        {
            if (!Allowed(staff))
                return;
            staff.CloseGump(typeof(RemovalReview));
            ResidentRegistry.Removal plan = new ResidentRegistry.Removal(list, map, homes, change);
            string problem = plan.Survey();
            if (problem != null)
            {
                staff.SendMessage(problem);
                return;
            }
            staff.CloseGump(typeof(ResidentDesk));
            staff.SendGump(new RemovalReview(staff, plan, Step.Choose, 0, 0));
        }

        internal static void One(Mobile staff, ResidentMobile body)
        {
            Start(staff, new List<ResidentMobile> { body }, null, false);
        }

        internal static void Here(Mobile staff, bool homes)
        {
            if (Allowed(staff) && WorldActors.Playable(staff.Map))
                Start(staff, null, staff.Map, homes);
        }

        // Check custody before a single target or an entire selection reaches native deletion.
        private static bool ProtectedAsset(Mobile staff, object obj)
        {
            Item item = obj as Item;
            object root = item == null ? obj : item.RootParent ?? item;
            PlayerVendor vendor = root as PlayerVendor;
            if (vendor != null && vendor.Owner is ResidentMobile)
            {
                staff.SendMessage("Settle the resident's shop and recover its stock before removal. Nothing deleted.");
                return true;
            }
            if (item == null)
                return false;

            // A secured box or a packed shop can hold goods that belong to an
            // outstanding receipt. Check the outer container even for a single item.
            Item storage = root as Item;
            if (storage != null && (storage is MovingCrate || storage.IsSecure || storage.IsLockedDown))
            {
                MovingCrate crate = storage as MovingCrate;
                BaseHouse property = crate == null ? BaseHouse.FindHouseAt(storage) : crate.House;
                if (property != null && property.Owner is ResidentMobile &&
                    (property.MovingCrate == storage || property.IsSecure(storage) || property.IsLockedDown(storage)))
                {
                    staff.SendMessage("Review the resident's house and belongings first. Nothing deleted.");
                    return true;
                }
            }

            ResidentMobile body = item.Parent as ResidentMobile;
            BankBox bank = item as BankBox;
            if ((bank != null && bank.Owner is ResidentMobile) ||
                (body != null && (item == body.Backpack || item == body.FindBankNoCreate())))
            {
                staff.SendMessage("Resident storage must stay with its owner. Nothing deleted.");
                return true;
            }

            HouseSign sign = item as HouseSign;
            BaseHouseDoor door = item as BaseHouseDoor;
            BaseHouse house = sign != null ? sign.Owner : door != null ? door.FindHouse() : item as BaseHouse;
            if (house == null || !(house.Owner is ResidentMobile))
                return false;
            staff.SendMessage("Review the resident before removing this home. Nothing deleted.");
            return true;
        }

        internal static bool Native(Mobile staff, object obj)
        {
            ResidentMobile body = obj as ResidentMobile;
            if (body == null)
                return ProtectedAsset(staff, obj);
            if (Allowed(staff))
                One(staff, body);
            else
                staff.SendMessage("Only an administrator can remove a Shardfolk resident.");
            return true;
        }

        // Inspect the entire selection before native deletion can change even one unrelated object.
        internal static bool NativeSelection(Mobile staff, IList list)
        {
            List<ResidentMobile> targets = null;
            foreach (object obj in list)
            {
                ResidentMobile body = obj as ResidentMobile;
                if (body != null)
                {
                    if (targets == null)
                        targets = new List<ResidentMobile>();
                    targets.Add(body);
                }
                else if (ProtectedAsset(staff, obj))
                    return true;
            }
            if (targets == null)
                return false;
            if (!Allowed(staff))
                staff.SendMessage("Only an administrator can remove a Shardfolk resident.");
            else if (targets.Count != list.Count)
                staff.SendMessage("Select residents separately from other objects. Nothing deleted.");
            else
                Start(staff, targets, null, false);
            return true;
        }

        [Usage("BotDelete <full name>")]
        [Description("Review removal of one verified active resident by exact name.")]
        internal static void Named(CommandEventArgs e)
        {
            if (e == null || !Allowed(e.Mobile))
                return;
            string name = e.Length == 1 ? e.GetString(0) : e.ArgString.Trim();
            List<ResidentMobile> matches = ResidentRegistry.DirectoryBodies();
            matches.RemoveAll(m => !String.Equals(m.Name, name, StringComparison.OrdinalIgnoreCase));
            if (name.Length == 0 || matches.Count != 1)
                e.Mobile.SendMessage("Use one exact active name or choose the resident in [BotList.");
            else
                One(e.Mobile, matches[0]);
        }

        [Usage("BotDeleteFacet [confirm]")]
        [Description("Review residents standing on this facet. A separate confirmation is always required.")]
        internal static void Standing(CommandEventArgs e)
        {
            if (e == null || !Allowed(e.Mobile))
                return;
            if (e.Length == 0 || (e.Length == 1 && String.Equals(e.GetString(0), "confirm", StringComparison.OrdinalIgnoreCase)))
                Here(e.Mobile, false);
            else
                e.Mobile.SendMessage("Use [BotDeleteFacet on a playable facet.");
        }

        [Usage("BotRetireFacet <facet>")]
        [Description("Review active residents living or standing on the named facet.")]
        internal static void Living(CommandEventArgs e)
        {
            if (e == null || !Allowed(e.Mobile))
                return;
            for (int i = 0; i < 7; ++i)
            {
                Map facet = Map.Maps[i];
                if (e.Length == 1 && WorldActors.Playable(facet) &&
                    String.Equals(e.GetString(0), facet.Name, StringComparison.OrdinalIgnoreCase))
                {
                    if (!ResidentRegistry.SurveyAllowed(e.Mobile))
                        e.Mobile.SendMessage("Check profile status, location and save activity.");
                    else
                    {
                        ResidentRegistry.FacetChange plan = new ResidentRegistry.FacetChange(e.Mobile, facet);
                        if (plan.Population == 0 && plan.OldPoints + plan.OldMarks > 0)
                            ResidentDesk.FacetResult(e.Mobile, plan);
                        else
                            Retire(e.Mobile, plan);
                    }
                    return;
                }
            }
            e.Mobile.SendMessage("Use [BotRetireFacet with the exact name of a playable facet.");
        }

        private void Link(int x, int y, int id, string text)
        {
            Offered.Add(id);
            AddButton(x, y + 3, 4005, 4007, id, GumpButtonType.Reply, 0);
            AddLabel(x + 36, y, Paper, text);
        }

        private void Line(int y, int color, string text)
        {
            AddLabelCropped(32, y, 510, 23, color, text);
        }

        private RemovalReview(Mobile owner, ResidentRegistry.Removal plan, Step step, int person, int page) : base(14, 39)
        {
            Plan = plan;
            Owner = owner;
            Session = owner.NetState;
            Drawn = step;
            Person = person;
            Page = page;
            ResidentRegistry.Estate entry = plan.Entries[person];
            bool single = plan.Entries.Count == 1;
            AddPage(0);
            AddBackground(0, 0, 568, 398, 9270);
            AddImageTiled(17, 17, 534, 364, 2624);
            AddAlphaRegion(17, 17, 534, 364);
            Line(23, Gold, "SHARDFOLK     " + (step == Step.Inventory ? "Property review" :
                step == Step.Choose ? (single ? "Remove resident" : "Remove residents") : step == Step.Custody ? "Confirm retirement" : "Confirm permanent removal"));
            string scope = plan.Facet == null ? (single ? "Selected resident" : "Selected residents") :
                (plan.IncludeHomes ? "Living or standing on " : "Standing on ") + plan.Facet.Name;
            Line(52, Paper, String.Format("{0}    {1} active    {2} held", scope, plan.Active, plan.Entries.Count - plan.Active));
            AddImageTiled(30, 79, 508, 2, 10001);

            if (step == Step.Inventory)
            {
                Line(88, Gold, String.Format("{0}/{1}   {2}   {3}   {4}", person + 1, plan.Entries.Count,
                    entry.Name, entry.Body.Serial, entry.Request));
                Line(112, Paper, String.Format("Carried {0:N0} gp    Bank {1:N0} gp    Items {2}    Homes {3}",
                    entry.Carried, entry.Bank, entry.Items, entry.House == null ? 0 : 1));
                for (int i = 0; i < 5 && page * 5 + i < entry.Lines.Count; ++i)
                    Line(141 + 23 * i, Paper, entry.Lines[page * 5 + i]);
                if (page > 0)
                    Link(32, 264, Previous, "Previous items");
                if ((page + 1) * 5 < entry.Lines.Count)
                    Link(281, 264, Next, "More items");
                if (person > 0)
                    Link(32, 297, Earlier, "Previous resident");
                if (person + 1 < plan.Entries.Count)
                    Link(281, 297, Later, "Next resident");
            }
            else
            {
                Line(91, Gold, single ? String.Format("{0}    {1}    {2}", entry.Name, entry.Body.Serial, entry.Request) :
                    String.Format("Applies to ALL {0} listed residents together.", plan.Entries.Count));
                Line(118, Paper, String.Format("{0:N0} items including containers     {1} {2}",
                    plan.Items, plan.Houses, plan.Houses == 1 ? "home" : "homes"));
                Line(144, Paper, String.Format("Carried {0:N0} gp     Bank {1:N0} gp     Includes checks", plan.Carried, plan.Bank));
                if (step == Step.Choose)
                {
                    if (plan.Active != 0)
                        Link(32, 182, Keep, "Resident only");
                    else
                        Line(182, Gold, "Already in custody.");
                    Line(208, Paper, "Keep the profile, home, purchases and bank in custody.");
                    if (plan.Block == null)
                        Link(32, 242, All, "Resident and all assets");
                    Line(269, Amber, plan.Block ?? "Erase the profile, home, carried items and bank permanently.");
                    Link(32, 298, View, "Review residents and property");
                }
                else
                {
                    Line(185, Amber, step == Step.Custody ? "Withdraw from play and retain all property?" :
                        single ? "Permanently erase this resident and their property?" :
                        "Permanently erase these residents and their property?");
                    Line(215, Paper, step == Step.Custody ? "The held profile keeps legal ownership." :
                        "Recovery requires an earlier world and profile pair.");
                    Line(242, Paper, "Completed trades and spending limits remain in effect.");
                    if (plan.Change != null)
                        Line(268, Amber, String.Format("Also retire {0} spawns and {1} waypoints including {2} plots.",
                            plan.Change.OldPoints, plan.Change.OldMarks, plan.Change.OldPlots));
                    else
                        Line(268, Paper, "Town routes and spawn settings stay unchanged.");
                    Link(32, 298, Confirm, step == Step.Custody ? "Confirm retirement" :
                        single ? "Erase resident and assets" : "Erase residents and assets");
                }
            }
            AddImageTiled(30, 332, 508, 2, 10001);
            if (step != Step.Choose)
                Link(32, 344, Back, "Back to choices");
            else
                Line(344, Paper, plan.Change == null ? "Review expires in two minutes." :
                    String.Format("Also retire {0} spawns, {1} waypoints.", plan.Change.OldPoints, plan.Change.OldMarks));
            Link(420, 344, Cancel, "Cancel");
        }

        public override void OnServerClose(NetState sender)
        {
            Closed = true;
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            if (Closed)
                return;
            Closed = true;
            if (sender != Session || sender == null || sender.Mobile != Owner || Owner.NetState != sender ||
                !Allowed(Owner) || info == null || !Offered.Contains(info.ButtonID) ||
                (info.Switches != null && info.Switches.Length != 0) || (info.TextEntries != null && info.TextEntries.Length != 0))
                return;
            if (info.ButtonID == Cancel)
            {
                Owner.SendMessage("Cancelled. No residents or assets removed.");
                return;
            }
            if (DateTime.UtcNow >= Plan.Expires || Plan.Version != ResidentRegistry.Revision ||
                (Plan.Facet != null && !Plan.IncludeHomes && Owner.Map != Plan.Facet))
            {
                Owner.SendMessage("Population or location changed, or review expired. No changes.");
                return;
            }
            int person = Person, page = Page;
            Step next = Drawn;
            switch (info.ButtonID)
            {
                case Keep: next = Step.Custody; break;
                case All: next = Step.Erase; break;
                case View: next = Step.Inventory; break;
                case Back: next = Step.Choose; person = page = 0; break;
                case Previous: --page; break;
                case Next: ++page; break;
                case Earlier: --person; page = 0; break;
                case Later: ++person; page = 0; break;
                case Confirm:
                    if (Drawn != Step.Custody && Drawn != Step.Erase)
                        return;
                    string result = Plan.Apply(Drawn == Step.Erase, Owner);
                    Owner.SendMessage(result);
                    CommandLogging.WriteLine(Owner, "Shardfolk {0}. Selected {1}. {2}", Drawn, Plan.Entries.Count, result);
                    return;
                default: return;
            }
            Owner.SendGump(new RemovalReview(Owner, Plan, next, person, page));
        }
    }
}
