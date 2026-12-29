"""Check the integrated resident sources against the signed clean scripts from the M4 housing build."""
import argparse
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import zipfile

import lab

BASE = "4f767fcbdd43afc11ee340f313180b42b836aa6d"
PRIOR = "cc5decd11bee77b93272b78595fec5640cb9bb2b721b042d6bc34f67100c9dcb"
ROOT = "Data/Scripts/Custom/Shardfolk/"
NEW = {"ExpeditionCash.cs","HuntGoods.cs","WorkFirst.cs","IronInputs.cs"}


# Reconstruct only the constant guards and comments that existed in the signed assembly inputs.
# Each old boolean was static readonly and true. Production has no runtime experiment switch.
CHANGES = {
    "IronInputs.cs": [
        ("// Disposable workshop comparison. No change to item order, work slots or the native consume call.\nusing System;", "using System;"),
        ("            internal static readonly bool Enabled = true;\n"
         "            internal static readonly bool PaidUnit = Enabled && true;\n"
         "            private readonly List<Item> m_Items", "            private readonly List<Item> m_Items"),
        ('if (!PaidUnit || lot.Source != "Listing" || lot.Units != 1', 'if (lot.Source != "Listing" || lot.Units != 1'),
        ("// The candidate parcel must provide a whole recipe independently of these.",
         "// Reconcile the entire additional quantity against known, uncharged inputs."),
        ('if (!Enabled || person.Trade != "Blacksmith"', 'if (person.Trade != "Blacksmith"'),
        ('(!PaidUnit || extra != 1 || lot.Source != "Listing")', '(extra != 1 || lot.Source != "Listing")'),
        ("if (!Enabled || parcel == null || parcel.Deleted", "if (parcel == null || parcel.Deleted"),
        ("if (total != used || (!WorkFirst && paid < 1) || lot == null", "if (total != used || lot == null"),
        ("if (!Remainder.Enabled || order.Material != typeof(IronIngot)", "if (order.Material != typeof(IronIngot)"),
        ("            int units = order.Recipe.Resources.GetAt(0).Amount;\n"
         "            int extra = InPack(body.Backpack, order.Material) - lot.Units;\n"
         "            if (extra < 1 || (!WorkFirst && extra >= units))",
         "            int extra = InPack(body.Backpack, order.Material) - lot.Units;\n            if (extra < 1)"),
    ],
    "WorkFirst.cs": [
        ("// Isolated M1 comparison. Select one paying job before starting a destination search.",
         "// Compare one paying job before starting a destination search."),
        ('return WorkshopOrders.WorkFirst && person.Job == "Crafter"', 'return person.Job == "Crafter"'),
        ("        internal static readonly bool WorkFirst = Remainder.Enabled &&\n"
         "            true;\n\n        // A public lot", "        // A public lot"),
    ],
    "WorkshopOrders.cs": [
        ("bool combine = compare || (WorkFirst && paid != null", "bool combine = compare || (paid != null"),
        ("if (!Remainder.Enabled || !whole || inventory != null", "if (!whole || inventory != null"),
        ("compare = compare && WorkFirst && product == typeof(IronIngot)",
         "compare = compare && product == typeof(IronIngot)"),
        ('(!Remainder.Enabled || paid.Kind != "Listing" || stock.GetType()', '(paid.Kind != "Listing" || stock.GetType()'),
    ],
}


def inputs():
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw364.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == PRIOR
    record = json.loads(raw)
    assert record["source"] == BASE and record["success"] and not record["edits"]
    return record["plotInputs"]["residents"],record["truth"]


def project(files,previous):
    truth = lab.truth(lab.root)
    assert truth == dict(previous, runtime=previous["runtime"]+len(NEW),project=previous["project"]+len(NEW))
    assert truth["missing"] == [] and not truth["duplicates"]
    assert not any("shardfolk" in path for path in truth["unlisted"])
    assert all((lab.root/ROOT/k).is_file() for k in files)
    return truth


def builds(summary):
    evidence = lab.root/"docs/living-world/evidence"
    bad,good = (json.loads((evidence/n).read_text("utf-8")) for n in ("ide03.json","ide04.json"))
    raw = gzip.decompress((evidence/"lw365.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "07de59ce60048ff65e4964c93965fa8e06073683a0e250545053b7c950107b6b"
    native = json.loads(raw)
    assert not bad["success"] and bad["errors"] == ["CS0103"]
    assert [k for k,v in bad["overlays"].items() if good["overlays"][k] != v] == [ROOT+"IronInputs.cs"]
    assert good["success"] and not good["errors"] and good["after"] == native["truth"] == summary
    assert good["source"] == native["source"] and good["overlays"] == native["edits"]
    assert len(native["edits"]) == 17
    for k,v in native["edits"].items():
        # The 17 declared overlays used LF. A fresh Windows checkout may use CRLF.
        assert sha256((lab.root/k).read_bytes().replace(b"\r\n",b"\n")).hexdigest() == v,k
    assert native["success"] and native["args"]["probe"] is None and not native["args"]["cold"]
    assert set(native["probes"]) == {"Session","settingsSite"}
    assert native["registryProof"]["files"] == summary["runtime"]+1
    b, = native["boots"]
    assert b["forceCompile"] and not b.get("forced") and b["audited"] and b["arch"] == "x86"
    assert not b["save"] and [r["kind"] for r in b["rows"]] == ["started","pulse","end"]
    assert all(r["healthy"]=="True" and not any(r[k] for k in
               ("accounts","clients","bodies","residents","mobiles","saves","carry")) for r in b["rows"])
    print("Same declared build inputs. Startup",b["startupSeconds"],"s. End",b["rows"][-1]["ms"],"ms.")


def verify():
    lab.preflight()
    expected,previous = inputs()
    archived = subprocess.check_output(["git","archive","--format=zip","-0",BASE,ROOT], cwd=lab.root)
    with zipfile.ZipFile(io.BytesIO(archived)) as z:
        before = {Path(n).name:z.read(n) for n in z.namelist() if n.endswith(".cs")}
    root = lab.root/ROOT
    files = {p.relative_to(root).as_posix():p for p in root.rglob("*.cs")}
    assert len(files) == len(expected) == 121 and set(files) == set(expected) == set(before)|NEW
    changed = []
    hooks = r"\b(?:Initialize|EventSink|Serialize|Deserialize|DelayCall|CommandSystem|PacketHandlers)\b"
    artifacts = r"\b(?:LW|ConficturaLab|ColdGap|WorkFirst|PaidUnit)\b|Remainder\.Enabled|GetEnvironmentVariable"
    for name,p in files.items():
        text = p.read_text("utf-8-sig")
        prior = before.get(name,b"")
        old = prior.decode("utf-8-sig").replace("\r\n","\n")
        if text == old:
            assert sha256(prior).hexdigest() == expected[name], name
            continue
        changed.append(name)
        assert not re.search(artifacts,text), name
        assert [s for s in text.splitlines() if re.search(hooks,s)] == [
            s for s in old.splitlines() if re.search(hooks,s)], name
        for source,result in reversed(CHANGES.get(name,())):
            assert text.count(result) == 1,(name,result)
            text = text.replace(result,source)
        assert sha256(text.encode()).hexdigest() == expected[name],name
    assert len(changed) == 16 and NEW|CHANGES.keys() <= set(changed)
    summary = project(files,previous)
    print("Matched",len(files),"resident scripts,", len(changed),"integrated,",len(NEW),"new.")
    print(summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--builds",action="store_true")
    options = parser.parse_args()
    if not __debug__:
        raise SystemExit("Assertions required")
    summary = verify()
    if options.builds:
        builds(summary)
