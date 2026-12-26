"""Observe the existing work and hunt decision operands in the private Town copy only."""
from pathlib import Path


def install(lab, meta, district_number=None, field_trace=False, service=False, careers=False, mining=False):
    lab.require(not careers or (district_number == 14 and field_trace and not service), "Britain career traces only")
    lab.require(not field_trace or district_number is not None, "Missing field district")
    lab.require(not service or (field_trace and district_number == 7), "Missing Lodoria operator")
    trace = meta["journey"] = {"driver": lab.sha(Path(__file__))}
    folder = lab.stage / lab.SCRIPT / "Custom/Shardfolk"

    def edit(path, transform):
        path = lab.safe(path)
        source = lab.sha(path)
        text = transform(path.read_text("utf-8-sig"))
        lab.atomic(path, text.encode())
        trace[path.stem] = [source, lab.sha(path)]

    def one(text, before, after):
        lab.require(text.count(before) == 1, "Journey source drift at " + before[:68])
        return text.replace(before, after)

    def section(text, start, end, transform):
        left = text.index(start)
        right = text.index(end, left + len(start))
        return text[:left] + transform(text[left:right]) + text[right:]

    def operands(text, pairs):
        # Preserve short circuiting. Each operand is still evaluated exactly once, in place.
        for label, expression in pairs:
            text = one(text, expression, 'LW.Town.Gate(body, "' + label + '", ' + expression + ')')
        return text

    def town(text):
        anchor = "        private static bool Synthetic(ResidentMobile body)"
        path = lab.here / "Journey.cs.txt"
        trace["methods"] = lab.sha(path)
        text = one(text, anchor, path.read_text("utf-8-sig").rstrip() + "\n\n" + anchor)
        for sign in ("+", "-"):
            hook = "ResidentTravel.Progress " + sign + "= Route;"
            pad = "\n" + (" " * (12 if sign == "+" else 16))
            text = one(text, hook, hook + pad + "HuntingTrip.Observed " + sign + "= Journey;" + pad +
                       "HuntRound.Observed " + sign + "= Battle;")
        # HuntRound.Searching would cause another target lookup. Do not subscribe.
        selected = "                int id = body.Serial.Value, decisions;"
        if mining:
            name = "        private static int Traveler;"
            text = one(text, name, name + "\n        private static readonly List<int> Cohort = new List<int>();")
            text = one(text, selected, selected + '\n                if (!Cohort.Contains(id)) Cohort.Add(id);')
        text = one(text, selected, selected + """
                if (person.Request == "lw-3" && person.Job == "Adventurer")
                {
                    if (Traveler != 0 && Traveler != id)
                        throw new InvalidOperationException("Traveler identity changed");
                    Traveler = id;
                }""")
        decision = "            Decisions[b.Serial.Value] = ++count;"
        return one(text, decision, decision + """
            if (b.Serial.Value == Traveler)
                Add("turntime", Traveler, count, choice, time.Ticks, time.Kind);""")

    def daily(text):
        clock = "            now = now.ToUniversalTime();"
        def entry(part, stage):
            return one(part, clock, clock + '\n            LW.Town.Window(body, "' + stage + '", now, profile);')
        text = section(text, "internal static void Plan(ResidentMobile", "private static bool LeaveEncounter",
                       lambda part: entry(part, "plan"))
        text = section(text, "private static bool Advance(ResidentMobile", "            Outing visit;",
                       lambda part: entry(part, "advance"))
        anchor = "            // Restocking can stay on the list for a whole outing."
        text = one(text, anchor, """            LW.Town.Consider(body, shift.ToString(), work.ToString(), trip.Choice,
                trip.Scan != null, trip.Target != null);
""" + anchor)
        sale = "WorkRoute.SaleItem(body, profile) == null"
        return section(text, anchor, "HuntingTrip.Begin(body, profile, now)",
                       lambda part: operands(part, [("unladen", sale)]))

    def equip(text):
        return operands(text, [
            ("poisoned", "body.Poisoned"), ("injured", "body.Hits * 10L < body.HitsMax * 8L"),
            ("noPack", "body.Backpack == null"), ("hungry", "body.Hunger <= 0"),
            ("blessed", "body.Blessed"), ("passive", "body.NoAutoAttack"),
            ("noBandage", "body.Backpack.GetAmount(typeof(Bandage)) < 1"),
            ("weapon", "arm != null"), ("worn", "arm.Parent == body"), ("intact", "!arm.Deleted"),
            ("armed", "!(arm is Fists)"), ("notTool", "!(arm is IUsesRemaining)"),
            ("notHatchet", "!(arm is Hatchet)"), ("stocked", "ExpeditionKit.Stocked(body)")])

    def begin(text):
        text = one(text, "            if ((person.Job", """            LW.Town.Window(body, "begin", now, person);
            if ((person.Job""")
        text = one(text, "if (old != null && (Underway(person)",
                   'if (LW.Town.Gate(body, "journal", old != null) && (Underway(person)')
        return operands(text, [
            ("owner", "ActorRoutine.OwnsStep(body)"), ("away", "person.MapIndex != body.Map.MapIndex"),
            ("noTrade", "person.Transactions.Count == 0"), ("enabled", "ResidentEconomy.Terms.Enabled"),
            ("travel", "ResidentTravel.CanTravel(body, person)"),
            ("inside", "DungeonRoad.Area(body.Map, body.Location) != null"),
            ("underway", "Underway(person)"),
            ("cooldown", 'old.SeenUtc > now.AddMinutes(\n                old.Fact == "failed" || old.Fact == "unmapped" ? -5 : -30).Ticks'),
            ("equipped", "Equipped(body, person)"), ("unmapped", "road == null"),
            ("recorded", 'Acquaintance.Save(person, Key, "failed", road.Inward.Portal.Serial, road.Outward.Portal.Serial, now)'),
            ("routed", "ResidentTravel.Through(body, road.Inward, road)")])

    def trip(text):
        text = section(text, "internal static bool Equipped(", "internal static DungeonRoad Choose(", equip)
        return section(text, "internal static bool Begin(", "private static bool ResumeOutbound(", begin)

    def encounter(text):
        start = "internal static bool Start(ResidentMobile"
        return section(text, start, "            HuntRound fight = new HuntRound", lambda part: operands(part, [
            ("empty", "foe == null"), ("noSource", "source == null"),
            ("noAI", "foe.AIObject == null || !foe.AIObject.RespondingToHunter")]))

    edit(lab.stage / lab.SCRIPT / "LWTown.cs", town)
    meta["probes"]["Town"] = trace["LWTown"][1]
    edit(folder / "DailyLife.cs", daily)
    edit(folder / "HuntingTrip.cs", trip)
    edit(folder / "HuntRound.cs", encounter)
    if mining:
        lab.require(district_number is None and not careers, "One mining cohort")
        import walk_trace
        walk_trace.install(lab, meta, edit, one)
    if district_number is not None:
        import district
        district.install(lab, meta, district_number, edit, one, section, service)
        if field_trace:
            import field_trace as probes
            probes.install(lab, meta, edit, one, section)
            if careers:
                import career_trace
                career_trace.install(lab, meta, edit, one, section)
                import walk_trace
                walk_trace.install(lab, meta, edit, one)
