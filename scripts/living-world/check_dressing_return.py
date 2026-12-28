"""Read finished receipts only. Compare original, shifted, payment and final inventory clocks."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SHIFT = 600_210_000   # StockDeadline uses milliseconds, DateTime stores 100 ns ticks.


def receipt(label, digest):
    data = gzip.decompress((ROOT / "docs/living-world/evidence" / (label + ".json.gz")).read_bytes())
    assert sha256(data).hexdigest() == digest
    r = json.loads(data)
    case = r["attempts"]["DressingReturn"]
    assert r["label"] == label and r["success"] and not r["dirty"] and case["exit"] == 0 and case["accepted"]
    assert len(r["stockInputs"]) == 117 and r["cases"] == ["DressingReturn"]
    for name in ("DressingReturn", "ToolMarket", "ToolStockCases"):
        path = "scripts/living-world/" + name + ".cs.txt"
        b = subprocess.check_output(["git", "show", r["head"] + ":" + path], cwd=ROOT)
        assert r["stages"][name + ".cs"] in (sha256(b).hexdigest(), sha256(b.replace(b"\n", b"\r\n")).hexdigest())
    return case["output"]


def first(lines):
    def one(pattern):
        matches = [m.groups() for line in lines if (m := re.fullmatch(pattern, line))]
        assert len(matches) == 1, pattern
        return tuple(map(int, matches[0]))

    one(r"counter 4 cloth=12 kit=3 scissors=3 ready=0 price=2 skills=50/50")
    kit, uses = one(r"stock before 2 SewingKit (\d+) 1 (\d+)")
    shears, = one(r"stock before 2 Scissors (\d+) 1 0")
    old, = one(r"stock ready 2 Cloth (\d+) 48 0")
    garment, = one(r"stock ready 2 Bandana (\d+) 1 0")
    rest, = one(r"stock sold 2 Cloth (\d+) 38 0")
    for tag in ("ready", "sold", "end"):
        one(f"stock {tag} 2 SewingKit {kit} 1 {uses-1}")
        one(f"stock {tag} 2 Scissors {shears} 1 0")
        one(f"stock {tag} 2 Bandana {garment} 1 0")
    one(fr"medical 2 Practice 4 {kit} 1 9 \d+")
    one(fr"medical 2 Practice 4 {shears} 1 11 \d+")
    item, opened = one(r"notice 1 2 posted 2 (\d+) 10 11 (\d+) \d+")
    start, stop = one(r"standing 1 (\d+) (\d+)")
    assert start == opened - SHIFT and stop == start + 3_000_000_000
    turn, paid = one(fr"paid (\d+) {item} 10 11 (\d+)")
    assert start + 600_000_000 <= paid < stop
    one(fr"notice {turn} 3 settled 2 {item} 10 11 {start} \d+")
    one(f"stock bought 3 Bandage {item} 10 0")
    one(r"cut sold 2 .* liquid=991 starts=2 hp=140/140 need=10 bills=4")
    one(r"cut bought 3 .* liquid=989 starts=0 hp=140/140 need=0 bills=2")
    heal_turn, hp = one(fr"care (\d+) {item} 10 9 128 (\d+) 140")
    assert turn < heal_turn and 128 <= hp <= 140
    shifts = sum(int(row.split()[1]) > turn for row in lines if row.startswith("standing "))
    for side in ("2 Sale 3", "3 Listing 2"):
        one(f"medical {side} {item} 10 11 {paid - shifts * SHIFT}")
    return one, old, rest, item, (paid - start) / 1e7, hp, heal_turn


def baseline():
    lines = receipt("lw339", "191f5f7dab3496f7b9578891438ee753b2ec1162515bca5a865da447ed528e0a")
    one, old, rest, item, age, hp, heal_turn = first(lines)
    assert old != rest and hp == 140
    bid_turn, bid = one(r"notice (\d+) 3 posted 3 0 1 2 (\d+) \d+")
    assert bid_turn > heal_turn and one(fr"standing {bid_turn} (\d+) \d+")[0] == bid - SHIFT
    one(f"stock end 3 Bandage {item} 9 0")
    one(f"stock end 2 Cloth {rest} 38 0")
    one(r"cut end 3 .* liquid=989 starts=0 hp=140/140 need=1 bills=2")
    one(r"cut end 2 .* liquid=991 starts=2 hp=140/140 need=10 bills=4")
    one("outcome turn-bound rounds=48 paid=1 postings=2 steps=0 cloth=12 kit=2 scissors=2 ready=0")
    print("lw339", old, "->", rest, "age", age, "post-treatment", hp, "HP. One requested, none resupplied.")


if __name__ == "__main__":
    baseline()
