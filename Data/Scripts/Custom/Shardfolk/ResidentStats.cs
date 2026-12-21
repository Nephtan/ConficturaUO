using System;
using System.Collections.Generic;
using System.Diagnostics;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal enum ResidentEvent
    {
        Walking, Working, Waiting, Fighting, Dead, Paused, Serving, Blocked,
        Samples, Shared, Seen,
        Start, Arrived, Interrupted, NoRoute, Routes, FailedRoutes, Alternate, Claimed, NoSpot,
        WatchedStep, UnseenStep, Crowded, Detour, Door, Gate, Denied, Leaving, NoExit,
        ClaimedSpeech, Answered, Greeting, Authored, Assisted, Requested, Valid, Timeout, Failed,
        Filtered, Backoff, Busy, Quota, Discarded,
        Death, Revive, Defense, Flee, Shelter, Bandage, Warning, Hunt, Kill, Rights, DeniedLoot,
        Corpses, Gems, NoTarget, Unseen, Abandoned,
        Grants, Sales, Purchases, Meals, Practice, Vendors, Tax, Deeds, Loot, Expeditions,
        Healers, Deposits, Withdrawals, Dressed, Issued, Upgrades, UpgradeSpend, Banked, Overflow, NoRoom, Returned, ReturnDeferred, DirectEarned, DirectSpent, Training, Recovery,
        Count
    }

    internal enum CraftEvent { Made, Exceptional, Failed, Interrupted, Refused, Tools, Income, Spent, Count }

    // Shard thread only. Use fixed monotonic minute slots, independent of the game clock and UTC corrections.
    internal static partial class ResidentStats
    {
        internal sealed class Window
        {
            private const int Length = 60;
            // Keep the size and its input together. Creating a window first must not initialize Counts recursively.
            internal static readonly string[] Trades = { "Blacksmith", "Tailoring", "Carpentry", "Tinkering", "Bowcraft" };
            private static readonly int Size = (int)ResidentEvent.Count + Trades.Length * (int)CraftEvent.Count;
            private readonly long[] Totals = new long[Size];
            private readonly long[][] Rows = new long[Length][];
            private readonly long[] At = new long[Length];
            private readonly int[] High = new int[Length];
            internal readonly long Began;
            internal int Stacked, Watched;

            internal Window(long minute)
            {
                Began = minute;
                for (int i = 0; i < Length; ++i)
                    Rows[i] = new long[Size];
            }

            internal void Add(long minute, int index, long value)
            {
                if (value <= 0 || minute < Began || index < 0 || index >= Size)
                    return;
                int slot = (int)(minute % Length);
                if (At[slot] != minute)
                {
                    At[slot] = minute;
                    High[slot] = 0;
                    Array.Clear(Rows[slot], 0, Size);
                }
                Totals[index] += value;
                Rows[slot][index] += value;
            }

            internal void Crowd(long minute, int shared, int seen)
            {
                Add(minute, (int)ResidentEvent.Samples, 1);
                Add(minute, (int)ResidentEvent.Shared, shared);
                Add(minute, (int)ResidentEvent.Seen, seen);
                int slot = (int)(minute % Length);
                High[slot] = Math.Max(High[slot], shared);
                Stacked = shared;
                Watched = seen;
            }

            internal long[] Hour(long minute, out int max)
            {
                long[] counts = new long[Size];
                max = 0;
                for (int i = 0; i < Length; ++i)
                {
                    if (At[i] > minute || minute - At[i] >= Length)
                        continue;
                    max = Math.Max(max, High[i]);
                    for (int k = 0; k < Size; ++k)
                        counts[k] += Rows[i][k];
                }
                return counts;
            }

            // Keep positions for shared resident tiles only. No viewer locations or mobile references.
            private sealed class SharedFloor
            {
                internal Map Facet;
                internal Point3D Place;
                internal int People, Samples;

                internal bool Before(SharedFloor other)
                {
                    if (Samples != other.Samples)
                        return Samples > other.Samples;
                    if (People != other.People)
                        return People > other.People;
                    if (Facet != other.Facet)
                        return Facet.MapIndex < other.Facet.MapIndex;
                    if (Place.X != other.Place.X)
                        return Place.X < other.Place.X;
                    if (Place.Y != other.Place.Y)
                        return Place.Y < other.Place.Y;
                    return Place.Z < other.Place.Z;
                }
            }

            private long LastSample = -1;
            private Dictionary<Map, Dictionary<Point3D, int>> Streaks = new Dictionary<Map, Dictionary<Point3D, int>>();
            private readonly List<SharedFloor> Busiest = new List<SharedFloor>(5);

            internal void Track(long minute, Dictionary<Map, Dictionary<Point3D, int>> floors)
            {
                if (minute < Began || minute < LastSample)
                    return;
                Busiest.Clear();
                Dictionary<Map, Dictionary<Point3D, int>> next = new Dictionary<Map, Dictionary<Point3D, int>>();
                foreach (KeyValuePair<Map, Dictionary<Point3D, int>> group in floors)
                {
                    Dictionary<Point3D, int> current = null, previous;
                    Streaks.TryGetValue(group.Key, out previous);
                    foreach (KeyValuePair<Point3D, int> tile in group.Value)
                    {
                        if (tile.Value < 2)
                            continue;
                        if (current == null)
                            next.Add(group.Key, current = new Dictionary<Point3D, int>());
                        int count = 0;
                        if (previous != null && minute - LastSample <= 1)
                            previous.TryGetValue(tile.Key, out count);
                        if (count < Int32.MaxValue)
                            ++count;
                        current.Add(tile.Key, count);
                        SharedFloor row = new SharedFloor { Facet = group.Key, Place = tile.Key, People = tile.Value, Samples = count };
                        int rank = 0;
                        while (rank < Busiest.Count && !row.Before(Busiest[rank]))
                            ++rank;
                        if (rank < 5)
                        {
                            if (Busiest.Count == 5)
                                Busiest.RemoveAt(4);
                            Busiest.Insert(rank, row);
                        }
                    }
                }
                Streaks = next;
                LastSample = minute;
            }

            internal List<string> CrowdedPlaces(long minute)
            {
                List<string> lines = new List<string>();
                if (LastSample < 0 || minute < LastSample || minute - LastSample >= Length || Busiest.Count == 0)
                    return lines;
                lines.Add("Shared at last sample    Residents / consecutive samples");
                foreach (SharedFloor row in Busiest)
                    lines.Add(String.Format("{0} {1}    {2} / {3}", row.Facet, row.Place, row.People, row.Samples));
                return lines;
            }

            internal long Total(int index)
            {
                return Totals[index];
            }
        }

        private static long Minute { get { return Stopwatch.GetTimestamp() / Stopwatch.Frequency / 60; } }
        private static Window Counts = new Window(Minute);
        private static Timer m_Sampler;
        private static int m_LogInterval;
        private static long m_NextLog;
        internal static long Revision { get; private set; }

        public static void Initialize()
        {
            if (m_Sampler != null)
                return;
            ResidentTravel.Progress += Travel;
            DialogueProvider.Observed += Provider;
            HuntRound.Observed += Hunt;
            HuntingTrip.Observed += Expedition;
            int period;
            if (Int32.TryParse(Environment.GetEnvironmentVariable("SF_STATS_MINUTES"), out period) &&
                period > 0 && period <= 1440)
            {
                m_LogInterval = period;
                m_NextLog = Minute + period;
            }
            m_Sampler = Timer.DelayCall(TimeSpan.FromMinutes(1), TimeSpan.FromMinutes(1), Sample);
        }

        internal static void Add(ResidentEvent action, long amount = 1)
        {
            if (action < ResidentEvent.Count)
                Counts.Add(Minute, (int)action, amount);
        }

        private static int Index(int trade, CraftEvent action)
        {
            return (int)ResidentEvent.Count + trade * (int)CraftEvent.Count + (int)action;
        }

        internal static void Craft(ResidentRecord person, CraftEvent action, long amount = 1)
        {
            if (person == null || person.Job != "Crafter" || action >= CraftEvent.Count)
                return;
            int trade = Array.IndexOf(Window.Trades, person.Trade);
            if (trade >= 0)
                Counts.Add(Minute, Index(trade, action), amount);
        }

        internal static void Payment(ResidentRecord person, Deal kind, int amount, int tax)
        {
            switch (kind)
            {
                case Deal.Grant: Add(ResidentEvent.Grants, amount); return;
                case Deal.Spoils: Add(ResidentEvent.Loot, amount); return;
                case Deal.Expedition: Add(ResidentEvent.Expeditions, amount); return;
                case Deal.Deposit: Add(ResidentEvent.Deposits, amount); return;
                case Deal.Withdrawal: Add(ResidentEvent.Withdrawals, amount); return;
                case Deal.Training: Add(ResidentEvent.Training, amount); return;
                case Deal.Recovery: Add(ResidentEvent.Recovery, amount); return;
                case Deal.Sale:
                    Add(ResidentEvent.Sales, amount);
                    Craft(person, CraftEvent.Income, amount);
                    return;
                case Deal.Listing:
                    Add(ResidentEvent.Vendors, amount);
                    Add(ResidentEvent.Tax, tax);
                    break;
                case Deal.Purchase: Add(ResidentEvent.Purchases, amount); break;
                case Deal.Practice: Add(ResidentEvent.Practice, amount); break;
                case Deal.Meal: Add(ResidentEvent.Meals, amount); break;
                case Deal.Deed: Add(ResidentEvent.Deeds, amount); break;
                default: return;
            }
            Craft(person, CraftEvent.Spent, amount);
        }

        private static void Travel(ResidentMobile actor, string step, int value)
        {
            switch (step)
            {
                case "start": Add(ResidentEvent.Start); break;
                case "arrived": Add(ResidentEvent.Arrived); break;
                case "interrupted": Add(ResidentEvent.Interrupted); break;
                case "no-route": Add(ResidentEvent.NoRoute); break;
                case "claimed": Add(ResidentEvent.Claimed); break;
                case "alternate": Add(ResidentEvent.Alternate); break;
                case "unobserved": Add(ResidentEvent.UnseenStep); break;
                case "visible": Add(ResidentEvent.WatchedStep); break;
                case "crowded": Add(ResidentEvent.Crowded); break;
                case "detoured": Add(ResidentEvent.Detour); break;
                case "door": Add(ResidentEvent.Door); break;
                case "passage": Add(ResidentEvent.Gate); break;
                case "passage-denied": Add(ResidentEvent.Denied); break;
            }
        }

        private static void Provider(string result, int elapsed)
        {
            switch (result)
            {
                case "detail":
                case "topic": Add(ResidentEvent.Requested); break;
                case "ok": Add(ResidentEvent.Valid); break;
                case "timeout": Add(ResidentEvent.Timeout); break;
                case "input":
                case "content": Add(ResidentEvent.Filtered); break;
                case "backoff":
                case "cooldown": Add(ResidentEvent.Backoff); break;
                case "limit":
                case "capacity": Add(ResidentEvent.Quota); break;
                case "busy": Add(ResidentEvent.Busy); break;
                case "discarded": Add(ResidentEvent.Discarded); break;
                default: Add(ResidentEvent.Failed); break;
            }
        }

        private static void Hunt(ResidentMobile actor, BaseCreature foe, string step)
        {
            switch (step)
            {
                case "started": Add(ResidentEvent.Hunt); break;
                case "earned": Add(ResidentEvent.Rights); break;
                case "no-rights": Add(ResidentEvent.DeniedLoot); break;
            }
        }

        private static void Expedition(ResidentMobile actor, string step, int value)
        {
            switch (step)
            {
                case "no-target": Add(ResidentEvent.NoTarget); break;
                case "leaving": Add(ResidentEvent.Leaving); break;
                case "waiting": Add(ResidentEvent.NoExit); break;
                case "unseen": Add(ResidentEvent.Unseen); break;
                case "abandoned": Add(ResidentEvent.Abandoned); break;
            }
        }

        private static ResidentEvent Activity(ResidentMobile actor, ResidentRecord person)
        {
            if (!actor.Alive)
                return ResidentEvent.Dead;
            if (ResidentRegistry.Paused)
                return ResidentEvent.Paused;
            if (person.Controller != 0)
                return ResidentEvent.Serving;
            if (!WorldActors.Playable(actor.Map) || actor.Frozen || actor.Paralyzed || actor.Holding != null)
                return ResidentEvent.Blocked;
            if (actor.Combatant != null || actor.Hunt != null)
                return ResidentEvent.Fighting;
            if (ResidentTravel.Busy(actor))
                return ResidentEvent.Walking;
            if (FieldWork.Busy(actor) || CraftWork.Busy(actor) || actor.Unseen != null)
                return ResidentEvent.Working;
            return ResidentEvent.Waiting;
        }

        private static void Sample()
        {
            if (!ResidentRegistry.Healthy || Core.Closing || World.Loading)
                return;
            long now = Minute;
            int shared = 0, watched = 0;
            Dictionary<Map, Dictionary<Point3D, int>> floors = new Dictionary<Map, Dictionary<Point3D, int>>();
            foreach (ResidentMobile actor in ResidentRegistry.DirectoryBodies())
            {
                ResidentRecord person = ResidentRegistry.ActiveProfile(actor);
                Counts.Add(now, (int)Activity(actor, person), 1);
                if (!actor.Alive || !WorldActors.Playable(actor.Map))
                    continue;
                Dictionary<Point3D, int> tiles;
                if (!floors.TryGetValue(actor.Map, out tiles))
                    floors.Add(actor.Map, tiles = new Dictionary<Point3D, int>());
                int here;
                tiles.TryGetValue(actor.Location, out here);
                tiles[actor.Location] = here + 1;
                if (here == 1)
                {
                    ++shared;
                    if (DailyLife.Nearby(actor))
                        ++watched;
                }
            }
            Counts.Crowd(now, shared, watched);
            Counts.Track(now, floors);
            if (m_LogInterval > 0 && now >= m_NextLog)
            {
                m_NextLog = now + m_LogInterval;
                int high;
                long[] h = Counts.Hour(now, out high);
                Console.WriteLine("Shardfolk last hour. Residents {0}, humans {1}, arrivals {2}, no route {3}, replies {4}, deaths {5}, sales {6} gp, peak shared tiles {7}.",
                    ResidentRegistry.ActiveCount, ResidentRegistry.ConnectedHumans(), h[(int)ResidentEvent.Arrived],
                    h[(int)ResidentEvent.NoRoute], h[(int)ResidentEvent.Answered], h[(int)ResidentEvent.Death],
                    h[(int)ResidentEvent.Sales], high);
            }
        }

        internal static string Reset(Mobile staff, long revision)
        {
            if (!ResidentDesk.Allowed(staff) || World.Saving || Revision != revision)
                return "Statistics changed or save in progress. Review again.";
            Counts = new Window(Minute);
            ++Revision;
            return "Statistics cleared. All gameplay and service limits remain.";
        }
    }
}
