using System;
using System.Collections.Generic;
using System.Globalization;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class HuntingTrip
    {
        internal const string Key = "personal/journey/dungeon";
        internal static event Action<ResidentMobile, string, int> Observed;

        private static void Note(ResidentMobile body, string result, int value)
        {
            Action<ResidentMobile, string, int> report = Observed;
            if (report != null)
                report(body, result, value);
        }

        // A remembered journey can only ask the traveler to walk again. Never
        // treat the note as a claim on a creature, a kill, supplies or a payout.
        private static string Address(ResidentPortal.Crossing trip)
        {
            return String.Format(CultureInfo.InvariantCulture, "{0}/{1}/{2}/{3}/{4}/{5}/{6}/{7}",
                trip.From.MapIndex, trip.Entrance.X, trip.Entrance.Y, trip.Entrance.Z,
                trip.To.MapIndex, trip.Exit.X, trip.Exit.Y, trip.Exit.Z);
        }

        private static string Address(DungeonRoad road)
        {
            return Address(road.Inward) + "/" + Address(road.Outward);
        }

        private static ExperienceRecord Journal(ResidentRecord person)
        {
            return person.Memories.Find(m => m.Key == Key);
        }

        private const string Resuming = "Resuming hunt";

        // Only a saved walk in progress can request a fresh path after loading.
        // An ordinary failed or cancelled walk has already lost its Travel intent.
        internal static string LoadedIntent(ResidentRecord person)
        {
            ExperienceRecord note = Journal(person);
            return person.Intent == "Travel" && note != null && note.Fact != null &&
                note.Fact.StartsWith("outbound|", StringComparison.Ordinal) ? Resuming : "Rest";
        }

        internal static bool Underway(ResidentRecord person)
        {
            ExperienceRecord note = Journal(person);
            return note != null && note.Fact != null && note.Fact.IndexOf('|') > 0;
        }

        private static void Change(ResidentMobile body, ResidentRecord person, ExperienceRecord note,
            string state, string address, DateTime now, int wait)
        {
            if (address == null)
                body.HuntTrail = null;
            note.Fact = address == null ? state : state + "|" + address;
            note.SeenUtc = now.Ticks;
            note.ExpiresUtc = now.AddHours(12).Ticks;
            person.ResumeUtc = now.AddSeconds(wait).Ticks;
            Note(body, state, note.Subject);
        }

        // A rescue can leave the hunter inside the same dungeon. Keep only
        // the directions, never a pending step or a right to resume combat.
        internal static void Rescued(ResidentMobile body, ResidentRecord person)
        {
            if (person.DiedUtc == 0 || World.Loading ||
                ExitAfterDeath(body, person, DateTime.UtcNow) == null)
                return;

            ExperienceRecord note = Journal(person);
            note.Fact = "rescued:" + note.Fact.Substring("lost:".Length);
        }

        internal static void Lost(ResidentRecord person, bool solo = false)
        {
            ExperienceRecord note = Journal(person);
            if (Underway(person))
            {
                // Keep the known crossing in the existing private fact. A lost
                // hunt is never underway and cannot resume combat or earn loot.
                string[] route = note.Fact.Split('|');
                note.Fact = solo && route.Length == 2 && route[0] != "homeward" ?
                    "lost:" + route[1] : "lost";
                note.SeenUtc = person.DiedUtc;
                note.ExpiresUtc = person.DiedUtc + 12 * TimeSpan.TicksPerHour;
            }
            else if (note != null && note.Fact != null && note.Fact.StartsWith("rescued:", StringComparison.Ordinal))
            {
                // Bind the same directions to the new death without refreshing
                // their expiry. ExitAfterDeath rechecks the room and live gate.
                // The verified rescue orders two deaths even within one clock tick.
                bool known = solo && note.SeenUtc > 0 && note.SeenUtc <= person.DiedUtc &&
                    person.DiedUtc < note.ExpiresUtc;
                note.Fact = known ? "lost:" + note.Fact.Substring("rescued:".Length) : "lost";
                if (known)
                    note.SeenUtc = person.DiedUtc;
            }
        }

        internal static ResidentPortal.Crossing ExitAfterDeath(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            ExperienceRecord note = Journal(person);
            if (note == null || note.SeenUtc != person.DiedUtc || now.Ticks >= note.ExpiresUtc ||
                note.Fact == null || !note.Fact.StartsWith("lost:", StringComparison.Ordinal))
                return null;

            ResidentPortal.Crossing gate = PassageIndex.Lookup(World.FindItem(note.Value));
            if (gate == null || gate.From != body.Map || gate.To.MapIndex != person.MapIndex ||
                gate.Portal is Moongate || !note.Fact.EndsWith("/" + Address(gate), StringComparison.Ordinal) ||
                !DungeonRoad.Available(gate) || DungeonRoad.Area(body.Map, body.Location) == null ||
                DungeonRoad.Area(gate.From, gate.Entrance) != DungeonRoad.Area(body.Map, body.Location) ||
                DungeonRoad.Area(gate.To, gate.Exit) != null)
                return null;
            return gate;
        }

        internal static bool Equipped(ResidentMobile body, ResidentRecord person)
        {
            if (body.Poisoned || body.Hits * 10L < body.HitsMax * 8L || body.Backpack == null ||
                body.Hunger <= 0 || body.Blessed || body.NoAutoAttack)
                return false;
            if (person.Job == "Mage")
                return BattleMagic.ReadyForHunt(body, person);
            if (person.Job != "Adventurer" || body.Backpack.GetAmount(typeof(Bandage)) < 1)
                return false;
            BaseWeapon arm = body.Weapon as BaseWeapon;
            return arm != null && arm.Parent == body && !arm.Deleted && !(arm is Fists) &&
                !(arm is IUsesRemaining) && !(arm is Hatchet) && ExpeditionKit.Stocked(body);
        }

        // The current trip stays local to a resident's home district. Inspect
        // a bounded selection of distinct ingress points, never every spawn per pulse.
        internal static DungeonRoad Choose(ResidentMobile body, ResidentRecord person, DateTime now, int skip)
        {
            double power = ResidentDefense.Power(body);
            DungeonRoad best = null;
            int score = Int32.MaxValue;
            int reviewed = 0;
            List<DungeonRoad> seen = new List<DungeonRoad>();
            List<ResidentPortal.Crossing> entries = PassageIndex.LocalEntrances(body.Map, body.Location, 384);
            ResidentRegistry.PreferMarked(body.Map, body.Location, entries);
            foreach (ResidentPortal.Crossing gate in entries)
            {
                if (gate.Portal.Serial == skip)
                    continue;
                bool overlap = false;
                foreach (DungeonRoad previous in seen)
                    if (previous.Inward.To == gate.To && RoadDanger.Nearby(previous.Inward.Exit, gate.Exit) &&
                        RoadDanger.Nearby(previous.Inward.Entrance, gate.Entrance))
                    {
                        overlap = true;
                        break;
                    }
                if (overlap)
                    continue;
                if (++reviewed > 24)
                    break;
                DungeonRoad road = DungeonRoad.Pair(gate);
                // Adjacent teleporters can share a destination while only the outer
                // step has a legal approach. Do not discard it behind a blocked step.
                if (road == null || !road.Permitted(body) || !StandingSpots.CanApproach(body, gate, now))
                    continue;
                seen.Add(road);
                DungeonRoad.Rating rating = road.Survey();
                int risk = rating.Samples == 0 ? 1 : rating.Typical < power ? 0 : 2;
                int cost = risk * 10000 + RoadGraph.Distance(body.Location, gate.Entrance);
                if (risk == 2)
                    cost += (int)Math.Min(9000, rating.Typical / power * 400);
                if (RoadDanger.Avoid(person, gate.From, gate.Entrance, now) ||
                    RoadDanger.Avoid(person, gate.To, gate.Exit, now))
                    cost += 40000;
                if (cost < score)
                {
                    score = cost;
                    best = road;
                }
                if (seen.Count >= 8 || score < 10000)
                    break;
            }
            return best;
        }

        internal static bool Begin(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if ((person.Job != "Mage" && person.Job != "Adventurer") || !ActorRoutine.OwnsStep(body) ||
                person.MapIndex != body.Map.MapIndex || person.Transactions.Count == 0 ||
                !ResidentEconomy.Terms.Enabled || !ResidentTravel.CanTravel(body, person) ||
                DungeonRoad.Area(body.Map, body.Location) != null)
                return false;
            ExperienceRecord old = Journal(person);
            if (old != null && (Underway(person) || old.SeenUtc > now.AddMinutes(
                old.Fact == "failed" || old.Fact == "unmapped" ? -5 : -30).Ticks))
                return false;
            if (!Equipped(body, person))
                return false;
            DungeonRoad road = Choose(body, person, now, old != null && old.Fact == "failed" ? old.Subject : 0);
            if (road == null)
            {
                Acquaintance.Save(person, Key, "unmapped", 0, 0, now);
                return false;
            }
            if (!Acquaintance.Save(person, Key, "failed", road.Inward.Portal.Serial, road.Outward.Portal.Serial, now) ||
                !ResidentTravel.Through(body, road.Inward, road))
                return false;
            body.HuntCycles = 0;
            body.ClearedFoe = false;
            Change(body, person, Journal(person), "outbound", Address(road), now, 0);
            return true;
        }

        private static bool ResumeOutbound(ResidentMobile body, ResidentRecord person, ExperienceRecord note,
            string[] route, DateTime now)
        {
            if (route.Length != 2 || now.Ticks >= note.ExpiresUtc || body.Map.MapIndex != person.MapIndex ||
                person.Transactions.Count == 0 || !ResidentEconomy.Terms.Enabled || !Equipped(body, person))
                return false;

            DungeonRoad road = DungeonRoad.Pair(PassageIndex.Lookup(World.FindItem(note.Subject)));
            return road != null && road.Outward.Portal.Serial == note.Value && Address(road) == route[1] &&
                road.Inward.From == body.Map && RoadGraph.Distance(body.Location, road.Inward.Entrance) <= 384 &&
                road.Permitted(body) && StandingSpots.CanApproach(body, road.Inward, now) &&
                ResidentTravel.ResumeEntry(body, road, note.SeenUtc, now);
        }

        private static bool Home(ResidentMobile body, ResidentRecord person, ExperienceRecord note, DateTime now)
        {
            Point3D home = HomeLife.Primary(body, person);
            if (body.Map.MapIndex == person.MapIndex && RoadGraph.Distance(body.Location, home) > 6 &&
                ResidentTravel.ReturnFromHunt(body, home))
            {
                Change(body, person, note, "homeward", "walk", now, 0);
                return true;
            }
            bool arrived = body.Map.MapIndex == person.MapIndex && RoadGraph.Distance(body.Location, home) <= 6;
            person.Intent = "Rest";
            Change(body, person, note, arrived ? "returned" : "interrupted", null, now, 12);
            DailyLife.FinishOuting(body, person, arrived ? "returned" : "interrupted");
            return true;
        }

        // An exhausted walk must stop. A logout or cold restart loses only
        // the transient route and may replan from the actual tile.
        internal static void ReturnBlocked(ResidentRecord person)
        {
            ExperienceRecord note = Journal(person);
            if (note != null && note.Fact == "homeward|walk")
                note.Fact = "homeward|blocked";
        }

        internal static bool Continue(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (!Underway(person))
                return false;
            ExperienceRecord note = Journal(person);
            if (!ActorRoutine.OwnsStep(body) || !ResidentTravel.CanTravel(body, person))
                return false;
            string[] route = note.Fact.Split('|');
            string phase = route[0];
            if (phase == "homeward")
            {
                if (note.Fact == "homeward|walk" && now.Ticks < note.ExpiresUtc &&
                    body.Map.MapIndex == person.MapIndex && DungeonRoad.Area(body.Map, body.Location) == null)
                    return Home(body, person, note, now);
                bool arrived = body.Map.MapIndex == person.MapIndex &&
                    RoadGraph.Distance(body.Location, HomeLife.Primary(body, person)) <= 6;
                Change(body, person, note, arrived ? "returned" : "interrupted", null, now, 12);
                DailyLife.FinishOuting(body, person, arrived ? "returned" : "interrupted");
                return true;
            }
            if (DungeonRoad.Area(body.Map, body.Location) == null)
            {
                if (phase == "outbound")
                {
                    if (person.Intent == Resuming)
                    {
                        person.Intent = "Rest";
                        if (ResumeOutbound(body, person, note, route, now))
                        {
                            Note(body, "resumed", note.Subject);
                            return true;
                        }
                    }
                    // A cancelled second leg can leave the hunter beyond
                    // Furnace's walls. Take the lawful return before resting.
                    if (ResidentTravel.OutsideFurnace(body, HomeLife.Primary(body, person)))
                        return Home(body, person, note, now);
                    Change(body, person, note, "failed", null, now, 15);
                    return true;
                }
                return Home(body, person, note, now);
            }

            ResidentPortal.Crossing entry = PassageIndex.Lookup(World.FindItem(note.Subject));
            ResidentPortal.Crossing exit = PassageIndex.Lookup(World.FindItem(note.Value));
            DungeonRoad road = DungeonRoad.Pair(entry);
            bool same = road != null && road.Outward == exit && route.Length == 2 &&
                route[1] == Address(road) && road.Contains(body.Map, body.Location) && road.Permitted(body);
            if (same && phase == "outbound" && now.Ticks < note.ExpiresUtc && Equipped(body, person))
            {
                DungeonRoad.Rating rating = road.Survey();
                person.Intent = "Scouting";
                Change(body, person, note, "scouting", route[1], now, 0);
                Note(body, "dangers", rating.Samples);
                ActorRoutine.Wake(body, true);
                ActorRoutine.Arrived(body);
                return true;
            }
            bool current = same && now.Ticks < note.ExpiresUtc;
            // Old unseen intentions can return home but cannot issue a reward.
            if (phase == "unseen")
                UnseenHunt.Cancel(body);
            bool cleared = body.ClearedFoe;
            body.ClearedFoe = false;
            bool looked = phase == "exploring" && person.Intent == "Arrived";
            if (current && (phase == "scouting" || looked || (phase == "hunting" && cleared)) &&
                body.HuntCycles < UnseenHunt.Cycles && Equipped(body, person) &&
                Mobile.BodyWeight + body.TotalWeight + 4 <= Server.Misc.WeightOverloading.GetMaxWeight(body))
            {
                bool empty;
                if (HuntRound.Start(body, person, road, out empty))
                {
                    ++body.HuntCycles;
                    person.Intent = "Hunting";
                    Change(body, person, note, "hunting", route[1], now, 0);
                    return true;
                }
                // One look beyond the entrance. A refusal, interruption or cold load
                // must not buy another walk or another round.
                if (empty && phase == "scouting" && ResidentTravel.Scout(body, body.DungeonEntry))
                {
                    Change(body, person, note, "exploring", route[1], now, 0);
                    return true;
                }
                Note(body, "no-target", note.Subject);
            }

            // A closed entry must not strand someone while the original exit
            // is still usable. A moved or reused item must be selected anew.
            if (exit == null || !DungeonRoad.Available(exit) || route.Length != 2 ||
                !route[1].EndsWith("/" + Address(exit), StringComparison.Ordinal) ||
                exit.From != body.Map || DungeonRoad.Area(exit.From, exit.Entrance) != DungeonRoad.Area(body.Map, body.Location) ||
                exit.To.MapIndex != person.MapIndex)
            {
                DungeonRoad alternate = PassageIndex.Inside(body);
                exit = alternate != null && alternate.Outward.To.MapIndex == person.MapIndex ?
                    alternate.Outward : null;
                if (exit != null)
                {
                    note.Subject = alternate.Inward.Portal.Serial;
                    note.Value = exit.Portal.Serial;
                    route[1] = Address(alternate);
                }
            }
            if (exit != null && ResidentTravel.Through(body, exit, null))
            {
                Change(body, person, note, "leaving", route[1], now, 0);
                return true;
            }
            person.Intent = "Waiting for a way back";
            person.ResumeUtc = now.AddSeconds(45).Ticks;
            Note(body, "waiting", note.Value);
            return true;
        }
    }
}
