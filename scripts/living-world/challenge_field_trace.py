"""Challenge observer order, timing, attribution and missing records without replaying a world."""
import copy
from collections import Counter
import sys
from check_field_trace import checks, scans, hunting, purchases, alternatives, review, read, rows


def verify_rejection(fn, original, defects):
    accepted = []
    for n, (index, field, value) in enumerate(defects):
        trial = copy.deepcopy(original)
        if field is None:
            del trial[index]
        else:
            assert trial[index][field] != value
            trial[index][field] = value
        try:
            fn(trial)
        except (AssertionError, IndexError, ValueError):
            continue
        accepted.append(n)
    assert not accepted, accepted
    return len(defects)


def split(text):
    return [line.split() for line in text.strip().splitlines()]


def survey():
    r = split("""
1 journey 547 outbound 10 1 5 6 0 True 140 140
2 surveyjoin 547 20 22 0 3 2 1 10/24/55
2 journey 547 scouting 10 1 20 22 0 True 140 140
2 journey 547 dangers 3 1 20 22 0 True 140 140
3 sightjoin 547 True 3 0/1/2
3 sight 547 1 20 22 0 True 3 False other/ai/range round
4 sightjoin 547 True 2 1/0
4 sight 547 1 20 22 0 True 2 True best/prior scout
5 journey 547 returned 10 1 5 6 0 True 140 140
6 sightjoin 547 False 1 unknown
6 sight 547 1 16 17 0 True 1 False other round""")
    for j in (1, 4, 5, 6, 7):
        k = -2 if r[j][1] == "sight" else -1
        r[j][k] = r[j][k].replace("/", " ")
    view = lambda s: hunting(s, 547)
    got = view(r)
    arrival, = got["visits"]
    assert arrival["in24"] == 2 and arrival["missed"] == [3] and arrival["seen"][1] == {"ai": 1, "best": 1}
    assert len(got["queries"]) == 3 and got["queries"][-1]["ambiguous"] == 1
    return verify_rejection(view, r, [(1, None, None), (1, -1, "10 24 61"), (1, -2, "4"), (1, 7, "0"),
                                     (2, None, None), (3, 4, "1"), (3, 7, "2"), (4, -1, "1 2 3"),
                                     (4, -1, "0 1 4"), (4, None, None), (5, None, None), (7, 9, "False"),
                                     (9, 3, "True"), (9, -1, "1")])


def pairs():
    r = split("""
1 fieldtrace 521 parcel 0 321 ShadowIronIngot 3
1 purpose 521 0 Deliver Early False
1 fieldtrace 521 scan 0 Deliver Shop 0 64 False False
1 bid 521 600 Tinker 321 ShadowIronIngot 3 0 noSellableLine
1 fieldtrace 521 buyer 0 600 False 0 - False
1 fieldtrace 521 match False 0 True
1 fieldtrace 521 closure 0 Deliver Shop 0 64 True True False
1 notice 521 alternate
1 reason 521 alternate 1
1 act 521 wait
6001 fieldtrace 521 parcel 1 321 ShadowIronIngot 3
6001 purpose 521 1 Deliver Early False
6001 fieldtrace 521 scan 1 Deliver Shop 0 64 False False
6001 bid 521 600 Tinker 321 ShadowIronIngot 3 0 noSellableLine
6001 fieldtrace 521 buyer 1 600 False 0 - False
6001 fieldtrace 521 match False 0 True
6001 fieldtrace 521 closure 1 Deliver Shop 0 64 True True False
6001 notice 521 alternate
6001 reason 521 alternate 2
6001 act 521 wait""")
    def view(v):
        return alternatives(v, scans(v)[0])
    pair, = view(r)["pairs"]
    assert pair["sameQuotes"] and pair["sameOrder"] and pair["scope"] == "same"
    another = copy.deepcopy(r)
    another[14][5] = another[13][3] = "601"
    assert view(another)["pairs"][0]["added"] == [601]
    assert not view(r[:10])["pairs"]
    assert not view(r[:10] + r[11:])["pairs"]
    assert view(r[:13] + r[14:])["pairs"][0]["scope"] == "unresolved"
    assert view(r[:16] + r[17:])["pairs"][0]["scope"] == "unresolved"
    assert view(r[:16] + [r[-1]])["pairs"][0]["secondary"] == "cut"
    limited = split("""
5 fieldtrace 521 scan 0 Mine Mountain 0 1 True False
5 fieldtrace 521 match False 0 False
5 fieldtrace 521 closure 0 Mine Mountain 1 1 False True True
5 act 521 wait""")
    assert scans(limited)[0][0]["result"] == "limited"
    return verify_rejection(view, r, [(2, None, None), (5, None, None), (6, 9, "False"),
                                      (6, 8, "65"), (6, 4, "1"), (14, 4, "0"), (14, None, None),
                                      (14, -1, "True"), (15, 4, "True")]) + verify_rejection(
        scans, limited, [(2, 7, "0"), (2, 9, "True")])


def funding():
    r = split("""
1 fieldtrace 521 checkout Purchase 1
1 fieldtrace 521 rowMissing False
1 fieldtrace 521 admitted True
1 fieldtrace 521 customer True
1 fieldtrace 521 line 77 Pickaxe 22
1 fieldtrace 521 lineChanged False
1 fieldtrace 521 priceChanged False
1 fieldtrace 521 cost True
1 fieldtrace 521 belowReserve False
1 fieldtrace 521 added True
1 fieldtrace 521 prepared True
1 fieldtrace 521 noGoods False
1 cash 521 before Purchase 77 345 Pickaxe 1 22 0 1000 0 1 False 50 Miner
1 fieldtrace 521 customerAgain True
1 fieldtrace 521 reserveAgain False
1 fieldtrace 521 completed True
1 cash 521 after Purchase 77 345 Pickaxe 1 22 0 978 0 1 True 50 Miner
1 fieldtrace 521 bought 22 345 Pickaxe 1
1 act 521 Work""")
    assert purchases(r)[0]["status"] == "settled"
    assert purchases(r[:11])[0]["status"] == "unresolved"
    limited = copy.deepcopy(r[:9])
    limited[-1][-1] = "True"
    assert purchases(limited)[0]["blocked"] == "belowReserve"
    return verify_rejection(purchases, r, [(15, None, None), (12, None, None), (16, 14, "False"),
        (16, 11, "1000"), (16, 9, "1"), (4, 4, "78"), (17, 5, "346"), (17, None, None)])


def capacity():
    r = split("""
1 fieldtrace 521 nonGatherer False
1 fieldtrace 521 unstackable False
1 fieldtrace 521 full False
1 fieldtrace 521 loaded False
1 fieldtrace 521 noTool True
1 fieldtrace 521 continue False""")
    assert checks(r)[0]["blocked"] == "noTool" and "reserve" not in checks(r)[0]["tested"]
    return verify_rejection(checks, r, [(3, None, None), (2, 4, "True"), (5, 4, "True"), (5, None, None)])


def lodoria(data):
    """Independent pass over the fixed lw133 receipt. Do not use these denominators for a new world."""
    from check_cycle import samples, difference
    starts = {521, 530, 542, 547}
    prior = None
    for i, boot in enumerate(data["boots"]):
        seq = rows(boot)
        frames = list(samples(seq))
        assert all(set(s["people"]) == starts for s in frames)
        if prior:
            delta = difference(prior, frames[0])
            assert delta["assets"] == delta["lots"] == 0
            print("cold gap s", (frames[0]["utc"]-prior["utc"])/1e7, delta)
        prior = frames[-1]
        if i in (0, 3):
            assert not any(v[1] in ("cash", "journey", "recipe") for v in seq)
            continue
        assert not any(v[1] in ("journey", "battle", "direct") for v in seq)
        calls = [v for v in seq if v[1] == "fieldtrace" and v[2] == "521"]
        n = 12-i
        scans = [v for v in calls if v[3] == "scan" and v[5] == "Mine"]
        assert [int(v[7]) for v in scans] == list(range(37))*n
        assert all(v[4:7] == ["0", "Mine", "Mountain"] and v[8:] == ["64", "True", "False"] for v in scans)
        assert [v[4:] for v in calls if v[3] == "closure" and v[5] == "Mine"] == [
            "0 Mine Mountain 36 64 True True True".split()]*n
        assert [v[4] for v in calls if v[3] == "miningToolMissing"] == ["True"]*len(scans)
        assert all(v[3] not in ("buyer", "checkout", "prospect") for v in calls)
        assert not any(v[1] == "cash" and v[2] in ("521", "530") and v[4] != "Grant" for v in seq)
        assert sum(v[1:5] == ["reason", "530", "tool-search", "WorkshopSupply"] for v in seq) == 11
        rows_paid = [v for v in seq if v[1] == "cash" and v[3] == "after"]
        assert [v[7] for v in rows_paid if v[4] != "Grant"] == (
            ["SewingKit", "Bandage", "Leather", "Leather"] if i == 1 else [])
        assert sum(int(v[9]) for v in rows_paid if v[4] == "Grant") == (4000 if i == 1 else 0)
        refused = [v for v in seq if v[1] == "cash" and v[3] == "refused"]
        assert Counter(v[5] for v in refused) == {"64164": 4, "64156": 4}
        assert all(v[2] == "542" and v[4] == "Training" and v[7:13] ==
                   ["Leather", "4", "24", "0", "949", "0"] for v in refused)
        assert [v[6:10:3] for v in seq if v[1] == "recipe"] == (
            [["26", "4"], ["25", "0"], ["25", "4"], ["24", "0"]] if i == 1 else [])
        assert prior["assets"][1073760278][:5] == ("542", "bank", "1073760278", "LeatherSandals", "1")
        assert prior["assets"][1073758007][:5] == ("547", "pack", "1073758007", "Bandage", "10")
        assert sum(int(v[4]) for v in prior["assets"].values() if v[3] == "Gold") == 3929
        # Only classify gates between Begin and its result. Shopping tests Equipped independently.
        active = False
        reasons = Counter()
        for v in seq:
            if v[1:4] == ["window", "547", "begin"]:
                assert not active
                active, failed = True, None
            if active and v[1] == "gate":
                if v[3:] in (["noBandage", "True"], ["worn", "False"]):
                    assert failed is None
                    failed = v[3]
                if v[3] == "equipped":
                    assert v[4] == "False" and failed
                    reasons[failed] += 1
                    active = False
        assert not active and reasons == ({"noBandage": 1, "worn": 19} if i == 1 else {"worn": 22})
        print("period", i, "prospect searches", n, "hunt checks", reasons)


if __name__ == "__main__":
    print("rejected controls", survey(), pairs(), funding(), capacity())
    for filename in sys.argv[1:]:
        data = read(filename)
        if data["args"]["label"] == "lw133":
            lodoria(data)
        report = review(data)
        worker, traveler = (report["starts"][s] for s in ("lw-0", "lw-3"))
        altered = 0
        for boot in data["boots"]:
            stream = rows(boot)
            sample = [v for v in stream if v[2] == str(worker)]
            for name, check, k, val in (("match", scans, None, None), ("closure", scans, 8, "99"),
                                         ("continue", checks, None, None), ("bought", purchases, 4, "9000000")):
                index = next((i for i, r in enumerate(sample) if r[1] == "fieldtrace" and r[3] == name), None)
                if index is not None:
                    altered += verify_rejection(check, sample, [(index, k, val)])
            for tag in ("surveyjoin", "sightjoin"):
                index = next((i for i, r in enumerate(stream) if r[1] == tag), None)
                if index is not None:
                    altered += verify_rejection(lambda seq: hunting(seq, traveler), stream, [(index, None, None)])
        print(filename, "rejected damaged joins", altered)
