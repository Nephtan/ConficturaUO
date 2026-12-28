"""Reverse one paid listing from the surviving items and orders in the closed M2 lab."""
import gzip
from hashlib import sha256
import json
from pathlib import Path

from check_machine import published
from smith_source import EXPECTED, observations


def check():
    evidence = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"
    raw = gzip.decompress((evidence/"lw346.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "bc5e65734f557e956c551bcdd0fd956706012d0e7dd087dcea3345c50f5b4c9a"
    data = json.loads(raw)
    old = json.loads(gzip.decompress((evidence/"lw345.json.gz").read_bytes()))
    assert old["stop"] == "Missing or extra listener" and not old["success"]
    assert data["success"] and data["head"].startswith("10a82b08") and data["probes"] == old["probes"]
    stage = data["smithCarry"]
    assert stage == old["smithCarry"] and len(stage["sources"]) == 6
    assert sha256(json.dumps(stage["sources"], sort_keys=True).encode()).hexdigest() == stage["digest"] == EXPECTED
    assert data["listenerPreflight"] == dict(exclusive=True, observed=1, released=True)
    write, cold = data["boots"]
    assert len(data["retainedFiles"]) == 43 and published(write) and "pair" not in cold
    assert write["save"] and not cold["save"] and write["pair"]["sequence"] == 1
    for i, boot in enumerate((write, cold)):
        assert boot["forceCompile"] and boot["audited"] and not boot.get("forced")
        assert [r["saves"] for r in boot["rows"]] == ([0,0,0] if i else [0,0,0,1])
        assert all(not r["clients"] and not r["accounts"] for r in boot["rows"])
        assert len(boot["rows"]) == len(boot["queues"]) and all(q[2:] == [0,0] for q in boot["queues"])
    assert observations(write["smithRows"], True) == observations(cold["smithRows"], False)

    # Reconstruct backwards without selecting a receipt by its original position.
    final = [line.split("\t") for line in cold["smithRows"]]
    paid = {v[3]: list(map(int,v[5:10])) for v in final if v[:2] == ["bill","end"]}
    seen = next(v for v in final if v[0] == "end")
    person, stall, cash, bank, funds, own, stack, tongs, unsold = (int(seen[i]) for i in (1,4,8,9,10,11,15,19,21))
    assert paid["Listing"] == [stall,stack,8,10,0] and paid["Purchase"][1:] == [tongs,1,13,0]
    assert cash + bank + sum(paid[k][3] for k in ("Listing","Purchase")) == paid["Grant"][3] == 1000
    rows = [line.split("\t") for line in write["smithRows"]]
    quotes = {int(v[1]):v for v in rows if v[0] == "choice"}
    assert set(quotes) == {unsold,stack} and all(int(v[4]) == own and int(v[15])+10 == funds for v in quotes.values())
    assert [int(r) for r in next(v for v in rows if v[0]=="purchase")[1:5]] == [person,stall,stack,unsold]
    print("lw346 verified five cuts. Actor", person, "stall", stall, "paid", paid["Listing"],
          "prior", own, "retained offer", unsold, "cash", cash, "vendor", funds)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    check()
