"""Join all normal-client dummy entries to native checks, lock changes and subsequent snapshots."""
from check_town import row

cuts = ("kind seq utc id phase value lock cap near nx ny nz far fx fy fz busy other calls delay").split()
actions = ("kind seq utc id item x y px py map access client alive mounted weapon reach busy limit lock value "
           "total strLock dexLock intLock str dex int stamp delay core use now xml prior").split()
rolls = ("kind seq utc id item skill low high before after success stamp endStamp used").split()
routes = ("kind seq utc id same plain grid selected container isPlain isGrid xml gate assigned next").split()


def attempt(lines, initial, user, positions, delay, prior):
    route = row(routes, lines[-1])
    lines = lines[:-1]
    assert len(lines) in (2, 3)
    enter, leave = [row(actions, l) for l in (lines[0], lines[-1])]
    assert enter["kind"] == "enter" and leave["kind"] == "leave"
    assert all(enter[k] == leave[k] for k in actions if k not in
               ("kind", "utc", "busy", "value", "total", "stamp", "delay", "now"))
    assert enter["id"] == user and enter["value"] == initial and enter["delay"] == delay
    assert enter["access"] == "Player" and enter["client"] == enter["alive"] == "True"
    assert enter["xml"] == enter["use"] == "True" and enter["mounted"] == enter["core"] == "False"
    assert route["kind"] == "route" and (route["id"], route["seq"]) == (user, enter["seq"])
    assert all(route[k] == "True" for k in ("same", "plain", "grid", "selected", "xml"))
    assert route["container"] in ("True", "False") and route["utc"] >= leave["utc"]
    assert route["isGrid"] == route["container"] and route["isPlain"] == str(route["container"] == "False")
    assert prior is None or prior == enter["prior"]
    assert enter["prior"] <= route["gate"] <= enter["now"] <= leave["now"] <= route["assigned"]
    assert route["next"] - route["assigned"] == 5000000
    assert enter["weapon"] == "Fists" and enter["reach"] == 1 and enter["limit"] == 25
    assert enter["busy"] == "False" and enter["utc"] <= leave["utc"] and enter["now"] <= leave["now"]
    assert (enter["map"], enter["px"], enter["py"]) == (1, 3579, 3423)
    assert (enter["strLock"], enter["dexLock"], enter["intLock"]) == ("Locked", "Down", "Locked")
    assert (enter["str"], enter["dex"], enter["int"]) == (60, 10, 10)
    distance = max(abs(enter["x"]-enter["px"]), abs(enter["y"]-enter["py"]))
    i = enter["seq"]
    assert (i, enter["lock"]) in ((1, "Up"), (2, "Up"), (3, "Locked"))
    assert (enter["item"], enter["x"], enter["y"], 0) == (positions[4:] if i == 1 else positions[:4])
    assert enter["total"] == 1000 + initial and leave["total"] == 1000 + leave["value"]
    if i == 1:
        assert distance > 1 and len(lines) == 2 and leave["busy"] == "False"
        assert all(enter[k] == leave[k] for k in ("value", "stamp", "delay"))
        print("out of reach", distance, "tiles. No roll or change")
    else:
        assert distance == 1 and len(lines) == 3 and leave["busy"] == "True"
        assert leave["delay"] == 5 * 60 * 10000000
        roll = row(rolls, lines[1])
        assert roll["kind"] == "roll" and roll["used"] == "True" and roll["skill"] == "FistFighting"
        assert all(roll[k] == enter[k] for k in ("seq", "item", "id"))
        assert roll["success"] in ("True", "False") and (roll["low"], roll["high"]) == (-25, 25)
        assert enter["utc"] <= roll["utc"] <= leave["utc"] and leave["delay"] == 3000000000
        assert (roll["before"], roll["after"]) == (initial, leave["value"])
        assert enter["now"] <= roll["stamp"] + 36006000000 <= leave["now"]
        assert roll["stamp"] == roll["endStamp"] == leave["stamp"]
        assert (1 <= leave["value"] <= 4 and initial == 0) if i == 2 else leave["value"] == initial
        print("native", enter["lock"], "check", roll["success"], "tenths", initial, "to", leave["value"])
    return leave["value"], leave["delay"], route["next"]


def check(boots, histories):
    user = next(r["id"] for r in histories[0] if r["slots"])
    positions = None
    skill = 0
    for i, (b, history) in enumerate(zip(boots, histories)):
        total = delay = previous = 0
        prior = None
        pending = []
        assert b["configuration"]["loaded"]["S_TrainMulti"] == 1
        assert b["configuration"]["mutations"]["end"] == ({"S_StatGainDelay": 5.0} if i == 0 else {})
        expected = [(n, r) for n, r in enumerate(history, 1) if r["slots"]]
        step = 0
        online = False
        for text in b["lesson"]:
            s = text.split("\t")
            now = int(s[2])
            assert now >= previous
            previous = now
            if s[0] == "cut":
                assert not pending and step < len(expected)
                cut = row(cuts, s)
                n, record = expected[step]
                step += 1
                assert (cut["seq"], cut["id"], cut["phase"]) == (n, user, record["phase"])
                assert record["utc"] <= now and cut["cap"] == 1000 and cut["calls"] == total
                assert cut["delay"] == delay and record["base"] == 1000 + skill and cut["value"] == skill
                assert record["med"] == record["focus"] == 0
                assert (record["str"], record["dex"], record["int"]) == (60, 10, 10)
                stations = tuple(cut[k] for k in cuts[8:16])
                if positions is None:
                    positions = stations
                    assert positions[0] != positions[4]
                assert stations == positions and cut["other"] == "False"
                if record["phase"] == "login":
                    online = True
                if record["phase"] == "disconnect":
                    online = False
                if not online or record["phase"] == "login":
                    locked = (i == 0 and total == 3) or (i == 1 and not total and
                              step <= next(j for j, (_, r) in enumerate(expected, 1) if r["phase"] == "login"))
                    assert cut["lock"] == ("Locked" if locked else "Up")
                if record["phase"] in ("end", "saved", "started", "login"):
                    assert cut["busy"] == "False"
            else:
                assert online and i == 0 and int(s[1]) == total+1 and total < 3
                assert s[0] in ("enter", "roll", "leave", "route")
                pending.append(s)
                if s[0] == "route":
                    skill, delay, prior = attempt(pending, skill, user, positions, delay, prior)
                    pending = []
                    total += 1
        assert not pending and step == len(expected) and total == (3 if i == 0 else 0)
    print("Fist Fighting tenths across both returns", skill)
