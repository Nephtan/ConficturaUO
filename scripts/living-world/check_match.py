"""Verify sibling edges and analyse each arm as its own continuation. Never sum across siblings."""
from collections import Counter
import sys

import check_machine
import check_scale
from check_scale import read, row, people
import rung_summary


def views(data):
    match = data["comparison"]
    parent = data["boots"][0]
    assert match["files"] == 43 and match["parent"] == parent["pair"]
    assigned = [0]
    if data["success"]:
        assert len(match["arms"]) == 2
    for arm in match["arms"]:
        assert arm["start"] == match["parent"]
        indices = arm["indices"]
        assigned.extend(indices)
        boots = [parent] + [data["boots"][i] for i in indices if i < len(data["boots"])]
        completed = "end" in arm
        if completed:
            assert len(boots) == data["args"]["periods"] + 2
            assert arm["end"] == boots[-2]["pair"] and not boots[-1]["save"]
        else:
            assert not data["success"]
        view = dict(data, boots=boots, success=completed)
        view.pop("comparison")
        if completed:
            view.pop("failure", None)
            view.pop("stop", None)
        yield arm["name"], view
    if data["success"]:
        assert assigned == list(range(len(data["boots"])))


def opening(view):
    return {r["id"]: r for line in view["boots"][1]["scale"] if line.startswith("actor\t0\t")
            for r in [row(people, line.split("\t"))]}


def check(data):
    if "comparison" not in data:
        print("Did not reach the first sibling", data.get("stop"))
        return False
    original = None
    for name, view in views(data):
        print("Arm", name)
        if not view["success"]:
            print("Incomplete", data.get("stop", data.get("failure")))
            continue
        assert check_machine.check(view) and check_scale.check(view)
        report = rung_summary.reduce(view)
        print("Hometowns", len(report.get("hometowns", {})), "including admission",
              report.get("byTrade", {}).get("all"))
        roster = opening(view)
        assert len(roster) == data["args"]["people"]
        if original is None:
            original = roster
        else:
            assert original.keys() == roster.keys()
            differences = Counter(k for i, r in roster.items() for k, v in r.items() if original[i][k] != v)
            print("Opening differences", dict(differences))
            assert not set(differences).intersection(check_scale.preserve + ["facet", "x", "y", "z", "alive",
                                                                           "gear", "lots"])
    return data["success"]


if __name__ == "__main__":
    if not all([check(read(path)) for path in sys.argv[1:]]):
        sys.exit(1)
