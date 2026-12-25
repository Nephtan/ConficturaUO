"""Identity and provenance gate. Do not substitute it for the fixed-count verdict."""
import sys
from collections import Counter
from check_scale import read


def check(data):
    assert data["success"] and data["args"]["links"] and data["args"]["slots"]
    parent, child = data["boots"]
    assert parent["siteMap"] == child["siteMap"]
    original = parent["links"]["loaded"]
    assert original["nests"] == 16 and original["members"] == 480
    assert original["originals"] == 66 and original["bonds"] == 5
    assert parent["lineage"]["loaded"]["kinds"] == {"RatmanNest": 8, "LizardmanNest": 8}
    assert parent["lineage"]["loaded"]["sources"] == {"unattached": 16}
    for boot in (parent, child):
        assert list(boot["links"]) == list(boot["lineage"])
        for cut, r in boot["links"].items():
            frame = boot["lineage"][cut]
            print(boot["index"], cut, frame["kinds"], frame["sources"], "issues", frame["issues"],
                  "vs original", frame["baseline"], "vs prior", frame["previous"])
            assert not frame["issues"] and "unverified" not in frame["sources"]
            assert r["proxies"] == r["nests"] == sum(frame["kinds"].values()) == sum(frame["sources"].values())
            assert r["duplicates"] == r["foreign"] == 0
            assert r["copies"] == r["riders"] == r["originals"] == 66 and r["bonds"] == 5
            # Pin the exact pre-repair fixture. Even a single residual copy after startup fails.
            if boot is parent and cut == "loaded":
                assert r["attached"] == r["contaminated"] == 66 and r["over"] == 3
            else:
                assert r["attached"] == r["contaminated"] == r["over"] == 0
            for compare in ("baseline", "previous"):
                x = frame[compare]
                assert x["lost"] == [0, 0, 0] and not x["newRides"]
                assert set(x["additions"]) <= {"authored"}
                assert set(x["growth"]) <= {"newXML", "existingXML"}
            x = frame["baseline"]
            assert r["nests"] == 16 + sum(x["additions"].values())
            assert r["members"] == 480 + sum(x["growth"].values())
            if cut in ("pulse", "end", "saved"):
                assert r["exact"] == r["members"]
            else:
                assert r["exact"] == 0
            if cut in ("loaded", "started", "saved"):
                assert not frame["previous"]["additions"] and not frame["previous"]["growth"]
    crossed = child["linkChanges"]
    assert not crossed["missing"] and crossed["same"] == {"nest": parent["links"]["saved"]["members"], "ride": 66}
    assert Counter(crossed["added"]) == Counter(nest=child["links"]["pulse"]["members"]-crossed["same"]["nest"])
    print("All original and intervening tuples accounted for, additions with positive provenance only")


if __name__ == "__main__":
    for path in sys.argv[1:]:
        check(read(path))
