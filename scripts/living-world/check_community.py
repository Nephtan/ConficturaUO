"""Recheck the saved population and each observed service window without running a shard."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import sys

import lab
import mixed_town as mixed
import umbra
from check_mixed_activity import report


def replay(data):
    assert data["testPolicy"] == lab.TEST_POLICY and data["input"] == umbra.reference()["input"]
    assert data["source"] == data["head"] and not data["edits"]
    assert data["registryProof"]["inputs"] == "ec21180c76eae94793879bb4df2e3772f5c923f13cc6e6d744775e0d1f7d38eb"
    assert data["args"]["people"] == 25 and data["args"]["probe"] == "Town"
    boots = data["boots"]
    results = report(data)["windows"]
    for i, (boot, window) in enumerate(zip(boots,results,strict=True)):
        assert boot["index"] == i and boot["testPolicy"] == boot["firstStep"] == lab.TEST_POLICY
        assert boot["save"] == (i < 2) and not boot.get("forced") and boot["audited"] > 0
        assert boot["rawGrowth"] == list(umbra.alarms(boot))
        fresh = dict(boot)
        mixed.verified(fresh,boots[i-1] if i else None,first_step=True)
        assert fresh == boot
        if boot["save"]:
            assert boot["pair"]["sequence"] == i+1 and len(boot["savedHashes"]) == 43+23*i
        if i:
            assert boot["previous"] == boots[0]["pair"]
            assert boot["entryTickets"] == boots[i-1]["savedTickets"]
        print("Boot",i,"healthy marks",len(boot["rows"]),"growth",Counter(r["metric"] for r in boot["rawGrowth"]),
              "stages",[(r["count"],r["surveys"],r["eligible"],r["served"]) for r in boot["stages"]])
        for k in ("openingLiquid","closingLiquid","closingBank","earnedRevenue","paidCount","countsByKind",
                  "goldByKind","packedLots","coldItems","withoutPaidActivity","withoutPackedLotOrTrade"):
            if k in window:
                print(k,window[k])

    old, work = boots[:2]
    study = data["growth"]
    assert study["workClean"] and len(work["savedHashes"]) == 66
    assert study["finalHashes"] == work["savedHashes"]
    if data["success"]:
        assert len(boots) == 3 and study["coldFiles"] == 66
        assert study["beforeLoad"] == [old["savedHashes"],work["savedHashes"]]
        assert not boots[2]["writeReturned"] and work["homes"] == boots[2]["homes"]
    else:
        assert len(boots) == 2 and data["stop"] == "Insufficient continuation space"
        assert study["beforeLoad"] == [old["savedHashes"]] and study["originalIntact"]
        assert study["unchangedLastImage"] and study["suspect"] and not study["custodyCredit"]
    assert len(work["homes"]) == 25 and sum(results[1]["roleCounts"].values()) == 25
    rows = umbra.rows(work)
    for kind, col in (("act",3),("lease",3),("leg",3),("made",7),("journey",3)):
        print(kind,Counter(r[col] for r in rows if r[1]==kind))
    for n, district in enumerate(mixed.SITES):
        actors = {k for k,r in work["homes"].items() if int(r[0])//5 == n}
        assert len(actors) == 5
        decisions = Counter(r[2] for r in rows if r[1] == "act" and r[2] in actors)
        steps = sum(r[1]=="walk" and r[2] in actors and r[11:14]!=r[14:17] for r in rows)
        trips = Counter(r[3] for r in rows if r[1]=="leg" and r[2] in actors)
        print(district[1],len(decisions),sum(decisions.values()),steps,trips)
    return results


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    raw = gzip.decompress((lab.root / "docs/living-world/evidence/lw393.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "6948d05220f02335d889b6deae9c7b22e38928f453ede777aa4f5e1bdc3cea24"
    receipt = json.loads(raw)
    assert receipt["source"] == "f1dd368bd6f5a8b4c0e8dea0432b8b5a08e87a32"
    assert not receipt["success"] and receipt["testPolicy"] == "M4-95"
    result = replay(receipt)[1]
    work = receipt["boots"][1]
    assert result["actorsWithDecision"] == 25 and result["observedDecisions"] == 6583
    assert result["closingLiquid"] == 24598 and result["closingBank"] == 26
    assert result["paidCount"] == 23 and not result["packedLots"] and not result["earnedRevenue"]
    assert work["savedTickets"] == 54 and work["verified"]["owners"] == 464
    assert all(r["healthy"] == "True" and not r["carry"] for r in work["rows"])
    print("lw393 preserved. G2 work image verified at save. No G2 cold entry.")
