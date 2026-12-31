"""Compare the compiled-in role groups with the anonymous Dec 23 summary. No save or accounts."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

SUMMARY = "467b1408db2c6d7ae675ac7cae0ffca4ab51c811c63a73650841ef689067fb6d"
PROJECTION = "cc15b1ae6187070cfb64869ca7d5f84e47d246b738e28760487c099cb0795a7a"
STYLES = {"Light layers":"Light", "Outer layer":"Outer", "Armor layers":"Field"}


def compare(path=None):
    source = Path(__file__).resolve().parents[2]/"Data/Scripts/Custom/Shardfolk/ResidentBuild.cs"
    definitions = source.read_text(encoding="utf-8")
    pattern = r"new ResidentBuild\(SkillName\.(\w+), (\d+), ([.\d]+), ([.\d]+), ([.\d]+), Style\.(\w+)\)"
    rows = re.findall(pattern, definitions)
    assert len(rows) == definitions.count("new ResidentBuild(") == 32
    assert len({r[0] for r in rows}) == 14
    assert sha256(json.dumps(rows, separators=(",",":")).encode()).hexdigest() == PROJECTION
    if path is not None:
        raw = path.read_bytes()
        assert sha256(raw).hexdigest() == SUMMARY
        data = json.loads(raw)
        assert [data[k] for k in ("ordinary","livingEquippedWithBase","uniqueExactPairMatches")] == [1490,1251,531]
        expected = []
        for r in data["roles"]:
            assert sum(p["Players"] for p in r["Variants"]) == r["Pool"]
            skill = r["Partner"] if r["Role"] == "Adventurer" else r["Main"]
            for p in r["Variants"]:
                assert p["Players"] >= 5 and all(p[k] == r[k] for k in ("Role","Main","Partner"))
                expected.append((skill,str(p["Players"]),*("%g" % p["Mid "+s] for s in ("Str","Dex","Int")),
                                 STYLES[p["Worn style"]]))
        assert rows == expected
    print("14 pools, 32 groups: matched", "grouped source" if path else "recorded projection")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) > 2:
        raise SystemExit("Use assertions and optionally the grouped reference JSON")
    compare(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
