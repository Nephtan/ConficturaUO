"""Stage an aggregate observer around the unmodified one-time material migration."""
from pathlib import Path
import re


def install(lab, meta):
    lab.install(meta, "ColorAudit")
    staged = lab.stage / lab.SCRIPT
    scale = lab.safe(staged / "LWScale.cs")
    tasks = lab.safe(staged / "System/Misc/Tasks.cs")
    materials = lab.safe(staged / "System/Misc/Materials.cs")

    def once(data, site, replacement):
        lab.require(data.count(site) == 1, "Color migration site")
        return data.replace(site, replacement)

    anchor = b"last = Stopwatch.GetTimestamp();"
    lab.atomic(scale, once(scale.read_bytes(), anchor, anchor + b"\n                LW.ColorAudit.Origin = last;"))
    marker = b'File.Exists("Info/colors.set")'
    text = once(tasks.read_bytes(), marker, b"LW.ColorAudit.Present(" + marker + b")")
    start = text.index(b"public static void UpdateMaterialColors()")
    end = text.index(b"public static bool IsColorUpdating", start)
    old = text[start:end].replace(b"\r\n", b"\n")
    loop = b"for (int i = 0; i < list.Count; ++i)"
    changed = once(old, loop, b"LW.ColorAudit.Candidates(list.Count);\n                " + loop)
    changed = once(changed, b"\n        }\n", b"\n            LW.ColorAudit.Finished();\n        }\n")
    lab.atomic(tasks, text[:start] + changed + text[end:])

    data = materials.read_bytes()
    start = data.index(b"public static void ConvertMaterial(Item item)")
    end = data.index(b"\n        }", start)
    body = data[start:end]
    changed, count = re.subn(rb'item\.Hue = (GetMaterialColor\("[a-z ]+", "alter", 9999[89]\));',
                             rb"item.Hue = LW.ColorAudit.Assign(\1);", body)
    lab.require(count == body.count(b"item.Hue = ") == 112, "Color assignment count")
    lab.atomic(materials, data[:start] + changed + data[end:])
    meta["probes"].update(Scale=lab.sha(scale), colorTimer=lab.sha(tasks), colorChanges=lab.sha(materials),
                          colorDriver=lab.sha(Path(__file__)))


def collect(lab, event, folder):
    path = lab.safe(folder / "colors.tsv")
    if path.exists():
        data = path.read_text("utf-8-sig").splitlines()
        lab.require(len(data) == 1 and re.fullmatch(r"\d+\t\d+\t\d+\t(True|False)\t\d+\t\d+", data[0]),
                    "Color migration record")
        event["colorAudit"] = data[0]
