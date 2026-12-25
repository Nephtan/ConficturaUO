"""Negative controls for the accounting code, never evidence of game outcomes."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import sys

from check_cycle import through_save, read
from check_offers import examine
from iron import trace
from ore_inputs import extraction
from smith_inputs import allocate
from work_pair import paths


def combine():
    log = []

    def add(*args):
        log.append("\t".join(map(str, (len(log), args[0], 100, *args[1:]))))

    add("cash", "after", "Purchase", 40, 77, "Pickaxe", 1, 22, 0, 0, 978, 1, 1, 50, 1)
    for i, item in enumerate((81, 82, 83)):
        add("made", item, "IronOre", 1, 6585, "Gather", 0, True, 1, 10, 10, 0)
        add("swing", 77, 50-i, 49-i, False, "Mining", 500, 500, False, True, 1, 1, 0)
        for art in (6585, 6584):
            add("use", "ore", "before", item, "IronOre", 1, art, 0, 100, 100, False)
            add("use", "ore", "after", item, "IronOre", 1, art-1, 0, 100, 100, False)
    for item in (82, 83):
        add("combine", 81, item, "IronOre", "IronOre", 6583, 6583, 2, True, True)
        add("use", "ore", "before", 81, "IronOre", 2, 6583, 0, 100, 100, False)
        if item == 83:
            add("made", 88, "IronIngot", 1, 7154, "Smelt", 0, True, 1, 10, 10, 0)
        add("use", "ore", "after", 81, "IronOre", int(item == 82), 6583, 0, 100, 100, False)

    def replay(rows):
        return extraction(dict(args={}, boots=[dict(index=0, town=rows)]), 100)

    observed = replay(log)
    assert not observed["gaps"] and len(observed["combinations"]) == 2 and not observed["remainingOre"]
    source = observed["ingots"][88]
    assert source["ore"] == [81, 82, 83] and source["lostHalfIngots"] == 10
    assert source["wear"] == Fraction(66, 50)
    for item in ("82", "83"):
        match = "\tcombine\t100\t81\t" + item + "\t"
        x = replay([line for line in log if match not in line])
        assert x["gaps"] and x["missingLinks"] and not x["ingots"]
        duplicate = replay([line.replace(match, "\tcombine\t100\t81\t87\t") for line in log])
        assert duplicate["gaps"] and not duplicate["ingots"]
    print("mock input controls passed, three paid charges once, two omitted and two unknown donor cases rejected")


def retained(data):
    label = data["args"]["label"]
    if label == "lw22":
        offers = list(examine(data))
        first, = [a for a in offers if a["item"] == 1073857136 and a["boot"] == 1]
        second, = [a for a in offers if a["item"] == 1073858031 and a["boot"] == 1]
        assert first["owner"] == second["owner"]
        assert first["item"] == 1073857136 and first["transferHook"] and first["observedMs"] >= 60000
        assert second["item"] == 1073858031 and second["observedMs"] == 21077
        assert second["eligibleCeilingMs"] == 0 and second["eligibleTimeCensored"]
        sale, = second["laterNPCSales"]
        assert (sale["gold"], sale["paidMs"], sale["shelfDelta"]) == (10, 35176, 4)
        print(label, "censored, later counter receipt separate")
        return
    runs = list(paths(data)) if "workPair" in data else [("single", data)]
    for name, trial in runs:
        paid = through_save(trial)
        result = trace(paid)
        if label == "lw47":
            assert not result["gaps"]
            received, = result["transfers"]
            assert received["item"] == 1073903699 and received["units"] == 10
            assert sum(a.get("fromPeer", 0) for a in result["attempts"]) == 10
            costs = allocate(paid, result)
            assert sum(v["consumed"] for a in costs["attempts"] for v in a["inputs"] if v["source"] == "peer") == 10
        if label == "lw54":
            first = result["asks"][0]
            assert first["item"] == 1073902911 and first["announcedMs"] - first["postedMs"] == 1
            assert first["production"] is None
            assert result["extraction"]["missingLinks"][0] == (2, 67289, 1073899143, [1073900243])
        # Announcement can cross a timestamp boundary without changing the native opening clock.
        for offer in result["asks"][:1]:
            altered = deepcopy(paid)
            group = altered["boots"][offer["boot"]]["town"]
            index = offer["announcement"]
            fields = group[index].split("\t")
            assert fields[1] == "market" and int(fields[9]) == offer["item"]
            fields[0] = str(int(fields[0]) + 1)
            group[index] = "\t".join(fields)
            after = trace(altered)["asks"][0]
            for k in ("item", "openedUtc", "eligibleCeilingMs", "qualifiedOrPaid", "observedMs"):
                assert offer[k] == after[k]
            if offer["product"] == "IronIngot":
                assert offer["production"] == after["production"]
        print(label, name, "asks", len(result["asks"]), "unresolved mining events", len(result["gaps"]))


if __name__ == "__main__":
    combine()
    for path in sys.argv[1:]:
        retained(read(Path(path)))
