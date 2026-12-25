"""Independently expand the current loops back into the Shardfolk chance sites."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

base = "d08944ac2e3d2f0b1bafed9b5de2268011b17077"
file = "Data/Scripts/System/Misc/Build.cs"
old = subprocess.check_output(["git", "show", base + ":" + file]).decode("utf8")
new = Path(file).read_text("utf8")
method = "        public static void PlantGardens()"
helper = "        // Plot bounds are inclusive."
start, end = new.index(helper), new.index(method)
assert new[:start] == old[:old.index(method)]
assert new[start:end].splitlines()[2:] == """        private static void PlantPlot(Map map, string crop, int x1, int y1, int x2, int y2, int z)
        {
            const int plantChance = 10;

            for (int x = x1; x <= x2; ++x)
            {
                for (int y = y1; y <= y2; ++y)
                {
                    if (plantChance >= Utility.RandomMinMax(1, 100))
                    {
                        Item plant = GetPlant(crop);
                        plant.MoveToWorld(new Point3D(x, y, z), map);
                    }
                }
            }
        }

""".splitlines()
assert len(new.split(method)) == 2
# No changes to the sweep, crop construction or remaining classes.
def split(source, marker):
    tail = source.split(method)[1]
    prefix, sep, body = tail.partition("            " + marker)
    part, close, rest = (sep + body).partition("\n        }\n")
    assert prefix and sep and part and close and rest
    return prefix, part, rest


before, original, after = split(old, "if (plantChance")
pre, candidate, post = split(new, "PlantPlot(")
assert before.replace("            int plantChance = 10;\n\n", "", 1) == pre and post == after
rows = []
facets = Counter()
plots = 0
for line in candidate.splitlines():
    if not line.strip():
        continue
    if line.strip() in ("thisCrop = RandomCrop();", "string thisCrop = RandomCrop();"):
        rows.append(line)
        continue
    matched = re.fullmatch(r' +PlantPlot\(Map\.(\w+), ("[a-z]+"|thisCrop), (-?\d+(?:, -?\d+){4})\);', line)
    assert matched, line
    facet, crop, bounds = matched.groups()
    x1, y1, x2, y2, z = map(int, bounds.split(", "))
    assert x2 >= x1 and y2 >= y1
    plots += 1
    for x in range(x1, x2+1):
        for y in range(y1, y2+1):
            facets[facet] += 1
            rows.append(f"""            if (plantChance >= Utility.RandomMinMax(1, 100))
            {{
                Item plant = GetPlant({crop});
                plant.MoveToWorld(new Point3D({x}, {y}, {z}), Map.{facet});
            }}""")
ordered = "\n".join(rows)
expected = "\n".join(line for line in original.splitlines() if line.strip() and line.strip().strip("/"))
assert ordered == expected
assert plots == 394 and sum(facets.values()) == 9052 and ordered.count("RandomCrop()") == 75
print(plots, "plots", dict(facets), "75 choices", hashlib.sha256(ordered.encode()).hexdigest())


def rotations(name):
    with (gzip.open if name.endswith(".gz") else open)(name, "rt") as fh:
        rec = json.load(fh)
    assert rec["success"] and rec["args"]["world"] == "empty" and len(rec["boots"]) == 2
    assert rec["args"]["probe"] == "Gardens" and rec["args"]["cold"]
    sequence = []
    times = []
    for boot in rec["boots"]:
        assert boot["audited"] and not boot.get("forced") and len(boot["plantings"]) == 4
        for event in boot["plantings"]:
            sequence.append(tuple(event[k] for k in ("seed", "count", "next", "digest")))
            times.append(round(event["ticks"] / 10000, 3))
    assert [r[0] for r in sequence] == [-1, 15, 42, 2311, -1, 77, 6006, 11799]
    assert sequence[0][1] == 0 and all(r[1] > 0 for r in sequence[1:])
    assert sequence[3][1::2] == sequence[4][1::2]
    print(name, "counts", [r[1] for r in sequence], "ms", times)
    return rec, sequence


if len(sys.argv) > 1:
    assert len(sys.argv) == 3
    a, baseline = rotations(sys.argv[1])
    b, comparison = rotations(sys.argv[2])
    assert a["dataTree"] == b["dataTree"] and a["probes"] == b["probes"]
    assert not a["edits"] and list(b["edits"]) == [file]
    assert baseline == comparison
    print("All rotations, streams and cold plantings agree.")
