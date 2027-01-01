using System;
using System.Collections.Generic;
using System.Diagnostics;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    public static partial class ResidentRegistry
    {
        internal sealed class FacetChange
        {
            internal readonly Map Land;
            internal readonly int OldPoints, OldMarks, OldPlots, Population, Centers;
            internal readonly List<string> Report = new List<string>();
            private readonly Mobile Owner;
            private readonly NetState Session;
            private readonly long Stamp = Revision;
            private readonly long Gates = PassageIndex.Revision;
            private DateTime Deadline;
            private bool Consumed;
            private List<TrailMark> NextMarks;
            private List<ResidentSpawn> NextSpawns;
            private readonly List<ResidentSpawn> Towns = new List<ResidentSpawn>();
            private readonly List<ResidentRecord> Homes = new List<ResidentRecord>();
            private readonly List<Move> Changes = new List<Move>();
            private readonly List<ResidentMobile> Reviewed = new List<ResidentMobile>();
            private readonly Queue<ResidentMobile> Waiting = new Queue<ResidentMobile>();
            private Move Pending;
            private int Offset, Attempt;

            internal int NewPoints { get { return Towns.Count; } }
            internal int NewMarks { get { return NextMarks == null ? 0 : NextMarks.Count - State.Marks.Count + OldMarks; } }
            internal int Relocating { get { return Changes.Count; } }
            internal string Problem { get; private set; }
            internal bool Complete { get; private set; }

            internal FacetChange(Mobile staff, Map land)
            {
                Land = land;
                Owner = staff;
                Session = staff.NetState;
                Deadline = DateTime.UtcNow.AddMinutes(2);
                OldPoints = State.Spawns.FindAll(s => s.Facet == land.MapIndex).Count;
                OldMarks = State.Marks.FindAll(m => m.Land == land).Count;
                OldPlots = State.Marks.FindAll(m => m.Land == land && m.Kind == "BuildSite").Count;
                foreach (ResidentMobile body in DirectoryBodies())
                    if (body.Map == land || Bodies[body.Serial].MapIndex == land.MapIndex)
                        ++Population;
                foreach (SettlementPlan.Town town in m_Plan.Towns)
                    if (town.Facet == land.MapIndex)
                        ++Centers;
            }

            internal bool Current(Mobile staff)
            {
                return !Consumed && Authorized(staff);
            }

            private bool Authorized(Mobile staff)
            {
                return staff != null && staff == Owner && Session != null && Session == staff.NetState &&
                    ResidentDesk.Allowed(staff) && staff.AccessLevel >= AccessLevel.Administrator &&
                    staff.Alive && WorldActors.Playable(staff.Map) && WorldActors.Playable(Land) &&
                    Revision == Stamp && PassageIndex.Revision == Gates && DateTime.UtcNow < Deadline &&
                    Healthy && m_Batch == null;
            }

            private static bool Safe()
            {
                return !RoadSurvey.Busy && !ResidentStore.Writing && CanChange() && VerifiedSpawns() && MarksIntact();
            }

            internal string Begin(Mobile staff)
            {
                if (!Current(staff) || !Safe() || Paused || Complete || NextSpawns != null)
                    return "Check access, pause, saves and active batches.";
                if (Centers == 0)
                    return "No configured town on " + Land.Name + ". Sites retained.";
                Deadline = DateTime.UtcNow.AddMinutes(15);
                return TrailSurvey.Begin(staff, false, this);
            }

            // Only named-facet retirement retires old planning records too.
            // Single removals and current-location selections never own map settings.
            internal bool CanRetire(Mobile staff)
            {
                return Current(staff) && !Complete && NextSpawns == null && Safe();
            }

            private string RetireSites()
            {
                Consumed = true;
                List<ResidentSpawn> points = SpawnList();
                List<TrailMark> marks = Marks();
                points.RemoveAll(s => s.Facet == Land.MapIndex);
                marks.RemoveAll(m => m.Land == Land);
                if (OldMarks > 0)
                    PublishMarks(marks);
                if (OldPoints > 0)
                    PublishSpawns(points);
                RoadGraph.For(Land).RebuildOnDemand();
                return String.Format("{0} waypoints and {1} spawn points retired.", OldMarks, OldPoints);
            }

            internal string AfterRetirement(Removal approved)
            {
                if (approved == null || approved.Change != this || !approved.Applied || Consumed)
                    throw new InvalidOperationException("Incomplete retirement.");
                return RetireSites();
            }

            internal string RetireEmpty(Mobile staff)
            {
                if (!CanRetire(staff) || Population != 0 || (OldPoints == 0 && OldMarks == 0))
                    return "Review expired or no sites.";
                foreach (ResidentMobile body in DirectoryBodies())
                    if (body.Map == Land || Bodies[body.Serial].MapIndex == Land.MapIndex)
                        return "Resident arrived. Review again.";
                return RetireSites();
            }

            private void Prepare(List<TrailMark> found)
            {
                NextSpawns = SpawnList();
                NextSpawns.RemoveAll(s => s.Facet == Land.MapIndex);
                foreach (SettlementPlan.Town town in m_Plan.Towns)
                {
                    if (town.Facet != Land.MapIndex)
                        continue;
                    if (!ResidentSpawn.InBounds(Land, town.Center) || Locality.Label(Land, town.Center) != town.Name ||
                        !ResidentSpawn.Add(Towns, Land, town.Center, 12))
                        Report.Add("Skipped center   " + town.Name);
                }
                NextSpawns.AddRange(Towns);
                NextMarks = Marks();
                NextMarks.RemoveAll(m => m.Land == Land);
                foreach (TrailMark mark in found)
                {
                    if (!mark.Automatic || mark.Land != Land || mark.Kind == "BuildSite")
                    {
                        Problem = "Invalid survey result.";
                        return;
                    }
                    NextMarks.Add(mark);
                }
                if (NewPoints == 0 || NewMarks == 0)
                    Problem = "No suitable towns or routes. Old sites retained.";
                else if (NextSpawns.Count > 512 || !TrailMark.Valid(NextMarks))
                    Problem = "Check capacity or duplicates. Sites retained.";
                if (Problem != null)
                    return;
                foreach (ResidentRecord person in State.People)
                {
                    if (person.Retired)
                        continue;
                    if (person.MapIndex == Land.MapIndex)
                        Homes.Add(person);
                    ResidentMobile body = World.FindMobile(person.Serial) as ResidentMobile;
                    if (person.MapIndex == Land.MapIndex || body.Map == Land)
                    {
                        Reviewed.Add(body);
                        Waiting.Enqueue(body);
                    }
                }
            }

            private string Hold(ResidentMobile body, ResidentRecord person)
            {
                if (person == null)
                    return "profile changed";
                if (person.MapIndex != Land.MapIndex)
                    return "visitor from " + Map.Maps[person.MapIndex].Name;
                if (body.Map != Land)
                    return "away from home facet";
                if (person.House != 0)
                    return "homeowner";
                if (person.PaidDeed != 0)
                    return "deed awaiting placement";
                if (ResidentTravel.Busy(body) || body.DungeonEntry != null)
                    return "travelling";
                if (body.Assistance != null || body.Fitting != null || !AvailableForRemoval(body, person) ||
                    !ResidentReturn.Ready(body, person) ||
                    !Server.Commands.Generic.BaseCommand.IsAccessible(Owner, body))
                    return "busy or restricted";
                return null;
            }

            private sealed class Move
            {
                internal readonly ResidentMobile Body;
                internal readonly ResidentRecord Person;
                internal readonly long Epoch;
                internal readonly Point3D Former;
                internal readonly string District, Name;
                internal ResidentSpawn Town;
                internal Point3D To;

                internal Move(ResidentMobile body, ResidentRecord person)
                {
                    Body = body;
                    Person = person;
                    Epoch = person.IntentEpoch;
                    Former = new Point3D(person.X, person.Y, person.Z);
                    District = person.Territory;
                    Name = body.Name;
                }

                internal void Commit(Map map)
                {
                    ResidentTravel.Cancel(Body);
                    BuilderWork.Release(Body);
                    LocalTalk.Interrupt(Body);
                    DailyLife.InterruptTrip(Body);
                    ++Person.IntentEpoch;
                    Person.Intent = "Rest";
                    TradeBook.BeforeMove(Person, map, Town.District);
                    Person.MapIndex = map.MapIndex;
                    Person.Territory = Town.District;
                    Person.X = To.X;
                    Person.Y = To.Y;
                    Person.Z = To.Z;
                    Body.MoveToWorld(To, map);
                    if (Body.Map != map || Body.Location != To || ActiveProfile(Body) != Person)
                        throw new InvalidOperationException("Relocation interrupted.");
                    ActorRoutine.Trace(Body, null, "facet-home");
                }
            }

            private bool Fits(Move move, ResidentSpawn town, Point3D spot, List<ResidentRecord> existing)
            {
                if (spot == town.Center || spot == move.Former || !ResidentSpawn.InBounds(Land, spot) ||
                    Region.Find(spot, Land) != Region.Find(town.Center, Land) ||
                    !HomeQuotas.Available(existing, Land, spot) ||
                    Locality.At(Land, spot).Profession(existing, Land, spot) == null ||
                    RoadGraph.Occupied(Land, spot, null))
                    return false;
                return ResidentReturn.Landable(move.Body, spot, town.District);
            }

            private void StartHome(ResidentMobile body)
            {
                ResidentRecord person = ActiveProfile(body);
                string reason = Hold(body, person);
                if (reason != null)
                {
                    Report.Add(body.Name + "   " + reason);
                    return;
                }
                Pending = new Move(body, person);
                Homes.Remove(person);
                Offset = Towns.FindIndex(t => t.District == person.Territory);
                if (Offset < 0)
                    Offset = Changes.Count % Towns.Count;
                Attempt = 0;
            }

            private static ResidentRecord Proposed(Move move)
            {
                return new ResidentRecord { MapIndex = move.Town.Facet, Job = move.Person.Job,
                    X = move.To.X, Y = move.To.Y, Z = move.To.Z };
            }

            private void TryTile()
            {
                // Visit each town square once in a fixed dispersed order, in short world-thread slices.
                int side = 25, area = side * side;
                if (Attempt >= area * Towns.Count)
                {
                    Homes.Add(Pending.Person);
                    Report.Add(Pending.Name + "   no legal landing");
                    Pending = null;
                    return;
                }
                ResidentSpawn town = Towns[(Offset + Attempt / area) % Towns.Count];
                int slot = (313 + (Attempt % area) * 151) % area;
                ++Attempt;
                int x = town.X + slot % side - 12, y = town.Y + slot / side - 12;
                if (x <= 0 || y <= 0 || x >= Land.Width - 1 || y >= Land.Height - 1)
                    return;
                foreach (Point3D spot in StandingSpots.Levels(Land, x, y, town.Z))
                {
                    if (!Fits(Pending, town, spot, Homes))
                        continue;
                    Pending.Town = town;
                    Pending.To = spot;
                    Homes.Add(Proposed(Pending));
                    Changes.Add(Pending);
                    Report.Add(Pending.Name + "   " + town.District + " " + spot);
                    Pending = null;
                    return;
                }
            }

            internal bool Advance(List<TrailMark> found)
            {
                if (Complete)
                    return true;
                if (NextSpawns == null)
                    Prepare(found);
                Stopwatch watch = Stopwatch.StartNew();
                for (int i = 0; Problem == null && i < 48 && watch.ElapsedMilliseconds < 3; ++i)
                {
                    if (Pending != null)
                        TryTile();
                    else if (Waiting.Count > 0)
                        StartHome(Waiting.Dequeue());
                    else
                        break;
                }
                if (Problem == null && (Pending != null || Waiting.Count > 0))
                    return false;
                Complete = true;
                Deadline = DateTime.UtcNow.AddMinutes(2);
                return true;
            }

            private bool SameHomes()
            {
                int n = 0;
                foreach (ResidentMobile body in DirectoryBodies())
                    if ((body.Map == Land || Bodies[body.Serial].MapIndex == Land.MapIndex) &&
                        (n == Reviewed.Count || Reviewed[n++] != body))
                        return false;
                if (n != Reviewed.Count)
                    return false;
                List<ResidentRecord> check = State.People.FindAll(p => !p.Retired && p.MapIndex == Land.MapIndex);
                foreach (Move move in Changes)
                {
                    ResidentRecord person = ActiveProfile(move.Body);
                    if (person != move.Person || person == null || move.Name != move.Body.Name ||
                        person.IntentEpoch != move.Epoch || person.Territory != move.District ||
                        move.Former != new Point3D(person.X, person.Y, person.Z) ||
                        Hold(move.Body, person) != null || !check.Remove(person) ||
                        !Fits(move, move.Town, move.To, check))
                        return false;
                    check.Add(Proposed(move));
                }
                return true;
            }

            internal string Apply(Mobile staff)
            {
                if (!Current(staff) || !Complete || Problem != null || !Safe() || Paused)
                    return "Review expired or busy. No reset.";
                Consumed = true;
                foreach (ResidentSpawn town in Towns)
                    if (!ResidentSpawn.ValidCenter(Land, town.Center) || Locality.Label(Land, town.Center) != town.District)
                        return "Town changed. Survey again.";
                foreach (TrailMark mark in NextMarks)
                    if (mark.Land == Land && mark.Problem() != null)
                        return "Route changed. Survey again.";
                if (!SameHomes())
                    return "Resident or landing changed. Survey again.";
                // Native region entry callbacks belong only to an approved attempt.
                foreach (Move move in Changes)
                    if (!ResidentPortal.Accessible(Land, move.To, move.Body))
                        return "Travel refused. No reset.";
                if (!Authorized(staff) || !Safe() || Paused || !SameHomes())
                    return "Access or conditions changed. Survey again.";
                int count = NewMarks;
                try
                {
                    foreach (Move move in Changes)
                        move.Commit(Land);
                    PublishMarks(NextMarks);
                    PublishSpawns(NextSpawns);
                    RoadGraph.For(Land).RebuildOnDemand();
                    return String.Format("{0} reset. {1} waypoints, {2} spawns, {3} moved.", Land.Name, count, NewPoints, Relocating);
                }
                catch (Exception e)
                {
                    Quarantine("Interrupted facet reset. Restore a matched pair. " + e.GetType().Name);
                    return Reason;
                }
            }
        }
    }
}
