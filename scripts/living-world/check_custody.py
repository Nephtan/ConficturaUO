"""Recompute conservation and independently identify any unresolved changes in a cold crossing."""
from collections import Counter
import sys
from check_scale import read

actors = set("unknown clone player hire resident native".split())
other = {"world", "container", "native", "nativeInventory"}


def check(data):
    assert data["success"] and data["args"]["custody"] and len(data["boots"]) >= 2
    print(data["args"]["label"], data["source"][:10])
    if data["args"].get("origins"):
        for idx, boot in enumerate(data["boots"]):
            origin = boot["origins"]
            for kind in ("mobiles", "items"):
                entry = origin["index"][kind.title()]
                assert entry["records"] == origin["before"][kind]
                assert 0 < entry["used"] <= entry["types"] and entry["indexSlack"] >= 0
                assert origin["after"][kind] == boot["rows"][0][kind]
                if idx:
                    prior = data["boots"][idx-1]["rows"]
                    assert prior[-2]["kind"] == "end" and prior[-1]["kind"] == "saved"
                    assert entry["records"] == prior[-1 if data["args"].get("twice") else -2][kind]
                    print(kind, "change after native write", prior[-1][kind]-prior[-2][kind])
            print("indexed", idx, origin["index"], "startup", origin["counts"])
            print("protected", {k: origin["changed"][k] for k in origin["protectedChanges"]})
    for parent, child in zip(data["boots"], data["boots"][1:]):
        a = child["custody"]
        print(parent["arch"], "to", child["arch"], "sequence", parent["pair"].get("sequence"))
        totals, protected = Counter(), Counter()
        for name, changes in a["changed"].items():
            kind = "mobile-" if name in actors else "item-"
            for field, count in changes.items():
                assert count > 0
                totals[kind+field] += count
                if name not in other:
                    protected[name] += count
        assert totals == a["counts"] and protected == a["protectedChanges"]
        for kind in ("mobile", "item"):
            key = kind+"s"
            assert a["before"][key] == parent["rows"][-1][key]
            assert a["after"][key] == child["rows"][0][key]
            assert a["before"][key] - totals[kind+"-missing"] + totals[kind+"-added"] == a["after"][key]
        for boundary in ("before", "after"):
            c = a[boundary]["counts"]
            assert sum(c.get(name, 0) for name in actors) == a[boundary]["mobiles"]
            assert sum(c.get(name+"Inventory", 0) for name in actors) + sum(
                c.get(name, 0) for name in ("secured", "container", "world", "house", "missingRoot")
            ) == a[boundary]["items"]
            print(boundary, "unresolved", a[boundary]["unresolved"], "missingRoot", c.get("missingRoot", 0))
        print("structural field deltas", dict(totals))
        if "internal" in a:
            print("internal changes", a["internal"], "linked region counts",
                  [a[mark]["counts"].get("regionSpawners", 0) for mark in ("before", "after")])
        print("protected deltas", {k: a["changed"][k] for k in protected})
        for kind, values in a["commonTypes"].items():
            assert sum(n for _, n in values) <= totals[kind]
            print(kind, ", ".join(name.rpartition(".")[2]+" "+str(count) for name, count in values[:8]))


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        check(read(filename))
