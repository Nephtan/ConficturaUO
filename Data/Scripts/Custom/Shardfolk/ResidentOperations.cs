using System;
using System.Collections.Generic;
using Server.Gumps;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class ResidentDesk
    {
        private const int PausePopulation = 71, ResumePopulation = 72, DrainPopulation = 73;
        private const int ExportCounts = 74, ConfirmControl = 75, CancelControl = 76, RemoveHere = 77, RemoveHomes = 78;
        private readonly long ControlVersion;
        private readonly string Proposal;

        private static bool Administrative(Section page)
        {
            return page == Section.Facets || page == Section.Admin || page == Section.Operations || page == Section.Custody || page == Section.Admission;
        }

        private void PopulationPage()
        {
            if (Owner.AccessLevel < AccessLevel.Administrator)
                return;
            if (!ResidentRegistry.Healthy)
            {
                AddLabel(32, 95, Amber, "Read-only. Profile ownership could not be verified.");
                Detail(125, "Restore the world and profiles from one complete pair.");
                Detail(150, "Use [Shardfolk status for the full reason.");
                Detail(180, ResidentRegistry.Reason ?? "Registry unavailable.");
                return;
            }

            int active = ResidentRegistry.ActiveCount;
            bool paused = ResidentRegistry.Paused;
            AddLabel(32, 95, paused ? Amber : Green, String.Format("Population {0}     Active {1} / {2}     Held {3}",
                paused ? "paused" : "running", active, ResidentRegistry.Capacity, ResidentRegistry.Count - active));

            if (Proposal != null)
            {
                AddLabel(32, 125, Gold, "Review the " + Proposal + " action");
                if (Proposal == "export")
                {
                    Detail(151, "Replaces Export/Shardfolk.tsv on this shard.");
                    Detail(177, "Only active and held counts and pause state are written.");
                }
                else if (Proposal == "resume")
                {
                    Detail(151, "Residents can return to their routines.");
                    Detail(177, "Companions must rejoin parties. Players must opt in again.");
                    Detail(203, "A cancelled population batch remains cancelled.");
                }
                else
                {
                    Detail(151, "Pausing ends companion participation and cancels travel.");
                    Detail(177, "It clears dialogue opt-ins and cancels the settlement batch.");
                    Detail(203, "Ordinary players remain connected.");
                    if (Proposal == "drain")
                        Detail(229, "Drain waits for the profile writer. Save the world separately.");
                }
                Link(32, 278, ConfirmControl, "Confirm " + Proposal);
                Link(291, 278, CancelControl, "Cancel");
                return;
            }

            Detail(126, ResidentRegistry.SettlementStatus);
            Detail(151, ResidentStore.Writing ? "Writing the world and profile pair." :
                "Profile writer idle. Drain waits for any pending write.");
            Detail(176, ResidentStore.Published == null ? "No world and profile pair published yet." :
                "Last pair   " + ResidentStore.Published);
            Link(32, 207, paused ? ResumePopulation : PausePopulation, paused ? "Resume" : "Pause");
            Link(185, 207, DrainPopulation, "Pause and drain");
            Link(368, 207, ExportCounts, "Export counts");
            Link(32, 241, RemoveHere, "Standing here");
            Link(260, 241, RemoveHomes, "Living or standing here");
            Detail(266, "Review removal on this facet. Living here includes those away.");
            if (!paused)
                Link(311, 295, (int)Section.Admission, "Add residents");
            if (ResidentRegistry.Count > active)
                Link(32, 295, (int)Section.Custody, "Review held residents");
        }

        private void CustodyPage()
        {
            List<ResidentMobile> held = ResidentRegistry.HeldBodies();
            RowTotal = held.Count;
            int pages = Math.Max(1, (RowTotal + RowCount - 1) / RowCount);
            Filter.HeldPage = Math.Max(0, Math.Min(Filter.HeldPage, pages - 1));
            AddLabel(32, 95, Gold, String.Format("Held residents     {0}     {1}/{2}", RowTotal, Filter.HeldPage + 1, pages));
            Link(333, 94, (int)Section.Operations, "Population controls");
            if (!ResidentRegistry.Healthy || RowTotal != ResidentRegistry.Count - ResidentRegistry.ActiveCount)
            {
                Detail(133, "Check profile ownership on Overview before continuing.");
                return;
            }
            if (RowTotal == 0)
            {
                Detail(133, "No residents in custody.");
                return;
            }

            Detail(121, "Open one record to review the property still in custody.");
            for (int i = 0; i < RowCount && Filter.HeldPage * RowCount + i < RowTotal; ++i)
            {
                ResidentMobile body = held[Filter.HeldPage * RowCount + i];
                ResidentRecord r = ResidentRegistry.HeldProfile(body);
                Rows.Add(body);
                int y = 150 + 24 * i;
                Offered.Add(FirstRow + i);
                AddButton(32, y, 4011, 4013, FirstRow + i, GumpButtonType.Reply, 0);
                AddLabelCropped(72, y, 128, 22, Paper, body.Name ?? "(unnamed)");
                AddLabel(206, y, Gold, body.Serial.ToString());
                AddLabelCropped(309, y, 224, 22, Paper, r.Request);
            }
            if (Filter.HeldPage > 0)
                Link(32, 297, Prev, "Previous");
            if (Filter.HeldPage + 1 < pages)
                Link(206, 297, Next, "Next");
        }

        private void AnswerCustody(int id)
        {
            if (ControlVersion != ResidentRegistry.Revision || !ResidentRegistry.Healthy)
            {
                Show(Owner, Section.Operations, false, "Population changed. Review current settings.", Filter);
                return;
            }
            if (id == Prev || id == Next)
            {
                Filter.HeldPage += id == Prev ? -1 : 1;
                Show(Owner, Section.Custody, false, null, Filter);
                return;
            }
            int row = id - FirstRow;
            if (row < 0 || row >= Rows.Count)
                return;
            List<ResidentMobile> held = ResidentRegistry.HeldBodies();
            int index = Filter.HeldPage * RowCount + row;
            if (held.Count != RowTotal || index >= held.Count || held[index] != Rows[row] ||
                ResidentRegistry.HeldProfile(Rows[row]) == null)
                Show(Owner, Section.Custody, false, "List changed. Select again.", Filter);
            else
                RemovalReview.One(Owner, Rows[row]);
        }

        private void AnswerPopulation(int id)
        {
            if (Owner.AccessLevel < AccessLevel.Administrator)
                return;
            string action = null;
            string result = null;
            if (id == CancelControl)
                result = "Cancelled. No change made.";
            else if (ControlVersion != ResidentRegistry.Revision || !ResidentRegistry.Healthy)
                result = "Population changed. Review current settings.";
            else if (Proposal == null)
            {
                if (id == RemoveHere || id == RemoveHomes)
                {
                    RemovalReview.Here(Owner, id == RemoveHomes);
                    return;
                }
                if (id == PausePopulation && !ResidentRegistry.Paused)
                    action = "pause";
                else if (id == ResumePopulation && ResidentRegistry.Paused)
                    action = "resume";
                else if (id == DrainPopulation)
                    action = "drain";
                else if (id == ExportCounts)
                    action = "export";
                else
                    return;
            }
            else if (id == ConfirmControl)
            {
                result = ResidentCommands.Control(Owner, Proposal);
                Owner.SendMessage(result);
            }
            else
                return;

            Show(Owner, Section.Operations, false, result, Filter, action);
        }
    }
}
