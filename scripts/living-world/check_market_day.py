"""Check the specific connected observations in the closed lw429 receipt, without launching."""
import gzip
import hashlib
import json
from pathlib import Path

import visit_fair as fair


def check(data):
    assert data["success"] and data["source"] == "3fd6ba18f32f21048861455569ff8912b93ccbe6"
    fair.verify(data)
    original, play, reopened = data["boots"]
    homes = {r[1] for r in fair.rows(original, "fair", "home")}
    shops = {r[1]:r[0] for r in fair.rows(original, "fair", "shop")}
    assert len(shops) == 7 and fair.rows(original, "fair", "unplaced") == [["Weaver"]]
    assert play["client"]["exit"] == 0
    cuts = fair.rows(play, "fair", "cut")
    start, stop = (next(r for r in cuts if r[0]==k) for k in ("login","disconnect"))
    since, until = int(start[1]), int(stop[1])
    assert all(7 <= int(c[23]) < 20 for c in cuts)
    assert start[6:9] != stop[6:9] and start[12:14] == ["100","11"]
    price, retail = fair.rows(play, "fair", "trade")
    assert price[0] == "price" and price[5:11] == [start[16],"6","0","4","100","11"]
    assert retail[0] == "retail" and shops[retail[4]] == "Weaponsmith"
    assert retail[6:11] == ["40","0","4","60","11"]
    assert since < int(price[1]) < int(retail[1]) < until
    mature = [r for r in cuts if r[21]=="True" and r[4]=="True"]
    assert int(price[1])+600000000 <= int(mature[0][1]) < until
    for r in [stop,*cuts[cuts.index(stop)+1:],*fair.rows(reopened,"fair","cut")]:
        assert r[11:22] == [start[11],"60","11",start[14],"4",start[16],"10",start[14],
                            "False","6","True"]
    answers = fair.rows(play,"fair","reply")
    assert [r[3] for r in answers] == ["Citizen-Day","Resident-Day","Resident-Work","Resident-Trade"]
    assert len({r[2] for r in answers}) == 4
    for stamp,update,actor,kind,visible,near in answers:
        assert since < int(stamp) < until and int(start[2]) < int(update) < int(stop[2])
        assert visible == near == "True" and (actor in homes) == kind.startswith("Resident-")
    plans = [list(map(int,r[2:])) for r in fair.rows(play,"crowd","plans")]
    assert all(p[3] > 0 and p[7] == p[5]+p[8]+p[2]+int(p[-1]>0) for p in plans)
    before, linked = fair.rows(play,"crowd","totals")
    assert not any(map(int,before[3:12]))
    assert all(not any(map(int,r[3:12])) for boot in (original,reopened)
               for r in fair.rows(boot,"crowd","totals"))
    draws = list(map(int, linked[3:15]))
    people = list(map(int, linked[15:]))
    assert people[1] == people[3] == people[4] == 95 and people[5:8] == [46,0,95]
    assert draws[4] == sum(draws[5:8]) == 650 and draws[5:9] == [136,0,514,118]
    assert draws[3]-draws[4] == 688
    assert int(play["runtime"][-1])==10000000
    print("Connected seconds",round((until-since)/1e7,3), "listed seconds",round((until-int(price[1]))/1e7,3))
    print("Resident retriers",sum(p[6]>0 for p in plans),"over 2s",sum(p[-2]>20000000 for p in plans),
          "max completed seconds",max(p[-2] for p in plans)/1e7,"open",sum(p[-1]>0 for p in plans))
    print("Doubles",people[4],"movers",people[5],"visits",draws[6],"study/drill",draws[7]-draws[8])
    print("Priority requests, charges, used, canceled, outstanding, oldest and delay ticks",play["turns"][1])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions are required")
    raw = gzip.decompress((Path(__file__).resolve().parents[2]/"docs/living-world/evidence/lw429.json.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "7bd26c83bdf1167ad31b6eb5eca766654f599b9775eff73d171087ef0c92d215"
    check(json.loads(raw))
