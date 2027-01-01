"""M4-211. Compare observed player service without modifying the earlier measurement contract."""
from collections import Counter
import gzip
import json
import sys

import check_qualified as q
from check_wake import EVIDENCE, PINS
from world_store import sha, encode

SEALED = "7484152feab5fb34823a4063bfff88c4c5466d30d15be8ee54b02066654b87a6"
RESULT = EVIDENCE/"m4-211-response.json"


def sample(label, pin, program):
    path = EVIDENCE/(label+".json.gz")
    raw = gzip.decompress(path.read_bytes())
    assert sha(raw) == pin
    record = json.loads(raw)
    assert record["success"] and record["args"]["label"] == label
    event = record["boots"][0]
    wave = event["wave"]
    hz = wave["hz"]
    log = q.history.rows(event, "trace")
    if program:
        assert record["parentUnchanged"] and record["retired"]
        scope = q.verify(record)
        assert json.loads(encode(scope)) == record["outcome"]
        edges = q.edges(event)
        marks = q.timers(log, hz, edges)
        _, phases = q.roads(log, edges, hz)
        metric = "interval"
    else:
        assert record["waveClosed"]
        scope = record["waveResult"]
        loops = q.history.read_loops(event)
        marks = q.history.timers(log, hz, loops, label=="lw439")
        for m in marks:
            m["observed"] = m["first"] + round(m["drain"]*hz/1000)
        metric = "update"
    actions,logins,visits = q.client_clock(event, log, marks)
    start = marks[1]["first"]
    end = start+220*hz
    run = wave["runs"][1]
    assert run["entered"] < start and run["stop"] >= end
    due = [a for a in actions if start <= a["requested"] < end]
    sent = [a for a in actions if start <= a["sent"] < end]
    demand = q.history.demand(run, actions, start, end)
    assert demand == (scope["common"]["demand"] if program else scope["commonDemand"])
    assert sum(v["answered"] for v in demand.values()) == len(due)

    def overlaps(left, right):
        return [m["number"] for m in marks if left < m["last"] and right > m["first"]]

    moves = []
    for index in range(3):
        count = Counter(a["accepted"] for a in due if a["seat"]==index and a["kind"]=="move")
        moves.append([count[k] for k in (2,1,0)])
    slow = [a for a in due if a["dueToReply"] >= 150]
    outside = [a for a in due if not overlaps(a["requested"],a["response"])]
    result = dict(raw=pin, actualSecondVisitSeconds=round((run["stop"]-run["entered"])/hz,4),
                  data=record["dataTree"],scheduled=demand, logins=q.describe(logins),
                  movementStepTurnRefusal=moves, warmMs={k:scope["warm"][k] for k in ("callback",metric,"drain")},
                  elapsed=scope["common"][metric], dueMs=q.describe(a["dueToReply"] for a in due),
                  outsideCallbackMs=q.describe(a["dueToReply"] for a in outside),
                  slow=len(slow), callbackIntersections=sum(bool(overlaps(a["requested"],a["response"])) for a in slow),
                  roundTripMs={k:q.describe(a["roundTrip"] for a in sent if a["kind"]==k)
                               for k in q.peer_visit.RATES})
    if not program:
        return result
    assert len(slow)==scope["common"]["slow"] and result["dueMs"]==scope["common"]["clients"]["all"]["dueToReply"]
    result["skipped"] = [[seat,kind,overlaps(when,late)] for seat,kind,when,late in run["late"] if start<=when<end]
    result["peak"] = [max(marks, key=lambda entry:entry[k])["number"] for k in ("callback","interval","drain")]
    result["first"] = {k:marks[0][k] for k in ("callback","interval","drain")}
    result["seats"] = scope["steps"]
    result["pressure"] = scope["resources"]
    result["callbackSamples"] = sum(any(m["first"]<=s[0]<=m["last"] for s in event["commitSamples"]) for m in marks)
    result["virtualMiB"] = round(max(r["virtual"] for r in event["rows"])/2**20,3)
    result["roadBacklog"] = []
    for minute in range(5):
        values = [p[-1] for p in phases if minute*60 <= (p[1]-edges[0])/hz < (minute+1)*60]
        assert values
        result["roadBacklog"].append([len(values),min(values),q.describe(values)["p50"],max(values),values[-1]])
    census = [[r[1],*map(int,r[4:])] for r in log if r[0]=="roster"]
    assert [a[0] for a in census]==["start","opening","logged","end"] and all(
        a[1:4]==[400,1504,1504] for a in census)
    assert all(s["observed"]==s["step"] for s in scope["steps"])
    result["roster"] = census
    result["roads"] = scope["roads"]
    result["activations"] = scope["activations"]
    result["locality"] = scope["observations"][0]
    result["forms"] = [item["closed"]["forms"] for item in record["boots"]]
    result["parent"] = record["installed"]["checkpoint"]
    result["after"] = record["after"]["active"]
    return result


def inspect():
    arms={"lw%d"%n:sample("lw%d"%n, pin, False) for n,pin in PINS.items()}
    arms["lw454"]=sample("lw454",SEALED,True)
    return dict(arms=arms,seconds=220,program=q.image.SHA,package=q.image.RECOVERY.archive,
                units="milliseconds except seconds, counts, sizes and explicit rates",
                source="lw454 uses completed script boundaries. Earlier records use core loop boundaries.",
                intervalIncludesWait=True, matchedInputsAcrossAllArms=False,releaseCertification=False)


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in (["--write"],["--check"]):
        raise SystemExit("--write once or --check")
    data=inspect()
    raw=(json.dumps(data,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode("utf8")
    if sys.argv[1]=="--write":
        with RESULT.open("xb") as dest:
            dest.write(raw)
    assert RESULT.read_bytes()==raw
    for name,a in data["arms"].items():
        print(name,a["warmMs"]["callback"]["p95"],a["elapsed"]["p95"],a["roundTripMs"]["ping"]["p95"],
              a["dueMs"]["n"],a["dueMs"]["p95"],a["outsideCallbackMs"]["p95"],a["callbackIntersections"],a["slow"])
    print(sha(raw))
