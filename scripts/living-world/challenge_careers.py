"""Separate the wizard, adventurer and universal hunt conditions under the actual decision logger."""
from check_journey import classify
from check_careers import cold
from check_cycle import immutable, condition
from copy import deepcopy


def persistence():
    saved = dict(assets={91: 3}, lots={92: 1}, people={1: dict.fromkeys(immutable, 0)},
                 skills={1: dict.fromkeys(condition[4:], 0)})
    saved["skills"][1].update(outings=4, resting="True")
    loaded = deepcopy(saved)
    loaded["skills"][1].update(outings=0, resting="False")
    delta, seen, invalid = cold(saved, loaded)
    assert delta == dict(assets=0, lots=0, outings=1, resting=1)
    assert seen == {1: ((4, "True"), (0, "False"))} and not invalid
    assert cold(saved, saved)[2]
    rejected = 1
    for key in saved:
        for field in (loaded[key][1] if key in ("people", "skills") else loaded[key]):
            wrong = deepcopy(loaded)
            part = wrong[key][1] if key in ("people", "skills") else wrong[key]
            part[field] = "True" if field == "resting" else -1
            assert cold(saved, wrong)[2]
            rejected += 1
    print("documented reset retained, corrupt openings rejected", rejected)


def equipment():
    begin = [("unladen", "True"), ("begin", "True"), ("owner", "True"), ("away", "False"),
             ("noTrade", "False"), ("enabled", "True"), ("travel", "True"), ("inside", "False"),
             ("journal", "False")]
    rest = [(v, "False") for v in ("poisoned", "injured", "noPack", "hungry", "blessed", "passive")]
    gear = [("noBandage", "False")] + [(v, "True") for v in (
        "weapon", "worn", "intact", "armed", "notTool", "notHatchet", "stocked")]
    enter = [("equipped", "True"), ("unmapped", "False"), ("recorded", "True"), ("routed", "True")]
    denied = [("equipped", "False")]
    changed = 0
    tests = 0
    for mage in (True, False):
        valid = [("mageReady", "True")] if mage else gear
        wrong = gear if mage else [("mageReady", "True")]
        for case, label in [(valid + enter, "outbound"), (valid + enter[:1]+[("unmapped", "True")], "noRoad"),
                            (valid + enter[:3]+[("routed", "False")], "routeFailed"),
                            ([(valid[0][0], str(mage is False))] + denied, "mageNotPrepared" if mage else "noBandage")]:
            assert classify(begin+rest+case, mage) == label
            tests += 1
        for i, (name, _) in enumerate(rest):
            assert classify(begin+rest[:i]+[(name, "True")]+denied, mage) == name
            tests += 1
        ordered = begin+rest+valid+enter
        bad = [begin+rest+wrong+enter, begin+rest+valid+denied, ordered + [("routed", "True")]]
        for idx in range(len(ordered)):
            bad.append(ordered[:idx]+ordered[idx+1:])
            bad.append(ordered[:idx]+[ordered[idx]]+ordered[idx:])
        for damaged in bad:
            try:
                classify(damaged, mage)
            except AssertionError:
                changed += 1
                continue
            raise AssertionError((mage, damaged))
    print("equipment", tests, "corrupt or wrong role rejected", changed)


if __name__ == "__main__":
    assert __debug__
    equipment()
    persistence()
