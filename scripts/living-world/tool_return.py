"""One disposable tool market across two real writes. Never continue a rejected image."""
from hashlib import sha256
from pathlib import Path
import re

from umbra import GUARD, alarms, one, retain, session

PARTS = {
    "ToolMarket": "65db18ef32540a434ead7b0c13f8f05b9e683f0f0fe7fc354d2c98aa4b48491b",
    "ToolReorder": "d3439bb30c45c55715a0919e912a317aa7520145dab3b1eb8a9687d33ece349d",
    "ToolStockCases": "fa51e6f8f5882c89c339decbf447833d6f28b076acdd30cab4e04b327bc29aee",
}
INCLUDE = (
    ("read-only appointment witness", "ToolMarket", 12, 22),
    ("three retail alternatives", "ToolReorder", 16, 29),
    ("paid-lot validation", "ToolReorder", 46, 61),
    ("established 60.021 second public deadline adjustment", "ToolStockCases", 267, 313),
    ("paired public ticket check", "ToolMarket", 93, 101),
)


def assemble(lab, meta):
    lab.install(meta, "UmbraGuard")
    directory = lab.stage / lab.SCRIPT
    inputs = {}
    for name, digest in PARTS.items():
        raw = (lab.here / (name + ".cs.txt")).read_text("utf-8-sig")
        lab.require(sha256(raw.encode()).hexdigest() == digest, "Changed component " + name)
        inputs[name] = raw.splitlines()
    script = lab.safe(directory / "LWToolReturn.cs")
    controller = lab.safe(directory / "LWSession.cs")
    text = script.read_text("utf-8-sig")
    for key, name, a, b in INCLUDE:
        site, = [r for r in text.splitlines() if key in r and r.strip().startswith("// Include ")]
        text = one(text, site, "\n".join(inputs[name][a-1:b]))
    lab.require("// Include " not in text and meta["probes"]["UmbraGuard"] == GUARD, "Incomplete tool observer")
    lab.atomic(script, text.encode())
    lab.atomic(controller, session(controller.read_text("utf-8-sig")).encode())
    pinned = dict(parts=PARTS, driver=lab.sha(Path(__file__)), observer=lab.sha(script), session=lab.sha(controller))
    lab.require(pinned["observer"] == "9fe38e58dcdee5cc772d2b1d4160c661d194fd7b9bcad282b8ab81e37751c2e8"
                and pinned["session"] == "c73ec00997f27d5d7ebebfbe0e035dca8ea67458bbb78eec70e068cb4a24b502",
                "Tool return stage drift")
    print("Return observer", pinned["observer"], pinned["session"], flush=True)
    return pinned


def collect(lab, event, folder):
    retain(lab, event, folder)
    data = lab.safe(folder / "tool-return.tsv")
    note = lab.safe(folder / "tool-stop.txt")
    if note.is_file():
        value = note.read_text("utf-8-sig")
        if re.fullmatch(r"[a-zA-Z -]{1,50}", value):
            event["returnStop"] = value
        else:
            event["incomplete"] = True
    if data.is_file():
        lines = data.read_text("utf-8-sig").splitlines()
        accepted = [line for line in lines if re.fullmatch(
            r"(turn|public|intent|closed|boundary|cut|bill|actor|start|asset|lot|poll)(\t[-a-zA-Z0-9_./|,]{1,130}){1,20}", line)]
        event["toolRows"] = accepted
        if len(accepted) != len(lines):
            event["incomplete"] = True


def cuts(event):
    state = {}
    for line in event["toolRows"]:
        kind, name, *fields = line.split("\t")
        if kind == "cut":
            assert name not in state and len(fields) == 15
            state[name] = {"shop": tuple(map(int, fields[2:])), "actor": [], "bill": [],
                           "asset": [], "start": [], "lot": []}
        elif kind in ("actor", "bill", "asset", "start", "lot"):
            assert name == next(reversed(state))
            state[name][kind].append(tuple(fields))
    for image in state.values():
        # Directory and container iteration order may differ. Preserve every
        # ticket position, clock, accountless owner and actual container.
        for k in ("actor", "asset", "lot"):
            image[k].sort()
        assert len(image["actor"]) == 3
    return state


def verify(event, parent=None):
    assert not event.get("incomplete") and "returnStop" not in event
    rows, guard, counters = event["rows"], event["guard"], event["queues"]
    assert len(rows) == len(guard) == len(event["closedCounts"]) and not list(alarms(event))
    assert len(counters) == sum(r["kind"] in ("pulse", "end") for r in rows)
    j = 0
    for i, (r, line) in enumerate(zip(rows, guard)):
        g = line.split("\t")
        assert g[:3] == [str(event["index"]), str(i), r["kind"]] and g[13] == "-"
        assert list(map(int, g[3:6])) == [r["ms"], r["queue"], r["handles"]]
        assert r["bodies"] == r["residents"] == 3 and not (r["clients"] or r["accounts"] or r["carry"])
        if r["kind"] in ("pulse", "end"):
            assert list(map(int, g[6:9])) == counters[j][1:] and g[8] == g[9]
            assert int(g[10]) > 0 and int(g[11]) == r["loops"] and g[12] == "0"
            j += 1
    s = cuts(event)
    if parent:
        assert s["start"] == cuts(parent)["saved"], "Cold change"
    if event["index"] == 2:
        assert list(s) == ["start", "end"] and s["end"] == s["start"] and not event["writeReturned"]
        return
    assert s["sealed"] == s["end"] == s["saved"] and event["writeReturned"], "Write boundary change"
    if not parent:
        # A second market is meaningful only with new, paid, undisplayed stock.
        assert s["ready"]["shop"][-5:-1] == (2, 1, 0, 0) and s["paid"]["shop"][-5:-1] == (1, 1, 0, 1)
        assert s["saved"]["shop"][-5:-1] == (2, 1, 6, 1), "Unexposed first market"
        old = {int(lot[1]) for lot in s["ready"]["lot"]}
        lots = [lot for lot in s["saved"]["lot"] if lot[2:4] == ("Craft", "Server.Items.Tongs")]
        assert len(lots) == 2 and sum(int(l[1]) not in old and l[-1] == "False" for l in lots) == 1


def challenge():
    """Same counts. A different holder, wear, cost or receipt must block the return."""
    def image(cut):
        return [line.replace("CUT", cut) for line in (
            "cut\tCUT\t1\t2\t5\t100\t2\t16\t8\t7\t5\t13\t2\t1\t6\t1\t300",
            "actor\tCUT\ta", "actor\tCUT\tb", "actor\tCUT\tc",
            "asset\tCUT\ta\t101\t451\tTongs\t1\t0\t50", "asset\tCUT\ta\t102\t452\tTongs\t1\t0\t40",
            "bill\tCUT\ta\ta/1\tGrant\tSettled\t0\t0\t1\t1000\t0\t1",
            "bill\tCUT\ta\ta/2\tPractice\tSettled\t5\t222\t1\t5\t0\t3",
            "lot\tCUT\ta\t451\tCraft\tServer.Items.Tongs\t1\t5\t6\tPractice\t222\t1\t5\t3\t0\t1\tFalse")]

    p = dict(toolRows=image("saved"))
    r = dict(index=2, toolRows=image("start")+image("end"), writeReturned=False,
             rows=[], guard=[], closedCounts=[], queues=[])
    # Exercise just the input comparator with a synthetic start and end.
    assert cuts(p)["saved"] == cuts(r)["start"] == cuts(r)["end"]
    base = image("start")
    for index, old, new in ((4, "451", "452"), (4, "101", "102"), (4, "50", "49"),
                            (7, "222", "333"), (7, "a/2", "a/3"), (8, "False", "True"),
                            (8, "\t5\t6", "\t4\t6"), (0, "\t13\t", "\t12\t")):
        altered = base.copy()
        altered[index] = altered[index].replace(old, new)
        assert cuts(p)["saved"] != cuts(dict(toolRows=altered))["start"]
    print("Cold comparator: matched control, rejected eight equal-count substitutions")


if __name__ == "__main__":
    assert __debug__
    challenge()
