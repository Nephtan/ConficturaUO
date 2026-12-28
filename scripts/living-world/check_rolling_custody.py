"""Prospective fourth work and read-only gate, with synthetic history and no native stage."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from check_bill_rotation import second_boot
from check_life_cut import rejects
from check_town import state
from work_window import TICKS, WINDOW, archive, replay
import lab
import market_cycle as cycle
import timer_delay
import umbra
import umbra_life as life
import work_boundary
import workshop_trial as study


def utc(seconds):
    return 50*WINDOW + seconds*TICKS


def stage(label):
    args, d = umbra.enrollment(lab, life, True, True, True, True, label)
    assert args.label == label and not (args.prepared_window or args.return_window or args.pair_work)
    d.update(dataTree=study.TREE, ironInputs=dict(termsHeld="synthetic"), registryProof=dict(files=6774))
    seller = life.registered_options(d, umbra.reference())
    d["workshop"]["recorded"] = seller["workshop"]["observed"]
    d["saleWatch"]["recorded"] = seller["recorded"]
    if label in (study.EVIDENCE_LABEL, study.REPLICA_LABEL):
        import deadline_evidence
        from check_work_timing import assembly
        assembly(d)
        pins = deadline_evidence.PINS
        assert d["timerDelay"]["pins"] == dict(timer_delay.PINS, Timer=pins["Timer"])
        assert d["workBoundary"]["pins"] == pins and d["coreInputs"]["Timer.cs"] == pins["Timer"]
    else:
        pins = work_boundary.TIMED
        d["timerDelay"]["pins"] = dict(timer_delay.PINS, Timer=pins["Timer"])
        d["workBoundary"]["pins"] = pins
        d["coreInputs"] = {"Timer.cs":pins["Timer"]}
    # The stage is synthetic. No simulated boot proves dispatch or world custody.
    root = Path("synthetic")
    hashes = {root/study.ORDERS: seller["workshop"]["observed"]}
    for k, v in (("LWTown.cs", life.WITNESS), ("LWUmbraGuard.cs", umbra.GUARD),
                 ("LWSession.cs", pins["Session"]), ("Mobiles/Base/ShopCatalog.cs", life.CATALOG[1])):
        hashes[root/lab.SCRIPT/k] = v
    after = {name: name for name in life.names}
    after["DailyLife.cs"] = seller["recorded"]
    for k, path in life.inputs(lab, root).items():
        hashes[path] = after[k]
    d["livelihood"].update(after=after, drivers={"work_window.py": study.READER})
    def digest(path):
        return lab.sha(path) if path in (lab.here/"work_window.py",lab.here/"deadline_evidence.py") else hashes[path]
    return d, SimpleNamespace(stage=root, SCRIPT=lab.SCRIPT, sha=digest, safe=lambda p:p, here=lab.here)


def saved(i, seconds, old, new):
    # (issued, folded) independently specifies every opening and closing.
    # Two old sales expire during the first return, then another on the next.
    start = utc(seconds)
    end = start + (480 if i else 6)*TICKS
    grant = [1, "Grant", 0, 0, 1, 1000, 0, utc(-4)]
    sales = [[n, "Sale", 10, n+60, 1, 1, 0, utc(at)]
             for n, at in enumerate((120, 285, 620, 7310, 7490, 7890), 2)]
    manifest = "m%d" % (i+1)
    book = dict(people={}, saved=end+1, reader=study.READER, manifest=manifest, sequence=i+1)
    town, seen = [], set()
    cuts = [("opening", start, old)]
    if i == 3:
        cuts.append(("pulse", utc(7380), (4, 1)))
    cuts.append(("end", end, new))
    for mark, stamp, (issued, folded) in cuts:
        town.append("0\tstamp\t%s\t%d" % (mark, stamp))
        if mark != "pulse":
            town.append("0\tgap-mode\t%s\t0\t0" % mark)
        for j, (job, specialty) in enumerate(umbra.CREW):
            actor = str(j+1)
            live = ([grant] if i or mark != "opening" else []) + (sales[folded:issued] if j == 0 else [])
            p = dict(request="lw-%d" % j, starts=[], live=live, total=archive(sales[:folded]) if j == 0 else {})
            book["people"][actor] = p
            fields = dict(kind="state", id=actor, mark=mark, request=p["request"], job=job,
                          specialty=specialty, receipts=len(live))
            town.append("\t".join(str(fields.get(field, 0)) for field in state))
            for index, ticket in enumerate(live):
                key = "\t".join(map(str, (0,"bill",actor,index,ticket[1],"Settled",*ticket[2:])))
                if key not in seen:
                    town.append(key)
                    seen.add(key)
    b = dict(town=town, index=i, verified=True, save=True, book=book, gapCut=0, prepared=False, defer=True,
             pair=dict(sequence=i+1, manifest=manifest), savedHashes=list(range(66)), imageDigest="i%d"%i,
             workSeconds=480 if i else 6, timed=True, timingProof=dict(synthetic=True), rows=[])
    if i:
        town.append("480000\tflush\t0\t1000")
        b["timingProof"]["beforeDequeue"] = True
        b["boundary"] = [480000, 1, 1, 1, 479999, 480000, 0, 1, 1]
        b["rows"] = [dict(kind="end", ms=480000, incoming=1, queue=1, breakCount=2),
                     dict(kind="saved", incoming=0, queue=1)]
    b["workProof"] = work_boundary.verify(b)
    return b


def close_book():
    # One complete prefix with six paid tickets, three of them folded.
    prefix = []
    old = (0,0)
    for i,(t,new) in enumerate(((-7,(0,0)), (10,(2,0)), (520,(3,0)), (7250,(5,2)), (7770,(6,3)))):
        prefix.append(saved(i,t,old,new))
        old = new
    cold = dict(index=5,save=False,writeReturned=False,workSeconds=8,
                town=saved(5,8260,old,old)["town"])
    assert study.cold_book(prefix+[cold]) == dict(live=7,archived=3,total=10)
    rows = cold["town"]
    a,b = [i for i,x in enumerate(rows) if x.startswith(("0\tbill\t1\t1\t","0\tbill\t1\t2\t"))]
    stale = next(x for x in prefix[3]["town"] if x.startswith("0\tbill\t1\t1\t"))
    assert stale != rows[a]
    for kind in ("stale","swap","late","wrong actor","duplicate","reordered"):
        bad = list(rows)
        if kind=="stale":
            bad[a] = stale
        if kind=="swap":
            bad[a],bad[b] = (bad[b].replace("bill\t1\t2","bill\t1\t1"),
                             bad[a].replace("bill\t1\t1","bill\t1\t2"))
        if kind=="late":
            bad.append(bad.pop(a))
        if kind=="wrong actor":
            bad[a] = bad[a].replace("bill\t1\t","bill\t2\t")
        if kind=="duplicate":
            bad[b] = bad[a]
        if kind=="reordered":
            bad[a],bad[b] = bad[b],bad[a]
        rejects(study.cold_book, prefix+[dict(cold,town=bad)])
    print("Ordered cold opening, seven live and three archived. Six equal-count faults blocked.")


def preflight(label="lw318"):
    d, fs = stage(label)
    clock = d["marketCycle"]
    def stamp(t):
        return [utc(t), t*1000, t*1000]
    env = {"LW_"+k:"1" for k in umbra.MODES}
    env.update(LW_OWNER="1", LW_RETURN_CUT="0", LW_PEOPLE="4", LW_ROSTER="umbra", LW_CYCLE="1",
               LW_TWICE="0", LW_STERILE="0", LW_WRITER="1", LW_LOCKED="1", LW_ARCH="x86", LW_DELAY="1")
    old = (0,0)
    for i, (t, new) in enumerate(((-7,(0,0)), (10,(2,0)), (520,(3,0)), (7250,(5,2)), (7770,(6,3)))):
        last = 3 if i < 3 else 5
        life.ready(fs, d, i, last)
        event = dict(index=i, save=True, batchSurplus=10)
        umbra.pin(d, event, env, 480 if i else 6)
        b = saved(i, t, old, new)
        d["boots"].append(b)
        assert len(replay(d["boots"])) == 4 + new[0]
        old = new
        if not i:
            d["umbra"]["admission"] = b["pair"]
            clock["anchor"] = stamp(0)
        if i == 2:
            d["umbra"]["workClean"] = True
            d["miningCut"] = dict(parent=b["pair"], reason="follow production", charges=1, tools=1,
                                  ore=1, possibleLink=False, problems=0, **{"continue":True})
            clock.update(parent=b["pair"], image=b["imageDigest"],
                         samples=[stamp(n) for n in range(1001,7202,10)])
    life.ready(fs, d, 5, 5)
    cold = dict(index=5, save=False, batchSurplus=10)
    umbra.pin(d, cold, env, 8)
    assert cold["timed"] and cold["workSeconds"] == 8 and not cold["prepared"]
    rejects(umbra.pin, d, dict(cold, save=True), env, 8)
    rejects(umbra.pin, d, cold, env, 480)
    rejects(life.ready, fs, dict(d, failure="AssertionError"), 5, 5)
    rejects(life.ready, fs, dict(d, rollingReader="other"), 5, 5)
    rejects(life.ready, fs, dict(d, args=dict(d["args"], label="lw317")), 5, 5)
    for index in (3,4):
        bad = deepcopy(d)
        bad["boots"][index]["book"]["reader"] = "other"
        rejects(life.ready, fs, bad, 5, 5)
        bad = deepcopy(d)
        bad["boots"][index]["verified"] = False
        rejects(life.ready, fs, bad, 5, 5)
    print("Synthetic G1-G5, two partial folds, fourth work and 8s read-only registration. Nine refusals.")
    if label in (study.EVIDENCE_LABEL, study.REPLICA_LABEL):
        rejects(life.ready, fs, dict(d, deadlineObserver="other"), 5, 5)
        rejects(life.ready, fs, {k:v for k,v in d.items() if k!="deadlineObserver"}, 5, 5)
        rejects(life.ready, fs, dict(d, workBoundary=dict(d["workBoundary"],pins=work_boundary.TIMED)), 5, 5)
        rejects(life.ready, fs, dict(d, args=dict(d["args"], label="lw318")), 5, 5)
        print("Wrong or absent observer, prior pins and spent label refused.")
    if label == study.REPLICA_LABEL:
        rejects(life.ready, fs, dict(d, replicationOf="other"), 5, 5)
        rejects(life.ready, fs, {k:v for k,v in d.items() if k!="replicationOf"}, 5, 5)
        rejects(life.ready, fs, dict(d, args=dict(d["args"], label=study.EVIDENCE_LABEL)), 5, 5)
        print("Unbound, wrong reference or original admission refused.")


def independent():
    """Only exercise the new registration. No world or saved image is used."""
    import gzip
    import hashlib
    import json
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw319.json.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == study.FIRST_LIFE
    original = json.loads(raw)
    assert original["success"] and study.registration(original) == (study.EVIDENCE_LABEL, study.EVIDENCE_STUDY)
    assert study.candidate(original) == study.FROZEN
    rejects(study.same_candidate, original)
    # Use only the old input manifest and new synthetic driver tags for comparison.
    args, new = umbra.enrollment(lab, life, True, True, True, True, study.REPLICA_LABEL)
    assert new["boots"] == [] and not new["success"] and not args.reuse_register
    d = dict(original, **new)
    d["livelihood"] = {**original["livelihood"], **new["livelihood"]}
    study.same_candidate(d)
    for key in ("register", "dataTree", "input", "hostProfile", "probes", "coreInputs"):
        rejects(study.same_candidate, dict(d, **{key:"different"}))
    rejects(study.same_candidate, dict(d, registryProof=dict(d["registryProof"], inputs="different")))
    rejects(study.same_candidate, dict(d, args=dict(d["args"], people=5)))
    rejects(study.same_candidate, dict(d, livelihood=dict(d["livelihood"], prices={})))
    print("Independent input identity", study.FROZEN, "prior run and nine changed inputs refused")
    preflight(study.REPLICA_LABEL)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    second_boot()
    preflight(study.EVIDENCE_LABEL)
    close_book()
