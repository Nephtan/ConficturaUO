"""Disposable per-slice measurements. No Timer.cs changes in the checkout or delivery build."""
from pathlib import Path
import re


def after(lab, file, anchor, extra):
    body = file.read_bytes()
    nl = b"\r\n" if b"\r\n" in body else b"\n"
    key = anchor.encode().replace(b"\n", nl)
    lab.require(body.count(key) == 1, "Timer site drift " + file.name)
    lab.atomic(file, body.replace(key, key + nl + extra.encode().replace(b"\n", nl)))


def core(lab, meta):
    file = lab.safe(lab.stage / "Data/System/Source/Timer.cs")
    proof = dict(original=lab.sha(file), driver=lab.sha(Path(__file__)))
    after(lab, file, "        private static int m_QueueCountAtSlice;", """
        public static int LWSequence, LWReturned, LWRemaining;
        public static long LWStart, LWFinish;
        public static int LWPending()
        {
            return System.Threading.Monitor.IsEntered(m_Queue) ? m_Queue.Count : -1;
        }""")
    after(lab, file, "                m_QueueCountAtSlice = m_Queue.Count;", """                ++LWSequence;
                LWStart = System.Diagnostics.Stopwatch.GetTimestamp();""")
    after(lab, file, """                    if (prof != null)
                    {
                        prof.Finish();
                    }
                }""", """                LWFinish = System.Diagnostics.Stopwatch.GetTimestamp();
                LWReturned = index;
                LWRemaining = m_Queue.Count;""")
    proof["instrumented"] = lab.sha(file)
    meta["timerSite"] = proof


def pull_site(lab, meta, files):
    # No timer references, actor IDs or additional clock/RNG calls. Only the
    # shared callback entry count since the previous completed timer slice.
    source = Path(lab.SCRIPT) / "Mobiles/Reptilian/Frogs/GiantToad.cs"
    target = lab.safe(lab.stage / source)
    if files is not None:
        original = lab.root / source
        lab.require(files.count(original) == 1 and not target.exists(), "Callback source drift")
        target.parent.mkdir(parents=True, exist_ok=True)
        lab.atomic(target, original.read_bytes())
        files[files.index(original)] = target
    audit = lab.safe(lab.stage / lab.SCRIPT / "LWQueueAudit.cs")
    before = lab.sha(target)
    after(lab, target, "            protected override void OnTick()\n            {",
          "                ++global::LW.QueueAudit.Pulls;")
    after(lab, audit, "        private static bool pulse;", "        internal static int Pulls;")
    after(lab, audit, "        internal static void Returned(int depth)\n        {",
          "            Rows.Append(Pulls).Append('\\t');\n            Pulls = 0;")
    meta["pullSite"] = dict(source=str(source), original=before, observed=lab.sha(target),
                            recorder=lab.sha(audit))
    meta["probes"]["QueueAudit"] = lab.sha(audit)


def split_counts(lab, event, lines):
    counts = event["pullCounts"] = []
    for i, s in enumerate(lines):
        if s.startswith(("started\t", "pulse\t", "end\t", "saved\t")):
            continue
        row = re.fullmatch(r"([0-9]{1,5})\t(done\t([0-9]+)\t([0-9]+)(?:\t[0-9]+){4})", s)
        lab.require(row and int(row[3]) == len(counts)+1 and int(row[1]) <= int(row[4]),
                    "Invalid callback entry count")
        counts.append(int(row[1]))
        lines[i] = row[2]


def script(lab, meta, intervals=False, files=None):
    lab.install(meta, "QueueAudit")
    if "oreBanks" in meta and "outlet" in meta:
        pull_site(lab, meta, files)
    file = lab.safe(lab.stage / lab.SCRIPT / "LWSession.cs")
    after(lab, file, "            carried += Math.Max(depth - Timer.BreakCount, 0);",
          "            QueueAudit.Returned(depth);")
    after(lab, file, "        private static void Report(string kind)\n        {",
          "            QueueAudit.Begin(kind, (int)QueueLength.GetValue(null));")
    if intervals:
        # Some probes have no native Scale.Step clock. Time completed loops at the
        # existing callback, independent of the in-lock timer measurements.
        after(lab, file, "        private static long batches;", r"""
        private static long previous;
        private static readonly System.Text.StringBuilder intervals = new System.Text.StringBuilder();

        private static void EndInterval()
        {
            long now = Stopwatch.GetTimestamp();
            intervals.Append(now - previous).AppendLine();
            previous = now;
            if (intervals.Length > 1024 * 1024)
                throw new InvalidOperationException("Timing observation overflow");
        }

        private static void WriteIntervals(string kind)
        {
            if (kind == "started")
            {
                previous = Stopwatch.GetTimestamp();
                intervals.Append(Stopwatch.Frequency).AppendLine();
            }
            File.AppendAllText("_lw/intervals.tsv", intervals.ToString());
            intervals.Length = 0;
        }""")
        after(lab, file, "        private static void CompletedLoop()\n        {",
              "            EndInterval();")
        after(lab, file, "            QueueAudit.Begin(kind, (int)QueueLength.GetValue(null));",
              "            WriteIntervals(kind);")
    meta["probes"]["Session"] = lab.sha(file)


def collect(lab, event, folder, intervals=False):
    path = lab.safe(folder / "timer.tsv")
    if path.is_file():
        lines = path.read_text("utf-8-sig").splitlines()
        if "revisit" in event:
            split_counts(lab, event, lines)
        lab.require(0 < len(lines) <= 110000 and all(re.fullmatch(
            r"(?:done(?:\t\d+){6}|(?:started|pulse|end|saved)\t\d+\t\d+\t-?\d+\t\d+)", s)
            for s in lines), "Invalid slice evidence")
        event["timerAudit"] = lines
    if intervals:
        path = lab.safe(folder / "intervals.tsv")
        if path.is_file():
            lines = path.read_text("utf-8-sig").splitlines()
            lab.require(0 < len(lines) <= 110000 and all(re.fullmatch(r"\d{1,18}", s) for s in lines),
                        "Invalid completed loop times")
            event["timerHz"], *event["ticks"] = map(int, lines)
