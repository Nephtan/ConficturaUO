"""Keep the connected disconnect and the interrupted follow-up distinct."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

import candidate_image
import check_backup_package as pairs


def partial():
    raw = gzip.decompress((Path(__file__).resolve().parents[2] /
                          "docs/living-world/evidence/lw461.json.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "1db454834b2b35c6c0cf3b70ab41ab0f933204322f769264e8e3941f6e68318c"
    d = json.loads(raw)
    assert not d["success"] and d["head"] == "375443fc1fed66e1aea4742b441c0ef493daf13b"
    assert d["candidate"] == candidate_image.ROSTER.archive and d["exe"] == candidate_image.SHA
    assert d["dataTree"] == candidate_image.ROSTER.tree and d["viewer"]["access"] == "Player"
    a, b = d["boots"]
    assert a["client"]["exit"] == 0 and a["pair"]["sequence"] == 1 and a["rows"][-1]["kind"] == "saved"
    assert a["rows"][-1]["clients"] == 0 and a["rows"][-1]["saves"] == 1 and len(a["nightImage"]) == 43
    pairs.verify(a["nightImage"], a["pair"]["manifest"], None)
    rows = [[line.split("\t") for line in boot["voices"]] for boot in (a,b)]

    def many(i, name):
        return [r for r in rows[i] if r[0] == name]

    def at(i, name, key):
        row, = [r[3:] for r in many(i, name) if r[2] == key]
        return row

    assert [r[2:] for r in many(0,"decision")] == [["1","5","True","False"],["2","7","True","False"]]
    assert [r[2:] for r in many(0,"order")] == [["1","5","spoken/Stay"],["1","5","party/Status"]]
    assert at(0,"group","mixed")[3:11] == ["15","4","0","1","0","1","1","True"]
    assert [r[2] for r in many(0,"logout")] == [r[2] for r in many(0,"out")] == ["2","0","1"]
    group = [r[3:9] for r in many(0,"group")]
    assert group.index(["7","5","4","3","2","0"]) < group.index(["7","5","5","0","0","0"])
    assert at(0,"group","end")[:6] == ["7","7","7","0","0","0"]
    assert at(0,"funds","opening")[1:7] == ["196","7","0","1073741846","25","7"]
    assert at(0,"funds","end")[1:7] == ["0","3","200","1073741846","0","7"]
    for field in ("contract","rider","double","funds","state"):
        assert at(0,field,"end") == at(0,field,"saved") == at(1,field,"opening")
    for field in ("rider","double","funds"):
        assert at(1,field,"opening") == at(1,field,"renewed")
    assert at(0,"contract","opening")[:5] == ["2","True","0","300","7"]
    assert at(0,"contract","paid")[5:10] == ["7","325","7","1","True"]
    assert at(1,"contract","token")[:5] == ["2","True","0","325","7"]
    assert at(1,"contract","renewed")[6:12] == ["325","7","1","True","False","True"]
    assert at(0,"double","mixed")[:10] == at(1,"double","opening")[:10]
    assert at(0,"double","mixed")[:10] == ["5","1073741863","1073741864","3","6","True","0","True","600","400"]
    assert at(0,"rider","mixed")[:10] == ["4","3","3","True","False","1073741858","3","3","True","False"]
    h = b["hearing"]
    assert h["failure"] == "visit" and h["condition"] == "unexpected close" and "released" not in h
    assert b["forced"] and "pair" not in b and not many(1,"pending") and not many(1,"gone")
    return dict(firstCut=43, firstPaid=25, contract=325, lessonGold=200, secondSave=False, success=False)


def refused():
    raw = gzip.decompress((Path(__file__).resolve().parents[2] /
                          "docs/living-world/evidence/lw462.json.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "6bf072ee7138485e8779cf0fb8fa26ce3dbd8e5df9d5c8b107c905367daa50f5"
    d = json.loads(raw)
    assert not d["success"] and d["head"] == "aad9e840ad48b8b6191cc5f3f109d6318c1a64d2"
    assert d["candidate"] == candidate_image.ROSTER.archive and d["exe"] == candidate_image.SHA
    assert d["dataTree"] == candidate_image.ROSTER.tree and d["viewer"]["access"] == "Player"
    a, b = d["boots"]
    assert a["client"]["exit"] == 0 and a["pair"]["sequence"] == 1 and a["rows"][-1]["kind"] == "saved"
    assert a["rows"][-1]["clients"] == 0 and a["rows"][-1]["saves"] == 1 and len(a["nightImage"]) == 43
    pairs.verify(a["nightImage"], a["pair"]["manifest"], None)
    records = [[line.split("\t") for line in boot["voices"]] for boot in (a,b)]

    def at(i, name, key):
        row, = [r[3:] for r in records[i] if r[0] == name and r[2] == key]
        return row

    copy = at(0,"double","away")
    assert copy == at(0,"double","saved") == at(1,"double","opening")
    coin = at(0,"coin","opening")
    assert coin[1:] == ["False","1",at(0,"funds","opening")[0],"False"]
    assert [r[2:] for r in records[0] if r[0] == "gift"] == [copy[:1]+coin[:1]+["False","False","True","0","False"]]
    for i,key in ((0,"bounced"),(0,"end"),(0,"saved"),(1,"opening")):
        assert at(i,"coin",key) == coin and at(i,"funds",key)[:4] == [coin[3],"1","7","0"]
        assert at(i,"group",key)[3:8] == ["0"]*5 and at(i,"state",key)[:4] == ["False"]*4
    assert not any(r[0] in {"decision","pending","gone"} for block in records for r in block)
    h = b["hearing"]
    assert h["failure"] == "visit" and h["condition"] == "unexpected close" and "released" not in h
    assert b["forced"] and "pair" not in b
    left, = [int(r[1]) for r in records[1] if r[0:1] == ["out"] and r[2] == "1"]
    return dict(firstCut=43, noOfferGold=1, openSeconds=round((left-h["listedAgain"])/h["hz"],3),
                secondSave=False, success=False)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--interrupted"]
    print(partial(), refused())
