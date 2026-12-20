using System;
using System.Diagnostics;

namespace Server.Custom.Confictura.Shardfolk
{
    // One slot per monotonic second, including the partial current second. Main shard thread only.
    internal static class ResidentTiming
    {
        private struct Second
        {
            internal long Stamp, Ticks, Peak;
            internal int Calls, Serial;
            internal string Before, After;
        }

        private static readonly Second[] Recent = new Second[60];

        internal static long Start()
        {
            return Stopwatch.GetTimestamp();
        }

        internal static void Record(long began, ResidentMobile body, string before)
        {
            long end = Stopwatch.GetTimestamp();
            long second = end / Stopwatch.Frequency;
            long elapsed = Math.Max(0L, end - began);
            int slot = (int)(second % Recent.Length);
            bool peak = Recent[slot].Stamp != second || elapsed > Recent[slot].Peak;
            Sample(second, elapsed);
            if (peak)
            {
                Recent[slot].Serial = body.Serial;
                Recent[slot].Before = before;
                Recent[slot].After = body.LastDecision;
            }
        }

        private static void Sample(long second, long elapsed)
        {
            int slot = (int)(second % Recent.Length);
            Second s = Recent[slot];
            if (s.Stamp != second)
                s = new Second { Stamp = second };
            ++s.Calls;
            s.Ticks += elapsed;
            s.Peak = Math.Max(s.Peak, elapsed);
            Recent[slot] = s;
        }

        internal static void Forget(int serial)
        {
            for (int i = 0; i < Recent.Length; ++i)
                if (Recent[i].Serial == serial)
                {
                    Recent[i].Serial = 0;
                    Recent[i].Before = Recent[i].After = null;
                }
        }

        internal static string Report()
        {
            return Summary(Stopwatch.GetTimestamp() / Stopwatch.Frequency);
        }

        private static Second Aggregate(long now, out long busiest)
        {
            Second result = new Second();
            busiest = 0;
            foreach (Second s in Recent)
            {
                if (s.Stamp > now || now - s.Stamp >= Recent.Length)
                    continue;
                result.Calls += s.Calls;
                result.Ticks += s.Ticks;
                busiest = Math.Max(busiest, s.Ticks);
                if (s.Peak > result.Peak)
                {
                    result.Peak = s.Peak;
                    result.Serial = s.Serial;
                    result.Before = s.Before;
                    result.After = s.After;
                }
            }
            return result;
        }

        internal static string[] Lines()
        {
            long busiest;
            Second s = Aggregate(Stopwatch.GetTimestamp() / Stopwatch.Frequency, out busiest);
            double ms = 1000.0 / Stopwatch.Frequency;
            string who = "No timed resident decision.";
            if (s.Serial != 0)
                who = String.Format("Slowest #{0}    {1} to {2}", s.Serial, s.Before ?? "idle", s.After ?? "idle");
            return new string[]
            {
                String.Format("Decisions in 60 s    {0}    {1:F1} ms    Mean {2:F1} us", s.Calls, s.Ticks * ms,
                    s.Calls == 0 ? 0.0 : s.Ticks * ms * 1000.0 / s.Calls),
                String.Format("Busiest second {0:F1} ms    Slowest call {1:F2} ms", busiest * ms, s.Peak * ms),
                who
            };
        }

        private static string Summary(long now)
        {
            long busiest;
            Second s = Aggregate(now, out busiest);
            long total = s.Ticks, slowest = s.Peak;
            int calls = s.Calls;
            double ms = 1000.0 / Stopwatch.Frequency;
            return String.Format("Resident decisions, last minute. {0} call{5}, {1:F1} ms total, {2:F1} us average, busiest second {3:F1} ms, slowest call {4:F2} ms.",
                calls, total * ms, calls == 0 ? 0.0 : total * ms * 1000.0 / calls, busiest * ms, slowest * ms, calls == 1 ? "" : "s");
        }
    }
}
