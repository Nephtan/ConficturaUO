"""Read-only controls for the protected continuation store. Export aggregate results only."""
from copy import deepcopy
import json
import sys

import world_store as store


def refuse(fn,*args):
    try:
        fn(*args)
    except (ValueError,store.Refusal):
        return 1
    raise AssertionError("invalid input passed")


def controls(cut):
    store.validate(cut)
    cases = 0
    bad = "a"*64
    for key in ("Saves/Items/Items.bin", "ShardfolkState/HEAD", "ShardfolkState/PREVIOUS",
                "ShardfolkState/pending", "Info/extra", "Saves/../escape", "Saves/items/items.bin"):
        broken = deepcopy(cut)
        broken["files"][key] = bad
        cases += refuse(store.validate,broken)
    for prefix in ("Backups/PairedPins/", "Backups/Unpaired-", "Data/Shardfolk/",
                   *("Backups/Paired/"+label+" (" for label in store.LABELS)):
        broken = deepcopy(cut)
        del broken["files"][next(k for k in cut["files"] if k.startswith(prefix))]
        cases += refuse(store.validate,broken)
    for field,value in (("parent",None), ("world","a"*32), ("legacy",{}),
                        ("marks",cut["marks"][1:]+cut["marks"][-2:])):
        future = dict(cut,number=cut["number"]+1,parent=store.name(cut),marks=cut["marks"]+[[bad]*3])
        future[field] = value
        cases += refuse(store.successor,cut,future)
    cases += refuse(store.successor,cut,cut)
    for key in ("../Saves", "Info/./folder", "Info/x:y", "D:/Backups", "Info/CON"):
        cases += refuse(store.valid_name,key)
    cases += refuse(store.profiles,dict(cut,world="0"*32))
    broken = deepcopy(cut)
    broken["marks"][-1][2] = bad
    cases += refuse(store.validate,broken)
    broken = deepcopy(cut)
    broken["dirs"].remove(next(k for k in cut["dirs"] if k.startswith("Backups/Paired/") and k.endswith("/Articles")))
    cases += refuse(store.validate,broken)
    broken = deepcopy(cut)
    prefix = "Backups/Paired/Most Recent ("
    broken["files"] = {k.replace(prefix,prefix.lower()):v for k,v in broken["files"].items()}
    cases += refuse(store.validate,broken)
    return cases


def compare(cut, arm):
    """Bind to the live G31 arm, never to the older side recovery."""
    import check_save_town
    import save_bills
    import save_town
    import world_handoff
    store.need(arm["args"]["label"]=="lw431" and cut["origin"]=="lw431" and
               arm["sourceUnchanged"] and cut["number"]==31, "origin")
    store.need(cut["source"]==arm["dataTree"]==save_town.GROWTH_TREE and
               arm["exe"]==world_handoff.FILES["ConficturaServer.exe"] and
               arm["config"]=="d048758d79c6e1e10b3e38064132de82c9f1d055547fbbbc03badc2c7bde383a" and
               arm["registryProof"]["inputs"]==save_town.LONG_REGISTRY, "build")
    live,cold = arm["boots"][:2]
    fixed = check_save_town.people(live,"last",400)
    store.need(fixed==check_save_town.people(cold,"opened",400)==check_save_town.people(cold,"end",400)
               and all(b["exe"]==arm["exe"] and b["locked"]==2123 for b in (live,cold)),"players")
    save_bills.verify(arm,fixed,cut["marks"][-1][0])
    marks = [[s[5],s[6].lower(),s[7].lower()] for s in save_town.records(arm["boots"][0],"save")]
    store.need(marks==cut["marks"] and store.validate(cut)==arm["image"]==arm["readImage"]
               and arm["image"]!=arm["restored"],"wrong-branch")
    store.need({"Saves/"+k:v for k,v in cut["legacy"].items()}==arm["worldBefore"]==arm["legacy"],"input")
    store.need({k:v for k,v in cut["files"].items() if k.startswith("Info/")}==arm["infoAfter"],"settings")
    store.need(len(arm["slotsAfter"])==6, "slots")
    for i,s in enumerate(arm["slotsAfter"]):
        store.need(s["label"].startswith(store.LABELS[i]+" (") and s["world"]==cut["world"] and
                   s["pin"]==marks[-1-i][2] and
                   store.subset(cut["files"],"Backups/Paired/"+s["label"])==s["files"], "slot")
    for k,pair in arm["admission"].items():
        store.need(cut["files"]["Data/Shardfolk/"+k+".cfg"]==pair[1],"admission")


if __name__=="__main__":
    if not __debug__ or (sys.argv[1:]!=["--controls"] and not (len(sys.argv)==3 and sys.argv[1]=="--closed-431")):
        raise SystemExit("Use --controls or --closed-431 EXPECTED_RAW_SHA256.")
    store.secure()
    current = store.current(full=True)
    rejected = controls(current)
    if sys.argv[1]=="--closed-431":
        import gzip
        raw = gzip.decompress((store.lab.root/"docs/living-world/evidence/lw431.json.gz").read_bytes())
        store.need(store.sha(raw)==sys.argv[2],"archive")
        compare(current,json.loads(raw))
    print(json.dumps(dict(store.describe(current),rejected=rejected,closed=sys.argv[1]=="--closed-431")))
