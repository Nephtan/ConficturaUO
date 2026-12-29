"""One unassigned, accountless retreat on a disposable source copy. No save."""
import hashlib
import json
from pathlib import Path
import re
import sys

import retreat
import umbra

ARGS = ["lw357", "--world", "empty", "--cpu", "dual", "--probe", "RetreatTown", "--seconds", "35"]
TREE = "3712450c70331c921a398b2d011ec381239a9465"
INPUTS = "d97bcc5a88dc93d04782b3a78c5ac184222dd074d8c8d05dd488e0ed5e7623cd"
REGISTRY = "5e04ff7a49ca135c591c24a80bc35e0a2b71244870587a52804d26eb13d4c4f1"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence/lw357.json.gz"
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"), "Registered retreat only")


def digest(meta):
    return hashlib.sha256(json.dumps({key:meta[key] for key in ("probes", "retreatStage", "dataTree")},
                                     sort_keys=True).encode("ascii")).hexdigest()


def install(lab, meta):
    from umbra import one
    lab.install(meta, "UmbraGuard")
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and meta["dataTree"] == TREE, "Retreat inputs")
    base = lab.stage / lab.SCRIPT
    files = [lab.safe(base / name) for name in ("Custom/Shardfolk/ActorRoutine.cs",
             "Custom/Shardfolk/ResidentDefense.cs", "Custom/Combat/TurnBased/TurnBasedCombatManager.cs",
             "LWSession.cs")]
    original = [lab.sha(p) for p in files]
    routine, defense, manager, session = [p.read_text("utf-8-sig") for p in files]
    routine, defense = retreat.candidate(routine, defense)
    clean = [hashlib.sha256(text.encode()).hexdigest() for text in (routine, defense)]
    # Record the actual rebase on both sides of the candidate. Avoid guessing from a later pulse.
    routine = one(routine, '                entry.Retreat = null;',
                  '''                LW.RetreatTown.Release(actor, logical, wall, entry.Due, entry.Retreat != null);
                entry.Retreat = null;''')
    rebase = '                entry.Due = TurnBasedCombatManager.ComputeRebasedCooldown(entry.Due, logical, wall);'
    routine = one(routine, rebase, rebase +
                  '\n                LW.RetreatTown.Release(actor, logical, wall, entry.Due, entry.Retreat != null);')
    defense = one(defense, '                line = plan;\n            }',
                  '                line = plan;\n                LW.RetreatTown.Memory("seen", body, line);\n            }')
    defense = one(defense, '            line = plan;\n            continueTurn = true;',
                  '            line = plan;\n            LW.RetreatTown.Memory("kept", body, line);\n            continueTurn = true;')
    defense = one(defense, '            manager.TryEscape(body, out reason);',
                  '''            LW.RetreatTown.Gate(body, "attempt");
            bool left = manager.TryEscape(body, out reason);
            LW.RetreatTown.Gate(body, left ? "escaped" : "denied");''')
    for anchor, mark in (("m_PendingActions[lease.ID] = pending;", "Action(participant, pending, null)"),
                         ("participant.Pending = null;", "Action(participant, pending, result)"),
                         ("m_Participants[mobile] = participant;", 'Edge(participant, "join")'),
                         ("next.LogicalTime += elapsed;", 'Edge(next, "advance")')):
        manager = one(manager, anchor, anchor + "\n            LW.RetreatTown." + mark + ";")
    for file, text in zip(files, (routine, defense, manager, umbra.session(session)), strict=True):
        lab.atomic(file, text.encode())
    meta["retreatStage"] = dict(original=original, clean=clean, observed=[lab.sha(p) for p in files],
                                source=lab.sha(Path(retreat.__file__)))
    lab.require(lab.sha(files[-1]) == umbra.STAGED["LWSession"], "Changed pressure handling")
    print("Retreat input digest", digest(meta), "before observation", *clean, flush=True)
    lab.require(digest(meta) == INPUTS, "Different retreat build")


def collect(lab, boot, folder):
    umbra.retain(lab, boot, folder)
    path = lab.safe(folder / "retreat.tsv")
    if path.is_file() and path.stat().st_size < 4 * lab.MiB:
        raw = path.read_text("utf-8-sig")
        lines = raw.splitlines()
        boot["retreat"] = [s for s in lines if re.fullmatch(r"\d+\t(?:view|wall|ap|line|poll|open)(?:\t[-A-Za-z0-9]+)+", s)]
        if not raw.endswith("\n") or lines != boot["retreat"]:
            boot["incomplete"] = True


def verify(meta):
    import lab
    assert __debug__ and digest(meta) == INPUTS and len(meta["boots"]) == 1
    assert meta["registryProof"]["inputs"] == REGISTRY
    boot, = meta["boots"]
    assert boot["index"] == 0 and not boot["save"] and not boot["writeReturned"] and not boot.get("incomplete")
    assert not list(umbra.alarms(boot))
    records, guards, queues = boot["rows"], boot["guard"], boot["queues"]
    assert len(guards) == len(records) == 1 + len(queues)
    assert ["\t".join(str(r[k]) for k in lab.fields) for r in records] == boot["closedCounts"]
    rows = [r.split("\t") for r in boot["retreat"]]
    assert rows and all(int(a[0]) <= int(b[0]) for a,b in zip(rows, rows[1:]))
    assert [r["kind"] for r in records] == ["started"] + ["pulse"] * (len(records)-2) + ["end"]
    start = 0
    for i, (r, entry) in enumerate(zip(records, guards, strict=True)):
        g = entry.split("\t")
        assert g[:3] == ["0", str(i), r["kind"]] and g[13] == "-"
        assert list(map(int, g[3:6])) == [r["ms"], r["queue"], r["handles"]]
        assert r["bodies"] == 1 and r["residents"] <= 1 and not (r["clients"] or r["accounts"] or r["carry"])
        if i:
            stop = start + int(g[10])
            assert stop > start and g[12] == "0" and int(g[11]) == r["loops"]
            assert list(map(int, g[6:9])) == queues[i-1][1:] and g[8] == g[9]
            assert rows[stop-1][1:] == ["poll", r["kind"], *map(str, queues[i-1]), g[11]]
            assert not any(q[1] == "poll" for q in rows[start:stop-1])
            start = stop
    assert start == len(rows)
    return rows
