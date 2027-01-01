"""Read-only release crosswalk and receipt checks. Never mark a phase passed here."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT/"docs/living-world"
FILES = DOC/"evidence"
DEFERRED = {"blindedObservation", "independentTesters"}
ACCEPTED = "Accepted in scope"


def check_ledger(state):
    assert [p["id"] for p in state["phases"]]==["%02d"%n for n in range(13)]
    assert len(state["checks"])==34 and len(state["additional"])==16 and len(state["requirements"])==59
    assert len(set(state["checks"]) | set(state["additional"]))==50
    assert all("section" in r and type(r["first"]) is int for r in state["requirements"])
    studies = state["studies"]
    for section in ("checks","additional"):
        for name,record in state[section].items():
            assert record["status"] in ("Open","Active","Superseded","Passed","Owner-deferred",ACCEPTED),name
            if record["status"] == "Owner-deferred":
                assert section == "additional" and name in DEFERRED and not record["results"],name
            assert not set(record["results"])-set(studies), name
    for phase in state["phases"]:
        assert sorted(phase["checks"])==sorted(k for k,v in state["checks"].items() if v["phase"]==phase["id"])
        assert not set(phase["reports"])-set(studies),phase["id"]
    assert state["checks"]["earnedPrivateHomes"]["status"]=="Superseded"
    # The frozen reviews predate Jeremy's January 1 scope decision.
    if "residentRelease" in state["decisions"]:
        scope = state["decisions"]["residentRelease"]
        assert scope["owner"]=="Jeremy" and scope["day"]=="2027-01-01"
        assert scope["comparisons"]=="Owner-deferred" and scope["representativeResidents"]==400
        assert scope["cloudflareFreeLive"]=="Required" and set(scope["deferred"])==DEFERRED
        assert all(state["additional"][key]["status"]=="Owner-deferred" for key in DEFERRED)
    decision = state["decisions"]["milestones"]
    if state["release"]==ACCEPTED:
        qa = state["decisions"]["residentRelease"]["acceptance"]
        assert qa["authority"]=="Independent Release QA" and qa["productionAuthorized"] is False
        assert qa["archive"]==studies["M4-242"]["package"] and qa["gameplay"]==studies["M4-242"]["gameplay"]
        assert all(p["status"]==ACCEPTED and p["previousNext"] for p in state["phases"])
        assert decision["active"] is None and decision["next"] is None
        assert set(decision["completed"])=={"M1","M2","M3","M4"}
        assert {"M4-237","M4-242"} <= set(decision["completed"]["M4"])
        for k in ("lw478.json.gz","m4-242-stock.json","m4-242-x64.json"):
            assert k in studies["M4-242"]["receipts"]
        raw = gzip.decompress((FILES/"lw478.json.gz").read_bytes())
        assert hashlib.sha256(raw).hexdigest()==studies["M4-242"]["raw"]
        case = json.loads(raw)
        assert case["success"] and case["candidate"]==qa["archive"]
        assert all(studies[f"M4-{n}"]["success"] is False for n in range(238,242))
    else:
        assert decision["active"]==decision["next"]=="M4"
        assert set(decision["completed"])=={"M1","M2","M3"}
    for result in decision["completed"].values():
        assert result and not set(result)-set(studies)
    assert decision["completed"]["M3"]==studies["M3-12"]["combined"]==["M3-7","M3-12"]
    assert studies["M3-9"]["fourthExpedition"] is False
    assert all(studies[k]["success"] is False for k in decision["completed"]["M3"])
    assert state["decisions"]["mining"]["revisionCeiling"] is None
    assert "December 23" in state["decisions"]["fixture"]
    m = studies["M1-25"]
    assert (m["receipts"],m["paymentCount"],m["receiptGold"])==(["lw180.json.gz"],2,12)


def receipts(studies):
    # Check committed membership. This does not award runtime credit to a receipt.
    names = set()
    for name,study in studies.items():
        listed = study["receipts"]
        assert type(listed)==list and all(type(x)==str and x and x==Path(x).name for x in listed),name
        names.update(listed)
    paths = subprocess.check_output(["git","ls-files","-z","--","docs/living-world/evidence"],cwd=ROOT)
    tracked = {p.decode() for p in paths.split(b"\0") if p}
    for key in names:
        path = FILES/key
        assert path.relative_to(ROOT).as_posix() in tracked and path.is_file() and path.stat().st_size>0,key
    for n,digest in (
        (180,"90e466812d4dfe7a6e56ddf4aff51ec973d2ea3636f99382fafb7a59c1c3c3b7"),
        (353,"5af89e783b64edc64ecfe3e804532db6dfc7bdff0e82fe7f6aaa5a15dee8dacf"),
        (355,"5f9809579eaf4c22b266230b2d3b7ba597d105d52d43c8880bc6b526be5498c3")):
        raw = gzip.decompress((FILES/("lw%d.json.gz"%n)).read_bytes())
        case = json.loads(raw)
        assert hashlib.sha256(raw).hexdigest()==digest and case["success"] is False
        if n==180:
            paid = [row.split("\t") for row in case["boots"][1]["town"]
                    if "\tcash\t521\tafter\tSale\t" in row]
            assert [(int(r[9]),int(r[11])) for r in paid]==[(10,998),(2,1000)]
            assert (sum(int(r[9]) for r in paid),len(paid))==(
                studies["M1-25"]["receiptGold"],studies["M1-25"]["paymentCount"])
    print(len(studies),"studies,",len(names),"distinct tracked receipts, three historical stops unchanged")


def crosswalk(state,guide):
    indexed = set()
    stories = []
    for line in guide.splitlines():
        if not line.startswith("| "):
            continue
        row = [x.strip() for x in line.split("|")[1:-1]]
        assert len(row)==3 and all(row),line
        if row[0] in ("Phase and check","Obligation","Story"):
            group = "checks" if row[0]=="Phase and check" else "additional" if row[0]=="Obligation" else "stories"
            continue
        if group=="stories":
            stories.append(row[0])
            continue
        m = re.fullmatch(r"(?:(\d\d) · )?\x60([a-zA-Z0-9-]+)\x60",row[0])
        assert m,row
        phase,key = m.groups()
        assert key not in indexed and key in state[group] and state[group][key].get("phase")==phase,row
        assert ("**Open." in row[1])==(state[group][key]["status"]=="Open"),row
        assert ("**Superseded**" in row[1])==(state[group][key]["status"]=="Superseded"),row
        assert ("**Owner-deferred.**" in row[1])==(state[group][key]["status"]=="Owner-deferred"),row
        indexed.add(key)
    assert indexed==set(state["checks"]) | set(state["additional"])
    assert stories==["A working town","A night away","A dangerous road","A town under pressure",
                     "The quiet service failure","A world that remembers"]
    status = ACCEPTED if state["release"]==ACCEPTED else "Active"
    if "M4-242" in state["studies"]:
        study = state["studies"]["M4-242"]
        assert study["success"] and study["syntheticOnly"] and (study["assisted"],study["disabled"])==(1,2)
        assert state["checks"]["cloudflareFreeLive"]["results"][-1]=="M4-242"
        assert Counter(x["status"] for x in state["checks"].values())=={status:33,"Superseded":1}
    else:
        assert Counter(x["status"] for x in state["checks"].values())==dict(Active=32,Open=1,Superseded=1)
    human_status = "Owner-deferred" if "residentRelease" in state["decisions"] else "Open"
    assert Counter(x["status"] for x in state["additional"].values())=={status:14,human_status:2}


def links(guide):
    targets = set()
    for url in re.findall(r"\]\(([^)]+)\)",guide):
        name,_,frag = url.partition("#")
        file = DOC/unquote(name) if name else DOC/"M4-STATUS.md"
        assert file.is_file(),url
        if frag:
            headings = re.findall(r"^#+ (.*)$",file.read_text(encoding="utf8"),re.M)
            assert frag in (re.sub("[^a-z0-9 -]","",h.lower()).replace(" ","-") for h in headings),url
        targets.add(url)
    return len(targets)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    data = json.loads((DOC/"Progress.json").read_text(encoding="utf8"))
    page = (DOC/"M4-STATUS.md").read_text(encoding="utf8")
    assert "residentRelease" in data["decisions"]
    check_ledger(data)
    receipts(data["studies"])
    crosswalk(data,page)
    print("13 phases, 34 formal checks, 16 additional obligations, six stories,",links(page),"distinct links")
