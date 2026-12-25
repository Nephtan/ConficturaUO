"""Independent re-read of the pre-development survival study. No shard or fixture import."""
from pathlib import Path
import hashlib
import json
from collections import Counter
from itertools import groupby

BASE = Path(__file__).resolve().parents[2] / "docs/living-world/study"
TICKS = 10_000_000
ARMS = ("n1", "d1", "r1")
EXPECTED = set("transfer forced low stay idle interrupt poison stock cloth empty hungry".split())


def read(arm):
    raw = (BASE / (arm + ".json")).read_bytes().replace(b"\r\n", b"\n")
    receipt = json.loads(raw)
    rows = [r.split("\t") for r in receipt["rows"]]
    assert receipt["released"] and receipt["closed"] == "shutdown"
    assert rows.pop() == ["summary", "11", "118", "0", "0"]
    assert Counter(r[1] for r in rows if r[2] == "need") == Counter({k: 1 for k in EXPECTED})
    assert Counter(r[1] for r in rows if r[2] == "end") == Counter({k: 1 for k in EXPECTED})
    assert all(r[1] in EXPECTED for r in rows)
    clients = [r for r in rows if len(r) == 23 and r[1] == "transfer"]
    join = next(i for i,r in enumerate(clients) if r[2] == "join")
    last = next(i for i,r in enumerate(clients) if r[2] == "preleave")
    active = clients[join:last+1]
    assert clients[join-1][2:3] == ["prejoin"] and clients[last+1][2] == "leave"
    assert clients[join-1][4] == clients[last+1][4] == "False"
    assert active[0][6] == clients[join-1][6] == clients[join-1][20] == "True"
    assert all(r[4] == "True" and r[20] == "False" for r in active)
    epochs = []
    for logical, group in groupby(active, key=lambda x: int(x[5])):
        observed = list(group)
        seconds, rem = divmod(logical - int(active[0][5]), TICKS)
        assert not rem and seconds == len(epochs) * 5
        epochs.append(dict(seconds=seconds, firstMs=int(observed[0][0]), hp=int(observed[0][3]),
                           atEntry=observed[0][6]=="True", atLastSample=observed[-1][6]=="True"))
    # This specific fixture has just one armed pair and only this actor has treatment.
    complete = [l for l in receipt["log"] if "event=bandage_completed" in l]
    assert all("group=1\tmobile=0x00000002:" in l for l in complete)
    assert len(complete) == len(epochs)-1
    for prev, after in zip(epochs,epochs[1:]):
        assert prev["atLastSample"] and not after["atEntry"] and after["hp"] > prev["hp"]
    care = {}
    for k in sorted(EXPECTED):
        arc = [r for r in rows if r[1] == k]
        samples = [r for r in arc if len(r) == 23]
        assert sum(r[2]=="sample" for r in samples) == 118
        c = Counter(r[2] for r in arc)
        care[k] = dict(initial=int(samples[0][3]), final=int(samples[-1][3]),
                       remaining=int(samples[-1][9])-int(samples[-1][3]),
                       context=any(r[6]=="True" for r in samples),
                       decisions=c["decision"] if receipt["arm"]=="recording" else None,
                       roadCalls=c["road"] if receipt["arm"]=="recording" else None,
                       bandages=[int(samples[0][12]),int(samples[-1][12])])
    return dict(receipt=hashlib.sha256(raw).hexdigest(), wallMs=int(active[-1][0])-int(active[0][0]),
                epochs=epochs, logged=len(complete), cohort=care)


def compare():
    results = {a: read(a) for a in ARMS}
    shared = min(v["epochs"][-1]["seconds"] for v in results.values())
    for r in results.values():
        r["within"] = sum(0 < x["seconds"] <= shared for x in r["epochs"])
        r["outside"] = r["logged"] - r["within"]
    return {"commonLogicalSeconds": shared, "conditions": results}


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
