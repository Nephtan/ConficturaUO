"""Specific V11 claims. Run against the preserved four-person visit, never as an admission target."""
import copy
import sys
from check_party import read, verify, sample


def xy(segment):
    assert all(facet == 1 and z == 0 for facet, _, _, z in segment)
    return tuple((x, y) for _, x, y, _ in segment)


def confirm(data, visits):
    sessions = [s["roster"] for s in visits]
    for visit, people in zip(visits, sessions):
        assert not visit["gaps"] and [p["actor"] for p in people] == [5, 7, 9, 11]
    first, mage, _, _ = sessions[0]
    assert not sessions[1][0]["attempts"] and all(not p["attempts"] for p in sessions[2])
    assert [v["logout"]["completed"] for v in visits[:2]] == [False, True]
    assert visits[2]["logout"] == "no client"
    for j, routes in enumerate([("menu", "target"), ("target", "menu"), ("menu", "target"), ("target", "menu")]):
        trials = [a for party in sessions for a in party[j]["attempts"]]
        assert tuple(a["route"] for a in trials) == routes
        for a in trials:
            if j < 2:
                assert a["allowed"] and a["threshold"] == a["second"] == "met" and a["outcome"] == "joined"
                assert a["start"] <= a["offered"] <= a["cleared"]
            else:
                assert not a["allowed"] and a["threshold"] == "below" and a["outcome"] == "refused"
                assert "offered" not in a and "second" not in a
    assert first["orders"] == [
        ("spoken", "Stay"), ("private", "Follow"), ("party", "Status"), ("spoken", "Defensive"),
        ("spoken", "Heal"), ("spoken", "Refuse"), ("spoken", "Help"), ("party", "Leave"),
        ("spoken", "Status"), ("spoken", "Stay")]
    assert mage["orders"] == [
        ("spoken", "Stay"), ("party", "Status"), ("spoken", "Come"), ("spoken", "Defensive"),
        ("private", "Passive"), ("spoken", "Refuse"), ("party", "Leave")]
    one, two, later = first["moves"]
    for group, name in (([one, two, later], ["Stay", "Follow", "Stay"]), (mage["moves"], ["Stay", "Come"])):
        assert [m["order"] for m in group] == name
    wait, come = mage["moves"]
    assert one["end"] == "Follow" and wait["end"] == "Come" and later["end"] == "disconnect"
    assert xy(one["owner"]) == xy(wait["owner"]) == tuple((2999, y) for y in range(1030, 1025, -1))
    for stay, go, path in ((one, two, [(2997, 1030), (2998, 1029), (2997, 1028), (2997, 1027), (2997, 1026)]),
                           (wait, come, [(2999, y) for y in range(1032, 1026, -1)])):
        assert not stay.get("offPost") and xy(stay["actor"]) == (path[0],)
        assert go["end"] == "Leave" and len(go["actor"]) == len(path) and xy(go["actor"]) == tuple(path)
        assert xy(go["owner"]) == ((2999, 1026),)
    assert not later.get("offPost") and len(later["actor"]) == 1
    assert sum(v["cuts"] for v in visits) == 191
    assert sessions[1][1]["orders"] == [("private", "Stay")]
    assert not sessions[1][1]["moves"][0].get("offPost")
    assert sessions[1][1]["moves"][0]["end"] == "disconnect"
    assert [p["actor"] for s in sessions for p in s if p["orders"]] == [5, 7, 7]
    for j, b in enumerate(data["boots"]):
        events = [sample(line, True) for line in b["party"]]
        assert all(r["state"] == "none" and r["seats"] == r["members"] == 0
                   for r in events if r["phase"] == "disconnect")
        assert max(r["seats"] for r in events) == (2, 1, 0)[j]
        if j < 2:
            assert [(r["actor"], r["stance"], r["hold"]) for r in events if r["phase"] == "answered"] == (
                [(5, "Aggressive", False), (7, "Aggressive", False), (5, "Aggressive", False)] if j == 0 else
                [(7, "Aggressive", False)])
    return [a["delayMs"] for people in sessions for p in people for a in p["attempts"] if "delayMs" in a]


def check(data):
    visits = verify(data)
    print("four identities, eight attempts, delays by session and identity", confirm(data, visits))
    for n in range(6):
        altered = copy.deepcopy(visits)
        if n == 0:
            altered[0]["roster"][1]["moves"][1]["actor"].pop()
        elif n == 1:
            altered[0]["roster"][0]["attempts"][0]["route"] = "target"
        elif n == 2:
            altered[0]["roster"][3]["attempts"] = []
        elif n == 3:
            altered[1]["roster"][1]["orders"] = [("spoken", "Stay")]
        elif n == 4:
            altered[0]["roster"][0]["moves"][0]["offPost"] = True
        else:
            altered[0]["logout"]["completed"] = True
        try:
            confirm(data, altered)
        except AssertionError:
            continue
        raise AssertionError(n)
    print("six altered interpretations rejected")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        check(read(name))
