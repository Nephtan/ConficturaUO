using System;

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
            return page == Section.Admin || page == Section.Operations;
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
            Link(32, 248, RemoveHere, "Remove those here");
            Link(260, 248, RemoveHomes, "Include homes on this facet");
            Detail(293, "Both review the current facet before any removal.");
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
