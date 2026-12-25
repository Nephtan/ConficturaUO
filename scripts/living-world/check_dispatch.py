"""Controller trace. Independent admissions supply the denominator, including never-served actors."""
from collections import Counter
import sys

from check_scale import read, row
from check_town import times

fields = ("ms phase actor kind request shell identity running stale current routine participant clockOwner ticks "
          "deleted alive hp maximum mana controlled master order team target spell active x y z out inc summoned").split()
side = "Ratman RatmanArcher RatmanMage Lizardman LizardmanArcher OrcishMage".split()
expected = side * 2 + ["HeadlessOne", "Healer", "AITester", "Ratman", "Cat", "HeadlessOne"]


def check(meta):
    assert meta["args"]["probe"] == "Dispatch" and meta["args"]["world"] == "empty"
    assert meta["success"] and len(meta["boots"]) == 1
    boot, = meta["boots"]
    # Core.Kill(false) shuts down then terminates its own process on Windows.
    assert boot["exit"] == 0xffffffff and boot["audited"] and not boot.get("forced") and not boot["save"]
    lines = boot["dispatch"]
    people, polls, lost, brains = map(int, lines[-1].split("\t")[1:])
    assert people == len(expected) and lost == 0 and polls >= 2
    events = [row(fields, line.split("\t")) for line in lines[:-1]]
    assert len([r for r in events if r["phase"] == "admit"]) == people
    assert {r["identity"] for r in events if r["shell"] != "-"} == set(range(brains))
    print(meta["args"]["label"], "admitted", people, "polls", polls, "lost", lost, "brain objects", brains)
    owners = {}
    errors = Counter()
    for i, kind in enumerate(expected):
        case = [r for r in events if r["actor"] == i]
        assert case[0]["phase"] == "admit" and case[-1]["phase"] == "end"
        assert all(r["kind"] == kind for r in case)
        assert len([r for r in case if r["phase"] == "poll"]) == polls
        assert [r["actor"] for r in case if r["phase"] == "armed"] == ([i] if 6 <= i < 12 else [])
        for r in case:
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
        if i in (14, 15):
            want = ["OmniAI"] * 3 if i == 14 else ["MeleeAI", "MageAI", "MeleeAI"]
            if changes != [("before", "after", a, b) for a, b in zip(want, want[1:])]:
                errors["controllerSwitch"] += 1
        if i == 16:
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
    print("violations", dict(errors))
    return not errors


if __name__ == "__main__":
    sys.exit(0 if all([check(read(p)) for p in sys.argv[1:]]) else 1)
