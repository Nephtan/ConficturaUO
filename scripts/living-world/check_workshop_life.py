"""Compose staged script evidence only. No build, restoration, admission or gameplay."""
from contextlib import redirect_stdout
from copy import deepcopy
import gzip
from hashlib import sha256
from io import StringIO
import json
import sys
from unittest.mock import patch

import lab
import machine
import register
import timer_delay
import umbra
import umbra_life as life
import work_boundary
import work_first_town
import workshop_trial as trial
from check_life_cut import rejects
from check_seller_inputs import StopSource, diff, no_io
from check_native_town import sources
from check_work_timing import trial as clock

evidence = lab.root / "docs/living-world/evidence"
BASE = "5dde0d067fbf8ed60fa030302bb17096a985ddc5a79dcdeb499f023218c2527b"


def prior():
    raw = gzip.decompress((evidence/"lw312.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == BASE
    return json.loads(raw)


def prepare(args, meta, work, stop):
    with lab.exclusive(), patch.object(machine, "build", sources), patch.object(umbra, "install", stop), \
            patch.object(life, "priced_work", work), patch.object(lab, "restore", no_io), patch.object(lab, "launch", no_io):
        try:
            with redirect_stdout(StringIO()):
                lab.prepare(meta, args)
        except StopSource:
            assert not any((lab.stage/name).exists() for name in ("Saves","ConficturaServer.exe","_imagex86"))
        else:
            raise RuntimeError("Missed offline boundary")


def compose():
    # Use the existing source path through the point before observers are applied.
    assert __debug__
    lab.preflight()
    base = prior()
    targets = [trial.ORDERS.replace("WorkshopOrders.cs","TradeBook.cs"), trial.ORDERS]
    assert lab.git("rev-parse","HEAD:Data") == trial.TREE
    assert not lab.git("status","--porcelain","--","Data")
    assert lab.git("diff","--name-only",base["head"],"HEAD","--","Data").splitlines() == targets
    result = {}
    args, meta = umbra.enrollment(lab, life, bounded=True, sale=True, native=True)
    args.label = trial.LABEL

    def work(lab, meta, env):
        work_first_town.materialize(lab, meta)
        env["LW_WORK_FIRST"] = "1"

    def stop(lab, meta, env):
        before = {k: deepcopy(base[k]) for k in umbra.LOCK if k not in ("addressLimit","probes")}
        current = json.loads(json.dumps({k:meta[k] for k in before}))
        changes = diff(before, current)
        assert all(k == "dataTree" or k.endswith((".TradeBook",".WorkshopOrders")) or k == "workFirst.terms"
                   for k in changes), list(changes)
        files = {p:lab.sha(lab.safe(lab.stage/p)) for p in targets}
        assert files[trial.ORDERS] == meta["workFirst"]["terms"][1]
        text = (lab.stage/trial.ORDERS).read_text("utf-8-sig")
        result.update(files=files, changes=changes, observed=sha256(trial.witness(text).encode()).hexdigest())
        raise StopSource

    prepare(args, meta, work, stop)
    raw = (json.dumps(result, sort_keys=True, indent=2)+"\n").encode()
    digest = sha256(raw).hexdigest()
    assert trial.PIN == digest
    path = lab.scratch/"workshop-inputs.json"
    if path.exists():
        assert path.read_bytes() == raw
    else:
        with path.open("xb") as f:
            f.write(raw)
    print(digest, sorted(result["changes"]))


def clocks():
    stopped = prior()
    assert list(umbra.alarms(stopped["boots"][-1])) == [
        dict(metric="queue", end=29, stride=3, values=[832,835,836,843,1112])]
    rejects(life.limit, stopped)
    pulse = clock("pulse")
    assert timer_delay.verify(pulse, False)["unreturned"] == ["pulse"]
    rejects(lambda: timer_delay.verify(pulse, True, before_dequeue=True))
    edge = clock("partial")
    edge["workProof"] = work_boundary.verify(edge)
    edge["timingProof"] = timer_delay.verify(edge, True, before_dequeue=True)
    rejects(timer_delay.verify, edge, True)
    assert edge["timingProof"]["returned"] == edge["workProof"]["returned"] == 2
    # Read only the old admission/cold timer evidence. These reports were inside
    # callbacks. Never substitute either mode for an ordinary strict work stop.
    raw = gzip.decompress((evidence/"lw306.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "0e8ac2dec8fe4bd8ef64d4ca346030464eed8ff04b0ed9d534b69eb00c801546"
    vectors = {480: edge}
    for event in json.loads(raw)["boots"][::2]:
        seconds = event["workSeconds"]
        assert seconds in (6,8) and timer_delay.verify(event, True) == event["timingProof"]
        rejects(lambda: timer_delay.verify(event, True, before_dequeue=True))
        vectors[seconds] = dict(rows=event["rows"], timingProof=event["timingProof"], workProof=work_boundary.verify(event))
    return vectors


def history(meta, env, vectors):
    # Only structural vectors for the already verified edges. No world images or saved outcomes.
    env = dict(env, LW_ARCH="x86")
    for last in (3, 5):
        case = deepcopy(meta)
        for index in range(last+1):
            if index == 3:
                cut = dict(parent=dict(sequence=3), problems=0, charges=1, tools=1, ore=1,
                           possibleLink=False, reason="follow production")
                cut["continue"] = last == 5
                case["miningCut"] = cut
                rejects(life.limit, dict(case,stop="Growth of queue"))
                rejects(life.limit, dict(case,umbra=dict(suspect=True)))
                if last == 5:
                    for bad in (dict(charges=0),dict(tools=0),dict(ore=0),dict(possibleLink=True),
                                dict(problems=1),dict(parent=dict(sequence=2))):
                        rejects(life.limit, dict(case,miningCut=dict(cut,**bad)))
            mark = 3 if index < 3 else last
            life.ready(lab, case, index, mark)
            seconds = 6 if index == 0 else 8 if index == last else 480
            event = dict(index=index,save=index < last,batchSurplus=10)
            rejects(umbra.pin, case, dict(event), env, seconds+1)
            rejects(umbra.pin, case, dict(event), dict(env,LW_DELAY="0"), seconds)
            umbra.pin(case, event, env, seconds)
            event.update(vectors[seconds])
            event.update(verified=True,pair=dict(sequence=index+1))
            case["boots"].append(event)
            if index == 1:
                for bad in (dict(timingProof=None),dict(timingProof=dict(unreturned=["pulse"])),
                            dict(verified=False),dict(timed=False),dict(workProof=None)):
                    rejects(life.ready,lab,dict(case,boots=[case["boots"][0],dict(event,**bad)]),2,mark)
        rejects(life.ready, lab, case, last+1, last)


def check():
    assert __debug__
    lab.preflight()
    vectors = clocks()
    args, meta = umbra.enrollment(lab, life, timing=True, bounded=True, sale=True, native=True)
    assert args.label == "lw314" and args.people == 4 and args.roster == "umbra"
    assert (args.periods,args.seconds) == (2,480) and not any((args.return_window,args.pair_work,args.prepared_window))
    ref = umbra.reference()
    install = umbra.install
    result = {}

    def stop(lab, meta, env):
        # No executable in this check. Exercise the input guard with the expected flag.
        meta["addressLimit"] = ref["addressLimit"]
        life.verify_inputs(meta, ref)
        paths = ("args.label","args.periods","args.seconds","args.people","args.roster","args.return_window",
                 "args.pair_work","args.prepared_window","dataTree","nativeTown","workBoundary.study",
                 "workBoundary.attempt","workBoundary.seconds","workBoundary.original","saleWatch.input",
                 "timerDelay.study","timerDelay.attempt","workshop.input","coreInputs.Timer.cs","probes.Town",
                 "workFirst.terms","coldGap.TradeBook","livelihood.authorized","livelihood.prices")
        for path in paths:
            alt = deepcopy(meta)
            parts = path.split(".", 1)
            target = alt[parts[0]] if len(parts) == 2 else alt
            assert parts[-1] in target
            target[parts[-1]] = "unexpected"
            rejects(life.verify_inputs,alt,ref)
        for field in ("workshop","workBoundary","saleWatch","nativeTown","timerDelay"):
            rejects(life.verify_inputs,{k:v for k,v in meta.items() if k != field},ref)
        for field in ("window","workPair","nativeGate"):
            rejects(life.verify_inputs,dict(meta,**{field:{}}),ref)
        install(lab, meta, env)
        meta["registryProof"] = register.proof(lab)
        assert meta["probes"]["UmbraGuard"] == umbra.GUARD and meta["probes"]["Town"] == life.WITNESS
        assert meta["workBoundary"]["pins"] == work_boundary.TIMED
        assert meta["timerDelay"]["pins"] == dict(timer_delay.PINS,Timer=work_boundary.TIMED["Timer"])
        assert env["LW_DELAY"] == "1" and env["LW_RETURN_CUT"] == "0"
        timer = lab.stage/"Data/System/Source/Timer.cs"
        script = lab.stage/lab.SCRIPT/"LWSession.cs"
        for path, terms in ((timer, ("boundary(index,", "m_Queue.Dequeue()", "int slot = LWCount++",
                                     "t.OnTick();", "boundary(index + 1,", "LWDispatch[slot, 8]")),
                            (script, ("QueueAudit.Begin(", "Timer.LWReport(", "UmbraGuard.Record(",
                                      "UmbraGuard.BeforeWrite(", "World.Save("))):
            source = path.read_text("utf-8-sig")
            assert all(source.count(t) == 1 for t in terms)
            assert [source.index(t) for t in terms] == sorted(source.index(t) for t in terms)
        history(meta, env, vectors)
        result.update(rejectedInputs=len(paths)+8,registry=meta["registryProof"],pins=meta["workBoundary"]["pins"],
                      witness=meta["workshop"]["recorded"])
        raise StopSource

    prepare(args, meta, life.priced_work, stop)
    print("Offline only, no build, world or write", json.dumps(result,sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    else:
        assert sys.argv[1:] == ["--compose"]
        compose()
