"""Challenge lab configuration independently using a DOM, reader blocks and the recorded field values."""
from pathlib import Path
import re
import subprocess
import sys
from xml.dom import minidom
from check_scale import read
import settings


def native():
    root = Path.cwd()
    code = (root / settings.reader).read_text("utf-8-sig")
    body = code.split("foreach (XmlElement node in root.SelectNodes", 1)[1].split("setting++;", 1)[0]
    blocks = body.split("if (setting == ")[1:]
    inputs = minidom.parse(str(root / settings.document)).documentElement
    nodes = [n for n in inputs.childNodes if n.nodeType == n.ELEMENT_NODE and n.tagName == "setting"]
    assert len(blocks) == len(nodes) == 91
    values = {}
    diff = []
    for n, (block, node) in enumerate(zip(blocks, nodes), 1):
        assert int(block.split(")")[0]) == n
        key, = re.findall(r"(S_\w+)\s*=", block)
        kind, default = re.findall(r"private static (\w+) " + key + r" = (.*?);", code)[0]
        parse = {"int": int, "double": float, "bool": lambda text: text.lower() == "true"}[kind]
        v = parse(node.firstChild.data.strip())
        if v != parse(default):
            diff.append(n)
        assert key not in values
        values[key] = v
    assert diff == [2, 3, 4, 6, 9, 12, 17, 21, 24, 27, 33, 38, 49, 52, 58, 63, 64, 65, 69, 72, 74, 80, 83, 85]
    assert values == {k: parts[3] for k, parts in settings.schema(root).items()}
    return values, diff


def challenge():
    values, _ = native()
    mapping = settings.schema(Path.cwd())
    cuts = []
    for tag in ("loaded", "started", "end"):
        cuts.extend(f"{tag}\t{k}\t{v}" for k, v in values.items())
        if tag != "loaded":
            cuts.append(f"effective\t{tag}\t1\tFalse\tFalse\tFalse\tTrue\t6000000000\tFalse")
    check = lambda rows: settings.compare(mapping, rows, 1)
    proof = check(cuts)
    assert proof["matched"] == 91 and "S_Port" not in proof["loaded"]
    i = next(i for i, s in enumerate(cuts) if s.startswith("end\tS_StatGainDelay\t"))
    changed = list(cuts)
    changed[i] = "end\tS_StatGainDelay\t5"
    assert check(changed)["mutations"]["end"] == {"S_StatGainDelay": 5.0}

    def substitute(prefix, col, value):
        bad = list(cuts)
        index = next(i for i, s in enumerate(bad) if s.startswith(prefix + "\t"))
        parts = bad[index].split("\t")
        assert parts[col] != value
        parts[col] = value
        bad[index] = "\t".join(parts)
        return bad

    invalid = [cuts[:-1], cuts[1:], cuts + [cuts[0]], cuts[91:] + cuts[:91],
               substitute("loaded\tS_SaveOnCharacterLogout", 2, "True"),
               substitute("loaded\tS_ServerSaveMinutes", 2, "30"),
               substitute("end\tS_Port", 2, "0"),
               substitute("started\tS_StatGainDelay", 1, "unknown")]
    for col, val in enumerate(("2", "True", "True", "True", "False", "18000000000", "True"), 2):
        invalid.append(substitute("effective\tstarted", col, val))
        invalid.append(substitute("effective\tend", col, val))
    for rows in invalid:
        try:
            check(rows)
        except RuntimeError:
            continue
        raise AssertionError("Accepted damaged setting receipt")
    xml = Path(settings.document).read_bytes()
    code = Path(settings.reader).read_bytes()
    spans = list(re.finditer(rb"<setting\b[^>]*>.*?</setting>", xml, re.S))
    first, second = spans[:2]
    wrong = xml[:first.start()] + second[0] + xml[first.end():second.start()] + first[0] + xml[second.end():]
    draw = b"if (chance >= " + (b"StockRoll" if b"StockRoll.RandomMinMax" in code else b"Utility")
    assert code.count(draw) == 7
    for x, c in ((b"", code), (wrong, code), (xml, code.replace(b"setting == 91", b"setting == 93")),
                 (xml, code.replace(draw, b"if (chance > Utility", 1))):
        try:
            settings.model(x, c)
        except RuntimeError:
            continue
        raise AssertionError("Accepted drifted settings")
    print("Rejected", len(invalid), "witness defects and 4 input defects. Recorded a controlled field mutation.")


def marker(data):
    # The two initial settings readers did not include the color marker. Never grant marker credit.
    if data["settingsDriver"] in ("f14edf702972b375e678784bfa481bb982beace222c9fb70c36cecca2cb1b018",
                                  "3ac2eaf0aaf8b81b2b6e8c1daffc4e8ca8bdd4acae540ff5492325e1878a234d"):
        assert "colorInput" not in data and all("colorMarker" not in b for b in data["boots"])
        print("Historical input without the tracked color marker")
        return False
    from hashlib import sha256
    digest = sha256(b"").hexdigest()
    assert settings.empty(Path(settings.marker).resolve()) == digest
    mode = data["args"]["color_audit"]
    assert mode in (None, "tracked", "omitted")
    assert data["colorInput"] == ("omitted" if mode == "omitted" else digest)
    assert all(b["colorMarker"] == digest for b in data["boots"])
    return mode != "omitted"


def check(data):
    marker(data)
    expected, differences = native()
    del expected["S_Port"]
    config = data["configuration"]
    assert data["success"] and data["boots"] and config["changed"] == differences
    assert re.fullmatch("[a-f0-9]{40}", data["source"]) and settings.reader not in data["edits"]
    raw = subprocess.check_output(["git", "show", data["source"]+":"+settings.reader])
    assert config["pins"] == settings.source_pins(raw) and config["fields"] == 91
    assert config["masked"] == ["S_Port", "S_AutoAccounts", "S_EnableConsole"]
    assert data["changes"]["System/Misc/Settings.cs"]["isolated"] != data["probes"]["settingsSite"]
    for b in data["boots"]:
        c = b["configuration"]
        assert c["matched"] == 91 and b["forceCompile"] and b["audited"] and not b.get("forced")
        assert list(c["effective"]) == ["started", "end"] and list(c["mutations"]) == ["loaded", "started", "end"]
        assert not c["mutations"]["loaded"] and all(set(m) <= expected.keys() for m in c["mutations"].values())
        assert all(e == dict(local=True, console=False, automaticAccounts=False, testCenter=False, autoSave=True,
                             intervalSeconds=600, logoutSave=False) for e in c["effective"].values())
        if "loaded" in c:
            assert c["loaded"] == expected
            for name, value in expected.items():
                assert type(c["loaded"][name]) == type(value)
        else:
            assert data["settingsDriver"] == "f14edf702972b375e678784bfa481bb982beace222c9fb70c36cecca2cb1b018"
        print(data["args"]["label"], b["index"], "stored field values", len(c.get("loaded", {})),
              "changed during run", c["mutations"]["started"], c["mutations"]["end"])


if __name__ == "__main__":
    challenge()
    complete = True
    for name in sys.argv[1:]:
        data = read(name)
        if not data["success"]:
            print(name, "incomplete settings verification", data.get("stop", data.get("failure")))
            complete = False
        else:
            check(data)
    if not complete:
        sys.exit(1)
