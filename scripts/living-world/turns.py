"""Staging-only scheduler controls. No rights changes, timing overrides or synthetic service."""
from pathlib import Path
import re

base = Path("Data/Scripts/Custom/Shardfolk")
files = ("ActorRoutine.cs", "DailyLife.cs")
orders = {"replay": ("original", "repeat"), "observer": ("off", "record"),
          "reverse-observer": ("record", "off"), "fixed": ("fixed", "share"), "share": ("share", "fixed")}


def install(lab, meta):
    sources = {name: lab.safe(lab.stage / base / name) for name in files}
    hashes = {name: lab.sha(path) for name, path in sources.items()}
    texts = {name: path.read_text("utf-8-sig") for name, path in sources.items()}

    def patch(name, old, new):
        lab.require(texts[name].count(old) == 1, "Scheduler anchor changed")
        texts[name] = texts[name].replace(old, new)

    actor, daily = files
    tick = "        private static void Tick()"
    patch(actor, tick, """        private static string Gate(ResidentMobile body, ResidentRecord profile)
        {
            Entry entry;
            if (profile == null || !Entries.TryGetValue(body, out entry))
                return "missing";
            if (ResidentRegistry.Paused)
                return "paused";
            if (!body.Alive)
                return "dead";
            if (TurnBasedCombatBridge.IsParticipant(body))
                return "turn";
            if (body.Hunt != null || body.Combatant != null || body.Aggressed.Count > 0 || body.Aggressors.Count > 0)
                return "defense";
            if (ResidentPortal.Waiting(body))
                return "crossing";
            if (FieldWork.Busy(body))
                return "field";
            if (CraftWork.Busy(body))
                return "craft";
            if (entry.Busy || !Available(body, profile))
                return "unavailable";

            DateTime now = TurnBasedCombatBridge.GetTime(body);
            if (ResidentTravel.Busy(body))
                return now < entry.Due ? "travelling" : ResidentTravel.ReadyToWalk(body) ? "step" : "route";
            if (now < entry.Due)
                return "notDue";
            return DailyLife.Opportunity(body, profile, now.ToUniversalTime());
        }

""" + tick)
    patch(actor, "            Surveys.Clear();\n            try", """            Surveys.Clear();
            if (LW.Turns.Observe)
            {
                LW.Turns.Begin();
                foreach (ResidentMobile target in ResidentRegistry.DirectoryBodies())
                {
                    ResidentRecord profile = ResidentRegistry.ActiveProfile(target);
                    LW.Turns.Sample(target, profile, Gate(target, profile));
                }
                LW.Turns.Sampled();
            }
            try""")
    patch(actor, "if (running)\n                    ShareUnused();",
          "if (running && LW.Turns.Share)\n                    ShareUnused();")
    patch(actor, "            FinishRound(running);", """            FinishRound(running);
            if (LW.Turns.Observe)
                LW.Turns.End(DailyLife.Used, DailyLife.PlanLimit, Claims.Count, Signals.Count);""")
    point = "            string before = resident == null ? null : resident.LastDecision;"
    patch(actor, point, "            if (!turn)\n                LW.Turns.Visit(resident);\n" + point)
    point = "                if (borrowed || !ResidentTravel.Plan(body))"
    patch(actor, point, "                bool measuredPlan = false;\n" + point)
    patch(actor, "                            entry.Plan = PlanTurn.Served;", """                        {
                            LW.Turns.Admit(body, borrowed, entry.Next.Kind);
                            measuredPlan = true;
                            entry.Plan = PlanTurn.Served;
                        }""")
    point = '                    Trace(body, null, "cancel");'
    patch(actor, point, "                    if (measuredPlan)\n                        LW.Turns.Execute(body, profile, -1);\n" + point)
    point = "                bool changed = request.Execute(body, profile, now);"
    patch(actor, point, """                if (measuredPlan)
                    LW.Turns.Execute(body, profile, -2);
                bool changed = request.Execute(body, profile, now);
                if (measuredPlan)
                    LW.Turns.Execute(body, profile, changed ? 1 : 0);""")
    point = "            if (borrowed && !ready)"
    patch(daily, point, """            if (LW.Turns.Observe)
                LW.Turns.Attempt(body, ready, borrowed, borrowed && !ready ? "invalidated" :
                    Planned >= MaxPlans ? "global" : !borrowed && Facets[body.Map.MapIndex] >= LocalPlans ? "facet" :
                    !accessible ? "location" : !privateSteps && !Locality.Available(body) ? "region" :
                    privateSteps ? "private" : "open");
""" + point)

    meta["turns"] = dict(driver=lab.sha(Path(__file__)), sources={})
    for name, path in sources.items():
        lab.atomic(path, texts[name].encode("utf8"))
        meta["turns"]["sources"][name] = [hashes[name], lab.sha(path)]


def collect(lab, event, folder):
    path = folder / "turns.tsv"
    if not path.is_file():
        return
    data = path.read_text().splitlines()
    lab.require(all(re.fullmatch(r"(flush|pulse|gate|plan|run|offer|visit|choice|notice)(\t[a-zA-Z0-9-]+)+", s)
                    for s in data), "Unexpected scheduler data")
    event["turns"] = data


def check(lab, event):
    lab.require(bool(event.get("turns")) == event["observe"], "Missing or unexpected scheduler data")
    if not event["observe"]:
        return
    n = frames = 0
    for line in event["turns"]:
        if not line.startswith("flush\t"):
            n += 1
            continue
        fields = line.split("\t")
        lab.require(int(fields[5]) == n and fields[6] == "0" and fields[8] == str(event["share"]),
                    "Turn record gap")
        frames += 1
        n = 0
    lab.require(n == 0 and frames == len(event["rows"]) - int(event["save"]), "Turn census missing")
