"""Offline checks for the one full-world Owner registration. No game or network activity."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile

import observer_policy as policy
from observer_records import Journal, Pilot
import owner_world as world
from check_observer import BASE, EXTERNAL, KEY, TAG, io, refuses


def model():
    base = replace(BASE, handles=438, private=530894848, virtual=847564800)
    facts = {k:True for k in policy.REQUIRED}
    small = policy.Observer(KEY)
    assert small.pulse(KEY, 0, base, None, facts).why == ("process-budget",)
    for field in ["private", "virtual", "threads"]:
        limit = 48 if field == "threads" else 1792*policy.MIB
        for value in [limit-1, limit]:
            check = world.OwnerEnvelope(KEY)
            state = check.pulse(KEY, 0, replace(base, **{field:value}), None, facts)
            assert state.why == (("process-budget",) if value == limit else ())
    for stride in (1, 3):
        for target in ("handles", "timers", "waiting", "routes", "reserved"):
            guard = world.OwnerEnvelope(KEY)
            origin = int(target in ("waiting", "routes", "reserved"))
            n = 4*stride+origin
            for i in range(n+1):
                step = max(0, (i-origin)//stride)
                meter = replace(base, ms=i*5000, handles=438+(step if target == "handles" else 0),
                                queue=step if target == "timers" else 0)
                town = tuple(step if target == x else 0 for x in ("waiting","routes","reserved"))
                result = guard.pulse(KEY, i, meter, town if i else None, facts)
                assert result.why == ((target,) if i == n else ()), (target, stride, i, result)
    print("Both growth strides stop on all five metrics. Full-world limits checked. Britain limits unchanged.")


def roster(folder):
    for i, count in enumerate([1491, 1, 1490, 1492]):
        ledger = Journal(folder/str(i), TAG)
        try:
            stream = world.OwnerStream(ledger, Pilot(ledger, None), KEY)
            def feed(kind, raw):
                stream.feed(kind, 100001, raw, EXTERNAL, lambda:100005, [1, 0, 0])
            feed("configured","1")
            for bad in ("0,800483,66993", "1505,800483,66993", "1490,788860,66520"):
                with refuses("owner-world"):
                    feed("setup", bad+",11,12,13,14")
            feed("setup","1490,800483,66993,11,12,13,14")
            row = [0,100000,438,24,530894848,847564800,3,0,0,0,
                   0,0,6432143,432134,6,5,3212321,0,0,0,0,-1,0,0,0,20000,count,4,1,800483,66993]
            pulse = " ".join(map(str,row))+"||||"+io(0,100000)+"|"
            if count == 1491:
                feed("pulse",pulse)
                assert stream.started and stream.terminal()["disabled"] == 1490
            else:
                with refuses("pulse-stop"):
                    feed("pulse",pulse)
                assert stream.model.stop.why == ("roster",)
        finally:
            ledger.stream.close()
    print("Missing, extra, wrong world and mismatched slot counts rejected.")


def fixtures(folder):
    # No real files in adversarial controls.
    root = folder/"fixture"
    for key in world.PAYLOAD:
        dest = root/"Saves"/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(b"x")
    stage = root/"Saves"
    sample = world.inventory(stage,False)
    for name in ("Accounts", "ChatBeta8"):
        extra = stage/name
        extra.mkdir()
        with refuses("not-unpaired-legacy-world"):
            world.check_copy(stage,sample)
        extra.rmdir()
    (stage/"Mobiles/Mobiles.bin").write_bytes(b"y")
    with refuses("changed-world-copy"):
        world.check_copy(stage,sample)
    (root/"ShardfolkState").mkdir()
    with refuses("not-unpaired-legacy-world"):
        world.inventory(stage,False)
    orig = world.inventory(world.SOURCE,True)
    world.check_indices(world.SOURCE)
    assert orig == world.inventory(world.SOURCE,True)
    print("Matched 11 original world files and all indexes. No credential or chat file read.")


if __name__ == "__main__":
    assert __debug__ and sys.dont_write_bytecode and sys.argv[1:] == ["--offline"]
    model()
    with tempfile.TemporaryDirectory() as folder:
        roster(Path(folder))
        fixtures(Path(folder))
