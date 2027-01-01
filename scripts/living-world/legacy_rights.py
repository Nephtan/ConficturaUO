"""Carry a paid legacy deed and city membership through the packaged reader, without new construction."""
import gzip
import json
import re
import sys
from pathlib import Path

import candidate_image
import check_backup_package as pairs
import legacy_seed
import matched

LABEL = "lw456"
ARGS = [LABEL, "--world", "legacy", "--probe", "Legacy", "--cold", "--periods", "2", "--arch", "x64"]
TREE = candidate_image.RECOVERY.tree
REGISTRY = "a335a27b8d0f7ee413287de53c1a9e96c1060980043c25c7a6adecf8064142b7"
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
DRIVERS = ("lab.py", "legacy_rights.py", "legacy_seed.py", "matched.py", "check_backup_package.py",
           "onward.py", "candidate_image.py", "register.py", "check_lab_listener.py")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and not RECEIPT.exists()
                and lab.git("rev-parse", "HEAD:Data") == TREE and not lab.git("status", "--porcelain"),
                "Only the pinned synthetic old-title case")


def image(lab):
    return {p.as_posix(): digest for p, digest in matched.stage_files(lab).items()}


def register(lab, meta):
    meta["titleInputs"] = {f:lab.sha(lab.here/f) for f in DRIVERS}
    lab.require(meta["registryProof"]["inputs"] == REGISTRY, "Changed old title inputs")


def load(lab, meta):
    source = meta["input"]
    source["image"] = image(lab)
    lab.require(source["fixture"] == legacy_seed.pin and not source["originalAccounts"] and
                int(pairs.verify(source["image"], source["opened"]["manifest"])[0][:16]) == 1, "G1 projection")


def observe(lab, folder, event):
    rows = lab.safe(folder/"rights.tsv").read_text("utf-8-sig").splitlines()
    lab.require(0 < len(rows) <= 8 and all(re.fullmatch(
        r"[0-2]\t(?:unbanned|member|loaded|started|pulse|end|saved)(?:\t[A-Za-z0-9]{1,16}){18}", row)
        for row in rows), "Unexpected old-title evidence")
    event["rights"] = [row.split("\t") for row in rows]
    event["image"] = image(lab)
    event["previous"] = lab.verify_pair(True)
    event["current"] = lab.verify_pair()
    pairs.verify(event["image"], event["current"]["manifest"], event["previous"]["manifest"])


def check(data):
    import check_legacy
    args = data["args"]
    assert __debug__ and args["label"] == LABEL and args["arch"] == "x64" and args["periods"] == 2
    assert args["cpu"] == "six" and args["cold"] and data["dataTree"] == TREE
    assert data["candidate"] == candidate_image.RECOVERY.archive and data["registryProof"]["inputs"] == REGISTRY
    assert data["exe"] == data["images"]["x64"]["exe"] == "ac95bf896a94f04661faa0a8c6c620e88a1fda7f60a151449c29c721c080d0c2"
    assert set(data["titleInputs"]) == set(DRIVERS) and data["runner"] == data["titleInputs"]["lab.py"]
    assert data["input"]["driver"] == data["titleInputs"]["legacy_seed.py"]
    assert {"Session", "BuilderRights", "Legacy"} <= data["probes"].keys()
    check_legacy.check(data)
    before, previous = data["input"]["image"], data["input"]["opened"]
    one = pairs.verify(before, previous["manifest"])[0]
    assert len(before) == 43 and all(before[pairs.STATE+one+"/"+path] == digest
                                     for path, digest in data["input"]["retained"].items())
    town = None
    for i,b in enumerate(data["boots"]):
        assert b["index"] == i and b["current"]["sequence"] == min(i+2, 3)
        assert b["previous"] == previous and len(b["image"]) == 66
        keys = pairs.verify(b["image"], b["current"]["manifest"], previous["manifest"])
        assert keys[1] == one
        prior = pairs.STATE+one+"/"
        assert sum(p.startswith(prior) for p in before) == 22
        assert all(b["image"][p] == h for p,h in before.items() if p.startswith(prior))
        if i < 2:
            assert b["pair"] == b["current"] and b["publication"]["people"] == 4
        if i == 0:
            previous, one = b["current"], keys[0]
        if i == 2:
            assert b["image"] == before and "pair" not in b and "publication" not in b
        before = b["image"]
        cuts = [r["kind"] for r in b["rows"]]
        assert cuts == ["started", "pulse", "end"] + (["saved"] if i < 2 else [])
        assert [r[1] for r in b["rights"]] == [["unbanned","member"],["loaded"],[]][i] + cuts
        for r in b["rights"]:
            if town is None:
                town = r[2]
                assert int(town) > 0x40000000
            member = i == 0 and r[1] != "unbanned" or r[1] == "loaded"
            debt = r[1] not in ("unbanned","member")
            assert r == [str(i),r[1],town,"1",str(1+int(member)),str(member),str(member),
                         "4","1073741864","37" if debt else "0",str(int(debt)),town if debt else "0",
                         "37" if debt else "0","150000","2","100","15161","Raised","1073741866","1073741865"]
    print("G1/G2/G3/reopen 43/66/66/66, city", town, "one membership, removed once, 37g still owed")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["--closed"]:
        raise SystemExit("Use --closed without optimization")
    check(json.loads(gzip.decompress(RECEIPT.read_bytes())))
