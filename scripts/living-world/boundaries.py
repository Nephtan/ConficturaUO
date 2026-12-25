"""Test delayed reverse links and separate in-memory expiry from the snapshot written to disk."""
from collections import Counter
from pathlib import Path
import re
from custody import Frame

fields = ("nests proxies members exact duplicates foreign copies riders originals bonds "
          "attached contaminated over").split()


def compare_links(lab, folder, event):
    rows = {}
    for row in lab.safe(folder / "links.tsv").read_text().splitlines():
        mark, *nums = row.split("\t")
        lab.require(mark in ("loaded", "started", "pulse", "end", "saved") and mark not in rows and
                    len(nums) == len(fields) and all(s.isdecimal() for s in nums), "Link observations")
        rows[mark] = dict(zip(fields, map(int, nums)))
    lab.require(list(rows) == ["loaded", "started", "pulse", "end"] + (["saved"] if event["save"] else []),
                "Missing link cut")
    event["links"] = rows
    if event["index"]:
        before = folder.parent / ("_lw" + str(event["index"]-1)) / "saved.links"
        after = folder / "pulse.links"

        def read(path):
            links = lab.safe(path).read_text("utf-8-sig").splitlines()
            lab.require(all(re.fullmatch(r"(?:nest(?:\t\d+){2}|ride(?:\t\d+){4}\t[01])", x) for x in links),
                        "Private link format")
            return Counter(links)

        l, r = read(before), read(after)
        event["linkChanges"] = {mark: dict(Counter(line.split("\t")[0] for line in pairs.elements()))
                                for mark, pairs in (("same", l & r), ("missing", l-r), ("added", r-l))}


def expiry(lab, previous, current):
    initial, saved, loaded = (Frame(lab, root) for root in
                              (previous / "end", previous / "saved", current / "indexed"))
    counts, by_group = Counter(), Counter()
    for serial, i in initial.where.items():
        lost = serial not in saved.where
        j = loaded.where.get(serial)
        if j is None:
            counts["absent" if lost else "lostAfterWrite"] += 1
        elif initial.kind(i) != loaded.kind(j):
            counts["indexRetyped"] += 1
        elif lost:
            counts["returned"] += 1
            if initial.words[i+2] == loaded.words[j+2] and initial.words[i+3] == loaded.words[j+3]:
                counts["sameParentAmount"] += 1
        if lost:
            group = initial.group(i)
            by_group[group] += 1
            if group == "world" and initial.words[i+7] & 64:
                counts["dueRoots"] += 1
            if group == "container" and initial.words[i+2] not in saved.where:
                counts["withParent"] += 1
    counts["before"] = len(initial.where)
    counts["after"] = len(saved.where)
    counts["disk"] = len(loaded.where)
    counts["createdDuringSave"] = sum(s not in initial.where for s in saved.where)
    counts["newOnDisk"] = sum(s not in initial.where for s in loaded.where)
    return dict(counts=counts, missing=by_group)
