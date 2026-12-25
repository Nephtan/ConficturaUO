"""A different home district and a count of the first failed predicate per ordinary nearest lookup."""
from pathlib import Path


def install(lab, meta, district, edit, one, section, service=False):
    # Public admission anchors only, from the same archive as the server.
    trace = meta["journey"]
    cfg = Path("Data/Shardfolk/Settlements.cfg")
    settings = lab.stage / cfg if "args" in meta else lab.root / cfg
    rows = [v.split("|") for v in settings.read_text("utf-8-sig").splitlines() if v.startswith("town|")]
    lab.require(len(rows) == 34 and len(set(r[2] for r in rows)) == 34 and 1 <= district <= len(rows),
                "Settlement table or district changed")
    _, facet, name, x, y, z = rows[district-1]
    pos = [int(n) for n in (facet, x, y, z)]
    trace["home"] = dict(index=district, center=pos, name=name, table=lab.sha(settings),
                         probe=lab.sha(Path(__file__)))
    if service:
        # First public opening at R5, before this cohort exists. The same native staff placement
        # still checks home, quota, occupancy, visibility, region and a reversible step for each job.
        import gzip
        import json
        path = lab.root / "docs/living-world/evidence/lw127.json.gz"
        lab.require(lab.sha(path) == "ebcb5c25953de150e3de69ebc5ff4d405dc1126c0497b3b3e4266ac9b50c7fe5",
                    "District survey changed")
        survey = json.loads(gzip.decompress(path.read_bytes()))
        lab.require(district == 7 and pos == [0, 1947, 2217, 5] and survey["success"] and
                    "7\tsurvey\t5\t1\tblacksmith\t1932\t2192\t5\t1926\t2193\t5" in survey["boots"][0]["districts"],
                    "Unverified district address")
        pos = [0, 1932, 2192, 5]
        trace["home"].update(staff=pos, source=lab.sha(path))
    methods = lab.here / "Sight.cs.txt"
    trace["sight"] = lab.sha(methods)
    trace["screeningVersion"] = 2
    scripts = lab.stage / lab.SCRIPT

    def admission(text):
        start = "                        Point3D p = i < 4 ?"
        end = "                        bool admitted = ResidentRegistry.Create("
        # Same staff entry, no selection of a particular character, kit, site or opponent.
        location = "                        staff.MoveToWorld(new Point3D(%d, %d, %d), Map.Maps[%d]);\n"
        text = section(text, start, end, lambda part: location % (*pos[1:], pos[0]))
        text = one(text, 'if (tag == "tool-search" ||', 'if (tag == "no-prospect" || tag == "tool-search" ||')
        anchor = "        private static int Traveler;"
        return one(text, anchor, methods.read_text("utf-8-sig").rstrip() + "\n\n" + anchor)

    def visibility(part, dormant):
        part = one(part, "BaseCreature foe, DungeonRoad road)",
                   "BaseCreature foe, DungeonRoad road, LW.Town.Sight view = null)")
        tests = [
            ("within", "Within(road, foe)"), ("wild", "Wild(foe)"),
            ("exclusive", "Exclusive(hunter, foe)"), ("lawful", "Lawful(hunter, foe)")]
        if dormant:
            tests.extend([
                ("dormancy", "foe.CantWalk && !foe.NoWalker && !foe.Frozen && !foe.Paralyzed &&\n"
                 "                foe.WhisperHue != 999 && foe.WhisperHue != 666 && foe.AllowedStealthSteps <= 0"),
                ("sightSetting", "Server.Misc.MyServerSettings.LineOfSight(foe, true)"),
                ("stealth", "!Server.Misc.IntelligentAction.IsHiding(foe)"),
                ("ordinary", "ResidentDefense.Ordinary(hunter, foe)"),
                ("update", "Utility.InUpdateRange(hunter, foe)"),
                ("hunterLOS", "hunter.InLOS(foe)"), ("foeLOS", "foe.InLOS(hunter)"),
                ("foeSee", "foe.CanSee(hunter)"), ("harm", "foe.CanBeHarmful(hunter, false)")])
        else:
            tests.extend([("opponent", "ResidentDefense.Opponent(hunter, foe)"),
                          ("perceives", "ActorRoutine.Perceives(hunter, foe, 16)")])
        for label, expr in tests:
            code = ("hidden." if dormant else "visible.") + label
            part = one(part, expr, 'LW.Town.Sight.Pass(view, "' + code + '", ' + expr + ')')
        return part

    def lookup(part):
        decl = "            BaseCreature best = null;"
        part = one(part, decl, decl + "\n            LW.Town.Sight view = new LW.Town.Sight();")
        cast = "                    BaseCreature foe = mobile as BaseCreature;"
        part = one(part, cast, "                    ++view.Seen;\n" + cast)
        tests = [
            ("other", "foe == null"), ("ai", "foe.AIObject == null"), ("health", "foe.Hits != foe.HitsMax"),
            ("occupied", "foe.Combatant != null"), ("turns", "TurnBasedCombatBridge.IsParticipant(foe)"),
            ("range", "!hunter.InRange(foe, 16)"), ("danger", "ResidentDefense.Danger(hunter, foe) >= 1.0"),
            ("prior", "range > distance || (range == distance && best != null && foe.Serial.Value >= best.Serial.Value)"),
            ("hidden.noScout", "!scouting"), ("visible.attack", "!hunter.CheckAttack(foe)"),
            ("source", "DungeonRoad.Source(foe) == null"), ("world", "!hunter.WorldPermits(foe)")]
        for label, expr in tests:
            part = one(part, expr, 'view.Skip("' + label + '", ' + expr + ')')
        for call in ("Dormant", "Eligible"):
            part = one(part, call + "(hunter, foe, road)", call + "(hunter, foe, road, view)")
        part = one(part, "                    best = foe;",
                   '                    best = foe;\n                    view.Skip("best", true);')
        return part + "            view.Report(hunter, scouting, best != null, survey);\n"

    def inquiry(text):
        text = one(text, "Nearest(body, road, true)", "Nearest(body, road, true, true)")
        text = one(text, "DungeonRoad road, bool scouting = false)",
                   "DungeonRoad road, bool scouting = false, bool survey = false)")
        text = section(text, "internal static bool Eligible(", "private static bool Dormant(",
                       lambda part: visibility(part, False))
        text = section(text, "private static bool Dormant(", "private static readonly int[] ScoutAngles",
                       lambda part: visibility(part, True))
        return section(text, "internal static BaseCreature Nearest(", "            return best;", lookup)

    trace["beforeDistrict"] = trace["LWTown"]
    edit(scripts / "LWTown.cs", admission)
    meta["probes"]["Town"] = trace["LWTown"][1]
    edit(scripts / "Custom/Shardfolk/HuntChoice.cs", inquiry)

    def route(text):
        anchor = '                Note(body, "search", route.Expanded);'
        return one(text, anchor, anchor + '\n                LW.Town.Searched(body, route.Expanded, '
                   'route.Path != null, route.Exhausted);')

    edit(scripts / "Custom/Shardfolk/ResidentTravel.cs", route)
