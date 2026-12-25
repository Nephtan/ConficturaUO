"""Join the existing Town claims to successful native route legs, without changing any stop."""
from pathlib import Path


def install(lab, meta, edit, one):
    scripts = lab.stage / lab.SCRIPT
    folder = scripts / "Custom/Shardfolk"
    parent = meta["journey"]
    info = parent["walks"] = dict(driver=lab.sha(Path(__file__)), prior={})

    def observe(path, transform):
        if path.stem in parent:
            info["prior"][path.stem] = parent[path.stem]
        edit(path, transform)

    def town(source):
        census = "            int reserved = StandingSpots.Count;"
        source = one(source, census, census + "\n            StandingSpots.LWInventory();")
        anchor = "        private static void Route(ResidentMobile b, string tag, int value)"
        return one(source, anchor, """        internal static void Position(ResidentMobile b, string stage, DateTime until, Map map, Point3D spot, long epoch)
        {
            if (!finished && Clock.IsRunning && Cohort.Contains(b.Serial.Value))
                Add("spot", b.Serial.Value, stage, epoch, map.MapIndex, spot.X, spot.Y, spot.Z,
                    until.Ticks, DateTime.UtcNow.Ticks, b.Map == null ? -1 : b.Map.MapIndex, b.X, b.Y, b.Z);
        }

        internal static void Service(ResidentMobile b, long epoch, SiteUse kind, WorkRoute.Need work, string stage)
        {
            if (!finished && Clock.IsRunning && Cohort.Contains(b.Serial.Value))
                Add("spot", b.Serial.Value, "visit", epoch, b.Map.MapIndex, b.X, b.Y, b.Z, kind, work, stage);
        }

        internal static void Leg(ResidentMobile b, string stage, long epoch, int leg, int tries, int steps,
            Point3D spot, bool workshop, bool scout, bool gate)
        {
            if (!finished && Clock.IsRunning && Cohort.Contains(b.Serial.Value))
                Add("leg", b.Serial.Value, stage, epoch, leg, tries, steps, b.Map == null ? -1 : b.Map.MapIndex,
                    b.X, b.Y, b.Z, spot.X, spot.Y, spot.Z, workshop, scout, gate);
        }

""" + anchor)

    def claims(source):
        anchor = "        internal static int Count { get { return Claims.Count; } }"
        source = one(source, anchor, anchor + """

        internal static void LWInventory()
        {
            foreach (KeyValuePair<ResidentMobile, Lease> pair in Claims)
            {
                Lease l = pair.Value;
                LW.Town.Position(pair.Key, "held", l.Until, l.Map, l.Position, l.Epoch);
            }
        }""")
        for stage, anchor, expr in (
                ("claim", '            LW.Town.Lease(actor, "claim", Claims.Count);', "Claims[actor]"),
                ("redirect", "            Claims[actor].Position = point;", "Claims[actor]"),
                ("renew", '            LW.Town.Lease(actor, "renew", Claims.Count);', "current")):
            source = one(source, anchor, anchor + '\n            LW.Town.Position(actor, "' + stage + '", ' +
                         ', '.join(expr + '.' + k for k in ("Until", "Map", "Position", "Epoch")) + ');')
        return source

    def travel(source):
        anchor = "            internal int OpenedAt;"
        source = one(source, anchor, anchor + """
            internal Queue<RoadGraph.Link> LWPath;
            internal int LWPathId;

            internal void LWLeg(ResidentMobile b, string stage)
            {
                LW.Town.Leg(b, stage, Epoch, Legs, Attempts, Steps, Spot, Workshop != null, Scouting != null, Exit != null);
            }

            internal struct LWPlan
            {
                internal Point3D Start, Spot;
                internal Queue<RoadGraph.Link> Path;
                internal int Count, Leg, Tries, Steps, Id;
                internal bool Planned;
            }

            internal LWPlan LWBefore(ResidentMobile b, RoadGraph.Link step)
            {
                Queue<RoadGraph.Link> path = Route == null ? null : Route.Path;
                if (LWPath != path)
                {
                    LWPath = path;
                    ++LWPathId;
                }
                int count = path == null ? -1 : path.Count;
                bool planned = count > 0 && path.Peek().End == step.End && path.Peek().Heading == step.Heading;
                return new LWPlan { Start = b.Location, Spot = Spot, Path = path, Count = count, Leg = Legs, Tries = Attempts,
                    Steps = Steps, Id = LWPathId, Planned = planned };
            }

            internal void LWStep(ResidentMobile b, Map facet, LWPlan prior, RoadGraph.Link step, bool success)
            {
                bool current = Route != null && prior.Path != null && prior.Path == Route.Path && prior.Count == Route.Path.Count
                    && prior.Leg == Legs && prior.Tries == Attempts && prior.Spot == Spot;
                LW.Town.Walk(b, Epoch, prior.Leg, prior.Tries, prior.Steps, prior.Id, prior.Count, prior.Planned, current,
                    facet, prior.Start, step.End, prior.Spot, success);
            }""")
        for anchor, call in (
                ('            Note(body, "start", map.MapIndex);', 'trip.LWLeg(body, "start");'),
                ('            Trips.Remove(body);', 'trip.LWLeg(body, result);'),
                ('            Note(actor, reason, trip.Attempts);', 'trip.LWLeg(actor, "retry");')):
            source = one(source, anchor, "            " + call + "\n" + anchor)
        # Ordinary, passing, yielding and scout calls all flow through Walk.
        # Read the queue before Move. It may be replaced or cleared inside a movement callback.
        source = one(source, "            body.Direction = step.Heading;\n            if (!body.Move(step.Heading)",
                     """            body.Direction = step.Heading;
            Trip.LWPlan lwStart = trip.LWBefore(body, step);
            if (!body.Move(step.Heading)""")
        anchor = '                graph.Invalidate(step.End);\n                return Retry(body, trip, false, "obstructed");'
        source = one(source, anchor, '                trip.LWStep(body, graph.Facet, lwStart, step, false);\n' + anchor)
        anchor = "            if (trip.Entering != null && trip.Legs == 0 && body.HuntTrail != null && body.HuntTrail.Count < 4096)"
        return one(source, anchor, '            trip.LWStep(body, graph.Facet, lwStart, step, true);\n' + anchor)

    def errand(source):
        anchor = "            string news = Visit(body, person, site, now, leisure, work);"
        call = '            LW.Town.Service(body, person.IntentEpoch, site.Purpose, work, '
        return one(source, anchor, call + '"enter");\n' + anchor + '\n' + call + 'news == null ? "none" : "outcome");')

    def step(source):
        anchor = "        private static void Route(ResidentMobile b, string tag, int value)"
        return one(source, anchor, """        internal static void Walk(ResidentMobile b, long epoch, int leg, int tries, int steps, int path, int count,
            bool planned, bool current, Map facet, Point3D start, Point3D target, Point3D spot, bool success)
        {
            if (!finished && Clock.IsRunning && Cohort.Contains(b.Serial.Value))
                Add("walk", b.Serial.Value, epoch, leg, tries, steps, path, count, planned, facet.MapIndex,
                    start.X, start.Y, start.Z, target.X, target.Y, target.Z, spot.X, spot.Y, spot.Z,
                    success, b.Map == null ? -1 : b.Map.MapIndex, b.X, b.Y, b.Z, current);
        }

""" + anchor)

    observe(scripts / "LWTown.cs", lambda text: step(town(text)))
    meta["probes"]["Town"] = parent["LWTown"][1]
    observe(folder / "StandingSpots.cs", claims)
    observe(folder / "ResidentTravel.cs", travel)
    observe(folder / "Errands.cs", errand)
