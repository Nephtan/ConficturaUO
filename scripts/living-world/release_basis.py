"""Reconcile retained operator, travel, clock, recovery and scheduling evidence without running a shard."""
from collections import Counter
import json
from pathlib import Path
import sys
import zipfile

import candidate_image as image
import release_paths as paths
import release_review as review


SELECTED = image.ROSTER
REPORT = review.SEALED / "m4-234-basis.json"
WRITER = "b21678a3e63e381b9bac40f34dc1244e3dd0e798"
CASES = {
    "11/banked-work-fp123": ("TownTrade", "WorkLots", "BankVisit"),
    "11/pooled-change-fp127": ("HuntLoot", "Errands", "TradeBook"),
    "08/staff-keeps-fp146": ("CloneCommands",),
    "08/keep-hire-fp147": ("CharacterClone", "Behavior"),
    "08/noble-visit-fp148": ("NobleSacrifice",),
    "09/fp149-rune-party": ("CompanionPassage", "Recall"),
    "09/fp159-book-party": ("CompanionPassage", "Recall"),
    "09/fp163-gate-distance": ("CompanionPassage", "Moongate"),
}


def earlier(key, pins):
    source = paths.EARLY / (key + ".json")
    data = source.read_bytes()
    pins[key] = image.digest(data)
    return json.loads(data.decode("utf-8-sig"))


def transfer(pins):
    # Hash the old source and sessions separately. Never run the old lab.
    archives, cases, files = {}, {}, {}
    checkpoints = {p.stem.split("-")[-1]:p for p in paths.EARLY.glob("??/checkpoint-*.json")}
    for key, names in CASES.items():
        result, (delta, inventory) = paths.retained(key, checkpoints, archives)
        data = earlier(key, pins)
        assert pins[key] == result["sha256"] and result["sessions"] == (3 if key.startswith("11/") else 1)
        if key.endswith("fp123"):
            assert [(x[0],x[1]) for x in data["transactions"]] == [
                ("Grant",1000),("Recovery",8),("Deposit",8),("Sale",8)]
            assert data["balances"] == [1008,8]
        elif key.endswith("fp148"):
            assert data["tithing"] == [30,30] and data["initialFees"] == data["closingFees"]
            assert len(data["initialFees"]) == 7 and data["result"] == "unchanged"
        selected = sorted(f for f in inventory if f.endswith(".cs") and Path(f).stem in names)
        assert sorted(Path(f).stem for f in selected) == sorted(names)
        result["paths"] = selected
        cases[key] = result
        with zipfile.ZipFile(delta) as archive:
            for name in selected:
                old = archive.read("TestShard/"+name)
                assert image.digest(old) == inventory[name]
                files[result["revision"],name] = old
    current = paths.objects((SELECTED.commit,p) for _,p in files)
    changes = {}
    for (revision,name),before in sorted(files.items()):
        oid,after = current[SELECTED.commit,name]
        a,b = paths.lines(before),paths.lines(after)
        mode = "same text" if a == b else "changed"
        if Path(name).stem == "CompanionPassage":
            guard = "Math.Abs(departure.Z - trip.Entrance.Z) > 16"
            assert a.count(guard) == 1 and b == a.replace(guard,"!ResidentPortal.ValidHeight(trip, departure)")
            mode = "only Crossed height test changed"
        changes.setdefault(revision,{})[name] = dict(archived=image.digest(before),current=oid,
                                                    currentSha256=image.digest(after),relation=mode)
    assert {Path(k).stem for d in changes.values() for k,v in d.items() if v["relation"]=="same text"} == {
        "CloneCommands","Recall","Moongate"}
    return dict(cases=cases,comparisons=changes,archives=len(archives),
                references=sum(t["sessions"] for t in cases.values()),
                meaning="Pre-overlay source files, normalizing the UTF-8 signature and CRLF only. "
                        "No credit for changed callers, eligibility, other types or dynamic state.")


def architecture(pins):
    pair = {}
    for tag,word in (("fp395","x86"),("fp396","x64")):
        row = earlier("11/paired-load-"+tag,pins)
        assert row["profile"] == word+"-dual" and row["logical"] == [0,2,4,6,8,10]
        assert row["strategy"] == ["dual","dual"] and row["point"]["intervals"] == 7
        first = row["start"]
        assert first["active"]==400 and first["clones"]==874
        pair[word] = dict(tag=tag,candidate=row["candidate"],opening=first,p95=row["loopAll"]["p95"],
                          privateMiB=row["point"]["peakPrivateMiB"],timings=row["timings"],
                          seconds=row["point"]["seconds"],mainMsPerSec=row["point"]["meanMainMsPerSec"])
    assert pair["x86"]["candidate"] == pair["x64"]["candidate"]
    assert pair["x86"]["opening"] == pair["x64"]["opening"]
    return pair


def planners(pins):
    trials = {}
    totals = Counter()
    for suffix,order in (("463",range(460,464)),("464",range(467,463,-1))):
        study = earlier("11/workers-through-fp"+suffix,pins)
        assert study["tags"] == [f"fp{v}" for v in order]
        assert len(study["arms"]) == 4
        for count,arm in enumerate(study["arms"]):
            key = "11/worker-" + arm["tag"]
            actual = earlier(key,pins)
            assert arm["tag"] == study["tags"][count] and key not in trials
            assert arm["hash"] == pins[key] and count == arm["workers"] == actual["mode"]
            assert arm["used"] == actual["used"] == arm["unresolved"] == actual["unresolved"] == 0
            assert arm["outcome"] == actual["status"]
            if count:
                totals.update(actual["status"])
            trials[key] = dict(workers=count,visitors=int(suffix=="464"),outcome=arm["outcome"],
                               used=actual["used"],candidate=actual["candidate"],
                               gameThreadMsPerSec=arm["cpu"]["main"],loopP95=arm["latency"]["p95"])
    assert totals == Counter(cold=80,sent=4,unknown=4) and len({r["candidate"] for r in trials.values()})==1
    return dict(trials=trials,cold=totals["cold"],submitted=totals["sent"],noRouteReturned=totals["unknown"],
                note="The four unknown responses are the four sent jobs. No worker result was used.")


def records(pins):
    fault = earlier("02/verified",pins)
    assert set(fault["faults"]) == {"torn","truncated","missing","stale","mix","wrong-id","wrong-serial","duplicate"}
    assert len(fault["receipts"]) == 4
    links = earlier("04/spawn-links-by6",pins)
    for trace in [*fault["receipts"],links]:
        name = trace["session"]
        assert Path(name).name == name and name not in (".","..")
        assert image.digest((paths.EARLY/"00"/name/"session.json").read_bytes()) == trace["receipt"]
    clock = earlier("03/a9-decision-report",pins)
    assert clock["evidence"] == "Evidence/03/a9-decisions.tsv"
    marks = image.digest((paths.EARLY/"03"/"a9-decisions.tsv").read_bytes())
    assert marks == clock["digest"]
    observed = {}
    for mode in ("wall","turn"):
        row = clock["observations"][mode]
        assert row["rows"] == 200 and row["unique"]["callback"] == 73
        observed[mode] = dict(setups=row["rows"],decisions=row["counts"],
                              unique=row["unique"],gaps=row["dispatchGaps"])
    return dict(clock=dict(candidate=clock["candidate"],marks=marks,observations=observed),
                custody=dict(candidate=fault["candidate"],faults=fault["faults"],recordedRuns=4),
                spawn=dict(candidate=links["candidate"],summary=links["summary"],session=links["receipt"]))


def writer():
    # Bind only the source of the earlier controls. The selected program is x64.
    same = {}
    for path in ("Data/System/Source", "Data/Scripts/Custom/Shardfolk/ResidentStore.cs",
                 "Data/Scripts/System/Misc/AutoSave.cs", "Data/Scripts/System/Misc/CrashGuard.cs",
                 "scripts/living-world/check_close.py", "scripts/living-world/CheckClose.cs.txt",
                 "scripts/living-world/CloseProbe.cs.txt"):
        old, new = review.git("rev-parse",WRITER+":"+path,SELECTED.commit+":"+path).decode().splitlines()
        assert old == new
        same[path] = old
    return dict(since=WRITER,objects=same,controls="M4-149. No replay or claim of an intercepted real exit.")


def report():
    pins = {}
    build,_,_ = image.inputs(SELECTED)
    assert build["data"] == SELECTED.tree and build["commit"] == SELECTED.commit
    assert build["zip"] == SELECTED.archive and build["exe"] == image.SHA
    return dict(package=SELECTED.archive,commit=SELECTED.commit,data=SELECTED.tree,program=image.SHA,
                earlierInputs=pins,history=records(pins),source=transfer(pins),earlierDual=architecture(pins),
                earlierPlanning=planners(pins),writer=writer(),certified=False,
                scope="Earlier reports and source comparisons. No new play, save, provider or production action.")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["--check"],["--record"]):
        raise SystemExit("Use --check with assertions enabled.")
    result = report()
    output = review.encoded(result)
    if sys.argv[1:] == ["--record"]:
        with REPORT.open("xb") as out:
            out.write(output)
    assert REPORT.read_bytes().replace(b"\r\n",b"\n") == output
    print("Release evidence basis", image.digest(output))
    print(len(result["earlierInputs"]), "historical artifacts,",result["source"]["references"],
          "travel, control and trade session references,",len(result["writer"]["objects"]),"writer paths")
