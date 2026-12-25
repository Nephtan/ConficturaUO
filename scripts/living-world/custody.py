"""Reconcile two in-stage entity images, retaining only aggregate structural changes."""
from collections import Counter, defaultdict
import re
import sys

actors = ("unknown", "player", "clone", "hire", "native", "resident")
mobile = "type category holding spawner master summoner rider state deleted".split()
item = "type parent amount spawner layer owner flags art hue".split()


class Frame:
    def __init__(self, lab, path):
        lab.require(sys.byteorder == "little", "Observation endian")
        self.words = memoryview(lab.safe(path.with_suffix(".bin")).read_bytes()).cast("i")
        self.types = lab.safe(path.with_suffix(".types")).read_text("utf-8-sig").splitlines()
        self.mobiles, self.items = self.words[:2]
        lab.require(len(self.words) == 2 + 10*(self.mobiles+self.items), "Truncated custody census")
        self.start = 2 + 10*self.mobiles
        self.where = {self.words[i]: i for i in range(2, len(self.words), 10)}
        lab.require(len(self.where) == self.mobiles+self.items and min(self.where) > 0, "Nonunique entities")
        self.dangling = Counter()

    def kind(self, i):
        code = self.words[i+1]
        if not 0 <= code < len(self.types):
            raise ValueError("Unknown entity code")
        return self.types[code]

    def group(self, i):
        w = self.words
        if i < self.start:
            return actors[w[i+2]]
        if w[i+7] & 16:
            return "house"
        path = i
        protected = False
        for _ in range(256):
            if path < self.start:
                return actors[w[path+2]] + "Inventory"
            if w[path+7] & 3:
                protected = True
            parent = w[path+2]
            if not parent:
                if protected:
                    return "secured"
                return "container" if path != i else "world"
            path = self.where.get(parent, 0)
            if not path:
                return "missingRoot"
        raise ValueError("Unbounded custody chain")

    def survey(self):
        w = self.words
        c = Counter()
        for at in self.where.values():
            group = self.group(at)
            c[group] += 1
            if at < self.start:
                attrs = mobile
                refs = (3, 4, 5, 6, 7)
                if w[at+8] & 1:
                    c["stabled"] += 1
            else:
                attrs = item
                refs = (2, 4, 6)
                if w[at+7] & 32:
                    c["internal"] += 1
            for k in refs:
                if w[at+k]:
                    name = attrs[k-1]
                    c[name] += 1
                    if name == "spawner" and w[at+k] <= -2:
                        c["regionSpawners"] += 1
                    elif w[at+k] not in self.where:
                        self.dangling[name] += 1
        return dict(mobiles=self.mobiles, items=self.items, counts=c, unresolved=self.dangling)


def compare(lab, previous, current, indexed=False):
    left = Frame(lab, previous / ("indexed" if indexed else "saved"))
    right = Frame(lab, current / "started")
    if indexed:
        import origins
        summary = origins.check(lab, previous, left)
    start, end = left.survey(), right.survey()
    changed = defaultdict(Counter)
    types = defaultdict(Counter)
    counts = Counter()
    protected = Counter()
    internal = Counter()
    changes_by_region = Counter()
    additions = Counter()
    bags = Counter()
    bag_types = {"Server.Items." + t for t in
                 ("SmallBagofHolding", "MediumBagofHolding", "LargeBagofHolding", "SackOfHolding")}

    def record(frame, i, change):
        group = frame.group(i)
        key = "mobile" if i < frame.start else "item"
        changed[group][change] += 1
        counts[key + "-" + change] += 1
        if key == "item" and frame.words[i+7] & 32:
            internal[change] += 1
        if change == "added" and group in ("world", "container"):
            root = i
            while frame.words[root+2]:
                root = frame.where[frame.words[root+2]]
            owner = frame.kind(root)
            if re.fullmatch(r"Server[.A-Za-z0-9_+]+", owner):
                additions[("new" if frame.words[root] not in left.where else "old") +
                          (" child " if root != i else " root ") + owner] += 1
        if group in ("world", "container", "native", "nativeInventory") or change in ("art", "hue"):
            t = frame.kind(i)
            if re.fullmatch(r"Server[.A-Za-z0-9_+]+", t):
                types[key + "-" + change][t] += 1
        if group not in ("world", "container", "native", "nativeInventory"):
            protected[group] += 1

    before, after = left.words, right.words
    for serial, i in left.where.items():
        j = right.where.get(serial)
        if i >= left.start and left.kind(i) in bag_types:
            bags[left.kind(i)] += 1
            if j is None or right.kind(j) != left.kind(i):
                bags["missingOrReplaced"] += 1
            elif before[i+2:i+10] != after[j+2:j+10]:
                bags["changed"] += 1
        if j is None:
            record(left, i, "missing")
            continue
        if left.kind(i) != right.kind(j) or (i < left.start) != (j < right.start):
            record(left, i, "type")
            continue
        fields = mobile if i < left.start else item
        if i < left.start and before[i+4] != after[j+4]:
            a, b = before[i+4], after[j+4]
            if a <= -2 and b <= -2:
                changes_by_region[str(-a-2) + " to " + str(-b-2)] += 1
        for k in range(2, 10):
            if before[i+k] != after[j+k]:
                record(left, i, fields[k-1])
        if i >= left.start and left.group(i) != right.group(j):
            record(left, i, "rootCategory")
    for serial, j in right.where.items():
        if serial not in left.where:
            record(right, j, "added")
    result = dict(before=start, after=end, changed=changed, counts=counts, protectedChanges=protected,
                  bags=bags, regionMoves=changes_by_region, originTypes=additions.most_common(32),
                  internal=internal, commonTypes={k: v.most_common(16) for k, v in types.items()})
    if indexed:
        result["index"] = summary
    return result
