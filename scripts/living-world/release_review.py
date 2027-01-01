"""Build a local, release-bound evidence set from the closed private studies.

Inventory and certification are separate. Never call a partial study a pass, and never
read a live save, a credential store, service output or the historical checkout.
"""
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import csv
import gzip
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

import candidate_image as image
import check_release_map as crosswalk
import release_discovery as discovery
import release_methods as methods
from review_page import reader

if not __debug__:
    raise RuntimeError('Enable the existing package and inventory assertions.')

ROOT = crosswalk.ROOT
DOC = crosswalk.DOC
SEALED = DOC / "evidence"
BUILD = image.RECOVERY
MANIFEST = "m4-205-x64.json"
OBSERVATIONS = "m4-212-checks.tsv"
COMPONENTS = "m4-212-interactions.tsv"
RESULTS = "m4-212-report.json"
OUT = ROOT / "output/lw"
SCOPE = ("inhabitedRegions","humanCountContinuity","economicAgency","professionLivelihoods")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+"\n").encode("utf8")


def read(path):
    check(path.is_file() and path.resolve()==path and path.stat().st_size>0, path.name)
    raw = path.read_bytes()
    return gzip.decompress(raw) if path.suffix==".gz" else raw


def table(name):
    return list(csv.DictReader(io.StringIO(read(SEALED / name).decode("utf-8-sig")),delimiter="\t"))


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def source_listing(commit):
    entries = {}
    for raw in git("ls-tree","-rz",commit,"--","Data").split(b"\0"):
        if raw:
            a,b = raw.decode("utf8").split("\t",1)
            if b.endswith(".cs") and b.startswith(("Data/Scripts/","Data/System/Source/")):
                entries[b] = a.split()[2]
    return entries


def receipt(item, blobs):
    check(Path(item).name==item,"receipt path")
    path = SEALED/item
    payload = read(path)
    stored = path.read_bytes()
    if item.endswith((".json",".tsv",".sha256",".md",".txt")):
        stored = payload = stored.replace(b"\r\n",b"\n")
    blob = sha1(b"blob "+str(len(stored)).encode()+b"\0"+stored).hexdigest()
    check(blobs.get(item)==blob,"changed receipt "+item)
    result = dict(file=path.relative_to(ROOT).as_posix(),gitBlob=blob,stored=digest(stored),
                  raw=digest(payload),bytes=len(payload))
    if item.endswith((".json",".json.gz")):
        body = json.loads(payload)
        if isinstance(body,dict):
            for k in ("start","started","end","ended","source","head","dataTree","exe","success"):
                value = body.get(k)
                if type(value)==bool or (isinstance(value,str) and (
                        re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}",value) or
                        re.fullmatch(r"\d{4}-\d\d-\d\d[T ][0-9:Z.+-]+",value))):
                    result[k] = value
            boots = body.get("boots")
            if isinstance(boots,list):
                result["boots"] = len(boots)
                result["clientBoots"] = sum(isinstance(b,dict) and "client" in b for b in boots)
            if "dataTree" in result:
                result["sameData"] = result["dataTree"]==BUILD.tree
            if "exe" in result:
                result["sameExe"] = result["exe"]==image.SHA
    return result


def requests(state):
    check(len(state["checks"])==34 and len(state["additional"])==16,"release scope")
    entries = {}
    for i,r in enumerate(table(OBSERVATIONS)):
        key = r["id"]
        check(key not in entries and r["actual"] and r["expected"] and r["state"] in
              ("Observed","Partial","Superseded","Open"),key)
        if i < 50:
            check(key in (state["checks"] if i < 34 else state["additional"]),key)
        else:
            check(key not in state["checks"] and key not in state["additional"],key)
        entries[key]=r
    check(len(entries)==56 and set(entries)==set(state["checks"])|set(state["additional"])|
          {"workingTown","nightAway","dangerousRoad","townPressure","quietFailure","remembers"},"stories")
    for ref in entries.values():
        ref["studies"] = ["M4-"+tag if tag.isdecimal() else tag for tag in ref["studies"].split()]
        check(all(k in state["studies"] for k in ref["studies"]),"unknown study")
        check((ref["state"]=="Open")== (not ref["studies"]),"evidence required")
        check((ref["id"]=="earnedPrivateHomes")== (ref["state"]=="Superseded"),"authority")
    return entries


def trace_checks(state, records):
    # Keep the older, incomplete results, including adverse exits and owner decisions.
    names = {key for entry in records.values() for key in entry["studies"]}
    subjects = {}
    sources = {}
    blobs = {}
    for line in git("ls-tree","-z",CUTOFF+":docs/living-world/evidence").split(b"\0"):
        if line:
            info,filename = line.decode().split("\t",1)
            blobs[filename] = info.split()[-1]
    for k in sorted(names):
        s = state["studies"][k]
        files = list(s["receipts"])
        subjects[k]=dict(title=s["summary"],studied=s.get("utc"),files=files)
        for item in files:
            if item not in sources:
                sources[item] = receipt(item,blobs)
    return subjects,sources



def find_source(paths, tail):
    choices = [p for p in paths if p.endswith("/"+tail+".cs")]
    check(len(choices)==1,tail)
    return choices[0]


def interactions(records, subjects, sources, target):
    entries, visits = {}, {}
    connected = table(COMPONENTS)
    for item in connected:
        key = item["id"]
        check(key not in entries and all(item.values()) and item["check"] in records,key)
        study = "M4-"+item.pop("study")
        trial = "lw"+item.pop("trial")+".json.gz"
        check(trial in subjects[study]["files"],(key,study,trial))
        src = sources[trial]
        check(src["success"] is True and src["start"] and src["end"],trial)
        method = item["method"]
        check(method in ("ClassicUO","Protocol","Server"),key)
        if method=="ClassicUO":
            check(src["clientBoots"]>0,trial)
        path = find_source(target,item["source"])
        if trial not in visits:
            check(git("rev-parse",src["source"]+":Data").decode().strip()==src["dataTree"],trial)
            visits[trial] = source_listing(src["source"])
        same = target[path]==visits[trial].get(path)
        exact = src["sameData"] and src["sameExe"]
        check(not exact or same,key)
        entries[key] = dict(item,source=path,study=study,receipt=trial,sameFile=same,testedSource=src["source"],
                            candidateBlob=target[path],testedBlob=visits[trial].get(path),
                            sameBuild=exact,started=src["start"],ended=src["end"])
    check(len(entries)==40 and len(visits)==9,"directed cases")
    return entries


def reviewed_inputs():
    meta = json.loads(read(SEALED/"inv08.json"))
    review = json.loads(read(SEALED/"inv08-review.json"))
    check(meta["exe"]==image.SHA and meta["data"]==review["data"]==BUILD.tree and
          meta["package"]==review["package"]==BUILD.archive and review["source"]==BUILD.commit,"inventory")
    for name, pin in review["files"].items():
        check(Path(name).name==name and digest(read(SEALED/name))==pin,name)
    native = sorted(row for rows in discovery.sites("inv08",meta).values() for row in rows)
    check(len(native)==review["native"]["after"]==46700 and meta["sites"]["entries"]==342364,"sites")
    buf = io.StringIO()
    out = csv.writer(buf,delimiter="\t",lineterminator="\n")
    out.writerow(discovery.HEADER.strip().split("\t")[1:])
    out.writerows(native)
    # The discovery export is syntax evidence. A registration is not a menu choice.
    listed = methods.read(read(SEALED/methods.NAME),BUILD.commit)
    check(len(listed)==review["methods"]["different"]==147,"method delta")
    delta = []
    for (path,sig),(before,after) in sorted(listed.items()):
        symbol, action = sig.split("::",1)
        change = "edited" if before and after else "introduced" if after else "removed"
        delta.append(dict(source=path,signature=sig,owner=symbol.split(".")[-1],change=change,
                          method=action.split("(")[0]))
    summary = dict(rawSites=meta["sites"]["entries"],native=review["native"],
                   kind=Counter(row[0] for row in native),methods=len(delta),
                   bodies=Counter(r["change"] for r in delta),
                   ai=review["ai"]["choices"],vendorSites=review["vendors"]["sitesAfter"],
                   differencesFromPriorComparison=len(review["methods"]["relativeToEarlier"]),
                   inputs=review["files"],extracted=meta["ended"])
    return summary,delta,gzip.compress(buf.getvalue().encode("utf8"),mtime=0)


def commands(target):
    registered = {}
    for path in sorted(target):
        if not path.startswith("Data/Scripts/Custom/Shardfolk/"):
            continue
        # Read committed files in a batch below. Do not parse edits in the checkout.
        registered[path] = target[path]
    process = io.BytesIO(subprocess.check_output(["git","cat-file","--batch"],cwd=ROOT,
                         input="".join(v+"\n" for v in registered.values()).encode()))
    found = []
    for path,blob in registered.items():
        actual,kind,size = process.readline().split()
        check(actual.decode()==blob and kind==b"blob",path)
        code = process.read(int(size)).decode("utf-8-sig")
        check(process.read(1)==b"\n",path)
        pattern = r'CommandSystem\.Register\("(\w+)", AccessLevel\.(\w+), ([\w.]+)\)'
        lines = code.splitlines()
        for i, line in enumerate(lines):
            if "CommandSystem.Register(" not in line:
                continue
            match = re.search(pattern,line)
            check(match,(path,i+1))
            name,access,handler = match.groups()
            dev = "if (Development &&" in lines[i-1]
            check(dev==(name in ("BotLootTest","GoBot","BotChatTest")),name)
            if dev:
                check('GetEnvironmentVariable("SF_DEVELOPMENT_COMMANDS") == "on"' in code,name)
            found.append(dict(name=name,file=path,line=i+1,access=access,handler=handler,
                              developmentOnly=dev))
    check(len(found)==len(set(t["name"].lower() for t in found))==28,"command paths")
    return found


def dispositions():
    source = image.lab.research/"Evidence/11/owner-choices.md"
    pin = digest(read(source))
    check(pin=="91cc5bce78477069eeba5ea15957b5648c7d768553ef52734acb13160f7fd362","decisions")
    items = {}
    groups = {
        "Adopted within the later role-ready scope": (2,3,8,10,11,12,13,14,16,17,18,19,20,21,22,
                                                        25,26,27,28,30,31,32,34,35,37,38,39,40,41),
        "Keep proven passing behavior only": (44,45),
        "Experimental only": (1,4,7,24,29,33,36),
        "Withheld or rejected": (42,43,46),
        "Separate evaluation only": (47,48,49)}
    for tag, numbers in groups.items():
        for n in numbers:
            check(n not in items,n)
            items[n] = tag
    for n,other in ((5,"H20"),(6,"P4"),(9,"H12"),(15,"H21"),(23,"H28")):
        check(n not in items,n)
        items[n] = "Superseded by "+other
    check(sorted(items)==list(range(1,50)),"owner decisions")
    return dict(source="Evidence/11/owner-choices.md lines 17-24",sha256=pin,
                status={"H"+str(n):items[n] for n in sorted(items)},
                precedence=["H37 governs H11 demand. No purchase is required of any resident.",
                            "P1–P7 are indexed separately. No experiment becomes an enabled option here.",
                            "Preserve existing property and paid obligations. M4-85 and M4-107 retire new home acquisition.",
                            "M4-198 replaces the hidden stationary patient and timed tombstone rules.",
                            "The 400 target and evolving private world supersede the earlier reference-only roster."])


def bands():
    """Join only by verified identity. A home is neither a trip origin nor a shop address."""
    import check_save_town as town
    import loop_town

    def boot(number):
        return json.loads(read(SEALED/f"lw{number}.json.gz"))

    def unpack(b, name):
        return [r.split("\t") for r in loop_town.unpack(b,name).decode("utf-8-sig").splitlines()]

    ordinary = boot(431)["boots"][0]
    connected = boot(454)
    visits = connected["boots"]
    home = {}
    earlier = town.people(ordinary,"end",400)
    for case in visits:
        for cut in ("started","end"):
            check(earlier==town.people({"automatic":case["closed"]["onward"]},cut,400),"roster changed")
    for row in unpack(ordinary,"events"):
        if row[0]=="start":
            serial = int(row[2])
            check(serial not in home and earlier[serial][4:10]==[row[3]]+row[5:],"admission")
            home[serial] = (row[4],row[-1] if row[-1]!="-" else row[-2])
    check(home.keys()==earlier.keys(),"400 admissions")
    roads = {}
    for row in unpack(visits[0],"trace"):
        if row[0]=="roads":
            serial,n,arrived,miss,stop,steps,left,age = map(int,row[1:])
            check(serial in home and serial not in roads and n==arrived+miss+stop+left and
                  min(n,arrived,miss,stop,steps,age)>=0 and left in (0,1) and (left or not age),"trip")
            roads[serial] = (n,arrived,miss,stop,steps,left,age)
    groups = [defaultdict(Counter),defaultdict(Counter)]
    for s,pair in home.items():
        n,arrived,miss,stop,steps,left,age = roads.get(s,(0,)*7)
        for bucket,label in zip(groups,pair):
            bucket[label].update(members=1,started=int(n>0),moved=int(steps>0),reached=int(arrived>0),
                                 starts=n,arrivals=arrived,noRoute=miss,canceled=stop,steps=steps,open=left)
    districts, roles = groups
    total = sum(districts.values(),Counter())
    check(total==sum(roles.values(),Counter()) and (len(districts),len(roles))==(34,11),"cohorts")
    check(len(roads)==343 and total["starts"]==1114 and total["arrivals"]==815 and
          total["noRoute"]==164 and total["open"]==135 and total["steps"]==35435,"travel totals")
    official = boot(453)
    commerce = json.loads(read(SEALED/"m4-210-roles.json"))
    bills = commerce["lifetime"]
    check(commerce["through"]==35 and commerce["checkpoint"]==official["checkpoint"]["checkpoint"]
          and set(bills)==set(roles) and all(roles[j]["members"]==bills[j]["members"] for j in roles),"jobs")
    totals = sum((Counter(row) for row in bills.values()),Counter())
    check((totals["members"],totals["Sale"],totals["SaleGold"],totals["sellers"])==(400,2379,18820,83),"bills")
    return dict(byAdmission=districts,byRole=roles,totals=total,through35=bills,bills=totals,
                identities=official["identities"],generations=official["checkpoint"]["generation"],
                source="lw431 admission and last roster, lw453 and m4-210-roles, lw454 connected and cold rosters",
                limits="Earlier cumulative ledger to G35. Travel is from the connected copy only. "
                       "No sale or earnings are inferred from a step, arrival or lack of travel.")


def menu_map(delta):
    # Changed source surfaces, not one more required run per class. Superseded bodies
    # stay in the comparison. Do not silently discard an unfamiliar replacement.
    associations = {
        "staff.interface":"InterfaceMobileGump","staff.client":"ClientGump","staff.admin":"AdminGump",
        "corpse.cityFee":"CityResFeeGump","corpse.obsolete":"ResurrectGump",
        "corpse.terms":"ResurrectCostGump","corpse.loss":"ResurrectNowGump",
        "market.sell":"Confirm","market.desk":"ResidentDesk"}
    related = {menu:case for case,menu in associations.items()}
    families = {
        "Government":"AssistMayorGump CityMarketGump ConfirmLeaveCityGump RemoveMemberGump VotingStoneGump",
        "Invasion":"SettlementInvasionPanel CityInvasion",
        "Shardfolk":"Consent Offer RemovalReview RequestBow",
        "Combat and groups":"CTFGump TeamsGump SummonFamiliarGump PartyGump PetResurrectGump",
        "Spellbooks":"DeathKnightSpellbookGump HolyManSpellbookGump",
        "Shop and bank":"PowerGump VendorPricePrompt AddToBankGump PlayerVendorBuyGump BOBGump BODBuyGump",
        "Other":"CharacterControlGump MyChat CharacterStatueGump"}
    family = {k:v for v,names in families.items() for k in names.split()}
    panel = set()
    for row in delta:
        name = row["owner"]
        if row["change"]=="removed":
            if row["method"]=="OnResponse":
                check("/Invasion System/" in row["source"],name)
                row["replacement"] = "SettlementInvasionPanel"
            else:
                check(row["source"].endswith("/ParallelSaveStrategy.cs") and row["method"]=="Save",name)
                row["replacement"] = "Parallel save overloads and close handoff, M4-131 to M4-134"
        elif row["method"]=="OnResponse":
            check(name not in panel and name in family.keys() | related.keys(),name)
            panel.add(name)
            if name in related:
                row["case"] = related[name]
            else:
                row["family"] = family[name]
    check(panel==family.keys() | related.keys() and len(panel)==36,"review response map")
    return sorted(panel)


def trade_scope(interactions):
    sale = interactions["market.sell"]
    before = sale["testedBlob"]
    after = sale["candidateBlob"]
    # The customer-specific bow enquiry changed. Protect against conflating this
    # with the earlier bandage target, confirmation and payment.
    cut = b"internal static string TradeReply("
    left,right = (git("cat-file","blob",blob) for blob in (before,after))
    check(left!=right and all(x.count(cut)==1 for x in (left,right)) and
          left.split(cut)[0]==right.split(cut)[0],"visitor target and review")
    names = ["DirectReceipts","StreetOffers","BandageDelivery"]
    old = source_listing(sale["testedSource"])
    target = source_listing(BUILD.commit)
    files = [find_source(target,k) for k in names]
    check(all(target[n]==old[n] for n in files),"settlement change")
    return dict(saleThroughConfirmation=digest(left.split(cut)[0]),sameFiles={n:target[n] for n in files},
                limits="The receipt concerns bandages. Later public replies and private bow terms differ. "
                       "No new commission or vendor withdrawal credit.")


def notes(text, records):
    rows = [tuple(re.sub(r"\[([^]]+)\]\([^)]+\)",r"\1",v.strip()) for v in line.split("|")[1:-1])
            for line in text.splitlines() if line.startswith("| ")]
    index = {}
    for name,observation,next_step in rows:
        if name in ("Phase and check","Obligation","Story"):
            continue
        if chr(96) in name:
            key = name.split(chr(96))[1]
        else:
            key, = [k for k,r in records.items() if r["expected"]==name]
        check(key in records and key not in index,key)
        index[key] = dict(notes=observation,scope=next_step)
    check(index.keys()==records.keys(),"unmapped checklist")
    return index



CUTOFF = "c617695960b347f5d373300251dfc7294fe0eccd"
FOLDER = "Evidence/"


def snapshot(name):
    return git("show",CUTOFF+":docs/living-world/"+name)


def local_guide(name):
    # Exports live in output/lw/review-<source>-<digest>/Evidence/.
    doc = snapshot(name).decode("utf8")
    def resolve(match):
        value = match.group(1)
        path = (DOC/value.partition("#")[0]).resolve()
        check(path.is_relative_to(ROOT) and path.is_file(),value)
        return "](../../../../docs/living-world/"+value+")"
    return re.sub(r"\]\(([^)]+)\)",resolve,doc).encode("utf8")


def package():
    record, _, _ = image.inputs(BUILD)
    check(git("rev-parse",CUTOFF+":Data").decode().strip()==BUILD.tree,"source")
    check(BUILD.record==SEALED/MANIFEST,"manifest")
    manifest = read(BUILD.record).replace(b"\r\n",b"\n")
    key = digest(manifest)
    result = {"Manifest.json":manifest}

    def add(name, data):
        name = FOLDER+name
        check(name not in result and ".." not in name and "\\" not in name,name)
        result[name] = data if isinstance(data,bytes) else encoded(data)
        return name

    state = json.loads(snapshot("Progress.json"))
    guide = snapshot("M4-STATUS.md").decode("utf8")
    crosswalk.check_ledger(state)
    crosswalk.crosswalk(state,guide)
    records = requests(state)
    gaps = notes(guide, records)
    subjects,sources = trace_checks(state,records)
    target = source_listing(BUILD.commit)
    check(len(target)==6890,"core + scripts")
    cases = interactions(records,subjects,sources,target)
    trade = trade_scope(cases)
    sites,delta,raw = reviewed_inputs()
    menu_map(delta)
    commands_found = commands(target)
    metrics = bands()
    decisions = dispositions()
    references = {
        "catalog":add("receipts.json",dict(candidate=key,studies=subjects,receipts=sources,
                       base=CUTOFF,meaning="Paths are relative to the project checkout at base. "
                       "SHA-256 uses Git bytes. Raw is decompressed for gzip. "
                       "An empty receipt list points to a recorded decision or analysis, not a new run.")),
        "discovery":add("native.tsv.gz",raw),
        "changed":add("changed.json",dict(candidate=key,inventory=sites,methods=delta,
                       commands=commands_found,bandageCase=trade,source="inv08 and M4-205")),
        "decisions":add("decisions.json",dict(candidate=key,owner=decisions,requirements=state["requirements"],
                        scope="59 section locators from the inherited contract, not extra release tests.")),
        "population":add("population.json",dict(candidate=key,**metrics)),
        "service":add("service.json",dict(candidate=key,**json.loads(read(SEALED/"m4-211-response.json")))),
        "operations":add("OPERATIONS.md",local_guide("OPERATIONS.md")),
        "coveragePolicy":add("COVERAGE.md",local_guide("COVERAGE.md"))}
    inventory,coverage = [],[]
    reports = {"checks":{},"additional":{},"stories":{},"phases":{},"world":{},"interactions":{}}

    def include(code, source, reason, status, method, facing, evidence):
        scope = "Exempt" if status=="Exempt" else "Applicable"
        item = dict(id=code,source=source,playerFacing=facing)
        inventory.append(dict(item,scope=scope))
        coverage.append(dict(item,reason=reason,status=status,method=method,candidate=key,evidence=evidence))

    for ident,case in cases.items():
        current = case["sameBuild"]
        status = "Passed" if current else "Earlier"
        explanation = "Applies to the recorded action, role and preparation only. "
        if not current:
            explanation += "Earlier run on a different candidate. Source continuity alone does not certify it. "
        path = add("actions/"+ident+".json",dict(candidate=key,status=status,
                   evidence=references["catalog"],**case))
        reports["interactions"][ident] = path
        include(ident,case["source"],explanation+case["actual"],status,case["method"],
                case["method"]!="Server",[path,references["catalog"]])

    # Registration review is separate from client credit. A menu test can exercise
    # one choice without reaching other actions inside the same OnResponse method.
    for command in commands_found:
        dev = command["developmentOnly"]
        refs = [references["changed"]]
        if command["name"] in ("Shardfolk","Bots","BotPopulate"):
            refs.append(reports["interactions"]["market.desk"])
        reason = ("Only registered when SF_DEVELOPMENT_COMMANDS is on. Excluded from ordinary settings."
                  if dev else "Registration and minimum access verified. Command dispatch requires interaction evidence.")
        include("command."+command["name"],command["file"]+"#L"+str(command["line"]),reason,
                "Exempt" if dev else "Located","Source",True,refs)
    for row in (x for x in delta if x["method"]=="OnResponse" and x["change"]!="removed"):
        refs = [references["changed"]]
        if "case" in row:
            refs.append(reports["interactions"][row["case"]])
        include("response."+row["owner"],row["source"]+" "+row["signature"],
                "Changed response. A linked action covers only that choice. This map awards no menu-wide pass.",
                "Located","Source",True,refs)

    for name,item in records.items():
        group = "checks" if name in state["checks"] else "additional" if name in state["additional"] else "stories"
        status = item["state"]
        callouts = [path for code,path in reports["interactions"].items() if cases[code]["check"]==name]
        data = dict(candidate=key,origin="Progress.json at "+CUTOFF,**item,**gaps[name],interactions=callouts,
                    references=references,receipts=sorted({v for k in item["studies"] for v in subjects[k]["files"]}))
        if name in SCOPE:
            if name=="inhabitedRegions":
                data.update(connected=metrics["byAdmission"],meaning="Admission districts. An arrival can be outside the district.")
            elif name=="humanCountContinuity":
                data.update(population=metrics["identities"],clients=[0,3],
                            meaning="lw453 onward, then lw454 on a copy. Visitors used the local protocol.")
            else:
                data.update(lifetimeByRole=metrics["through35"],lifetime=metrics["bills"],
                            meaning="G35 cumulative gross receipts. A grant is not income. A sale is not net profit.")
        report = add(group+"/"+name+".json",data)
        reports[group][name] = report
        if name in SCOPE:
            reports["world"][name] = report
        include(name,"M4-STATUS.md / "+name,item["actual"],"Exempt" if status=="Superseded" else status,
                "Reconciliation",group=="stories",[report,references["catalog"],*callouts])
    for phase in state["phases"]:
        links = phase["checks"]
        reports["phases"][phase["id"]] = add("phases/"+phase["id"]+".json",
            dict(candidate=key,title=phase["title"],checks={k:reports["checks"][k] for k in links},
                 actual={k:records[k]["actual"] for k in links},limits={k:gaps[k]["scope"] for k in links},
                 certified=False))
    index = add("inventory.json",dict(candidate=key,entries=inventory,
                scope="Obligations, directed cases, Shardfolk commands and changed response methods. "
                      "This is a partial index. The native appendix is discovery, not an exhaustive gameplay verdict."))
    evidence = add("coverage.json",coverage)
    add("final.json",dict(candidate=key,manifest="Manifest.json",inventory=index,coverage=evidence,
        **reports,**references,base=image.BASE,snapshot=CUTOFF,program=image.SHA,package=record["zip"],
        approved=False,complete=False,releaseReady=False,providerEnabled=False,
        limits=["This is a development handoff. Only directed actions may carry a scoped pass.",
                "Story, family, earlier-source and human observation gaps remain open.",
                "No independent players or provider acceptance. No external request, deployment or live-scale guarantee.",
                "The measured inputs and locked test cohorts supply no production configuration or authorized identities."],
        reproduction="Read the matched recipe from the linked receipt and its recorded runner revision. "
                     "Use the private operations guide for the next ordinary session. Never recreate a prior world here."))
    result["index.html"] = reader(key,records,gaps,reports,cases,metrics)
    return result


def relative(path):
    return type(path)==str and path.startswith(FOLDER) and "\\" not in path and ":" not in path and \
        all(piece not in ("",".","..") for piece in path.split("/")) and str(PurePosixPath(path))==path


def verify(files):
    final = json.loads(files[FOLDER+"final.json"])
    key = digest(files["Manifest.json"])
    check(final["manifest"]=="Manifest.json" and key==final["candidate"] and
          final["package"]==BUILD.archive and not any(final[n] for n in
          ("approved","complete","releaseReady","providerEnabled")),"identity")
    for name,count in (("checks",34),("additional",16),("stories",6),("phases",13),("world",4),("interactions",40)):
        index = final[name]
        check(len(index)==count and len(set(index.values()))==count,name)
        for code,ref in index.items():
            check(relative(ref) and ref in files and json.loads(files[ref])["candidate"]==key,code)
    check(all(final["world"][k]==final["checks"][k] for k in SCOPE),"reports")
    inventory = json.loads(files[final["inventory"]])
    rows = json.loads(files[final["coverage"]])
    left = {v["id"]:v for v in inventory["entries"]}
    right = {v["id"]:v for v in rows}
    check(inventory["candidate"]==key and left.keys()==right.keys() and
          len(left)==len(inventory["entries"])==len(rows)==160,"inventory or coverage")
    for ident,v in right.items():
        entry = left[ident]
        check(all(entry[k]==v[k] for k in ("id","source","playerFacing")) and
              type(v["playerFacing"])==bool and v["candidate"]==key and v["reason"] and
              (entry["scope"]=="Exempt")== (v["status"]=="Exempt"),ident)
        check(v["evidence"] and all(relative(n) and files[n] for n in v["evidence"]),ident)
        if v["status"]=="Passed":
            check(ident in final["interactions"] and (not v["playerFacing"] or v["method"]=="ClassicUO"),ident)
            action = json.loads(files[final["interactions"][ident]])
            check(action["sameBuild"] and action["sameFile"] and action["expected"] and action["actual"] and
                  action["role"] and action["started"] and action["ended"],ident)
    linked = json.loads(files[final["catalog"]])
    changed = json.loads(files[final["changed"]])
    service = json.loads(files[final["population"]])
    check([linked["receipts"]["lw%d.json.gz"%n]["success"] for n in (353,355,419,444,452)]==[False]*5,
          "prior stops")
    return dict(manifest=key,source=BUILD.commit,archive=BUILD.archive,program=image.SHA,
        cutoff=CUTOFF,eligible=False,counts={k:len(final[k]) for k in
        ("checks","additional","stories","phases","world","interactions")},
        studies=len(linked["studies"]),receipts=len(linked["receipts"]),states=Counter(r["status"] for r in rows),
        clientCases=sum(r["status"]=="Passed" and r["method"]=="ClassicUO" for r in rows),
        native=changed["inventory"]["native"],activeResponses=36,commands=len(changed["commands"]),
        districts=len(service["byAdmission"]),seenByDistrict=service["byAdmission"],roles=service["byRole"],
        total=service["totals"],lifetime=service["bills"],files=len(files),
        bundle=digest(encoded({n:digest(gzip.decompress(v) if n.endswith(".gz") else v) for n,v in files.items()})))



def exercise(files):
    original = verify(files)
    coverage = FOLDER+"coverage.json"
    experiments = []
    for name,operation in (
            ("duplicate",lambda a:a.append(a[0])),
            ("omitted",lambda a:a.pop()),
            ("wrong manifest",lambda a:a[1].update(candidate="0"*64)),
            ("outside evidence",lambda a:a[0].update(evidence=["Evidence/../Manifest.json"])),
            ("earlier passed",lambda a:next(v for v in a if v["status"]=="Earlier").update(status="Passed")),
            ("automatic credit",lambda a:a[0].update(method="Protocol")),
            ("unsupported exemption",lambda a:a[1].update(status="Exempt"))):
        rows = json.loads(files[coverage])
        operation(rows)
        experiments.append((name,{coverage:encoded(rows)}))
    experiments.append(("missing case",{FOLDER+"actions/staff.interface.json":b""}))
    experiments.append(("certification",{FOLDER+"final.json":encoded(
        dict(json.loads(files[FOLDER+"final.json"]),approved=True))}))
    for name,changes in experiments:
        try:
            verify(dict(files,**changes))
        except (ValueError,KeyError):
            continue
        raise ValueError("undetected "+name)
    return dict(original,negativeChecks=[name for name,_ in experiments])


def identical(directory, files):
    check(directory.is_dir() and directory.resolve()==directory,"real export folder")
    contents = {}
    for path in directory.rglob("*"):
        check(path.resolve()==path,"redirected export")
        if not path.is_dir():
            check(path.is_file() and path.stat().st_nlink==1,path.name)
            contents[path.relative_to(directory).as_posix()] = path.read_bytes()
    check(contents==files,"different review at destination")
    verify(contents)


def export(files, mark):
    check(OUT.is_dir() and OUT.resolve()==OUT,"local output")
    path = OUT/("review-"+BUILD.tree[:8]+"-"+mark[:12])
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=OUT,prefix="review-") as tmp:
            stage = Path(tmp)/"ready"
            for name,value in files.items():
                check(name in ("Manifest.json","index.html") or relative(name),"path")
                target = stage/name
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open("xb") as out:
                    out.write(value)
            identical(stage,files)
            check(not path.exists(),"existing output")
            stage.rename(path)
    identical(path,files)
    print(path/"index.html")


def main(option):
    check(option in ("--check","--export","--record"),"use --check, --export or --record")
    files = package()
    record = exercise(files)
    destination = SEALED/RESULTS
    if option=="--record":
        with destination.open("xb") as stream:
            stream.write(encoded(record))
    check(read(destination).replace(b"\r\n",b"\n")==encoded(record),"changed review")
    if option=="--export":
        export(files,record["bundle"])
    print("Review only",record["counts"],record["states"],len(record["negativeChecks"]),"negative controls")
    print(record["receipts"],"linked receipts",record["bundle"],"no release authorization")


if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)==2 else "")
