"""Reconcile client send and reply stamps with the main thread's waiting intervals."""
import math
import bisect
import gzip
import json
import hashlib
from pathlib import Path

import check_client_load as checker

EVIDENCE = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"
PINS = {
    439: "131aa7d62faa70a488459affef284c23ccb2398da2fb0606a747e17d61d05a60",
    434: "bebd789c86a0833e31f81a40ae3fe969a128a4869017874a30e9621e489f341d",
    435: "a5d41bad32f2c795b7a2d378febf3b87905cc6b1fd5fcb4c0cf790aa198e67e2",
    440: "d5fbb2169dd3f1d9e1cbd4c613d9a16213c52eb2b80281136c4a6c8d154b9b2e",
}


def pct(data, q=.95):
    vals = sorted(data)
    return round(vals[math.ceil(len(vals)*q)-1], 4) if vals else None


def examine(number, cutoff):
    raw = gzip.decompress((EVIDENCE/("lw%d.json.gz"%number)).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == PINS[number]
    case = json.loads(raw)
    assert case["success"] and case["args"]["label"] == "lw%d"%number
    boot = case["boots"][0]
    hz = boot["wave"]["hz"]
    unit = hz/1000
    trace = checker.rows(boot, "trace")
    loops = checker.read_loops(boot)
    marks = checker.timers(trace, hz, loops, number == 439)
    events, _, _ = checker.traffic(boot, trace, loops, marks)
    start = marks[1]["first"]
    finish = start+hz*220
    starts = [q[0] for q in loops]
    chosen = {i:q for i,q in enumerate(loops) if start <= q[0] and q[-1] <= finish}
    elapsed = [(q[-1]-q[0])/unit for q in chosen.values()]
    assert number == 439 or cutoff
    if not cutoff:
        cutoff = 1.1*sorted(elapsed)[math.ceil(.95*len(elapsed))-1]
    waits = {i:(q[1]-q[0])/unit for i,q in chosen.items()}
    early = sum(v>30 and chosen[i][0] < start+80*hz for i,v in waits.items())
    messages = [e for e in events if start <= e["sent"] < finish]
    asleep = []
    late = []
    busy = []
    for e in messages:
        sent = e["sent"]
        i = bisect.bisect_right(starts, sent)-1
        if i not in chosen:
            continue
        first, wake = loops[i][:2]
        if sent > wake:
            busy.append(e)
            continue
        # This measures the observed wait bracket, not kernel sleep or socket arrival.
        asleep.append(e)
        if sent-first > cutoff*unit:
            late.append(((wake-sent)/unit, e["roundTrip"], e["turn"]-i))
    due = [e for e in events if start <= e["requested"] < finish]
    slow = [e for e in due if e["dueToReply"] >= 150]
    overlaps = sum(any(m["first"]<e["response"] and m["last"]>e["requested"] for m in marks) for e in slow)
    assert len(busy)+len(asleep) <= len(messages) and all(lag>=0 for _,_,lag in late)
    print(number, "elapsed/limit", pct(elapsed),round(cutoff,5), "updates",len(chosen),
          "wait p95, >30ms before/after 80s",pct(waits.values()),early,sum(v>30 for v in waits.values())-early,
          "sent, in wait, after limit",len(messages),len(asleep),len(late),
          "residual p95/max, RTT p95/max",*[pct([r[k] for r in late],q) for k in (0,1) for q in (.95,1)],
          "answered by due scope",len(due),"due-to-reply p95/99/max",*[pct([e["dueToReply"] for e in due],q) for q in (.95,.99,1)],
          ">=150ms, callback overlaps",len(slow),overlaps)
    return cutoff


if __name__ == "__main__":
    assert __debug__
    limit = examine(439, None)
    for arm in (434,435,440):
        examine(arm, limit)
