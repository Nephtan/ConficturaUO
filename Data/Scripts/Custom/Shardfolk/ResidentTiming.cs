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
            internal int Calls;
        }

        private static readonly Second[] Recent = new Second[60];

        internal static long Start()
        {
            return Stopwatch.GetTimestamp();
        }

        internal static void Record(long began)
        {
            long end = Stopwatch.GetTimestamp();
            Sample(end / Stopwatch.Frequency, Math.Max(0L, end - began));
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

        internal static string Report()
        {
            return Summary(Stopwatch.GetTimestamp() / Stopwatch.Frequency);
        }

        private static string Summary(long now)
        {
            long total = 0, busiest = 0, slowest = 0;
            int calls = 0;
            foreach (Second s in Recent)
            {
                if (s.Stamp > now || now - s.Stamp >= Recent.Length)
                    continue;
                calls += s.Calls;
                total += s.Ticks;
                busiest = Math.Max(busiest, s.Ticks);
                slowest = Math.Max(slowest, s.Peak);
            }

            double ms = 1000.0 / Stopwatch.Frequency;
            return String.Format("Resident decisions, last minute. {0} call{5}, {1:F1} ms total, {2:F1} us average, busiest second {3:F1} ms, slowest call {4:F2} ms.",
                calls, total * ms, calls == 0 ? 0.0 : total * ms * 1000.0 / calls, busiest * ms, slowest * ms, calls == 1 ? "" : "s");
        }
    }
}
