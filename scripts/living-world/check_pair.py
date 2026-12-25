"""Independent sanity check of retained L1 receipts. No original accounts, save payloads, logs or player names."""
import hashlib
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
receipt = json.loads(path.read_text(encoding="utf-8-sig"))
assert receipt["success"] and receipt["args"]["world"] == "frozen" and receipt["args"]["cold"]
assert receipt["input"]["originalAccounts"] == 0 and receipt["input"]["included"] == 19
assert receipt["port"] == 39274
logical = receipt["logical"]
assert len(set(logical)) == len(logical) == 6
assert receipt["otherMiB"] + receipt["endMiB"] < 4096
here = Path(__file__).resolve().parent
for name, field in (("lab.py", receipt["runner"]), ("Session.cs.txt", receipt["probes"]["Session"])):
    print(name, "current" if hashlib.sha256((here / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == field
          else "historical, check pinned version", field)
first, cold = receipt["boots"]
assert first["save"] and not cold["save"] and first["pair"]["files"] == 21
for idx, boot in enumerate([first, cold]):
    assert boot["index"] == idx and boot["forceCompile"] and boot["audited"] > 0 and "forced" not in boot
    core, clr, mask, listeners, accounts, clients, registry = boot["environment"]
    assert int(mask) == sum(2**i for i in logical) and core == clr
    assert [listeners, accounts, clients, registry] == ["1", "0", "0", "True"]
    rows = boot["rows"]
    assert rows[0]["kind"] == "started" and rows[0]["saves"] == 0 and rows[-1]["saves"] == int(not idx)
    assert all(row["word"] == 4 and row["healthy"] == "True" and row["clients"] == row["accounts"] ==
               row["residents"] == row["bodies"] == 0 and row["virtual"] + 256*2**20 < receipt["addressLimit"]
               for row in rows)
    print("boot", idx, "core", core, "affinity", int(mask).bit_count(), "endpoint audits", boot["audited"],
          "post-start observations", [(r["kind"], r["ms"], r["mobiles"], r["items"]) for r in rows])
for row in first["rows"][-2:]:
    print("Difference", row["kind"], "to restarted", {k: cold["rows"][0][k] - row[k]
          for k in ["mobiles", "items", "residents", "clients"]})
print("pause and drain ms", first["pauseMs"], first["drainMs"])
