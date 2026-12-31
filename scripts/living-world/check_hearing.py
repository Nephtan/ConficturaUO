"""Check only the approved speech delta against the previously connected x64 candidate."""
from hashlib import sha256
import sys

import candidate_image as earlier
import check_candidate as old

BASE = earlier.COMMIT
FOLDER = "Data/Scripts/Custom/Shardfolk/"
NAMES = "Acquaintance CompanionLife CompanionTalk LocalTalk Neighborhood Recital SocialTalk StreetTradeMenu"
CHANGED = {FOLDER+n+".cs" for n in NAMES.split()}
REGISTER = "64c630c6126e1a2d0a08c7a541d96bb25da633de67fccabfc6a6425a5ad88a0d"


def privacy(files):
    market = old.canonical(files[FOLDER+"StreetTradeMenu.cs"])
    speech = market.split("internal static string TradeReply(",1)[1].split("private static StreetOffer BowTerms(",1)[0]
    assert "BowTerms(worker, DateTime.UtcNow, out retail)" in speech and "BowVisit(" not in speech
    assert all(key not in speech for key in ("GetAmount(", "Backpack", "Requested("))
    for text in ("I can't trade with you here", "I'm considering your bow request"):
        assert ('personal = true; return "'+text) in " ".join(speech.split())
    terms,visit = market.split("private static StreetOffer BowTerms(",1)[1].split("private static BowEnquiry BowVisit(")
    assert "CraftWork.BowEstimate(worker, person, retail)" in terms
    assert all(key not in terms for key in (" from","buyer","Buyer","Customer","Requested(","Backpack","GetAmount("))
    assert all(key in visit for key in ("AtMarket(from, worker)", "!Requested(worker, from, now)",
                "from.Backpack.GetAmount(typeof(Gold)) >= visit.Price", "visit.CustomerAllowed(from)"))
    companion = old.canonical(files[FOLDER+"CompanionTalk.cs"])
    assert "personal = true; return LocalTalk.LessonAvailable(copy, visitor)" in " ".join(companion.split())
    assert "role != Voice.Resident && LessonAvailable" in old.canonical(files[FOLDER+"LocalTalk.cs"])


def verify(files, data):
    assert len(CHANGED)==8
    privacy(files)
    before = old.git("show",BASE+":"+old.CSV)
    previous,conditions = old.catalogue(before)
    current,latest = old.catalogue(data)
    assert previous.keys()==current.keys() and conditions==latest
    assert {p for p,v in previous.items() if v!=current[p]} == CHANGED
    assert sha256(data).hexdigest()==REGISTER
    for name in CHANGED:
        path = old.ROOT/name
        assert old.canonical(path.read_bytes())==old.canonical(files[name])
    old.analyze(files,data,replaced=111)
    return old.compare(files)


def delta(revision):
    fixed = ["Data", "Spawns", "Info", "*.dll", earlier.PROGRAM, earlier.CONFIG, old.CSV]
    differences = old.git("diff","--name-only","--no-renames",BASE,revision,"--",*fixed).decode().splitlines()
    assert set(differences)==CHANGED|{old.CSV}
    assert not old.git("diff","--name-only",revision,"HEAD","--",*fixed)
    assert not old.git("status","--porcelain","--untracked-files=all","--",*fixed)
    return old.git("rev-parse",revision+":Data").decode().strip()


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in (["--check"],["--component"]):
        raise SystemExit("--check or --component")
    tree = delta("HEAD")
    files = old.material(tree)
    data = old.git("show","HEAD:"+old.CSV)
    linked = verify(files,data)
    if sys.argv[1:] == ["--component"]:
        old.component(files,linked,data,hearing=True)
    print("Eight scripts and their register hashes. No new or altered core, configuration or dependency.")
