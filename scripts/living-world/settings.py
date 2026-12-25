"""Pin only the committed settings document and empty color migration marker."""
from hashlib import sha256
from pathlib import Path
import re
from xml.etree import ElementTree

document = "Info/settings.xml"
marker = "Info/colors.set"
reader = "Data/Scripts/System/Misc/Settings.cs"
pins = {document: "96823f207f9d19efddef2943f6f75496e877d6e9999c00e477528aa166e95b81",
        reader: "e226d403484a111bad3a5bdaf698ddbf7271c488d2ec60018f7641223c56cf2f"}
shop_reader = "7a2d0656449fd4c0e1d69e45c26dadf5d6c5f8dff0488207ceacf3b70a03eaf5"


def demand(ok, detail):
    if not ok:
        raise RuntimeError("Settings " + detail)


def pinned(path, raw):
    data = raw.replace(b"\r\n", b"\n")
    known = data
    if path == reader and sha256(data).hexdigest() == shop_reader:
        call = b"if (chance >= StockRoll.RandomMinMax(1, 100))"
        demand(data.count(call) == 7, "catalog draw sites")
        known = data.replace(call, call.replace(b"StockRoll", b"Utility"))
    demand(sha256(known).hexdigest() == pins[path], "input drift")
    return data.decode("utf-8-sig")


def source_pins(raw):
    pinned(reader, raw)
    return {document: pins[document], reader: sha256(raw.replace(b"\r\n", b"\n")).hexdigest()}


def value(kind, text):
    if kind == "bool":
        demand(text.lower() in ("true", "false"), "boolean")
        return text.lower() == "true"
    if kind == "int":
        return int(text)
    demand(kind == "double", "type")
    return float(text)


def model(xml, code):
    tree = ElementTree.fromstring(pinned(document, xml))
    source = pinned(reader, code)
    nodes = tree.findall("setting")
    defaults = {key: (kind, value(kind, text)) for kind, key, text in re.findall(
        r"private static (bool|int|double) (S_\w+)\s*=\s*([^;\n]+);", source)}
    # Entry 91 declares a temporary before TryParse. Names in XML comments have no binding role.
    links = re.findall(r"if \(setting == (\d+)\)\s*\{\s*(?:bool enabled;\s*)?(S_\w+)\s*=", source)
    demand(tree.tag == "settings" and len(nodes) == len(defaults) == len(links) == 91 and
           [int(i) for i, k in links] == list(range(1, 92)) and set(defaults) == {k for i, k in links},
           "order or schema")
    result = {}
    for (number, key), node in zip(links, nodes):
        kind, initial = defaults[key]
        result[key] = (int(number), kind, initial, value(kind, node.text))
    return result


def schema(base):
    return model((base / document).read_bytes(), (base / reader).read_bytes())


def identity(mapping):
    return dict(pins=pins, fields=len(mapping), changed=[i for i, t, default, val in mapping.values() if val != default],
                masked=["S_Port", "S_AutoAccounts", "S_EnableConsole"])


def install(lab, meta):
    mapping = schema(lab.stage)
    demand(identity(mapping) == identity(schema(lab.root)), "checkout drift")
    meta["configuration"] = identity(mapping)
    meta["configuration"]["pins"] = source_pins((lab.stage / reader).read_bytes())
    if meta["args"]["source"] == "HEAD":
        demand(meta["configuration"]["pins"] == source_pins((lab.root / reader).read_bytes()), "reader drift")
    meta["settingsDriver"] = lab.sha(Path(__file__))
    expected = {lab.stage / document}
    if meta["args"]["color_audit"] != "omitted":
        expected.add(lab.stage / marker)
    demand(set((lab.stage / "Info").iterdir()) == expected, "unexpected input")
    demand(empty(lab.root / marker), "missing checkout color marker")
    meta["colorInput"] = marker_start(lab, meta, 0)


def empty(path):
    demand(path.is_file() and path.stat().st_size == 0 and path.resolve() == path, "invalid color marker")
    return sha256(path.read_bytes()).hexdigest()


def marker_start(lab, meta, index):
    path = lab.safe(lab.stage / marker)
    if meta["args"]["color_audit"] == "omitted" and index == 0:
        demand(not path.exists(), "unexpected color marker")
        return "omitted"
    return empty(path)


def observe(lab, meta):
    path = lab.safe(lab.stage / reader)
    before = path.read_bytes()
    site = b"setting++;"
    demand(before.count(site) == 1 and lab.sha(path) == meta["changes"]["System/Misc/Settings.cs"]["isolated"],
           "reader patch")
    lab.atomic(path, before.replace(site, b"if (setting == 91) LW.Session.Loaded();\n                        " + site))
    meta["probes"]["settingsSite"] = lab.sha(path)


def compare(mapping, rows, port):
    # The disposable file has only values of these pinned primitive fields. Keep the configured
    # port out of all receipts. The effective local listener is checked independently at runtime.
    fields, effects = {}, {}
    for line in rows:
        cols = line.split("\t")
        cut = cols[0]
        if cut == "effective":
            demand(len(cols) == 9 and cols[1] in ("started", "end") and cols[1] not in effects, "service cut")
            demand(cols[2:] == [str(port), "False", "False", "False", "True", "6000000000", "False"],
                   "service values")
            effects[cols[1]] = dict(local=True, console=False, automaticAccounts=False,
                                    testCenter=False, autoSave=True, intervalSeconds=600, logoutSave=False)
            continue
        demand(len(cols) == 3 and cut in ("loaded", "started", "end") and cols[1] in mapping, "field record")
        name = cols[1]
        demand(name not in fields.setdefault(cut, {}), "duplicate field")
        fields[cut][name] = value(mapping[name][1], cols[2])
    demand(list(fields) == ["loaded", "started", "end"] and list(effects) == ["started", "end"] and
           all(set(cut) == set(mapping) for cut in fields.values()), "missing cut")
    demand(all(fields["loaded"][name] == specification[-1] for name, specification in mapping.items()),
           "assignment mismatch")
    changes = {}
    for cut, observed in fields.items():
        diff = {name: val for name, val in observed.items() if val != fields["loaded"][name]}
        demand(not set(diff).intersection(identity(mapping)["masked"]), "guarded field drift")
        changes[cut] = diff
    loaded = {k: v for k, v in fields["loaded"].items() if k != "S_Port"}
    return dict(matched=len(mapping), effective=effects, mutations=changes, loaded=loaded)


def collect(lab, meta, event, folder):
    event["colorMarker"] = empty(lab.safe(lab.stage / marker))
    path = lab.safe(folder / "settings.tsv")
    demand(path.is_file() and path.stat().st_size < 32768, "missing witness")
    pinned(document, lab.safe(lab.stage / document).read_bytes())
    demand(lab.sha(lab.safe(lab.stage / reader)) == meta["probes"]["settingsSite"], "staged reader drift")
    event["configuration"] = compare(schema(lab.root), path.read_text("utf-8-sig").splitlines(), lab.port)
