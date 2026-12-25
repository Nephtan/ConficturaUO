"""Second pass on market replies, exact physical goods, both cold cuts and damaged controls."""
import contextlib
from copy import deepcopy
import io
import sys

from check_scale import read
from check_visit_market import verify


def recount(data):
    incoming, cost, recovered, returned, filled = 0, 0, 0, 0, 0
    lot, coins, held, serials = None, None, None, set()
    for n, b in enumerate(data["boots"]):
        events = [s.split("\t") for s in b["market"]]
        end = [s for s in events if s[:2] == ["state", "end"]]
        customers = [s for s in events if s[0] == "state"]
        if not n:
            coins = int(customers[0][27])
            assert not int(customers[0][31])
        before, after = {}, {}
        for s in customers:
            shop = s[3]
            if shop not in before:
                before[shop] = s
            after[shop] = s
            assert s[9] == "Local"
            if s[1].endswith("Before"):
                assert s[25] == "True" and s[20] == s[5]
                age = int(s[2])-int(s[10])
                assert age > 0 and (age > 72000000000) == (n == 1 and shop not in serials)
                if n == 1:
                    serials.add(shop)
        if held:
            assert before.keys() == held.keys()
            for uid, prev in held.items():
                new = before[uid]
                assert prev[3:19] == new[3:19] and prev[26:32] == new[26:32]
        held = after
        assert len(end) == len(held) == 2
        for j, s in enumerate(events):
            if s[0] not in ("request", "offer"):
                continue
            buy = s[0] == "request"
            a, z = events[j-1], events[j+1]
            assert a[3:6] == z[3:6] and s[1] == z[3] and s[4] == "True"
            line = events[j-3]
            assert line[:3] == ["ask" if buy else "bid", s[1], s[2]]
            paid = int(z[27])-int(a[27])
            diff = int(z[31])-int(a[31])
            delta = int(z[15])-int(a[15])
            if paid == diff == 0:
                assert delta == 0
                continue
            assert int(s[3]) == abs(diff) and paid == -diff*int(line[3])
            assert (diff > 0) == buy
            if buy:
                assert lot is None and delta == -diff
                lot = z[30]
                incoming += diff
                cost -= paid
            else:
                assert lot == s[2] == a[30] == z[30] and 0 <= delta <= -diff
                returned -= diff
                recovered += paid
                filled += delta
        assert all(int(s[27]) == coins-cost+recovered and int(s[31]) == incoming-returned
                   and s[30] == lot for s in end)
        # Recover data from the separate property observer without using the trade parser.
        for phase in ("end", "saved") if n < 2 else ("started", "end"):
            trace = [r.split("\t") for r in b["property"]]
            cut, = (v for v in trace if v[0] == "bank" and v[4] == phase)
            bag = [v for v in trace if v[:3] == ["child", cut[1], cut[7]]]
            assert sum(int(v[5]) for v in bag if v[4] == "Gold") == coins-cost+recovered
            assert [(v[3], int(v[5])) for v in bag if v[4] == "IronIngot"] == [(lot, incoming-returned)]
        print("boot", n, "cumulative acquired / spent / sold / recovered / filled",
              incoming, cost, returned, recovered, filled)
    assert len(serials) == 2 and 0 < returned < incoming
    assert cost % incoming == 0
    print("realized", recovered-returned*(cost//incoming), "held cost", (incoming-returned)*(cost//incoming))


def challenge(data):
    cases = [(0, "market", "guide", 3, "9"), (0, "market", "state\tarrival", 13, "989"),
             (0, "market", "ask", 3, "999"), (0, "market", "request", None, ""),
             (0, "market", "request", 2, "999"), (0, "market", "request", 4, "False"),
             (0, "market", "offer", 2, "999"), (0, "market", "offer", 3, "999"),
             (0, "market", "offer", 4, "False"), (0, "market", "purchase", None, ""),
             (0, "market", "bid", 5, "False"), (0, "market", "public", None, ""),
             (0, "market", "state\tsellDone", 27, "999"), (0, "market", "state\tbuyDone", 15, "0"),
             (0, "market", "state\tend", 31, "0"), (1, "market", "state\tloaded", 10, "1"),
             (1, "market", "state\tloaded", 17, "9"), (1, "market", "state\tloaded", 15, "0"),
             (1, "market", "state\tsellBefore", 20, "0"), (1, "market", "state\tsellAfter", None, ""),
             (1, "market", "state\tlogin", 26, "1"), (1, "visit", "login", 7, "123"),
             (1, "steps", "save", 6, "False"), (1, "property", "remove", 5, "2"),
             (2, "property", "child", 5, "999999"), (2, "market", "state\tloaded", 30, "1"),
             (2, "market", "state\tend", 27, "999"), (2, "market", "state\tend", 12, "1")]

    def reject(altered):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                verify(altered)
        except AssertionError:
            return
        raise AssertionError("damaged copy accepted")

    for i, table, phase, k, val in cases:
        clone = deepcopy(data)
        rows = clone["boots"][i][table]
        index = next(j for j, r in enumerate(rows) if r.startswith(phase+"\t"))
        if k is None:
            del rows[index]
        else:
            v = rows[index].split("\t")
            assert v[k] != val
            v[k] = val
            rows[index] = "\t".join(v)
        try:
            reject(clone)
        except AssertionError as e:
            raise AssertionError((i, table, phase, k)) from e
    for key in ("seconds", "elapsed"):
        clone = deepcopy(data)
        clone["marketVisit"]["gap"][key] = 0
        reject(clone)
    clone = deepcopy(data)
    clone["boots"][2]["previous"]["manifest"] = "-"
    reject(clone)
    print("damaged copies rejected", len(cases)+3)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:]
    for path in sys.argv[1:]:
        d = read(path)
        recount(d)
        with contextlib.redirect_stdout(io.StringIO()):
            verify(d)
        challenge(d)
