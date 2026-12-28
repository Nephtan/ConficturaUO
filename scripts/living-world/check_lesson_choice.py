"""Compare only the resident lesson selector. No shard, script runtime, timer or lab driver."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import gzip
import json
import os
import re
import subprocess
import sys

from lesson_choice import candidate


here = Path(__file__).resolve().parent
root = here.parents[1]
scripts = root / "Data/Scripts"
evidence = root / "docs/living-world/evidence"
orders = (scripts / "Custom/Shardfolk/WorkshopOrders.cs").read_text("utf-8-sig")
draft = candidate(orders)
counts = {"Blacksmithy": (128, 121), "Tinkering": (218, 61), "Carpentry": (94, 33),
          "Tailoring": (202, 163), "BowFletching": (14, 8)}


def block(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def source(path):
    return (scripts / path).read_text("utf-8-sig")


def types():
    # Only simple, unambiguous inheritance chains used by this catalogue.
    pattern = r"(?:abstract\s+)?(?:partial\s+)?class [A-Za-z0-9_]+\s*:\s*[\w.]+"
    text = subprocess.check_output(["rg", "-U", "--no-heading", "-I", "--no-line-number", "-g", "*.cs",
                                    "-g", "!**/bin/**", "-g", "!**/obj/**", "-o", pattern,
                                    "Data/Scripts", "Data/System/Source"], cwd=root, timeout=60).decode("utf8")
    table = defaultdict(set)
    for line in re.findall(pattern, text):
        child, base = line.split(":")
        table[child.split()[-1]].add((base.strip().split(".")[-1], "abstract" in child))
    return table


def ordinary(name, table):
    text = block(source("Trades/Crafting/Def" + name + ".cs"), "public override void InitCraftList()", "\n        }")
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    text = re.sub(r"if \(!Core.AOS\)\s*\{[^{}]*\}", "", text)
    assert set(re.findall(r"\bif\s*\(([^)]*)\)", text)) <= {"Core.AOS", "Core.SE"}
    assert not re.search(r"\b(?:for|foreach|while)\b", re.sub(r'"[^"]*"', "", text))
    seen, rows = set(), []
    for call in re.finditer(r"\b(AddCraft|AddRes|AddSkill|SetUse\w+|SetNeeded\w+)\s*\((.*?)\);", text, re.S):
        if call[1] != "AddCraft":
            assert indexed and call[2].strip().startswith("index,") and "false" not in call[2]
            rows[-1][-1] = rows[-1][-1] or call[1]
            continue
        indexed = text[:call.start()].strip().endswith("index =")
        args = next(csv.reader([call[2].replace("\n", "")], skipinitialspace=True))
        item, _, label, low, high, material, _, units, _ = [v.strip() for v in args]
        item, material = [re.fullmatch(r"typeof\((\w+)\)", v)[1] for v in (item, material)]
        skip = "duplicate" if item in seen else None
        seen.add(item)  # CraftItemCol.SearchFor returns the first, including ineligible ones.
        if material not in {"BaseLog", "Log", "IronIngot", "Board", "Leather", "Cloth"}:
            skip = skip or "input"
        floor = 0.5 if name not in ("Blacksmithy", "Tinkering") or label in ("1044258", "1046445") else 0.0
        rows.append([item, "Log" if material == "BaseLog" else material, int(units), float(low), float(high), floor, skip])
    for row in rows:
        if row[-1]:
            continue
        item = row[0]
        path = set()
        while item not in ("Item", "Container", "CustomCraft"):
            assert item not in path and len(table[item]) == 1, item
            path.add(item)
            item, abstract = next(iter(table[item]))
            assert len(path) > 1 or not abstract
        if item != "Item":
            row[-1] = item
    assert len(rows) == text.count("AddCraft(") == counts[name][0]
    live = [r[:-1] for r in rows if not r[-1]]
    assert len(live) == counts[name][1]
    return live, dict(Counter(r[-1] for r in rows if r[-1]))


def fixture():
    original, changed = [block(s, "        private static Order Lesson(", "        private static GenericBuyInfo PracticeLine(")
                         for s in (orders, draft)]
    assert draft.replace(changed, original) == orders
    parts = {
        "// @original": original.replace("Order Lesson(", "Order Original("),
        "// @candidate": changed,
        "// @learn": block(orders, "        private static bool HasRoom(", "        internal static bool Materials("),
        "// @chance": block(source("Trades/Core/CraftItem.cs"), "        public double GetSuccessChance(", "        public void Craft("),
        "/* @cost */": block(source("Mobiles/Base/ShopOrder.cs"), "        internal static bool AddCost(", "        internal bool Add(")
    }
    text = (here / "LessonProjection.cs.txt").read_text("utf-8-sig")
    for slot, body in parts.items():
        assert text.count(slot) == 1
        text = text.replace(slot, body)
    return text


def execute(program, data):
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
    with TemporaryDirectory(dir=root, prefix="lesson-") as directory:
        path = Path(directory) / "Projection.cs"
        path.write_text(program, encoding="utf8", newline="\n")
        subprocess.run([compiler, "/nologo", "/warnaserror+", "/optimize+", "/out:Projection.exe", path.name],
                       check=True, cwd=directory, timeout=60)
        return subprocess.run([path.with_suffix(".exe")], input="\n".join(data)+"\n", text=True,
                              stdout=subprocess.PIPE, check=True, timeout=90, cwd=directory).stdout.splitlines()


def probability(row, value):
    _, _, _, low, high, floor = row
    if not low <= value < high:
        return None  # CanLearn excludes no-challenge and zero-width windows.
    p = (value - low) / (high - low)
    output = floor + (1-floor)*p
    return (p, output) if output > 0 else None


def gain(p, base, cap, total_room, divisor):
    # Independent expectation over the passive roll, not the subsequent item roll.
    if base < 10:
        return 1.0
    room = total_room + (cap-base)/cap
    def on(success):
        chance = (room/divisor + (1-p)*(0.5 if success else 0.0))/divisor
        return min(1.0, max(0.01, chance))
    return p*on(True) + (1-p)*on(False)


def trial(material, value, units=60, price=1, owned=False, cash=1000, held=None, unsold="-",
          flag="ok", base=None, cap=125):
    return (material, value, value if base is None else base, cap, units, price, cash,
            (units if owned else 0) if held is None else held, "owned" if owned else "shop", unsold, flag)


def grid(recipes):
    for material in sorted({r[1] for r in recipes}):
        sizes = sorted({r[2] for r in recipes if r[1] == material and r[2] <= 60})
        for tenth in range(1251):
            value = tenth/10
            yield trial(material, value)
            for units in sizes:
                yield trial(material, value, units, units, True)


def verify(recipes, tools, case, actual):
    mat, value, base, cap, stock, price, cash, held, mode, unsold, flag = case
    owned = mode == "owned"
    legal = {}
    if (base < cap and stock > 0 and price > 0 and held == (stock if owned else 0)
            and flag not in ("full", "lock", "spent", "absent")):
        for row in recipes:
            name, material, units = row[:3]
            if material != mat or units > stock or (owned and units != stock):
                continue
            cost = price if owned else price*units
            chances = probability(row, value)
            if chances and cost <= 60 and (owned or cost <= cash-250):
                key = "%s/%d/%d" % (name, cost, 0 if owned else units)
                legal[key] = (cost, chances)
    original, changed = actual.split()
    assert original == min(legal, key=lambda k: legal[k][0], default="-"), (case, actual, legal)
    if original == "-":
        assert changed == "-"
        return "blocked"
    baseline, (p, success) = legal[original]
    if original == changed:
        return "retained"
    # Challenge the final pair, independent of the draft's sequential tie comparisons.
    cost, (q, improvement) = legal[changed]
    assert baseline == cost and changed.split("/")[1:] == original.split("/")[1:]
    assert original.split("/")[0] not in tools and changed.split("/")[0] != unsold
    assert improvement > success and flag not in ("legacy", "sample"), (case, actual, p, q)
    for g in (2, 1.5, 1.4, 1.3, 1.2, 1.1, 1):
        for room in (0, 0.001, 0.25, 0.75, 1):
            assert gain(q, base, cap, room, g) + 1e-14 >= gain(p, base, cap, room, g), (case, actual)
    return "changed"


def controls():
    for value in (25, 25.1, 25.2, 30.1, 37.5, 49.9, 50, 55, 79.9, 80, 95):
        yield str(value), trial("IronIngot", value, 44, 5)
    for flag in ("full", "lock", "spent", "legacy"):
        yield flag, trial("IronIngot", 25.1, 1, 5, flag=flag)
    for label, options in [("noStock", dict(units=0)), ("owned", dict(units=1, owned=True, cash=0)),
                           ("wrongCount", dict(units=1, owned=True, held=2)), ("mixed", dict(held=1)),
                           ("tooDear", dict(price=61)), ("overflow", dict(price=2147483647)),
                           ("exactBudget", dict(price=60, cash=310)), ("reserve", dict(cash=254)),
                           ("skillCap", dict(base=100, cap=100)), ("nearCap", dict(base=99, cap=100)),
                           ("effective", dict(base=25)), ("sample", dict(unsold="SpoonLeft", flag="sample")),
                           ("unsoldCraft", dict(unsold="SpoonLeft"))]:
        yield label, trial("IronIngot", 25.1, **{"price": 5, **options})


def shelves(name):
    # Actual opening terms. Availability of skill, a suitable kit and access is conditional.
    if name == "Blacksmithy":
        for value in (20, 39, 39.1, 50):
            yield "smith/" + str(value), trial("IronIngot", value, 65, 5)
    elif name == "Tinkering":
        yield "tinker/50", trial("IronIngot", 50, 65, 5)
        yield "shop/last5g", trial("IronIngot", 25.2, 45, 5, cash=938)
        yield "held/last5g", trial("IronIngot", 25.2, 1, 5, True, cash=933)
    elif name == "Tailoring":
        yield "tailor/no-kit", trial("Cloth", 50, 824, 3, flag="absent")
        yield "tailor/if-equipped-9", trial("Cloth", 50, 9, 2)
        yield "tailor/if-equipped-824", trial("Cloth", 50, 824, 3)
    else:
        yield name + "/50", trial("Board", 50, 46, 5)
        yield name + "/board", trial("Board", 70 if name == "BowFletching" else 25, 46, 5)


def compare():
    table = types()
    registry = block(orders, "private static readonly TownTrade.ShoppingList Smith", "internal static bool WorkTool(")
    fields = block(source("Custom/Shardfolk/Errands.cs"), "ShoppingList Timber =", "ShoppingList FoodList =")
    tools = set(re.findall(r"typeof\((\w+)\)", registry + fields))
    assert {"Tongs", "Scissors", "Hammer", "SewingKit", "Pickaxe", "Shovel"} <= tools
    vectors, checks, summary = [], [], {}
    digest = sha256()
    for name in counts:
        recipes, skip = ordinary(name, table)
        summary[name] = dict(ordinary=len(recipes), excluded=skip, cases=defaultdict(Counter), changes=Counter())
        vectors.append("catalog")
        for row in recipes:
            vectors.append("item " + " ".join(map(str, row)) + (" tool" if row[0] in tools else " other"))
        for case in grid(recipes):
            checks.append((name, recipes, case, ""))
            vectors.append(" ".join(map(str, case)))
        for label, case in [*shelves(name), *(controls() if name == "Tinkering" else ())]:
            checks.append((name, recipes, case, label))
            vectors.append(" ".join(map(str, case)))
    program = fixture()
    answers = execute(program, vectors)
    examples = {}
    for (name, recipes, case, label), actual in zip(checks, answers, strict=True):
        state = verify(recipes, tools, case, actual)
        if label:
            examples[label] = actual
        else:
            summary[name]["cases"][case[8]][state] += 1
            if state == "changed":
                summary[name]["changes"][" -> ".join(s.split("/")[0] for s in actual.split())] += 1
        digest.update((name+str(case)+actual+"\n").encode())
    assert examples["25"] == "SpoonLeft/5/1 SpoonLeft/5/1"
    assert examples["25.1"] == examples["25.2"] == examples["effective"] == "MapmakersPen/5/1 SpoonLeft/5/1"
    assert examples["owned"] == "MapmakersPen/5/0 SpoonLeft/5/0"
    assert examples["exactBudget"] == "MapmakersPen/60/1 SpoonLeft/60/1"
    assert examples["30.1"] == "Hammer/5/1 Hammer/5/1"
    assert examples["79.9"] == examples["30.1"] and examples["80"] == "Lockpick/5/1 Lockpick/5/1"
    assert examples["shop/last5g"] == examples["25.2"] and examples["held/last5g"] == examples["owned"]
    assert examples["smith/39"] == examples["smith/39.1"] == "AssassinSpike/15/3 AssassinSpike/15/3"
    assert examples["smith/20"] == "AssassinSpike/15/3 Dagger/15/3"
    assert examples["tailor/no-kit"] == examples["tailor/if-equipped-9"] == "- -"
    for role, product in (("tinker/50", "Hammer/5/1"), ("smith/50", "Leafblade/25/5"),
                          ("tailor/if-equipped-824", "Skirt/30/10"), ("Carpentry/50", "Club/25/5"),
                          ("BowFletching/50", "Bow/35/7")):
        assert examples[role].split() == [product, product]
    assert examples["unsoldCraft"] == "MapmakersPen/5/1 SpoonRight/5/1"
    for label in ("nearCap", "legacy", "sample"):
        assert examples[label] == "MapmakersPen/5/1 MapmakersPen/5/1"
    for label in ("lock", "full", "spent", "noStock", "wrongCount", "mixed", "tooDear", "overflow", "reserve", "skillCap"):
        assert examples[label] == "- -"
    return dict(disciplines=summary, focused=examples, pairCount=len(answers), pairs=digest.hexdigest(),
                projection=sha256(program.encode()).hexdigest(), alternative=sha256(draft.encode()).hexdigest(),
                original=sha256(orders.encode()).hexdigest())


def history():
    raw = gzip.decompress((evidence / "lw300.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "17f7b6fbd315f16fc3a50359a7c7ff4b95ffb0b38b974808e6881b2e27af0344"
    period = json.loads(raw)["boots"][1]
    assert period["configuration"]["loaded"]["S_SkillGain"] == 0
    rows = [v.split("\t") for v in period["town"]]
    def events(tag, who="547"):
        return [r for r in rows if r[1:3] == [tag, who]]
    money = [r for r in events("cash") if r[3:5] == ["after", "Training"]]
    assert [v[2:] for v in events("retail", "65610") if v[3] == "IronIngot"][0] == ["65610", "IronIngot", "65", "5"]
    assert ["Board", "46", "5"] in [v[3:] for v in events("retail", "65612") if int(v[0]) < 1000]
    assert ["UncutCloth", "9", "2"] in [v[3:] for v in events("retail", "65625") if int(v[0]) < 1000]
    assert ["UncutCloth", "824", "3"] in [v[3:] for v in events("retail", "65634") if int(v[0]) < 1000]
    last = money[-1]
    assert last[11:13] == ["933", "0"]
    assert any(r[3:6] == ["before", "65610", last[6]] and r[7] == "IronIngot" and r[10:13] == ["45", "65", "5"]
               for r in events("shelf"))
    live = period["book"]["people"]["547"]["live"]
    assert [r[1] for r in live] == ["Grant", "Practice"] + ["Training"] * 12
    assert sum(r[5] for r in live[2:-1]) == 55 and sum(r[5] for r in live[2:]) == 60
    assert live[1][2:6] == [65602, 1073758006, 1, 7]
    inputs = events("input")
    crafts = events("recipe")
    assert len(money) == len(inputs) == len(crafts)//2 == len(period["book"]["people"]["547"]["starts"]) == 12
    for i, (paid, debit, begin, end) in enumerate(zip(money, inputs, crafts[::2], crafts[1::2], strict=True)):
        assert paid[5] == "65610" and paid[7:10] == ["IronIngot", "1", "5"]
        assert debit[4:7] == paid[6:9] and begin[7] == end[7] == paid[6]
        assert begin[3] == "try" and end[3] == "end" and int(paid[0]) < int(begin[0]) < int(end[0])
        assert begin[4] == end[4] == ("MapmakersPen" if i else "SpoonLeft")
        assert begin[5] == end[5] == "1073758006" and [int(begin[6]), int(end[6])] == [62-i, 61-i]
        assert begin[9] == "1" and end[9] == "0"
    assert all(r[7] == "Lesson" for r in events("made"))
    assert sorted({int(r[8]) for r in events("skills")}) == [250, 251, 252]
    primary = events("primary", "542")
    assert len(primary) == 225 and sorted(Counter(r[4] for r in primary).values()) == [9] * 25
    assert sum(r[4] == "65625" for r in primary) == 9 and not any(r[4] == "65602" for r in primary)
    assert all(r[7] == "tool" and r[-1] == "0" for r in primary)
    assert sum(r[3] == "no-tool-road" for r in events("notice", "542")) == 9
    for name, term in (("access-local", "True"), ("access-public", "True:True")):
        assert sum(r[3] == name and r[4].startswith("WorkshopSupply:" + term) for r in events("reason", "542")) == 9
    assert [t[1] for t in period["book"]["people"]["542"]["live"]] == ["Grant"]
    assert not events("recipe", "542") and not any(r[1] == "retail" and r[3] == "SewingKit" for r in rows)
    return dict(raw=sha256(raw).hexdigest(), paidIron=12, spent=60, charges=12, visibleBaseTenths=[250, 251, 252],
                tailor=dict(searches=9, negativeRows=225, distinctCounters=25, observedKitLines=0))


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--record"]):
        raise SystemExit("Use assertions and no arguments for replay")
    assert subprocess.check_output(["git", "rev-parse", "HEAD:Data"], cwd=root).strip() == b"aa997a85c1952fa308fd27dc8d7236f1f725f832"
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", "Data"], cwd=root)
    result = dict(lw300=history(), **compare())
    note = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if sys.argv[1:]:
        with (root / "output/lw/lesson-choices.json").open("x", encoding="utf8", newline="\n") as file:
            file.write(note)
    else:
        assert json.loads((evidence / "lesson-choices.json").read_text()) == result
    print(result["pairCount"], "offline pairs including", len(result["focused"]), "focused inputs", result["pairs"])
    for name, record in result["disciplines"].items():
        print(name, record["ordinary"], dict(record["cases"]))
