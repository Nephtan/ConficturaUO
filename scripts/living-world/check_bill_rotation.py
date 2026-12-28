"""Synthetic list-position checks. No game data, files, clocks or live calls."""
from copy import deepcopy
from work_window import rotation, archive, extend, WINDOW


def fixture():
    # Eight tickets across two actors. At each true retention boundary, validate
    # against handwritten positions (opening/final alone miss three changes).
    base = 50*WINDOW
    def sale(i, item, stamp):
        return [i, "Sale", 810, item, 5, 5, 0, base + stamp]
    grant = [1, "Grant", 0, 0, 1, 1000, 0, base - 100]
    a = [grant, sale(2, 61, 1), sale(3, 62, 7), sale(4, 63, 60),
         sale(5, 64, WINDOW+2)]
    b = [grant, sale(2, 71, 3), sale(3, 72, 61)]
    histories = {"a": a, "b": b}
    def account(lines, archived=()):
        return dict(live=lines, total=archive(archived))
    old = {"a":account(a[:4]), "b":account(b)}
    final = {"a":account([grant,*a[3:]],a[1:3]), "b":account([grant,b[2]],b[1:2])}
    rows = []
    def state(actor, count, changes):
        rows.append(["0","state",actor,kind,str(count),"0"])
        for index,line in changes:
            rows.append(["0","bill",actor,str(index),line[1],"Settled",*map(str,line[2:])])
    for tick,kind in ((0,"opening"),(1,"pulse"),(2,"pulse"),(5,"pulse"),(7,"pulse"),(101,"end")):
        rows.append(["0","stamp",kind,str(base+WINDOW+tick)])
        if tick == 0:
            state("a",4,enumerate(a[:4]))
            state("b",3,enumerate(b))
        elif tick == 1:
            state("a",3,((1,a[2]),(2,a[3])))
            state("b",3,[])
        elif tick == 2:
            state("a",4,[(3,a[4])])
            state("b",3,[])
        elif tick == 5:
            state("a",4,[])
            state("b",2,[(1,b[2])])
        elif tick == 7:
            state("a",3,[(1,a[3]),(2,a[4])])
            state("b",2,[])
        else:
            # No further call to Allows. Expiration alone does not fold.
            state("a",3,[])
            state("b",2,[])
    return rows, old, final, histories


def check():
    rows,old,final,history = fixture()
    assert rotation(rows,old,final,history) == {"a":3,"b":0}
    stamps = [i for i,r in enumerate(rows) if r[1]=="stamp"]
    transient = stamps[1]+2
    second = stamps[2]+2
    assert rows[transient][1:4]==["bill","a","1"]
    cases = {}
    def change(name):
        cases[name] = deepcopy(rows)
        return cases[name]
    change("omission").pop(transient)
    change("duplicate").insert(transient,rows[transient])
    change("displaced")[transient][3] = "2"
    change("payload")[second][9] = "6"
    change("premature")[stamps[1]][3] = rows[stamps[0]][3]
    change("future")[stamps[2]][3] = rows[stamps[1]][3]
    change("wrong size")[stamps[3]+1][-2] = "3"
    change("wrong actor")[second][2] = "b"
    change("missing census").pop(stamps[3]+1)
    change("late outstanding")[stamps[4]+1][-2] = "4"
    # Both independent ledger images would pass at t=7. A removed
    # ticket due at 7 with a different actor's t=3 ticket retained
    # contradicts a single TradeBook.Allows iteration.
    mixed = change("different cutoffs")
    b_shift = mixed.pop(stamps[4]-1)
    assert b_shift[1:3] == ["bill","b"]
    mixed[stamps[4]-2][-2] = "3"
    mixed[stamps[5]-2][-2] = "3"
    mixed.append(b_shift)
    for name, sample in cases.items():
        try:
            rotation(sample,old,final,history)
        except AssertionError as failure:
            if name == "different cutoffs":
                assert str(failure) == "No common retention cutoff"
        else:
            raise AssertionError(name)
    print("Exact reindexing, one new payment, simultaneous cutoffs, idle expiry.",
          len(cases), "negative cases rejected.")


def second_boot():
    # Reopen with rows already folded by a prior boot. A later payment
    # compacts BOTH lists. The old live index can then be reused.
    _, _, prior, history = fixture()
    a, b = history["a"], history["b"]
    base = a[0][-1] + 100 + WINDOW
    b.append([4, "Training", 810, 91, 1, 5, 0, base + 111])
    a.append([6, "Sale", 810, 65, 5, 5, 0, base + 128])
    final = {"a": dict(live=[a[0], a[4], a[5]], total=archive(a[1:4])),
             "b": dict(live=[b[0], b[3]], total=archive(b[1:3]))}
    rows = []
    for mark, tick, actors in (
            ("opening", 110, [("a", 3, [(0, a[0]), (1, a[3]), (2, a[4])]),
                              ("b", 2, [(0, b[0]), (1, b[2])])]),
            ("pulse", 111, [("a", 2, [(1, a[4])]), ("b", 2, [(1, b[3])])]),
            ("end", 135, [("a", 3, [(2, a[5])]), ("b", 2, [])])):
        rows.append(["0", "stamp", mark, str(base + tick)])
        for actor, count, fresh in actors:
            rows.append(["0", "state", actor, mark, str(count), "0"])
            for index, r in fresh:
                rows.append(["0", "bill", actor, str(index), r[1], "Settled", *map(str, r[2:])])
    for actor in history:
        check = history[actor][:-1]
        extend(check, prior[actor], base + 101)
        extend(check, final[actor], base + 135)
        assert check == history[actor]
    assert rotation(rows, prior, final, history) == {"a": 0, "b": 0}
    impostor = deepcopy(rows)
    old = next(r for r in rows if r[1:4] == ["bill", "a", "2"])
    impostor[-2] = old
    try:
        rotation(impostor, prior, final, history)
    except AssertionError as error:
        assert str(error) == "Incomplete ledger image"
    else:
        raise AssertionError("A reused live position accepted the wrong ticket")
    print("Prior archive, new fold and reused position verified. Stale substitution rejected.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    check()
    second_boot()
