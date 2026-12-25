"""Controller trace. Independent admissions supply the denominator, including never-served actors."""
from collections import Counter
import sys

from check_scale import read, row
from check_town import times

fields = ("ms phase actor kind request shell identity running stale current routine participant clockOwner ticks "
          "deleted alive hp maximum mana controlled master order team target spell active x y z out inc summoned").split()
extended = ("session group round turn logical internal stabled roster pending follower custodian slots cost "
            "contracts assigned following together").split()
side = "Ratman RatmanArcher RatmanMage Lizardman LizardmanArcher OrcishMage".split()
expected = side * 2 + ["HeadlessOne", "Healer", "AITester", "Ratman", "Cat", "HeadlessOne"]


def custody(case):
    order, claim, returned, again = [case.index(next(r for r in case if r["phase"] == stage))
                                    for stage in ("ordered", "claim", "returned", "reordered")]
    assert 0 < order < claim < returned < again < len(case) - 1
    owner = case[order]["master"]
    assert owner > 0 and case[order]["cost"] > 0
    stored = [j for j, r in enumerate(case) if r["stabled"] == "True"]
    assert stored and stored == list(range(stored[0], claim+1)) and stored[0] > order
    for j, r in enumerate(case):
        if j < order:
            continue
        if stored[0] <= j <= claim:
            assert all(r[k] == "True" for k in ("internal", "roster", "pending", "custodian", "assigned"))
            assert all(r[k] == "False" for k in ("follower", "controlled", "following", "together"))
            assert r["slots"] == r["master"] == 0 and r["contracts"] == 1 and r["order"] == "None"
            assert not r["phase"].startswith("act-")
        else:
            assert all(r[k] == "False" for k in ("internal", "roster", "pending", "custodian", "assigned"))
            assert all(r[k] == "True" for k in ("follower", "controlled", "together"))
            assert r["master"] == owner and r["slots"] == r["cost"] and r["contracts"] == 0
            if j == returned:
                assert r["order"] == "Follow" and r["following"] == "True"
            else:
                assert r["order"] == "Stay"
    print("pet first stable, claim, returned, Stay at ms", [case[j]["ms"] for j in (stored[0], claim, returned, again)])


def check(meta):
    assert meta["args"]["probe"] == "Dispatch" and meta["args"]["world"] == "empty"
    assert len(meta["boots"]) == 1
    boot, = meta["boots"]
    assert boot["audited"] and not boot["save"] and not boot.get("badDispatch")
    if not boot.get("dispatch"):
        print("NO DISPATCH EVIDENCE", meta["args"]["label"], meta.get("stop"))
        return False
    lines = list(boot["dispatch"])
    final = lines[-1].startswith("summary\t")
    if meta["success"]:
        # Core.Kill(false) shuts down then terminates its own process on Windows.
        assert boot["exit"] == 0xffffffff and not boot.get("forced") and final
    else:
        print("INCOMPLETE, no pass", meta.get("stop"))
    if final:
        people, polls, lost, brains = map(int, lines.pop().split("\t")[1:])
        assert people == len(expected) and lost == 0 and polls >= 2
    else:
        people, lost = len(expected), "unknown"
        polls = sum(r.split("\t")[1:3] == ["poll", "0"] for r in lines)
        brains = len({r.split("\t")[6] for r in lines if r.split("\t")[5] != "-"})
    detailed = len(lines[0].split("\t")) == len(fields) + len(extended)
    if not detailed:
        assert meta["args"]["label"] == "lw61"
    events = [row(fields + (extended if detailed else []), line.split("\t")) for line in lines]
    assert len([r for r in events if r["phase"] == "admit"]) == people
    assert {r["actor"] for r in events} == set(range(people))
    assert {r["identity"] for r in events if r["shell"] != "-"} == set(range(brains))
    print(meta["args"]["label"], "admitted", people, "polls", polls, "lost", lost, "brain objects", brains)
    owners = {}
    sessions = {}
    errors = Counter()
    for i, kind in enumerate(expected):
        case = [r for r in events if r["actor"] == i]
        assert case[0]["phase"] == "admit" and (not final or case[-1]["phase"] == "end")
        assert all(r["kind"] == kind for r in case)
        assert len([r for r in case if r["phase"] == "poll"]) == polls
        assert [r["actor"] for r in case if r["phase"] == "armed"] == ([i] if 6 <= i < 12 else [])
        for r in case:
            if detailed:
                assert r["participant"] == str(r["session"] >= 0)
                if r["session"] >= 0:
                    assert sessions.setdefault(r["session"], i) == i
                    assert 6 <= i < 12 and r["group"] > 0 and r["logical"] == r["ticks"]
                else:
                    assert r["group"] == -1 and r["logical"] == 0 and r["turn"] == "False"
            if r["identity"] >= 0:
                assert owners.setdefault(r["identity"], i) == i
            if r["stale"]:
                errors["displacedTimer"] += 1
            if r["routine"] == "True" and r["identity"] >= 0:
                errors["routineAndShell"] += 1
        actions = [r for r in case if r["phase"].startswith("act-")]
        elapsed = Counter()
        changes = []
        for a, b in zip(case, case[1:]):
            assert b["ms"] >= a["ms"]
            if a["identity"] != b["identity"]:
                changes.append((a["phase"], b["phase"], a["shell"], b["shell"]))
            if a["participant"] != b["participant"]:
                continue  # do not subtract across a change of clock
            if detailed and (a["session"], a["group"]) != (b["session"], b["group"]):
                continue
            if a["deleted"] == "True" or b["deleted"] == "True" or b["alive"] == "False":
                continue
            change = b["ticks"] - a["ticks"]
            if change < 0:
                errors["clockRegressed"] += 1
                continue
            elapsed["turn" if b["participant"] == "True" else "wall"] += change
        for r in actions:
            if r["current"] != "True" or r["clockOwner"] != "True" or r["phase"] != "act-native":
                errors["wrongOwner"] += 1
            if detailed and r["participant"] == "True" and r["turn"] != "True":
                errors["outOfTurn"] += 1
        if detailed:
            if 6 <= i < 12 and not any(r["participant"] == "True" for r in actions):
                errors["unexercisedTurn"] += 1
            if i == 12 and (actions or any(r["active"] == "True" for r in case)):
                errors["inactiveControl"] += 1
            if i in (13, 14, 15, 16, 17) and not actions:
                errors["unexercisedControl"] += 1
            if i in (14, 15):
                for change in [r for r in case if r["phase"] == "after"]:
                    if not any(r["identity"] == change["identity"] for r in actions):
                        errors["unexercisedChange"] += 1
                if meta["args"].get("sectors"):
                    replacements = [r for r in case if r["phase"] == "after"]
                    inactive, active = replacements
                    wake = next(r for r in case if r["phase"] == "wake")
                    assert wake["identity"] == inactive["identity"]
                    assert inactive["active"] == inactive["running"] == "False"
                    assert active["active"] == active["running"] == wake["active"] == wake["running"] == "True"
                    quiet = case[case.index(inactive):case.index(wake)]
                    assert quiet and all(r["running"] == "False" and r["active"] == "False" and
                                         not r["phase"].startswith("act-") for r in quiet)
                    print("sleeping switch", i, len(quiet), "observations, served after wake and active switch",
                          [sum(a["identity"] == r["identity"] for a in actions) for r in replacements])
            if i == 15:
                assert [r["shell"] for r in case if r["phase"] == "wake"] == ["MageAI", "MeleeAI"]
            if i == 16:
                custody(case)
        if i in (14, 15):
            want = ["OmniAI"] * 3 if i == 14 else ["MeleeAI", "MageAI", "MeleeAI"]
            if changes != [("before", "after", a, b) for a, b in zip(want, want[1:])]:
                errors["controllerSwitch"] += 1
        if i == 16 and not detailed:
            order, = [r for r in case if r["phase"] == "ordered"]
            if any(r["controlled"] != "True" or r["master"] != order["master"] or r["order"] != "Stay"
                   for r in case[case.index(order):]):
                errors["lostOrder"] += 1
        times_seen = [r["ms"] for r in actions]
        gap = times([b-a for a, b in zip(times_seen, times_seen[1:])])
        observed = Counter(r["participant"] for r in actions)
        targets = {r["target"] for r in case if r["target"] != -1}
        engaged = sum(r["out"] > 0 or r["inc"] > 0 for r in case)
        inactive = sum(r["active"] == "False" for r in actions)
        print(i, kind, case[0]["shell"], "decisions by participant", dict(observed),
              "inactive", inactive, "logical ms", {k: round(t / 10000, 1) for k, t in elapsed.items()},
              "wall gap max", gap.get("p100"), "targets", sorted(targets), "aggression rows", engaged,
              "hp", (case[0]["hp"], min(r["hp"] for r in case), case[-1]["hp"]), "alive", case[-1]["alive"],
              "spells", sorted({r["spell"] for r in case if r["spell"] != "-"}), "switches", changes)
    print("violations", dict(errors), "complete", meta["success"] and final)
    return meta["success"] and final and not errors


if __name__ == "__main__":
    sys.exit(0 if all([check(read(p)) for p in sys.argv[1:]]) else 1)
