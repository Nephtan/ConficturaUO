"""One G3 return on native clocks, anchored to admission so work ages out during play."""
import hashlib
from pathlib import Path
import time

from umbra import require
from work_window import TICKS, elapsed, snapshot

TARGET = 7_201_000
DRIVER = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def plan():
    return dict(driver=DRIVER, anchor=1, after=3, targetMs=TARGET, prepared=False)


def admission(meta):
    m = meta["marketCycle"]
    require(m["plan"] == plan() and not meta.get("failure") and not meta.get("stop") and
            not meta["umbra"].get("suspect"), "Closed market cycle")
    first = meta["boots"][0]
    require(first["verified"] and first["pair"]["sequence"] == 1 and
            first["pair"]["manifest"] == meta["umbra"]["admission"]["manifest"] and
            first["book"]["saved"] <= m["anchor"][0] <= first["book"]["saved"] + 90*TICKS,
            "Unverified admission clock")
    return m


def anchor(lab, meta):
    m = meta["marketCycle"]
    require(len(meta["boots"]) == 1 and set(m) == {"plan"}, "Repeated admission clock")
    m["anchor"] = snapshot(lab)
    admission(meta)


def history(meta):
    m = admission(meta)
    boots = meta["boots"]
    require(len(boots) >= 3 and meta["miningCut"]["continue"] and meta["umbra"]["workClean"]
            and all(b["save"] and b["verified"] and b["pair"]["sequence"] == i+1 and
                    not b["prepared"] and not b["gapCut"] and not b.get("incomplete") and
                    b["book"]["manifest"] == b["pair"]["manifest"] for i, b in enumerate(boots[:3]))
            and meta["miningCut"]["parent"] == boots[2]["pair"] == m["parent"]
            and m["image"] == boots[2]["imageDigest"] and len(boots[2]["savedHashes"]) == 66,
            "Wrong market parent")
    stamps = m["samples"]
    require(stamps and boots[2]["book"]["saved"] <= stamps[0][0] <= boots[2]["book"]["saved"]+90*TICKS,
            "Late or missing market close")
    first = m["anchor"]
    require(960_000 <= elapsed(first, stamps[0]) <= 1_600_000, "Unexpected first block")
    for a, b in zip(stamps, stamps[1:]):
        require(elapsed(first, a) < TARGET and 0 < elapsed(a, b) <= 30_000, "Market gap in service checks")
    require(elapsed(first, stamps[-1]) >= TARGET, "Early return")
    return stamps[-1]


def opened(meta, opening):
    last = history(meta)
    require(last[0] <= opening <= last[0]+180*TICKS, "Missed native return")


def gate(meta, index, last):
    # Called before each launch as well as by the guarded command builder.
    import umbra_life
    m = meta["marketCycle"]
    require(umbra_life.limit(meta) == last, "Changed continuation authority")
    require(len(meta["boots"]) == index <= last and (last == 3 if index < 3 else last in (3, 5))
            and m["plan"] == plan() and not meta.get("stop") and not meta.get("failure") and
            not meta["umbra"].get("suspect"), "Invalid market cycle")
    if index == 0:
        require(set(m) == {"plan"}, "Reused clock")
        return
    admission(meta)
    if index < 3 or last == 3:
        require(set(m) == {"plan", "anchor"} and
                (index < 3 or not meta["miningCut"]["continue"]), "Unjustified wait")
        return
    require(set(m) == {"plan", "anchor", "parent", "image", "samples"}, "Missing market clock")
    history(meta)
    if index > 3:
        from work_pair import frames
        first, _ = frames(meta["boots"][3])
        opened(meta, first["utc"])


def wait(lab, meta, used, parent, image):
    # All processes have exited. Do not start a shard, restore, fork, change
    # any economic timestamp or keep an offer active during the cold gap.
    from matched import stage_files
    from umbra import seal
    import umbra_life
    m = admission(meta)
    require(set(m) == {"plan", "anchor"} and len(meta["boots"]) == 3 and umbra_life.limit(meta) == 5
            and meta["miningCut"] == umbra_life.decision(meta) and meta["umbra"]["workClean"],
            "No ordinary return authority")
    boot = meta["boots"][2]
    m.update(parent=boot["pair"].copy(), image=boot["imageDigest"], samples=[])
    print("G3 closed. Market return measured from G1. No server running.", flush=True)
    while True:
        require(not lab.safe(lab.stage / "halt-window").exists(), "Requested pause")
        lab.headroom()
        lab.space()
        stamp = snapshot(lab)
        stamps = m["samples"]
        if stamps:
            require(0 < elapsed(stamps[-1], stamp) <= 30_000, "Missing market sample")
        else:
            require(960_000 <= elapsed(m["anchor"], stamp) <= 1_600_000 and
                    boot["book"]["saved"] <= stamp[0] <= boot["book"]["saved"]+90*TICKS, "Late market hold")
        stamps.append(stamp)
        left = TARGET - elapsed(m["anchor"], stamp)
        if left <= 0:
            break
        time.sleep(min(10, max(0.05, left/1000)))
    history(meta)
    lab.continuation_room(used)
    require(lab.verify_pair() == m["parent"] and stage_files(lab) == image and
            sorted(image.values()) == boot["savedHashes"] and seal(parent) == meta["umbra"]["admission"],
            "Market custody changed")
    require(lab.sha(Path(lab.__file__)) == meta["runner"] and lab.git("rev-parse","HEAD") == meta["head"] and
            hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == DRIVER and
            not lab.safe(lab.stage / "halt-window").exists(), "Changed market registration")
    print("G3 still intact. Entering final ordinary work block.", flush=True)
