"""Independently replay movements by actor and verify rejected, incomplete and rerouted paths."""
from collections import Counter, defaultdict
import sys
from check_scale import read
from check_walks import analyze, period, window
from check_work_pair import rows


def cases():
    # Actual adjacent steps around an obstacle can increase distance before getting closer.
    dest = (1, 5, 1, 0)
    a, b, c = [(1, x, y, 0) for x, y in ((3, 1), (2, 2), (3, 3))]
    leg = (101, 2, 0, 1)
    moves = [(1, leg, a, b, 0, 7), (2, leg, b, c, 1, 6)]

    def verify(expected, events=(), edges=moves, point=a, at=c, expired=False):
        tags = [(1, tag) for tag in events]
        actual = window(tags, edges, point, at, dest, expired)
        assert actual == expected, (expected, actual)

    verify("samePath")
    verify("unknown", edges=moves[:1])
    verify("unknown", edges=moves[1:])
    verify("unknown", edges=[moves[0], (2, (101, 2, 1, 2), b, c, 1, 6)])
    verify("unknown", edges=[moves[0], (2, leg, b, c, 1, 5)])
    verify("unknown", edges=[moves[0], (2, leg, b, c, 2, 6)])
    verify("noTraversal", ("renew",), [], a, a)
    verify("unknown", ("renew",), [])
    verify("stillAtGoal", (), [], dest, dest)
    verify("expired", expired=True)
    verify("arrived", ("arrived",), [], dest, dest)
    verify("bankEntrance", ("arrived", "entrance"), [], dest, a)
    verify("unknown", ("entrance",), [], dest, dest)
    for stage in ("retry", "replan", "revisit", "discontinuity", "unverified", "newTrip", "unmatchedEpoch"):
        verify("review", (stage,))
    print("20 movement and holding cases")


def cross(boot, result):
    log = rows(boot)
    census = [i for i, v in enumerate(log) if v[1] == "queues"]
    expected = result["totals"]
    groups = defaultdict(list)
    for v in log:
        if v[1] in ("spot", "walk", "lease", "leg", "route"):
            groups[int(v[2])].append(v)
    assert len(census) == result["polls"]
    receipts = Counter()
    samples = 0
    checks = 0
    for who, stream in groups.items():
        # Only use the old lease events and public Progress notifications to enumerate starts,
        # closures and steps. Then demand one exact observer match per native step.
        seen = [int(v[4]) for v in stream if v[1] == "route" and v[3] in ("visible", "unobserved")]
        steps = [v for v in stream if v[1] == "walk" and v[20] == "True"]
        assert seen == [1+int(v[6]) for v in steps]
        for step in steps:
            assert step[10] == step[21] and step[14:17] == step[22:25]
        checks += len(steps)
        active = False
        for v in stream:
            if v[1] == "lease":
                if v[3] == "claim":
                    active = True
                elif v[3] == "renew":
                    assert active
                else:
                    assert active and v[3] in ("release", "expire")
                    active = False
            if v[1:2] == ["spot"] and v[3] == "held":
                assert active
                samples += 1
        resolved = [t for t in result["trips"] if t["who"] == who and t["result"] != "pending"]
        statuses = [v[3] for v in stream if v[1] == "route" and v[3] in ("no-route", "arrived", "interrupted")]
        assert statuses == [t["result"] for t in resolved]
        receipts.update(statuses)
    assert checks == expected["passed"] and sum(int(log[pos][4]) for pos in census) == samples
    assert all(expected["leg/"+k] == n for k, n in receipts.items())
    # Require the queue, epoch, spot and the actual step in order across every same-path claim.
    # Rebuild the event sequence backwards from the later poll instead of relying on lifetimes.
    same = 0
    matches = set()
    farther = 0
    example = []
    for n, (l, r) in enumerate(zip(census, census[1:]), 1):
        before = {v[2]: v for v in log[census[n-2]+1 if n > 1 else 0:l] if v[1] == "spot" and v[3] == "held"}
        after = {v[2]: v for v in log[l+1:r] if v[1] == "spot" and v[3] == "held"}
        for actor in after.keys() & before.keys():
            a, b = before[actor], after[actor]
            if a[4:9] != b[4:9] or int(a[9]) <= int(a[10]) or int(b[9]) <= int(b[10]):
                continue
            key = order = None
            following = b[11:]
            moves = 0
            valid = True
            for v in reversed(log[l+1:r]):
                if v[2] != actor:
                    continue
                if ((v[1] == "lease" and v[3] != "renew") or
                        (v[1] == "spot" and v[3] == "redirect") or v[1] == "leg"):
                    valid = False
                    break
                if v[1] != "walk":
                    continue
                route = v[3:6]+[v[7]]
                seq = int(v[6]), int(v[8])
                if (v[20] != "True" or v[9] != "True" or v[25] != "True" or v[21:25] != following
                        or v[3] != b[4] or v[17:20] != b[6:9] or v[10] != b[5]
                        or (key and route != key) or (order and order != (seq[0]+1, seq[1]-1))):
                    valid = False
                    break
                key, order = route, seq
                following = v[10:14]
                moves += 1
            if not valid or not moves or following != a[11:]:
                continue
            same += 1
            matches.add((int(actor), n-1, n, moves))
            dist = lambda s: max(abs(int(s[6])-int(s[12])), abs(int(s[7])-int(s[13])))
            if dist(b) > dist(a):
                farther += 1
                if len(example) < 3:
                    example.append((n, actor, moves, dist(a), dist(b)))
    strict = result["counts"]["interval/samePath"]
    accepted = {(s["actor"], a, b, count) for s in result["segments"]
                for a, b, verdict, count in s["intervals"] if verdict == "samePath"}
    assert strict == len(accepted) and accepted <= matches and len(matches) == same
    print(boot["index"], "confirmed walks", checks, "held", samples, "reverse same path candidates", same,
          "including possibly revisited, farther", farther, example, "strict", strict)


def challenge(boot):
    stream = rows(boot)
    count = 0
    for tag, sub, col, value in (
            ("spot", "claim", None, None), ("spot", "held", None, None),
            ("spot", "held", 6, "-1"), ("spot", "held", 12, "-1"), ("spot", "held", 9, "1"),
            ("walk", None, 3, "-1"), ("walk", None, 6, "-1"), ("walk", None, 22, "-1"),
            ("walk", None, 20, "False"), ("walk", None, None, None), ("lease", "renew", None, None),
            ("leg", "start", None, None), ("leg", "arrived", None, None),
            ("route", "arrived", None, None), ("lease", "release", 4, "1000")):
        k = next((i for i, v in enumerate(stream) if v[1] == tag and (sub is None or v[3] == sub)
                  and (tag != "walk" or v[20] == "True")), None)
        if k is None:
            continue
        clone = list(stream)
        if col is None:
            clone.pop(k)
        else:
            clone[k] = list(clone[k])
            assert clone[k][col] != value
            clone[k][col] = value
        try:
            period(clone, True)
        except (IndexError, AssertionError, KeyError):
            count += 1
            continue
        raise AssertionError((tag, sub, col))
    # A lost confirmation disqualifies that one edge even when every coordinate and callback remains.
    k = next((i for i, v in enumerate(stream) if v[1] == "walk" and v[9] == v[20] == v[25] == "True"), None)
    if k is not None:
        previous = period(stream, True)["totals"]
        for col in (9, 25):
            changed = list(stream)
            changed[k] = list(changed[k])
            changed[k][col] = "False"
            trial = period(changed, True)["totals"]
            assert trial["passed"] == previous["passed"] and trial["verified"] == previous["verified"]-1
            count += 1
    print("rejected or demoted", count)


if __name__ == "__main__":
    assert __debug__
    cases()
    for name in sys.argv[1:]:
        d = read(name)
        for boot, result in zip(d["boots"], analyze(d), strict=True):
            if result["complete"]:
                cross(boot, result)
                challenge(boot)
        assert d["success"]
