"""Read only the closed A07 archive. Does not import the client, launcher or World."""
import base64
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import struct
import zlib

from observer_records import encode


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def archive():
    path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence/admin-a07.json.gz"
    raw = gzip.decompress(path.read_bytes())
    assert digest(raw) == "3216142f8cc26dc3d20695849a6714421ebdf2212294aaad6ad97854622483c8"
    saved = json.loads(raw)
    files = saved["files"]
    assert set(files) == {n+".json" for n in ("assigned","screen","ready","result","sealed","status")}
    assert saved["sha256"] == {k:digest(encode(v)) for k,v in files.items()}
    book = zlib.decompress(base64.b64decode(saved["telemetry"], validate=True))
    assignment, result, sealed = (files[n+".json"] for n in ("assigned","result","sealed"))
    assert assignment["source"] == "054e18b92a79d7b73a658bdc54cd4b8c39b09934"
    assert assignment["review"] == "a318452dd5c284712562b01369423a8e8aa3e99ae2089e3e23e2f3c63b39fe3d"
    assert digest(book) == "09256cb418f89416ea4417e372272c089aa0b3d02472c673ed6562625862c5dc"
    assert all(result[k] == v for k,v in sealed.items()) and sealed["digest"] == digest(book)
    tag = assignment["session"]
    assert tag == sealed["session"] and result["reason"] == "safety-stop" and not result["qualified"]
    layout = {"health":(120,1024), "minutes":(1440,2048), "terminal":(1,65536)}
    layout.update({"actor"+str(i):(20,512) for i in range(4)})
    layout["pilot"] = (512,512)
    layout.update({"actor"+str(i):(20,512) for i in range(4,11)})
    assert set(sealed["sizes"]) == set(layout)-{"pilot"}
    data = {}
    cursor = 0
    for name,(count,width) in layout.items():
        total = sealed["sizes"].get(name,0)
        data[name] = []
        for n in range(max(0,total-count),total):
            pos = cursor + (n % count)*width
            block = book[pos:pos+width]
            ordinal,length = struct.unpack_from("<QI",block)
            compressed = block[44:44+length]
            assert ordinal == n and length == len(compressed) and not any(block[44+length:])
            assert hashlib.sha256((tag+name).encode()+block[:12]+compressed).digest() == block[12:44]
            data[name].append(json.loads(zlib.decompress(compressed)))
        assert not any(book[cursor+min(total,count)*width:cursor+count*width])
        cursor += count*width
    assert cursor == len(book) == sealed["size"]
    assert sum(map(len,data.values())) == 392
    t, = data["terminal"]
    assert t == saved["terminal"] and t["build"] == assignment["source"] and t["review"] == assignment["review"]
    return data,t


def verify():
    d,t = archive()
    h = d["health"]
    assert t["forced"] and t["observedClose"] is None and t["settled"] is None
    assert t["stopped"] == ["reserved"] and t["errors"] == ["pulse-stop"]
    assert all(t["cleanup"][key] for key in ("owned_processes_gone","port_free","stage_removed","secrets_removed"))
    assert t["nativeLogin"] and t["access"][-1][0] == "selected" and t["peerProofs"] == 2
    assert t["last"] - t["login"] == 517700 and t["login"]-t["lastWindow"] == 2492967
    assert t["service"] == [70910,1064997,1196] and len(set(t["roles"])) == 11
    assert [v[0][0] for v in h] == list(range(468,588))
    signals = []
    histories = []
    for fields,w,r,s,net,extra,cause in h:
        i = fields[0]
        people,on,off,total = w.split(":")
        assert len(people)+int(on)+int(off) == int(total)
        assert fields[8] > 0 and fields[9] == 0 and fields[25] == 20000 and fields[27] == 11
        assert all(len(set(v)) == len(v) and set(v) <= set("0123456789A") for v in (people,s))
        assert cause == ("reserved" if i == 587 else "")
        histories.append([fields[2],fields[9],len(people),len(r),len(s),int(total)])
        for stride in (1,3):
            if len(histories) <= stride*4:
                continue
            for k,key in enumerate(("handles","carry","waiting","routes","reserved","total")):
                vals = [histories[-1-stride*j][k] for j in range(4,-1,-1)]
                if all(a < b for a,b in zip(vals,vals[1:])):
                    signals.append((i,key,stride))
    assert signals == [(522,"handles",3),(552,"handles",3),(587,"handles",3),(587,"reserved",3)]
    holders = [row[3] for row in h[-13::3]]
    assert holders == ["18","623","6231","683701","6813702"] and not set.intersection(*map(set,holders))
    assert fields[1] == t["last"] and fields[22:25] == [t["login"],0,0]
    assert net[0] == "s1" and net[1][10] == 1 and extra[4:6] == [0,0]
    moved = {k for k in holders[-1] if len({tuple(p[2:]) for p in d["actor"+k]
                                        if h[-2][0][1] < p[0] <= t["last"]}) > 1}
    assert moved == set("01236")
    assert len(d["minutes"]) == 51 and t["last"]-d["minutes"][-1][0] == 16649
    for key,field in (("totals",3),("activity",4)):
        counts = Counter()
        for entry in d["minutes"]:
            assert not entry[2]
            counts.update(entry[field])
        assert dict(counts) == t[key]
    def values(key,indices):
        return [t[key].get(str(i),0) for i in indices]
    # The registered A07 ResidentEvent order ends at 85. CraftEvent has 8 entries per trade.
    assert values("totals",[11,12,14,20,21,59,60,61,63,70,83,84]) == [104,90,9,794,3322,11000,0,669,51,30,160,30]
    assert values("totals",[85+8*i for i in range(5)]) == [2,2,2,0,0]
    assert values("activity",[15,23,25,26,34,36,37,75,76]) == [0,2,2,2,2,2,2,1,1]
    assert sum(t["decisions"].values()) == 7015 and min(values("activity",range(42,53))) > 0
    print("A07 forced stop verified. 392 records. Holders",holders,"moved",sorted(moved))
    print("Completed buckets: 4116 steps, 90 arrivals, 6 craft reports, 669g purchases. No save or normal settlement.")


if __name__ == "__main__":
    assert __debug__
    verify()
