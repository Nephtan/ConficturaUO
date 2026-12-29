"""One sterile shadow/control and temporary role comparison. No residents, save or client."""
import hashlib
import json
from pathlib import Path
import re
import sys

import umbra

ARGS = ["lw368", "--world", "empty", "--cpu", "dual", "--probe", "RoleStudy", "--seconds", "35"]
TREE = "5857b43d8db07da2df9943cbcc674c1e340a30b1"
INPUTS = "5ceae0fc4bf091bdabe618dde0309edf5d9e3996ed7f911ab82ac2f913da1ff5"
REGISTRY = "5aa63b9b5933fb269e2854ac9867584767d91f28326545d868c3c2e32af8067c"
PRIOR = ("af146dc0ae5af45b79869afcefe2348d390e15c5a16f212ba7eccc86022e970d",
         "792414593e30d1ced6b80472443187c564a57326d87737ccfe6735d2cc819cb4")


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence/lw368.json.gz"
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain")
                and bool(re.fullmatch("[0-9a-f]{128}", INPUTS+REGISTRY)), "Registered role study only")


def digest(meta):
    group = {k: meta[k] for k in ("probes", "roleStage", "dataTree")}
    return hashlib.sha256(json.dumps(group, sort_keys=True).encode("ascii")).hexdigest()


def behavior(source):
    anchor = "                    if (theirVal > val && m_Mobile.InLOS(m))"
    source = umbra.one(source, anchor,
        "                    theirVal = LW.RoleStudy.Select(m_Mobile, m, acqType, bPlayerOnly, bFacFriend, bFacFoe, theirVal);\n"+anchor)
    anchor = "                                double val = -m_Mobile.GetDistanceToSqrt(m);"
    source = umbra.one(source, anchor, anchor+
        "\n                                val = LW.RoleStudy.Assist(m_Mobile, m, funcs == m_All, i, val);")
    anchor = "                Mobile toHelp = Find(m_All);"
    source = umbra.one(source, anchor, anchor+"\n                LW.RoleStudy.Patient(m_Mobile, toHelp);")
    for name in ("toHelp", "toTarget"):
        anchor = f"                    targ.Invoke(m_Mobile, {name});"
        source = umbra.one(source, anchor,
            f'                    LW.RoleStudy.Recipient(m_Mobile, {name}, targ, "before");\n'+anchor+
            f'\n                    LW.RoleStudy.Recipient(m_Mobile, {name}, targ, "after");')
    assert source.index("if (bFacFoe && !bFacFriend && !m_Mobile.CanBeHarmful(m, false))") < \
           source.index("LW.RoleStudy.Select(") < source.index("if (theirVal > val && m_Mobile.InLOS(m))")
    return source


def spell(source):
    anchor = "                m_Caster.Mana -= mana;"
    return umbra.one(source, anchor, "                int observedMana = m_Caster.Mana;\n"+anchor+
                     "\n                LW.RoleStudy.Spent(m_Caster, this, observedMana, mana);")


def stage_files(lab, meta):
    lab.install(meta, "UmbraGuard")
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and meta["dataTree"] == TREE, "Role input drift")
    stage = meta["roleStage"] = {}
    for name, edit in (("Mobiles/Base/Behavior.cs", behavior), ("Magic/Base/Spell.cs", spell),
                       ("LWSession.cs", umbra.session)):
        p = lab.safe(lab.stage / lab.SCRIPT / name)
        before = lab.sha(p)
        lab.atomic(p, edit(p.read_text("utf-8-sig")).encode())
        stage[name] = [before, lab.sha(p)]
    lab.require(stage["LWSession.cs"][1] == umbra.STAGED["LWSession"], "Role stop drift")


def install(lab, meta):
    stage_files(lab, meta)
    lab.require(digest(meta) == INPUTS, "Different staged roles")


def collect(lab, boot, folder):
    umbra.retain(lab, boot, folder)
    path = lab.safe(folder / "roles.tsv")
    if path.is_file() and path.stat().st_size < 3*lab.MiB:
        raw = path.read_text("utf-8-sig")
        lines = raw.splitlines()
        boot["roles"] = [s for s in lines if re.fullmatch(r"\d+\t\d+\t[a-zA-Z]+(?:\t[-.a-zA-Z0-9_]+)+", s)]
        if not raw.endswith("\n") or lines != boot["roles"]:
            boot["incomplete"] = True


def verify(lab, meta):
    inputs, registry = {"lw367": PRIOR, "lw368": (INPUTS, REGISTRY)}[meta["args"]["label"]]
    assert __debug__ and digest(meta) == inputs and meta["registryProof"]["inputs"] == registry
    boot, = meta["boots"]
    assert boot["index"] == 0 and not boot["save"] and not boot["writeReturned"] and not boot.get("incomplete")
    assert not list(umbra.alarms(boot))
    reports, guards, queues = boot["rows"], boot["guard"], boot["queues"]
    assert len(reports) == len(guards) == 1+len(queues)
    assert ["\t".join(str(r[k]) for k in lab.fields) for r in reports] == boot["closedCounts"]
    assert [r["kind"] for r in reports] == ["started"] + ["pulse"]*(len(reports)-2) + ["end"]
    rows = [line.split("\t") for line in boot["roles"]]
    assert rows and all(int(a[0]) <= int(b[0]) and int(a[1]) <= int(b[1]) for a,b in zip(rows, rows[1:]))
    start = 0
    for i, (rec, guard) in enumerate(zip(reports, guards, strict=True)):
        g = guard.split("\t")
        assert g[:3] == ["0", str(i), rec["kind"]] and g[13] == "-"
        assert list(map(int, g[3:6])) == [rec["ms"], rec["queue"], rec["handles"]]
        assert not any(rec[k] for k in ("clients", "accounts", "residents", "bodies", "carry"))
        if i:
            stop = start + int(g[10])
            assert stop > start and g[12] == "0" and int(g[11]) == rec["loops"]
            assert list(map(int, g[6:10])) == [*queues[i-1][1:], 0] == [0]*4
            assert rows[stop-1][2:] == ["poll", rec["kind"], *map(str, queues[i-1]), g[11]]
            assert not any(r[2] == "poll" for r in rows[start:stop-1])
            start = stop
    assert start == len(rows) and len([r for r in rows if r[2] == "complete"]) == 1
    return rows
