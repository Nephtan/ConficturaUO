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
    lineage(lab, folder, event)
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


def site_map(lab):
    # Use only public authored sites. Never export serials, coordinates, names or roster contents.
    from xml.etree import ElementTree
    xml = lab.root / "Data/XMLSpawn/nests.xml"
    sites = {}
    for node in ElementTree.parse(xml).getroot():
        key = node.findtext("UniqueId")
        lab.require(key not in sites and node.findtext("Map") == "Sosaria" and
                    node.findtext("MaxCount") == "1" and node.findtext("Objects2").startswith("UndeadNest:MX=1:"),
                    "Unexpected XML source")
        sites[key] = tuple(int(node.findtext(k)) for k in ("CentreX", "CentreY", "X", "Y", "Width", "Height"))
    lab.require(len(sites) == 6, "Authored nest inventory")
    return lab.sha(xml), sites


def inspect(lab, folder, cut, xml):
    sites = {}
    cohort, seeded, resolved, rides = Counter(), Counter(), Counter(), Counter()
    owners, classes = Counter(), Counter()
    issues = Counter()
    for line in lab.safe(folder / (cut + ".roster")).read_text("utf-8-sig").splitlines():
        fields = line.split("\t")
        if fields[0] == "member":
            lab.require(len(fields) == 3 and all(x.isdecimal() for x in fields[1:]), "Member fields")
            seeded[tuple(fields[1:])] += 1
            continue
        lab.require(len(fields) == 18 and fields[0] == "site" and fields[1] not in sites, "Site fields")
        _, nest, proxy, kind, cap, n, sosaria, x, y, z, source, key, count, exact, same, cx, cy, linked = fields
        lab.require(kind in ("MonsterNest", "UndeadNest", "RatmanNest", "LizardmanNest"), "Unexpected class")
        sites[nest] = int(n)
        classes[kind] += 1
        if proxy == "0" or int(n) > int(cap):
            issues["proxyOrLimit"] += 1
        origin = "unattached" if linked == "False" else "other"
        if key in xml:
            sx, sy, left, top, width, height = xml[key]
            if (kind == "UndeadNest" and int(cap) == 30 and linked == same == sosaria == "True" and
                    count == exact == "1" and (int(cx), int(cy)) == (sx, sy) and
                    left <= int(x) <= left + width and top <= int(y) <= top + height):
                origin = "authored"
            else:
                origin = "unverified"
            owners[key] += 1
        # Distinguish additions and changed owners from a replacement with the same total.
        cohort[(nest, proxy, kind, cap, sosaria, x, y, z, source, key, origin)] += 1
    for entry in lab.safe(folder / (cut + ".links")).read_text("utf-8-sig").splitlines():
        lab.require(re.fullmatch(r"(?:nest(?:\t\d+){2}|ride(?:\t\d+){4}\t[01])", entry), "Link fields")
        if entry.startswith("nest"):
            resolved[tuple(entry.split("\t")[1:])] += 1
        else:
            rides[entry] += 1
    totals = Counter(pair[0] for pair in seeded.elements())
    if any(totals[k] != n for k, n in sites.items()) or set(totals)-set(sites):
        issues["missingRoster"] += 1
    for name, values in (("source", owners.elements()), ("defender", (m for _, m in seeded.elements())),
                         ("proxy", (s[1] for s in cohort)), ("ride", rides.elements())):
        repeats = sum(n-1 for n in Counter(values).values())
        if repeats:
            issues["duplicate" + name] += repeats
    if resolved-seeded:
        issues["foreign"] += sum((resolved-seeded).values())
    return cohort, seeded, resolved, rides, classes, issues


def changes(before, now):
    new = now[0]-before[0]
    born = {r[0] for r in new if r[-1] == "authored"} - {r[0] for r in before[0]}
    existing = {r[0] for r in now[0] if r[-1] == "authored" and r in before[0]}
    growth = Counter("newXML" if nest in born else "existingXML" if nest in existing else "other"
                     for nest, defender in (now[1]-before[1]).elements())
    return dict(lost=[sum((before[j]-now[j]).values()) for j in (0, 1, 3)],
                additions=dict(Counter(r[-1] for r in new.elements())),
                newRides=sum((now[3]-before[3]).values()), growth=dict(growth))


def lineage(lab, folder, event):
    digest, xml = site_map(lab)
    initial = folder if not event["index"] else folder.parent / "_lw0"
    base = inspect(lab, initial, "loaded", xml)
    prior = base if not event["index"] else inspect(lab, initial, "saved", xml)
    event["siteMap"] = digest
    event["lineage"] = {}
    for cut, row in event["links"].items():
        frame = inspect(lab, folder, cut, xml)
        totals = [sum(v.values()) for v in frame[:4]]
        lab.require(totals == [row[k] for k in ("nests", "members", "exact", "originals")], "Link count mismatch")
        event["lineage"][cut] = dict(kinds=dict(frame[4]), issues=dict(frame[5]),
                                    sources=dict(Counter(r[-1] for r in frame[0])),
                                    baseline=changes(base, frame), previous=changes(prior, frame))
        prior = frame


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
