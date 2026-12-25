"""Reconstruct the four mixed-starter outcomes from purchases, inputs, native effects and the next opening."""
from collections import Counter
import sys

from check_scale import read
from check_work_pair import rows
from check_careers import study
from career_economy import transactions


def check(d):
    r = study(d)
    assert d["args"]["roster"] == "mixed" and r["completed"] and not r["missing"] and not r["gaps"]
    miner, tinker, mage, singer = [r["ids"]["lw-"+str(i)] for i in range(4)]
    assert len({miner, tinker, mage, singer}) == 4
    bought, learned = {}, set()
    source, kit = [], []
    for b in d["boots"]:
        period = b["index"]
        stream = rows(b)
        stock = [v for v in stream if v[1] == "retail" and v[3] in ("TinkerTools", "TinkersTools")]
        sellers = [v for v in stream if v[1] == "shop" and v[3] == "Tinker"]
        assert len(sellers) == 2 and sellers[0][2:] == sellers[1][2:]
        source.append(sellers[0][2:])
        kit.append([v[2:] for v in stock])
        if period == 3:
            first = next(i for i,v in enumerate(stream) if v[1] == "stamp" and v[2] != "opening")
            held = {(int(v[2]), int(v[4])): (v[5], v[3]) for v in stream[:first] if v[1] == "asset"}
            for k, t in bought.items():
                if k in learned:
                    assert k not in held
                    print(k, t["product"], "gone, native preparation confirmed")
                else:
                    assert held[k][0] == t["product"]
                    print(k, held[k])
            break
        if not period:
            continue
        primary = [v for v in stream if v[1] == "primary" and int(v[2]) == tinker]
        order = [v[4] for v in primary]
        assert len(set(order)) == 17 and order == order[:17]*9 and sellers[0][2] not in order
        assert all((v[3], v[7], v[9]) == ("search", "tool", "-") for v in primary)
        readiness = [i for i, v in enumerate(stream) if v[1:4] == ["gate", str(mage), "mageReady"]]
        assert readiness and all(stream[i][4] == "False" and stream[i-1][1:] ==
                                 ["career", str(mage), "noBook", "-1", "True"] for i in readiness)
        print("mage checks", len(readiness), stream[readiness[0]][0], stream[readiness[-1]][0])
        print(period, "tool inquiries", Counter((v[3], v[7], v[9]) for v in primary),
              "distinct shops", len({v[4] for v in primary}), "tinker", sum(v[5] == "Tinker" for v in primary))
        print("known kit stock", Counter((v[2], v[3], v[4]) for v in stream
                                         if v[1] == "retail" and v[3] in ("TinkerTools", "TinkersTools")))
        scans = [v for v in stream if v[1:4] == ["fieldtrace", str(miner), "closure"] and v[5] == "Mine"]
        print("miner completed and limited", Counter(tuple(v[6:]) for v in scans))
        print("social and equipment", Counter((v[2], v[3], v[5]) for v in stream if v[1] == "career"))
        receipts = {}
        for t in transactions(stream):
            if not t["paid"] or t["event"] != "Purchase":
                continue
            k = t["who"], t["serial"]
            assert t["shelf"] and t["shelf"][0]-t["shelf"][1] == t["quantity"] == 1
            assert k not in bought and t["net"] == -t["gold"]
            assert len([v for v in stream if v[1:3] == ["bill", str(t["who"])] and
                        v[4:10] == ["Purchase", "Settled", str(t["vendor"]), str(t["serial"]), "1", str(t["gold"])]]) == 1
            receipts[k] = bought[k] = t
            print(t["ms"], k, t["vendor"], t["product"], t["gold"], t["shelf"])
        music = [t for k, t in receipts.items() if k[0] == singer and t["product"] in (
            "SongBook", "KnightsMinneScroll", "Lute")]
        steps = []
        for v in stream:
            if v[2] != str(singer):
                continue
            if v[1] == "cash" and v[3:5] == ["after", "Purchase"] and any(
                    t["serial"] == int(v[6]) for t in music):
                steps.append((v[7], v[6]))
            if v[1] == "career" and v[3] == "songPrepared":
                steps.append(("prepared", v[5]))
        if music:
            assert [t["product"] for t in music] == ["SongBook", "KnightsMinneScroll", "Lute"]
            assert steps == [(key, value) for i, t in enumerate(music) for key, value in
                             ((t["product"], str(t["serial"])), ("prepared", str(i == 2)))]
            assert len({t["vendor"] for t in music}) == 1
            learned.add((singer, music[1]["serial"]))
        else:
            assert not steps
        print("combat", Counter(v[1] for v in stream if v[1] in ("battle", "turntime", "journey")))
    assert len(learned) == 1
    assert len({tuple(s) for s in source}) == 1
    assert kit[0] == kit[1] == kit[3] and len(kit[0]) == 2 and not kit[2]
    print("unchanged tinker and opening kit", source[0], kit[0])


if __name__ == "__main__":
    assert __debug__
    for file in sys.argv[1:]:
        check(read(file))
