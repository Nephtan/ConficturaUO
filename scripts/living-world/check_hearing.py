"""Check only the approved speech delta against the previously connected x64 candidate."""
from hashlib import sha256
import sys

import candidate_image as earlier
import check_candidate as old

BASE = earlier.COMMIT
FOLDER = "Data/Scripts/Custom/Shardfolk/"
NAMES = "Acquaintance CompanionLife CompanionTalk LocalTalk Neighborhood Recital SocialTalk StreetTradeMenu"
CHANGED = {FOLDER+n+".cs" for n in NAMES.split()}
REGISTER = "b344aeff5a175784297ec57ebb6f4f5491c2448deff7973dbf389d402463ef09"


def verify(files, data):
    assert len(CHANGED)==8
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
