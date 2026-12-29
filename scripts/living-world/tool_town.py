"""Registered local markets with ordinary competing counters and independent schedules."""
import argparse
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as XML

import seller_trial
import timer_delay
import umbra
import umbra_life as life
import work_boundary
import work_first_town
import workshop_trial
from umbra import require, one
from umbra_life import check_skills

TREE = "0d28f3b2c747e919a4facf8b558b2a77a74ad907"
SURVEY = "9db2e909bf0a2c2eb925b7d3d9006742f1ca9779f97d388b1953ee83663a3d32"
PLACES = {"lw324": ("Kuldara", 17, 7, 6786, 1697, 17), "lw325": ("Britain", 14, 21, 3026, 1008, 5)}
STUDY = "Iron-83"
# Bound by a source-only preflight before either admission.
PILOT = "dcf0077c50b648bd20f3b7bd734f46d07692fc52e046187c8776ddf119c505fe"
COMPAT = "971b55052974e32d880068ab373cd0cc50e98fd330e1b279e7f7faf82cff9b36"
REJECTED = "lw332"
ARTISANS = "lw333"
STOP_SHA = "7244e6bd35fa564e51892cc916cfadad7f216da7231bfa93f46bd6ca0f37c4be"
CENTRE = ("Britain", 14, 21, 3010, 1010, 5)
CENTRE_TREE = "0b22e18f8b1cd31c65af30201bf3a7c2f34cfed4"
CENTRE_PILOT = "9793c95a21f031265c9b6dc572dea5735a6c40b84206fcce3923d709cb4a5a8d"
CENTRE_COMPAT = "e99f175fdf8f78089c16d04f4601eb8af4c640d18256b521ebb37a4f2d4e520f"
COMMUNITY = "lw347"
MIXED = "lw356"
COMMUNITY_STUDY = "M2-M18"
COMMUNITY_TREE = "3712450c70331c921a398b2d011ec381239a9465"
COMMUNITY_PILOT = "5dd46e9d5354885c8dbe595b5feac5f9dd1521cd63cbd06becd4d98a61156d56"
COMMUNITY_COMPAT = "beee61e525e9a066e9287e98321b22822e426b5ba24b0b3fd8477193c5ff4103"


def workshop(meta):
    return meta["args"]["label"] in (REJECTED, ARTISANS, COMMUNITY, MIXED)


def tree_for(label):
    if label in (COMMUNITY, MIXED):
        return COMMUNITY_TREE
    return CENTRE_TREE if label in (REJECTED, ARTISANS) else TREE


def place(label):
    if label == MIXED:
        return CENTRE, "M4-2"
    if label == COMMUNITY:
        return CENTRE, COMMUNITY_STUDY
    if label in (REJECTED, ARTISANS):
        return CENTRE, "Iron-92" if label == REJECTED else "Iron-94"
    return PLACES[label], STUDY


@lru_cache(maxsize=2)
def expected(label):
    if label == MIXED:
        return dict(life.options(umbra.reference(), True, True, True, True),
                    periods=1, label=label, people=25, roster="staged")
    return dict(life.options(umbra.reference(), True, True, True, True),
                periods=2 if label == COMMUNITY else 1, label=label)


def enrollment(lab, label):
    require(__debug__ and (label in PLACES or label in (ARTISANS, COMMUNITY, MIXED)), "Unknown market")
    (name, number, population, x, y, z), study = place(label)
    towns = [s.split("|") for s in (lab.root / "Data/Shardfolk/Settlements.cfg").read_text(
        "utf-8-sig").splitlines() if s.startswith("town|")]
    require(len(towns) == 34 and towns[number-1][1:3] == ["1", "the City of " + name], "Town changed")
    raw = gzip.decompress((lab.root / "docs/living-world/evidence/lw127.json.gz").read_bytes())
    require(sha256(raw).hexdigest() == SURVEY, "Origin survey")
    start = label in (ARTISANS, COMMUNITY, MIXED)
    match = [s.split("\t") for s in json.loads(raw)["boots"][0]["districts"] if
             s.startswith(str(number) + ("\tstart\t" if start else "\tsurvey\t"))]
    if start:
        require(len(match) == 1 and match[0][2:6] == list(map(str,(1,x,y,z))) and
                towns[number-1][3:] == match[0][3:6], "Changed registered centre")
    else:
        require(len(match) == 1 and match[0][2:8] == list(map(str, (number,population,"blacksmith",x,y,z))),
                "Public service changed")
    args = argparse.Namespace(**json.loads(json.dumps(expected(label))))
    meta = dict(args=vars(args), helperPins=lab.pins, runner=lab.sha(Path(lab.__file__)), start=lab.utc(),
                boots=[], success=False, umbra=dict(driver=lab.sha(Path(umbra.__file__)), starts=1),
                toolTown=dict(name=name, district=number, staff=[1,x,y,z], survey=SURVEY, study=study),
                livelihood=dict(driver=lab.sha(Path(__file__)), authorized="team-"+study),
                workshop=dict(input=workshop_trial.PIN, driver=lab.sha(Path(workshop_trial.__file__))),
                timerDelay=dict(study=study,attempt=1), workBoundary=dict(study=study,attempt=1,seconds=480),
                nativeTown=seller_trial.SKILL_INPUT, deadlineObserver=lab.sha(lab.here / "deadline_evidence.py"),
                saleWatch=dict(driver=lab.sha(Path(seller_trial.__file__)), input=seller_trial.PIN))
    return args, meta


def combined(meta):
    label = meta["args"]["label"]
    (name, number, _, x, y, z), study = place(label)
    require(__debug__ and meta["args"] == expected(label) and meta["toolTown"] == dict(
        name=name, district=number, staff=[1,x,y,z], survey=SURVEY, study=study)
        and not {"nativeGate","window","workPair","marketCycle","rollingReader","replicationOf"}.intersection(meta)
        and all(meta[k]["study"] == study and meta[k]["attempt"] == 1 for k in ("workBoundary","timerDelay"))
        and meta["workBoundary"]["seconds"] == 480 and meta["nativeTown"] == seller_trial.SKILL_INPUT
        and meta["saleWatch"]["input"] == seller_trial.PIN and meta["workshop"]["input"] == workshop_trial.PIN
        and meta["deadlineObserver"] == workshop_trial.OBSERVER and meta["livelihood"]["authorized"] == "team-"+study,
        "Market registration")
    return True


def priced_work(lab, meta, env):
    tree = tree_for(meta["args"]["label"])
    require(combined(meta) and meta["head"] == meta["source"] and meta["dataTree"] == tree and not meta["edits"]
            and meta["tinkerCatalog"] == meta["armorerCatalog"] == life.CATALOG[0]
            and meta["tradeAudit"]["ShopCatalog"] == life.CATALOG, "Changed tool or purchase terms")
    baseline = json.loads((lab.root/"docs/living-world/evidence/seller-inputs.json").read_bytes())
    prices = seller_trial.prices(baseline, life.PRICE)
    for file, digest in prices.items():
        source = lab.root / lab.SCRIPT / "Mobiles/Base" / file
        require(sha256(source.read_bytes().replace(b"\r\n",b"\n")).hexdigest() == digest, "Unapproved base price")
    meta["livelihood"]["prices"] = prices
    work_first_town.materialize(lab, meta)
    env["LW_WORK_FIRST"] = "1"
    env["LW_MARKET"] = meta["toolTown"]["name"]


def verify_inputs(meta, original):
    tree = tree_for(meta["args"]["label"])
    policy = "access+inputs" if workshop(meta) else "access"
    require(combined(meta) and meta["source"] == meta["head"] and meta["dataTree"] == tree and not meta["edits"]
            and meta["manualWriter"] == 1 and meta["addressLimit"] == original["addressLimit"]
            and meta["coreInputs"]["Timer.cs"] == work_boundary.pins_for(meta)["Timer"]
            and meta["choices"]["policy"] == policy and meta["workFirst"]["termsHeld"] == 9,
            "Unexpected market inputs")


def skills(lab, meta):
    # Both towns use the same script files. A guarded staff origin is chosen before creation.
    require(lab.sha(lab.stage / lab.SCRIPT / "LWTown.cs") == umbra.STAGED["LWTown"], "Town witness changed")
    meta["livelihood"]["reference"] = life.SKILLS
    for key, value in life.inputs(lab, lab.stage).items():
        if key == "DailyLife.cs":
            raw = seller_trial.seller_edges(value.read_text("utf-8-sig")).encode()
            lab.atomic(value, raw)
            meta["saleWatch"]["recorded"] = lab.sha(value)
    path = lab.safe(lab.stage / lab.SCRIPT / "LWTown.cs")
    text = life.witness(path.read_text("utf-8-sig"))
    require(sha256(text.encode()).hexdigest() == life.WITNESS, "Different skill witness")
    start = text.index("                        Point3D p = i < 4 ?")
    stop = text.index("                        bool admitted = ResidentRegistry.Create(", start)
    staff = """                        string town = Environment.GetEnvironmentVariable("LW_MARKET");
                        if (expected != 4 || (town != "Kuldara" && town != "Britain"))
                            throw new InvalidOperationException("Market admission");
                        staff.MoveToWorld(town == "Kuldara" ? new Point3D(6786, 1697, 17) :
                            new Point3D(3026, 1008, 5), Map.Maps[1]);
"""
    if workshop(meta):
        staff = """                        if (expected != 4 || Environment.GetEnvironmentVariable("LW_MARKET") != "Britain")
                            throw new InvalidOperationException("Workshop admission");
                        staff.MoveToWorld(new Point3D(3010, 1010, 5), Map.Maps[1]);
"""
    text = text[:start] + staff + text[stop:]
    if workshop(meta):
        meta["umbra"]["roster"] = umbra.ARTISAN_JOBS
        text = one(text, '"Miner", "blacksmith", "tailor", "tinker",',
                   '"carpenter", "blacksmith", "tailor", "tinker",')
        text = one(text, 'body.Skills.GetBaseTotal());',
                   'body.Skills.GetBaseTotal(), body.Skills[SkillName.Carpentry].BaseFixedPoint);')
        text = one(text, 'if (tag == "tool-search" ||',
                   'if (tag == "tool-inputs" || tag == "tool-search" ||')
    marker = '                Decisions.TryGetValue(id, out decisions);'
    value = (lab.here / "ToolWitness.cs.txt").read_text("utf-8-sig").rstrip()
    text = one(text, marker, marker + '\n                if (kind == "opening" || kind == "end")\n' +
               '                    ToolAssets(body, person, kind);')
    key = "        private static void LastState(string kind)"
    text = one(text, key, value + "\n\n" + key)
    lab.atomic(path, text.encode())
    meta["probes"]["Town"] = meta["livelihood"]["witness"] = lab.sha(path)


def observe(lab, meta):
    root = lab.stage / lab.SCRIPT / "Custom/Shardfolk"
    path = lab.safe(root / "WorkshopOrders.cs")
    require(lab.sha(path) == meta["workFirst"]["terms"][1], "Different order selection")
    lab.atomic(path, workshop_trial.witness(path.read_text("utf-8-sig")).encode())
    meta["workshop"]["recorded"] = lab.sha(path)
    # Existing facts only. No extra visit, stock scan, RNG call, demand, or delay.
    for name, spot, record in (
        ("Neighborhood", "chat.First.WantedUntil = utc.AddMinutes(5);",
         'LW.Town.Requested(chat.First, body, request, utc.Ticks);'),
        ("ToolStock", "plan.Inventory = lot;",
         'LW.Town.Funded(body, plan, lot);')):
        source = lab.safe(root / (name+".cs"))
        raw = source.read_text("utf-8-sig")
        indent = "                    " if name == "Neighborhood" else "            "
        lab.atomic(source, one(raw, indent + spot + "\n", indent + spot + "\n" + indent + record + "\n").encode())
    meta["toolsObserved"] = {f.name:lab.sha(f) for f in (
        root/"DailyLife.cs", root/"ToolStock.cs", root/"WorkshopOrders.cs", root/"Neighborhood.cs")}
    meta["livelihood"]["drivers"] = {"work_window.py": lab.sha(lab.here/"work_window.py")}


def pilot(meta):
    fields = umbra.LOCK + ("nativeTown","deadlineObserver","toolsObserved")
    values = {k:meta[k] for k in fields}
    return sha256(json.dumps(values,sort_keys=True).encode("ascii")).hexdigest()


def authorize(lab, label):
    require(label != REJECTED, "Spent workshop admission")
    tree = tree_for(label)
    require(not lab.git("status","--porcelain") and lab.git("rev-parse","HEAD:Data") == tree,
            "Dirty stage or changed candidate")
    if label == COMMUNITY:
        study = json.loads((lab.root / "docs/living-world/Progress.json").read_bytes())["studies"][COMMUNITY_STUDY]
        require(study["label"] == label and study["smithReviews"] == ["design", "independent"] and
                study["pilot"] == COMMUNITY_PILOT and study["compat"] == COMMUNITY_COMPAT and
                study["seconds"] == [6,480,480,8], "Unapproved community schedule")
    if label == "lw325":
        # A stop in the first market holds the second. No implicit retry.
        path = lab.root / "docs/living-world/evidence/lw324.json.gz"
        first = json.loads(gzip.decompress(path.read_bytes()))
        require(first["success"] and first["args"] == expected("lw324") and pilot(first) == PILOT and
                first["registryProof"]["inputs"] == COMPAT and len(first["boots"]) == 3 and
                first["umbra"]["workClean"] and first["umbra"]["coldFiles"] == 66 and
                first["umbra"]["coldBook"]["total"] >= 0 and not first["umbra"].get("suspect") and
                all(b["verified"] and not list(umbra.alarms(b)) for b in first["boots"]),
                "Unverified first market")


def limit(meta):
    require(combined(meta), "Missing study")
    return 3 if meta["args"]["label"] == COMMUNITY else 2


def same_workshops(lab, meta):
    """Only the host reader and registration change. Never load a rejected generation."""
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw332.json.gz").read_bytes())
    require(sha256(raw).hexdigest() == STOP_SHA and combined(meta) and
            meta["args"]["label"] == ARTISANS, "Wrong admission control")
    old = json.loads(raw)
    require(not old["success"] and old["stop"] == "Unexpected observation" and
            old["umbra"]["blockedAt"] == 0 and not old["umbra"]["custodyCredit"] and
            len(old["boots"]) == 1 and "pair" not in old["boots"][0] and
            old["args"] == dict(meta["args"], label=REJECTED), "Unexpected prior observation")
    current = json.loads(json.dumps({k:meta[k] for k in
        ("config","configuration","coreInputs","input","dependencies","helperPins","probes","dataTree")}))
    require(all(v == old[k] for k,v in current.items()) and
            pilot(meta) == pilot(old) == CENTRE_PILOT and
            meta["registryProof"]["inputs"] == old["registryProof"]["inputs"] == CENTRE_COMPAT,
            "Changed workshop stage")
    meta["priorAdmission"] = STOP_SHA


def pin(meta, event, env):
    require(env.get("LW_MARKET") == meta["toolTown"]["name"], "Unexpected town")
    event["toolTown"] = meta["toolTown"]["name"]
    if meta["args"]["label"] == MIXED:
        import mixed_town
        mixed_town.pin(meta, event)
    elif workshop(meta):
        require(meta["umbra"]["roster"] == umbra.ARTISAN_JOBS, "Different workshop crew")
        event["workshops"] = True


def ready(lab, meta, index, last):
    workshop_trial.check_reader(lab, meta)
    require(limit(meta) == last and index == len(meta["boots"]) <= last and
            all(b.get("verified") and b["pair"]["sequence"] == b["index"] + 1 and b.get("timingProof") and
                ("beforeDequeue" in b["timingProof"]) == (b["workSeconds"] == 480) and
                work_boundary.verify(b) == b["workProof"] for b in meta["boots"]), "Incomplete history")
    pins = work_boundary.pins_for(meta)
    require(meta["workBoundary"]["pins"] == pins and meta["coreInputs"]["Timer.cs"] == pins["Timer"]
            and meta["timerDelay"]["pins"] == dict(timer_delay.PINS, Timer=pins["Timer"])
            and meta["livelihood"]["drivers"]["work_window.py"] == workshop_trial.READER,
            "Timing or reader changed")
    import register
    plan, inputs = (CENTRE_PILOT, CENTRE_COMPAT) if workshop(meta) else (PILOT, COMPAT)
    if meta["args"]["label"] == COMMUNITY:
        plan, inputs = COMMUNITY_PILOT, COMMUNITY_COMPAT
        require(not meta.get("priorAdmission") and "miningCut" not in meta and
                all(b["index"] == i and b["save"] and b["workshops"] and not list(umbra.alarms(b))
                    for i,b in enumerate(meta["boots"])), "Unverified community history")
        if index:
            require(meta["umbra"].get("admission") and meta["boots"][-1].get("toolSeal")
                    and (index == 1 or len(meta["boots"][-1]["savedHashes"]) == 66),
                    "Missing community generation")
    require(pilot(meta) == plan and meta["registryProof"]["files"] == 6775 and
            register.proof(lab)["inputs"] == meta["registryProof"]["inputs"] == inputs,
            "Unrecognized staged sources")
    root = lab.stage / lab.SCRIPT
    for file, digest in (("LWSession",pins["Session"]),("LWUmbraGuard",umbra.GUARD),
                         ("LWTown",meta["livelihood"]["witness"])):
        require(lab.sha(root / (file+".cs")) == digest, "Changed observer")


def closed(meta, image):
    require(2 <= len(meta["boots"]) <= limit(meta), "Unexpected work generation")
    # A second artisan period is fixed at registration. It is never a miner continuation.
    if meta["args"]["label"] == COMMUNITY:
        life.seal_work(meta, image)
    else:
        life.closed(meta, image)

def stock_xml(root, *, staged=False):
    """Limit the paired comparison to the registered synthetic records and nonprivate tool fields."""
    require(root.tag == "ResidentState", "Wrong profile store")
    people = list(root.find("People"))
    requests, makers = ["lw-0","lw-1","lw-2","lw-3"], {"lw-3"}
    if staged:
        import mixed_town
        requests = [] if root.findtext("Sequence") == "1" else mixed_town.ACTORS
        makers = {k for k, role in zip(requests, mixed_town.JOBS) if role == "tinker"}
    require(sorted(p.findtext("Request") for p in people) == sorted(requests), "Different market")
    result = []
    for p in people:
        stock = p.find("Tools")
        if stock is None:
            continue
        require(p.findtext("Request") in makers and p.findtext("Trade") == "Tinkering", "Non-maker inventory")
        actor = p.findtext("Serial")
        goals, bank = list(stock.find("Goals")), list(stock.find("Banked"))
        result.append((actor,"tools","/".join([stock.findtext("LastAttempt") or "-", str(len(goals)), str(len(bank))])))
        for goal in goals:
            result.append((actor,"tool-goal","/".join(goal.findtext(k) for k in
                           ("Product","Target","Sales","OfferedUntil"))))
        for key, group in (("active",list(p.find("Lots"))),("stored",bank)):
            for lot in group:
                funding = lot.find("Funding")
                if funding is None:
                    continue
                terms = [lot.findtext(k) for k in ("Serial","Type","Source","Units","Cost","MadeUtc")]
                terms += [funding.findtext(k) for k in ("Item","Quantity","Gold","Low","High","PaidUtc","Kind")]
                terms.append(funding.findtext("Shown").capitalize())
                result.append((actor,"tool-share","/".join([key]+terms)))
    return result


def custody(lab, meta, boot):
    resident = next(k for k,v in boot["verified"]["people"].items() if v == "lw-3")
    store = {"opening": [], "end": []}
    for row in umbra.rows(boot):
        if row[1] == "reason" and row[3] in ("tools","tool-goal","tool-share"):
            mark, value = row[4].split("/",1)
            require(row[2] == resident and mark in store, "Changed shopkeeper")
            store[mark].append((resident,row[3],value))
    index = boot["index"]
    if index:
        require(meta["boots"][index-1]["toolSeal"] == digest(store["opening"]), "Changed cold workshop")
    else:
        require(not store["opening"] and not store["end"], "Prepared workshop")
    folder = lab.safe(lab.stage/"ShardfolkState")
    key, manifest = lab.safe(folder/"HEAD").read_text("utf-8-sig").split()
    pair = lab.verify_pair()
    require(pair["sequence"] == min(index + 1,limit(meta)) and pair["manifest"] == manifest, "Wrong generation")
    record = XML.parse(lab.safe(folder/key/"profiles.xml")).getroot()
    require(int(record.findtext("Sequence")) == pair["sequence"] and
            store["end"] == stock_xml(record), "Workshop save mismatch")
    if not boot["save"]:
        require(store["opening"] == store["end"], "Workshop changed during cold read")
    boot["toolSeal"] = digest(store["end"])


def digest(items):
    return sha256(json.dumps(items,sort_keys=True).encode("ascii")).hexdigest()
