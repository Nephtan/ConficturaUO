"""Reconstruct local ages from Dusk's retained opening and closing snapshots and UTC samples."""
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree
from check_fallback import dusk
from check_scale import read
from check_work_pair import rows

# [TimeZoneInfo]::Local.GetUtcOffset([DateTime]::new(639337975207520766,[DateTimeKind]::Utc)).Ticks
offset = -216000000000


def region_at(x, y):
    source = Path(__file__).resolve().parents[2] / "Data/System/XML/Regions.xml"
    facet = ElementTree.parse(source).getroot().find("./Facet[@name='Lodor']")
    return [(r.get("type"), r.get("name")) for r in facet.iter("region") if any(
        int(j.get("x")) <= x < int(j.get("x"))+int(j.get("width")) and
        int(j.get("y")) <= y < int(j.get("y"))+int(j.get("height"))
        for j in r.findall("rect") if j.get("width") and j.get("height"))]


def age(stream):
    intercepts = [int(v[3])-10000*int(v[0]) for v in stream if v[1] == "stamp"]
    assert max(intercepts)-min(intercepts) < 100000
    shops = {}
    for v in stream:
        if v[1] == "shop":
            shops.setdefault(v[2], []).append(v)
    assert len(shops) == 19
    for pair in shops.values():
        a, b = pair
        assert a[3] == b[3] and a[11] == b[11] and int(b[0]) > int(a[0])

    def bounds(event):
        key = 3
        a, b = shops[event[key]]
        assert int(a[0]) <= int(event[0]) <= int(b[0]) and event[4] == a[3]
        if event[1] == "refresh":
            assert event[5] == event[6] == a[11]
        return tuple((base+offset+10000*int(event[0])-int(a[11]))/1e7
                     for base in (min(intercepts), max(intercepts)))
    return bounds


def examine(data):
    assert data["args"]["label"] == "lw126" and data["success"]
    refresh, contacts = [], []
    places = Counter()
    for i, b in enumerate(data["boots"]):
        loaded = b["configuration"]["loaded"]
        assert loaded["S_BuyChance"] == 50 and loaded["S_SoldResource"] is False
        stream = rows(b)
        when = age(stream)
        for v in stream:
            if v[1] == "refresh":
                refresh.append((*when(v), v[4]))
        if i != 2:
            continue
        miner = [v for v in stream if v[2] == "521"]
        dusk(miner)
        before = None
        pending = []
        for v in miner:
            if v[1] == "act":
                for reply in pending:
                    assert before[4:] == v[4:] and before[4] == "0"
                    places[tuple(map(int, v[5:8]))] += 1
                    contacts.append(when(reply))
                before, pending = v, []
            elif v[1] == "bid" and v[5] == "1073756231":
                pending.append(v)
        assert not pending
    assert len(refresh) == 111 and all(0 < a <= b < 7200 for a, b, _ in refresh)
    assert len(contacts) == 396 and all(0 < a <= b < 7200 for a, b in contacts)
    assert sum(a > 900 for a, b in contacts) == sum(b > 900 for a, b in contacts) == 144
    for x, y, z in places:
        assert region_at(x, y) == [("VillageRegion", "the Port of Dusk")]
    print("bracketed positions", places)
    print("age sensitivity, seconds", min(a for a, b in contacts), max(b for a, b in contacts))
    print("monitored refreshes", len(refresh), "max", max(b for a, b, _ in refresh),
          "IronWorker", max(b for a, b, name in refresh if name == "IronWorker"))


if __name__ == "__main__":
    for path in sys.argv[1:]:
        examine(read(path))
