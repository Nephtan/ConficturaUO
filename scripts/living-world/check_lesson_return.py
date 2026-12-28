"""Reconstruct only the completed Britain trips and the isolated refusal cases."""
from hashlib import sha256
from pathlib import Path
import gzip
import json

import umbra


def read(number, expected):
    base = Path(__file__).resolve().parents[2] / "docs/living-world/evidence"
    data = gzip.decompress((base / ("lw%d.json.gz" % number)).read_bytes())
    assert __debug__ and sha256(data).hexdigest() == expected
    return json.loads(data)


def trips():
    source = read(325, "8d0f3739be04d3358bbd83610dae6487cb3af562007ece73eadf97c13f15f69d")
    rows = [x for x in umbra.rows(source["boots"][1]) if x[2] == "530"]
    debits = [x for x in rows if x[1] == "cash" and x[3] == "after"]
    assert [x[4] for x in debits] == ["Grant", "Practice", "Training", "Training"]
    assert all(x[5] == "65064" for x in debits[1:])
    assert all(x[7:10] == ["IronIngot", "5", "25"] for x in debits[2:])
    assert int(debits[2][0]) - int(debits[1][0]) == 810
    assert int(debits[0][9]) - sum(int(x[9]) for x in debits[1:]) == 929
    access = [x for x in rows if x[1] == "refresh" and x[3] == "65064"]
    assert {stamp for x in access for stamp in x[5:7]} == {"639340502118527456"}
    refused = [i for i,x in enumerate(rows) if x[1:4] == ["notice","530","declined-supply"]]
    counts, elapsed, epochs = [], [], []
    for i in refused:
        assert rows[i-2][1:4] == ["notice","530","training-over"]
        assert rows[i-3][1:] == ["primary","530","visit","65064","Blacksmith","Dagger","input","3","IronIngot","17"]
        assert int(debits[-1][0]) < int(rows[i][0]) < int(debits[2][0]) + 7200000
        start = max(j for j in range(i) if rows[j][1:4] == ["leg","530","start"])
        epoch = rows[start][4]
        assert rows[i-1][1:5] == ["spot","530","visit",epoch]
        walked = [x for x in rows[start:i] if x[1] == "walk"]
        arrival = [x for x in rows[start:i] if x[1:5] == ["leg","530","arrived",epoch]]
        assert len(arrival) == 1 and int(arrival[0][7]) == len(walked)
        assert all(x[3] == epoch and x[20] == x[25] == "True" and x[14:17] == x[22:25] for x in walked)
        epochs.append(epoch)
        counts.append(len(walked))
        elapsed.append(int(walked[-1][0])-int(walked[0][0]))
    assert len(set(epochs)) == len(refused) == 5 and counts == [15,72,53,53,53]
    assert sum(counts[1:]) == 231 and sum(elapsed[1:]) == 94033
    print("Britain", epochs, counts, elapsed, "repeat steps", sum(counts[1:]))


def results():
    case = read(329, "d9083129c540249efcbf268799ebf95b76065a3904fc37dbbc0c57f934845d6e")
    assert case["success"] and case["cases"] == ["LessonRepeat","LessonPaying"]
    for name in case["cases"]:
        events = case["attempts"][name]["output"]
        assert events[-1] == name + " checked"
        assert sum(x.startswith("repeats=4 destinations=0 ") for x in events) == 1
        if name == "LessonRepeat":
            assert events[2] == "confirmed Leafblade stock=17 qty=5 cost=25 room=10 cash=929 bills=4"
            assert events[4].startswith("reopened room=35 paid=25 stock=12 cash=904 serial=")
        else:
            assert events[2] == "confirmed Leafblade stock=15 qty=5 cost=5 room=0 cash=919 bills=5"
            assert events[4] == "visible shops=2 dagger=5 room=0"
        print(name, events[2:5])


if __name__ == "__main__":
    trips()
    results()
