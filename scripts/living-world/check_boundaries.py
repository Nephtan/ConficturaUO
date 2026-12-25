"""Reject a broken nest, player horse, clone saddle or pre/post-write reconciliation."""
from check_scale import read
import sys


def check(data):
    assert data["success"] and data["args"]["links"] and data["args"]["slots"]
    parent, child = data["boots"]
    print(data["args"]["label"], data["source"][:10], "second", parent.get("secondPause"))
    for b in (parent, child):
        for cut, r in b["links"].items():
            print(b["index"], cut, "exact", r["exact"], "originals", r["originals"], "bonds", r["bonds"],
                  "copy still attached", r["attached"], "contaminated", r["contaminated"], "over", r["over"])
    lost = child["expiry"]["missing"]
    counts = child["expiry"]["counts"]
    print("linked membership", child["linkChanges"])
    print("post-write", counts, lost)
    bags = child["custody"]["bags"]
    print("observed bags", bags)
    assert len(bags) == 4 and all(k.startswith("Server.Items.") and n > 0 for k, n in bags.items())
    for b in (parent, child):
        for cut, r in b["links"].items():
            if cut not in ("pulse", "end", "saved"):
                continue
            assert r["exact"] == r["members"] == 480 and r["nests"] == r["proxies"] == 16
            assert r["duplicates"] == r["foreign"] == 0
            assert r["copies"] == r["riders"] == r["originals"] == 66 and r["bonds"] == 5
            assert r["attached"] == r["contaminated"] == r["over"] == 0
    assert child["linkChanges"] == {"same": {"nest": 480, "ride": 66}, "missing": {}, "added": {}}
    assert set(lost) <= {"world", "container"} and counts["before"]-counts["after"] == sum(lost.values())
    assert counts.get("dueRoots", 0) == lost.get("world", 0)
    assert counts.get("withParent", 0) == lost.get("container", 0)
    assert not any(counts.get(key) for key in ("createdDuringSave", "newOnDisk", "lostAfterWrite", "indexRetyped"))
    if data["args"]["twice"]:
        assert counts["disk"] == counts["after"] and counts.get("absent", 0) == sum(lost.values())
        assert parent["pair"]["sequence"] == 2
    else:
        assert counts["disk"] == counts["before"]
        assert counts.get("returned", 0) == counts.get("sameParentAmount", 0) == sum(lost.values())


if __name__ == "__main__":
    for path in sys.argv[1:]:
        check(read(path))
