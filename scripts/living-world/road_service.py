"""Test-only attribution and service counters. No work outside existing native pulses."""
from collections import Counter

COUNTERS = """
        // Only exported after the measured window. One capture per actor pulse.
        private static readonly long[,] Phases = new long[10000, 11];
        private static int PulseCount, Position;
        private static long Longest, Unpaired;
        internal static int Expired;
        private static readonly Dictionary<int, long> Departures = new Dictionary<int, long>();
        private static readonly Dictionary<int, int[]> Totals = new Dictionary<int, int[]>();

        internal static void Phase(int part)
        {
            if (Index != 0 || PulseCount >= Phases.GetLength(0))
                return;
            if (part == 0)
                Phases[PulseCount, 0] = Core.LWCompleted;
            Position = part;
            Phases[PulseCount, 1 + part] = Stopwatch.GetTimestamp();
            if (part == 7)
            {
                Phases[PulseCount, 10] = ResidentTravel.LWPending;
                ++PulseCount;
            }
        }

        internal static void Duration(long ticks)
        {
            if (Position == 3 && PulseCount < Phases.GetLength(0))
                Phases[PulseCount, 9] = Math.Max(Phases[PulseCount, 9], ticks);
        }

        private static void Trip(ResidentMobile actor, string action, int value)
        {
            int kind = action == "start" ? 0 : action == "arrived" ? 1 : action == "no-route" ? 2 :
                action == "interrupted" ? 3 : action == "visible" || action == "unobserved" ? 4 : -1;
            if (kind < 0)
                return;
            int id = actor.Serial.Value;
            int[] counts;
            if (!Totals.TryGetValue(id, out counts))
                Totals[id] = counts = new int[5];
            ++counts[kind];
            if (kind == 0)
            {
                if (Departures.ContainsKey(id))
                    ++Unpaired;
                Departures[id] = Stopwatch.GetTimestamp();
            }
            else if (kind != 4)
            {
                long start;
                if (Departures.TryGetValue(id, out start))
                {
                    Longest = Math.Max(Longest, Stopwatch.GetTimestamp() - start);
                    Departures.Remove(id);
                }
                else
                    ++Unpaired;
            }
        }

        private static void ExportService()
        {
            long now = Stopwatch.GetTimestamp();
            foreach (KeyValuePair<int, int[]> pair in Totals)
            {
                long began;
                bool open = Departures.TryGetValue(pair.Key, out began);
                int[] c = pair.Value;
                Row("roads", pair.Key, c[0], c[1], c[2], c[3], c[4], open ? 1 : 0, open ? now - began : 0);
            }
            Row("terms", PulseCount, Expired, Longest, Unpaired);
            for (int i = 0; i < PulseCount; ++i)
                Row("phase", Phases[i, 0], Phases[i, 1], Phases[i, 2], Phases[i, 3], Phases[i, 4],
                    Phases[i, 5], Phases[i, 6], Phases[i, 7], Phases[i, 8], Phases[i, 9], Phases[i, 10]);
        }

"""


def wave(src, one):
    anchor = "        private static void Row(params object[] data)"
    src = one(src, anchor, COUNTERS + anchor)
    site = "                ActorRoutine.Observed +="
    src = one(src, site, "                if (Index == 0) ResidentTravel.Progress += Trip;\n" + site)
    return one(src, "Core.LWExport();", "Core.LWExport();\n                if (Index == 0) ExportService();")


def install(change, one):
    def patch(name, *pairs):
        def alter(src):
            for before, after in pairs:
                src = one(src, before, after)
            return src
        change(name, alter)

    def clock(at,line,after=False):
        mark = line[:len(line)-len(line.lstrip())]+"LW.Wave.Phase("+str(at)+");"
        return line, (line+"\n"+mark if after else mark+"\n"+line)
    patch("Custom/Shardfolk/ActorRoutine.cs",
         clock(0,"            CompanionParty.Check();"),
         clock(1,"            ResidentTravel.Slice(running);"),
         clock(2,"            ResidentReturn.Slice();"),
         clock(3,"                RunRound(populated, canSearch, utc);"),
         clock(4,"                if (running)\n                    ShareUnused();"),
         clock(5,"            if (running && Waiting.Count > 48)"),
         clock(6,"            // Only spare planning slots can survey nearby venues. The actor's"),
         clock(7,"            FinishRound(running);",True))
    elapsed = "            long elapsed = Math.Max(0L, end - began);"
    patch("Custom/Shardfolk/ResidentTiming.cs", (elapsed, elapsed+"\n            LW.Wave.Duration(elapsed);"))
    budget = "        private static int m_Budget;"
    patch("Custom/Shardfolk/ResidentTravel.cs",
          (budget, budget+"\n        internal static int LWPending { get { return Pending.Count; } }"))
    expiry = "                if (pair.Value.Until <= now || actor.Map != pair.Value.Map || record == null ||"
    patch("Custom/Shardfolk/StandingSpots.cs",
          (expiry, "                if (pair.Value.Until <= now) ++LW.Wave.Expired;\n"+expiry))


def observe(trace, loops, hz):
    counts = Counter()
    seen = set()
    oldest = 0
    for row in trace:
        if row[0] != "roads":
            continue
        serial, start, arrived, failed, stopped, steps, busy, age = map(int, row[1:])
        assert serial not in seen and min(start, arrived, failed, stopped, steps, age) >= 0
        assert start == arrived + failed + stopped + busy and busy in (0, 1) and (busy or age == 0)
        oldest = max(age, oldest)
        seen.add(serial)
        counts.update(dict(starts=start, arrivals=arrived, failed=failed, canceled=stopped, steps=steps,
                           busy=busy, arrivedActors=int(arrived>0), movedActors=int(steps>0)))
    [(n, expired, longest, orphan)] = [tuple(map(int, r[1:])) for r in trace if r[0]=="terms"]
    spans = [tuple(map(int, r[1:])) for r in trace if r[0]=="phase"]
    assert n == len(spans) and 0 < n < 10000 and min(expired, longest) >= 0 and orphan == 0
    prev = 0
    for entry in spans:
        step, *times, peak, pending = entry
        assert len(times)==8 and sorted(times)==times and times[0] >= prev
        assert loops[step][3] <= times[0] <= times[-1] <= loops[step][4]
        assert pending >= 0 and 0 <= peak <= times[4]-times[3]
        prev = times[-1]
    return dict(counts, actors=len(seen), pulses=n, expired=expired, terminalMax=longest/hz, openMax=oldest/hz)
