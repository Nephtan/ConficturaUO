using System;
using Server.Gumps;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class ResidentDesk
    {
        private const int FirstJob = 200, FirstTrade = 210, AddOne = 220, AddTowns = 221, AddNearby = 222;
        private const int SubmitAdmission = 223, CancelAdmission = 224;
        private const int NewName = 12, NewCount = 13, NewRadius = 14;
        private static readonly string[] Trades = { "Roll", "Blacksmith", "Tailor", "Carpenter", "Tinker", "Bowyer" };
        private static readonly string[] Gathering = { "Local", "Miner", "Woodcutter" };

        private string AdmissionJob(int index)
        {
            string category = ResidentRegistry.JobOrder[index];
            return category == "Miner" ? "Gatherer" : category;
        }

        private string[] Specialties()
        {
            return AdmissionJob(Filter.NewJob) == "Gatherer" ? Gathering : Trades;
        }

        private readonly Map AdmissionFacet;
        private readonly Point3D AdmissionCenter;
        private readonly int AdmissionCount;

        private void AdmissionInput(int x, int y, int width, int id, string text, int limit)
        {
            AddBackground(x, y, width, 26, 0x2486);
            AddTextEntry(x + 5, y + 2, width - 10, 22, 0, id, text, limit);
        }

        private void Choice(int x, int y, int id, string label, bool chosen)
        {
            if (chosen)
                AddLabel(x + 36, y, Gold, label);
            else
                Link(x, y, id, label);
        }

        private void AdmissionPage()
        {
            if (Owner.AccessLevel < AccessLevel.Administrator)
                return;
            string job = AdmissionJob(Filter.NewJob);
            string[] options = Specialties();
            string trade = options[Filter.NewTrade];
            bool specialty = job == "Crafter" || job == "Gatherer";
            if (Proposal != null)
            {
                bool one = Proposal == "one";
                bool local = Proposal == "nearby";
                AddLabel(32, 95, Gold, one ? "Review resident" : "Review population increase");
                if (one)
                    Detail(129, Filter.Given + "     " + job + (specialty ? "     " + trade : ""));
                else
                    Detail(129, String.Format("Add up to {0}. Current population {1} / {2}.", AdmissionCount,
                        ResidentRegistry.ActiveCount, ResidentRegistry.Capacity));
                Detail(156, one || local ? String.Format("Near {0} {1}     Radius {2}", AdmissionFacet, AdmissionCenter,
                    one ? "3" : Filter.Radius) : "Across configured towns with verified openings.");
                Detail(184, one ? "A persistent identity, outfit and bank will be created." :
                    "Available jobs, local density and safe openings may limit the count.");
                Detail(212, one ? "Names are checked again on confirmation." :
                    "Check Population controls for progress. Pause cancels the batch.");
                Link(32, 270, SubmitAdmission, one ? "Create resident" : "Start population");
                Link(310, 270, CancelAdmission, "Cancel");
                return;
            }
            AddLabel(32, 96, Gold, "Name");
            AdmissionInput(91, 94, 171, NewName, Filter.Given, 16);
            Link(272, 95, AddOne, "Create one");
            Link(410, 95, (int)Section.Operations, "Controls");
            for (int i = 0; i < ResidentRegistry.JobOrder.Length; ++i)
                Choice(32 + 127 * (i % 4), 128 + 24 * (i / 4), FirstJob + i, AdmissionJob(i), Filter.NewJob == i);
            if (specialty)
            {
                for (int i = 0; i < options.Length; ++i)
                    Choice(32 + 165 * (i % 3), 178 + 23 * (i / 3), FirstTrade + i, options[i], Filter.NewTrade == i);
            }
            else
                Detail(187, "One name, 2 to 16 letters. Crafters and gatherers have specialties.");
            AddImageTiled(30, 227, Width - 60, 2, 10001);
            AddLabel(32, 240, Gold, "How many to add");
            AdmissionInput(187, 238, 68, NewCount, Filter.Quantity, 4);
            AddLabel(285, 240, Gold, "Radius here");
            AdmissionInput(396, 238, 65, NewRadius, Filter.Radius, 2);
            Link(32, 272, AddTowns, "Across towns");
            Link(284, 272, AddNearby, "Near me");
            Detail(302, "Groups choose local jobs and names. Nearby radius is 1 to 50.");
        }

        private bool ReadAdmission(RelayInfo info)
        {
            if (info.TextEntries == null || info.TextEntries.Length != 3)
                return false;
            for (int i = NewName; i <= NewRadius; ++i)
            {
                TextRelay field = info.GetTextEntry(i);
                if (field == null || field.Text == null || field.Text.Length > (i == NewName ? 16 : i == NewCount ? 4 : 2))
                    return false;
                foreach (char ch in field.Text)
                    if (Char.IsControl(ch))
                        return false;
            }
            Filter.Given = info.GetTextEntry(NewName).Text.Trim();
            Filter.Quantity = info.GetTextEntry(NewCount).Text.Trim();
            Filter.Radius = info.GetTextEntry(NewRadius).Text.Trim();
            return true;
        }

        private void AnswerAdmission(int id)
        {
            if (Owner.AccessLevel < AccessLevel.Administrator)
                return;
            string note = null;
            string confirm = null;
            if (id == CancelAdmission)
                note = "Cancelled. No residents added.";
            else if (ControlVersion != ResidentRegistry.Revision || !ResidentRegistry.Healthy || ResidentRegistry.Paused)
                note = "Population changed or paused. Check controls.";
            else if (id >= FirstJob && id < FirstJob + ResidentRegistry.JobOrder.Length)
            {
                Filter.NewJob = id - FirstJob;
                Filter.NewTrade = 0;
            }
            else if (id >= FirstTrade && id < FirstTrade + Specialties().Length &&
                (AdmissionJob(Filter.NewJob) == "Crafter" || AdmissionJob(Filter.NewJob) == "Gatherer"))
                Filter.NewTrade = id - FirstTrade;
            else if (id == AddOne)
            {
                if (ResidentRegistry.ActiveCount >= ResidentRegistry.Capacity)
                    note = "Population limit reached.";
                else if (!ResidentRegistry.CanName(Filter.Given))
                    note = "Enter an available single name of 2 to 16 characters.";
                else
                    confirm = "one";
            }
            else if (id == AddTowns || id == AddNearby)
            {
                int count, radius;
                if (!Int32.TryParse(Filter.Quantity, out count) || count < 1)
                    note = "Enter a positive number of residents to add.";
                else if (id == AddNearby && (!Int32.TryParse(Filter.Radius, out radius) || radius < 1 || radius > 50))
                    note = "Use a nearby radius from 1 to 50.";
                else if (ResidentRegistry.ActiveCount >= ResidentRegistry.Capacity)
                    note = "Population limit reached.";
                else
                    confirm = id == AddNearby ? "nearby" : "towns";
            }
            else if (id == SubmitAdmission && Proposal != null)
            {
                if (Proposal != "towns" && (Owner.Map != AdmissionFacet || Owner.Location != AdmissionCenter))
                    note = "Position changed. Review the location again.";
                else
                {
                    if (Proposal == "one")
                        note = ResidentRegistry.Named(Owner, Filter.Given, AdmissionJob(Filter.NewJob),
                            Filter.NewTrade == 0 ? null : Specialties()[Filter.NewTrade]);
                    else
                        note = ResidentRegistry.AddResidents(Owner, AdmissionCount, Proposal == "nearby" ? Int32.Parse(Filter.Radius) : 0);
                    Owner.SendMessage(note);
                    if (note.StartsWith("Created."))
                    {
                        note = "Created " + Filter.Given + ". Open Residents to inspect.";
                        Filter.Given = "";
                    }
                    else if (note.StartsWith("Adding up to "))
                    {
                        Show(Owner, Section.Operations, false, "Batch started. Refresh for progress.", Filter);
                        return;
                    }
                }
            }
            else
                return;
            Show(Owner, Section.Admission, false, note, Filter, confirm);
        }
    }
}
