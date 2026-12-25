"""Separate the wizard, adventurer and universal hunt conditions under the actual decision logger."""
from check_journey import classify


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
