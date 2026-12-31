"""Read the sealed M4-90 stop. No launch, continuation or policy override."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import sys

import check_mixed_activity as activity
from check_first_step import chunks
from check_umbra import windows
import first_step
import lab
import mixed_town as mixed
import population_trial as trial
from step_publication import prefixes
import timer_delay
import umbra


def claims(boot):
    """Use acquisitions, not serials. Only a step after the latest redirect counts."""
    model = first_step.FirstStep(True)
    frames = []
    for i, (block, queue, seal) in enumerate(chunks(boot["town"], boot["queues"])):
        before = model.previous
        assert seal[2] == "0" and seal[-1] == "False"
        assert model.report(block, queue) == ("NORMAL" if i < 37 else "STOP")
        frames.append({c.number for c in model.claims.values()})
    assert len(frames) == 38 and model.stopped and model.error == "no eligible first step"
    assert not model.used and not model.wait and model.sequence == 25
    assert not set.intersection(*frames[25::3])
    age = {}
    active = {}
    for who, claim in model.claims.items():
        assert not claim.uncertain
        if claim.arrival >= 0:
            assert claim.goal == claim.here
            age[who] = queue[0] - claim.arrival
        else:
            assert before < claim.stepped <= queue[0]
            active[who] = queue[0] - claim.stepped
    assert age == {1333:1694, 1337:12475} and len(active) == 7 and max(active.values()) == 269
    print("Final step age in ms", active, "Arrival age in ms", age)


def closed():
    raw = gzip.decompress((lab.root / "docs/living-world/evidence/lw391.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "9bad89f1fb53075c4c8875340015f51b19507b3aef70a28fc2813609649e1877"
    data = json.loads(raw)
    assert data["head"] == data["source"] == "22ee7591413413f331a1bd75d2f09c1a366029d4"
    # Keep the consumed M4-67 registration independent of later launch policies.
    assert data["args"] == dict(trial.options(), label="lw391") and data["input"] == umbra.reference()["input"]
    assert data["failedStartup"] == "863087830a9cf239e5230423edada7bdc00579129e60ce62bc2f8348d6e3762e"
    assert data["firstStep"]["policy"] == "M4-67"
    assert data["firstStep"]["plan"] == dict(mixed.plan(),driver="af5bdf3aa6717b8b6695ad78440621364470ac9abc8daf470ab202b6ab0c6de0")
    assert all(data[k]["attempt"] == 1 and data[k]["study"] == "M4-67" for k in ("workBoundary","timerDelay"))
    assert data["workBoundary"]["seconds"] == 480
    assert data["registryProof"]["inputs"] == "995afc429ffb06a4bcbf27a08d9938eb3a32c320125d9b7520eec9343c9c7a47" and data["probes"]["UmbraGuard"] == "0f4e2307e06ab83ca43c09363c7295085557f8ed3264aa7012a7fd4c91046411"
    assert trial.fingerprint(data) == "f03667c9613a26a08ebb5312c0b4e28ebeb281531836ee31514d9c370bd32a65" and not data["success"]
    assert data["failure"] == "ValueError" and data["stop"] == "Stop or missing raw alarm"
    first, boot = data["boots"]
    assert first["verified"] == umbra.evidence(lab, first, first_step=True)
    assert first["stages"] == mixed.service(first, first_step=True) and not windows(first)
    assert first["writeReturned"] and first["pair"]["sequence"] == 1
    result = data["growth"]
    assert result["blockedAt"] == 1 and result["suspect"] and not result["custodyCredit"]
    assert result["originalIntact"] and result["unchangedOnDisk"] and result["unchangedLastImage"]
    assert result["beforeLoad"] == [result["finalHashes"]] and len(result["finalHashes"]) == 43
    assert not boot["writeReturned"] and "pair" not in boot and not boot["strategies"]
    assert all(r["healthy"] and not r["carry"] and not r["saves"] for r in boot["rows"])
    assert windows(boot) == [(3,37,"reserved",[1,3,5,6,9])] and list(umbra.alarms(boot)) == result["alarms"]
    assert [r["residents"] for r in boot["rows"][26::3]] == [1,5,5,10,10]
    assert boot["publications"][-1] == "38\tpulse\t194557\t194539\tSTOP\tTrue\t-\t0\t0\t0\t0\t2\tTrue"
    assert boot["guard"][-1].endswith("\treserved")
    # The host rejected the terminal row before it could update the list of accepted states.
    try:
        prefixes(boot, True)
    except ValueError as e:
        assert str(e) == data["stop"]
    else:
        raise AssertionError("Accepted the native stop")
    prefix = dict(boot)
    for key in ("queues","publications","guard","closedCounts"):
        prefix[key] = boot[key][:-1]
    prefix["town"] = boot["town"][:-(1 + int(boot["guard"][-1].split("\t")[10]))]
    assert prefixes(prefix) == boot["stepStates"] == ["NORMAL"] * 37
    claims(boot)
    proof = umbra.evidence(lab, boot, False)
    assert set(mixed.registration(boot, stopped=True)) == proof["people"].keys()
    stages = mixed.service(boot, stopped=True)
    assert [(r["count"],r["surveys"],r["served"]) for r in stages] == [(0,13,0),(1,13,1),(5,7,5),(10,5,10)]
    stream = umbra.rows(boot)
    assert Counter(r[3] for r in stream if r[1] == "lease") == dict(claim=25, renew=618, release=12, expire=4)
    assert sum(r[1] == "walk" for r in stream) == 547
    assert sum(r[1] == "leg" and r[3] == "arrived" for r in stream) == 12
    assert sum(r[1] == "act" for r in stream) == 826
    final = list(activity.samples(stream))[-1]
    assert final["mark"] == "pulse" and final["ms"] == 194539 and len(final["people"]) == 10
    _, bills, bank = activity.transfers(stream, set(), data["flow"]["articleAfterSale"])
    accounts = activity.reconcile({}, final["people"], bills, bank)
    assert len(bills) == 15 and sum(a["closingLiquid"] for a in accounts.values()) == 9901
    assert not any(a["earnedRevenue"] for a in accounts.values())
    assert sum((a["goldByKind"] for a in accounts.values()), Counter()) == dict(Grant=10000, Practice=24, Training=75)
    print("Stopped at ten, five surveys, no work save.", proof)
    print("Open timer sample", timer_delay.verify(boot, False))


if __name__ == "__main__":
    lab.require(__debug__ and sys.argv[1:] == ["--closed"], "Use --closed")
    closed()
