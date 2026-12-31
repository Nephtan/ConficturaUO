"""M4-2. One growing Town, no enrollment from the historical four-person CLI."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as XML

import lab
import register
import tool_town as town
import umbra
import work_boundary
import work_window
from umbra import require, one, rows

# District, actual map and configured service origin. Never move an admitted resident.
SITES = ((14, "Britain", 1, 3010, 1010, 5), (17, "Kuldara", 1, 6747, 1720, 20),
         (27, "Umbra", 1, 2669, 3262, 0), (7, "Lodoria", 0, 1947, 2217, 5),
         (3, "Ravendark", 0, 6793, 3695, 20))
JOBS = ["tinker", "Woodcutter", "carpenter", "blacksmith", "tailor",
        "Miner", "tinker", "blacksmith", "Mage", "Merchant",
        "Miner", "blacksmith", "tailor", "Adventurer", "Socialite",
        "Woodcutter", "carpenter", "bowyer", "Adventurer", "Socialite",
        "Woodcutter", "bowyer", "Merchant", "Mage", "tinker"]
CRAFT = dict(tinker="Tinkering", carpenter="Carpentry", blacksmith="Blacksmith",
             tailor="Tailoring", bowyer="Bowcraft")
CREW = [("Crafter", CRAFT[j]) if j in CRAFT else ("Miner", "Lumberjacking") if j == "Woodcutter"
        else (j, "-") for j in JOBS]
ACTORS = ["lw-"+str(i) for i in range(len(JOBS))]
STAGES = [0, 1, 5, 10, 15, 20, 25]
SAMPLES = [13, 13, 7, 13, 7, 7, 13]
HERE = Path(__file__).resolve()
PILOT = "819061a025da1e1ed19b77a2c567f6ae6230d0acd3fb8d2d5e798f90a001d36f"
REGISTRY = "a3d196418173f6397cd20cd2a5cde27b7013f3deb16e50aaf43142d03480b908"


def plan():
    return dict(study="M4-2", roles=JOBS, homes=[list(x) for x in SITES], stages=STAGES, surveys=SAMPLES,
                observer=lab.sha(lab.here/"MixedTown.cs.txt"), driver=lab.sha(HERE))


def enrollment():
    args, meta = town.enrollment(lab, town.MIXED)
    cfg = [s.split("|") for s in (lab.root/"Data/Shardfolk/Settlements.cfg").read_text(
        "utf-8-sig").splitlines() if s.startswith("town|")]
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw127.json.gz").read_bytes())
    require(sha256(raw).hexdigest() == town.SURVEY, "Unrecognized district witness")
    survey = json.loads(raw)["boots"][0]["districts"]
    for i, name, facet, x, y, z in SITES:
        loc = list(map(str, [facet, x, y, z]))
        observed = [s.split("\t")[2:6] for s in survey if s.startswith(str(i)+"\tstart\t")]
        require(observed == [loc] and cfg[i-1][2].endswith(" of "+name)
                and cfg[i-1][1:2] + cfg[i-1][3:] == loc, "Changed starting district")
    meta["mixedTown"] = dict(plan=plan())
    return args, meta


def layer(source, snippet):
    array = lambda items: ", ".join(json.dumps(item) for item in items)
    for key, values in (("ROLES", [v[0] for v in CREW]), ("TRADES", [v[1] for v in CREW]),
                        ("FACETS", [p[2] for p in SITES])):
        snippet = one(snippet, "@"+key+"@", array(values))
    snippet = one(snippet, "@SITES@", ", ".join("new Point3D(%d, %d, %d)" % p[3:] for p in SITES))

    def replace_span(text, left, right, value):
        a = text.index(left)
        return text[:a] + value + text[text.index(right, a):]

    source = replace_span(source, "        private static readonly string[] Jobs",
                          "        private static readonly Dictionary<int, int> Decisions",
                          "        private static readonly string[] Jobs = { "+array(JOBS)+" };\n")
    source = replace_span(source, "        private static readonly string[] Actors", "        public static void Initialize()",
                          "        private static readonly string[] Actors = { "+array(ACTORS)+" };\n"+snippet+"\n\n")
    source = one(source, "body.Map != Map.Sosaria || ", "body.Map == null || ")
    source = replace_span(source, "            if (admission)\n", "            if (!ResidentRegistry.Healthy",
                          "            CheckStart(admission);\n")
    source = one(source, "if (ResidentRegistry.Count != expected)", "if (ResidentRegistry.Count != Population)")
    source = one(source, "                    RememberOpening(body, person);", "                    Bind(body, person, false);")
    source = one(source, '            LastState(kind);', '            LastState(kind);\n            Service(kind);')
    source = one(source, '                    ToolAssets(body, person, kind);', '''                {
                    ToolAssets(body, person, kind);
                    Bases(body, kind);
                }''')
    # The old single adventurer filter applies only to observation. Track both schools by actual actor.
    source = replace_span(source, '                if (person.Request == "lw-3"', '                if (!Cohort.Contains(id))', '')
    source = one(source, "private static int Traveler;", "private static readonly List<int> Travelers = new List<int>();")
    for actor in ("body", "b"):
        source = source.replace(actor+".Serial.Value == Traveler", "Travelers.Contains("+actor+".Serial.Value)")
    source = source.replace('"turntime", Traveler,', '"turntime", b.Serial.Value,').replace(", Traveler,", ", body.Serial.Value,")
    require(not re.search(r'\bTraveler\b|lw-3" &&|expected != 4|Map\.Sosaria', source), "Residual fixed crew")
    return source


def install(module, meta):
    trace = meta["mixedTown"]
    require(town.combined(meta) and trace["plan"] == plan() and meta["args"]["label"] == town.MIXED
            and town.pilot(meta) == town.COMMUNITY_PILOT, "Changed community input")
    root = module.stage/module.SCRIPT
    trace["before"] = town.pilot(meta)
    snippet = (module.here/"MixedTown.cs.txt").read_text("utf-8-sig").rstrip()
    # The additional check runs after every original guard decision, before enrollment or writing.
    session = "                UmbraGuard.Record(observed);"
    hook = "                bool walking = !turn && ResidentTravel.Busy(actor as ResidentMobile);"
    for name, change in (
        ("LWTown", lambda s: layer(s, snippet)),
        ("LWSession", lambda s: one(s, session, session+"\n                Town.AfterReport(kind);")),
        ("Custom/Shardfolk/ActorRoutine", lambda s: one(s, hook,
            "                if (resident != null)\n                    LW.Town.CanDecide(resident);\n"+hook))):
        path = module.safe(root/(name+".cs"))
        before = module.sha(path)
        source = change(path.read_text("utf-8-sig"))
        if name == "LWSession":
            require(source.index("UmbraGuard.BeforeWrite(name)") < source.index("World.Save(")
                    and source.index('Report("end")') < source.index('Write("save")'), "Missing veto")
        module.atomic(path, source.encode())
        trace[path.stem] = [before, module.sha(path)]
        if name.startswith("LW"):
            require(before == meta["probes"][name[2:]], "Unexpected source")
            meta["probes"][name[2:]] = module.sha(path)
    meta["umbra"]["roster"] = JOBS
    meta["livelihood"]["witness"] = trace["LWTown"][1]


def pin(meta, event):
    require(meta["mixedTown"]["plan"] == plan() and meta["umbra"]["roster"] == JOBS and
            meta["args"] == town.expected(town.MIXED), "Crew changed")
    event.update(mixedTown="M4-2", workshops=True)


def reason(block, key):
    return [s for s in block if s[1] == "reason" and s[3] == key]


def population(boot, seen, block, report):
    stage, = reason(block, "stage")
    count = int(stage[7])
    require(boot["mixedTown"] == "M4-2" and stage[4] == report["kind"] and
            stage[5] == str(boot["index"]) and count in STAGES and count == report["bodies"] == report["residents"]
            and stage[12] == "True" and len(reason(block, "service")) == count, "Census identity")
    if seen == 0:
        require(count == (25 if boot["index"] == 2 else 0), "Unexpected opening population")
    return count


def service(boot, *, stopped=False, first_step=False):
    """Verify service within each rung. Counter growth and alarms span rungs."""
    stage = surveys = 0
    index = boot["index"]
    passive = first_step and boot.get("firstStep") == lab.TEST_POLICY
    decisions = None
    current = 0
    if first_step:
        import step_publication
        decisions = step_publication.prefixes(boot,True)
    baseline = {}
    timeline = []
    stream = rows(boot)
    start = 0
    for end, seal in enumerate(stream):
        if seal[1] != "flush":
            continue
        block = stream[start:end]
        start = end + 1
        s, = reason(block, "stage")
        population = 0 if index == 0 else STAGES[stage] if index == 1 else 25
        require(s[5:9] == list(map(str, [index, stage, population, surveys+1])), "Missed rung")
        if surveys == 0:
            first = int(s[0])
            timeline.append(dict(count=population, first=first))
        surveys += 1
        elapsed = int(s[9])
        # Add stamps the record after Service reads the elapsed clock.
        require(elapsed >= 0 and (elapsed == 0 if surveys == 1 else elapsed >= timeline[-1]["span"]),
                "Stage clock regressed")
        raw = {r[2]: tuple(map(int, r[4:6])) for r in reason(block, "service")}
        states = {r[2]: int(r[7]) for r in block if r[1] == "state" and r[3] == s[4]}
        require(len(raw) == population and states == {k:v[1] for k,v in raw.items()}
                and baseline.keys() <= raw.keys(), "Missing service identity")
        due = served = 0
        for r in reason(block, "service"):
            prior = baseline.get(r[2], (0, 0))
            eligible, action = (v-p for v,p in zip(raw[r[2]], prior))
            require(min(eligible, action) >= 0 and [eligible, action] == list(map(int, r[6:])),
                    "Cross-stage service")
            due += eligible > 0
            served += min(eligible, action) > 0
        ready = (index == 1 and surveys >= SAMPLES[stage] and elapsed >= (SAMPLES[stage]-1)*5000
                 and (passive or served == population))
        require(s[10:] == list(map(str, [due, served, True, ready])), "Wrong eligibility count")
        timeline[-1].update(surveys=surveys, span=elapsed, eligible=due, served=served,
                            unserved=population-served, last=int(s[0]))
        if passive:
            timeline[-1].update(neverEligible=population-due, eligibleUnserved=due-served)
        blocked = first_step and decisions[current] == "PENDING"
        current += 1
        if ready and not blocked and stage < len(STAGES)-1:
            require(s[4] == "pulse", "Terminal enrollment")
            baseline, surveys, stage = raw, 0, stage+1
    if stopped:
        require(index == 1 and not boot["writeReturned"] and list(umbra.alarms(boot))
                and s[4] == "pulse" and stage < len(STAGES)-1, "Not a censored stage")
    require(start == len(stream) and timeline and (stopped or index != 1 or stage == len(STAGES)-1 and ready),
            "Incomplete growth")
    return timeline


def bases(stream, phase):
    values = {}
    for r in reason(stream, "base"):
        if r[4] == phase:
            target = values.setdefault(r[2], {})
            require(r[5] not in target and int(r[6]) > 0, "Duplicate skill")
            target[r[5]] = int(r[6])
    return values


def openings(stream):
    from population_trial import DISTRICTS
    found = {}
    for r in reason(stream, "street"):
        slot = int(r[2])
        require(0 <= slot < len(DISTRICTS) and slot not in found and len(r) == 23, "Opening count")
        district = DISTRICTS[slot]
        town, name, facet, x, y, z = SITES[district]
        a, b, level, hx, hy, hz = map(int, r[10:16])
        steps, cx, cy, cz, reach = map(int, r[18:])
        require(r[4:7] == list(map(str,(district,town,facet))) and 0 < int(r[7]) <= 32 and
                int(r[8]) > 0 and r[9] != "-" and r[16] != "-" and r[17] in ("True","False") and
                max(abs(a-x), abs(b-y)) <= 40 and abs(level-z) <= 32 and
                6 <= max(abs(hx-a),abs(hy-b)) <= 12 and
                1 <= reach <= 3 and 0 < max(abs(a-cx),abs(b-cy)) <= reach and abs(cz-level) <= 16 and
                max(abs(cx-hx),abs(cy-hy)) <= steps <= 23, "Unverified service opening")
        for other,px,py,pz in found.values():
            require(other != facet or abs(pz-hz) >= 16 or max(abs(hx-px),abs(hy-py)) > 3,
                    "Insufficient home spacing")
        found[slot] = (facet,hx,hy,hz)
    return found


def registration(boot, *, stopped=False):
    stream = rows(boot)
    streets = boot.get("neighborhoods")
    if streets:
        from population_trial import DISTRICTS, SELECTION
        require(streets == SELECTION, "Unknown district schedule")
        surveyed = openings(stream)
        require(boot["index"] == 1 or not surveyed, "Repeated opening")
    homes = {}
    schools = {"Swords","Fencing","Bludgeoning","Marksmanship"}
    skills = dict(Miner="Mining Blacksmith", Woodcutter="Lumberjacking Carpentry",
                  Mage="Magery Meditation", Merchant="Mercantile ArmsLore", Socialite="Musicianship Begging",
                  tinker="Tinkering Mining", tailor="Tailoring ArmsLore", blacksmith="Blacksmith Mining",
                  bowyer="Bowcraft Lumberjacking", carpenter="Carpentry Lumberjacking")
    opening = bases(stream, "admit" if boot["index"] == 1 else "opening")
    for r in reason(stream, "registered"):
        serial, slot = r[2], int(r[4])
        _, name, facet, x, y, z = SITES[DISTRICTS[slot] if streets else slot//5]
        if streets:
            require(boot["index"] == 2 or tuple(map(int, r[5:9])) == surveyed.get(slot), "Different opening")
        else:
            require(r[8] == str(z) and 1 <= max(abs(int(r[6])-x), abs(int(r[7])-y)) <= 3,
                    "Different staff opening")
        require(serial not in homes and r[5] == str(facet) and
                tuple(r[9:11]) == CREW[slot] and r[11] == "1" and
                sum(opening[serial].values()) == int(r[12]), "Home or career drift")
        homes[serial] = r[4:12]
        if boot["index"] == 1:
            role = JOBS[slot]
            if role == "Adventurer":
                school, = schools.intersection(opening[serial])
                expected = {"Tactics":200, "Healing":500, school:500}
            else:
                expected = {name:500 for name in skills[role].split()}
            require(opening[serial] == expected, "Unexpected initial skills")
    count = 25 if boot["index"] else 0
    if stopped:
        count = service(boot, stopped=True)[-1]["count"]
    if streets and boot["index"] == 1:
        require(sorted(surveyed) == list(range(count)), "Incomplete street survey")
    require(len(homes) == count and set(homes) == set(opening) and
            sorted(int(r[0]) for r in homes.values()) == list(range(count)), "Incomplete roster")
    for r in stream:
        if r[1] == "state":
            require(r[4] == ACTORS[int(homes[r[2]][0])], "Reassigned resident")
    return homes


def capture(module, boot):
    """The window starts empty, lasts under one fold interval and has no other settlements."""
    pair = boot["pair"]
    require(module.verify_pair() == pair, "Unpaired ledger")
    folder = module.safe(module.stage/"ShardfolkState")
    key, digest = module.safe(folder/"HEAD").read_text("utf-8-sig").split()
    path = module.safe(folder/key/"profiles.xml")
    root = XML.parse(path).getroot()
    saved = int(root.findtext("SavedUtc"))
    require(root.tag == "ResidentState" and int(root.findtext("Sequence")) == pair["sequence"] == 1+boot["index"]
            and digest == pair["manifest"] and len(root.find("Ledger")) == 0, "Unexpected rotation")
    people, keys = {}, set()
    for person in root.find("People"):
        actor, request, key = (person.findtext(tag) for tag in ("Serial","Request","Id"))
        require(key and key not in keys and actor not in people and person.findtext("Retired") == "false"
                and request in ACTORS, "Unknown profile")
        keys.add(key)
        starts = [int(n.text) for n in person.find("WorkStarts")]
        require(len(starts) <= 12 and starts == sorted(starts) and all(0 < v <= saved for v in starts),
                "Invalid work count")
        live = []
        for pos, ticket in enumerate(person.find("Transactions"), 1):
            kind = ticket.findtext("Kind")
            require(ticket.findtext("Id") == key+"/"+str(pos) and ticket.findtext("State") == "Settled"
                    and not ticket.findtext("BookedAt") and kind in work_window.KINDS, "Unknown settlement")
            live.append([pos, kind] + [int(ticket.findtext(f)) for f in
                         ("Counterparty", "Item", "Quantity", "Gold", "Tax", "CreatedUtc")])
        people[actor] = dict(request=request, starts=starts, live=live)
    require(len(people) == (25 if boot["index"] else 0) and module.verify_pair() == pair,
            "Unconfirmed ledger")
    boot["toolSeal"] = town.digest(sorted(town.stock_xml(root, staged=True)))
    boot["book"] = dict(sequence=pair["sequence"], saved=saved, people=people,
                        digest=module.sha(path), manifest=digest, reader=module.sha(HERE))


def bills(boot, book, cold):
    """Observe every ordered live ticket, including grants. A cold position must exist at entry."""
    people = book["people"]
    actual = {k:[] for k in people}
    mark = None
    for r in rows(boot):
        if r[1] == "stamp":
            if cold and mark:
                break
            mark = r[2]
            require(not cold or mark == "opening", "Late cold sample")
        if r[1] == "state" and mark == ("opening" if cold else "end"):
            require(r[4] == people[r[2]]["request"] and int(r[-2]) == len(people[r[2]]["live"]),
                    "Unmatched billed owner")
        if r[1] == "bill":
            actual[r[2]].append(r[3:])
    for actor, entry in people.items():
        expected = [[str(pos-1), kind, "Settled", *map(str, data)] for pos,kind,*data in entry["live"]]
        require(actual[actor] == expected, "Ordered ticket mismatch")
    return sum(map(len, actual.values()))


def tool_cut(boot, phase):
    facts = []
    for r in rows(boot):
        if r[1] == "reason" and r[3] in ("tools","tool-goal","tool-share"):
            mark, value = r[4].split("/", 1)
            require(mark in ("opening","end"), "Unknown tool observation")
            if mark == phase:
                facts.append((r[2], r[3], value))
    return town.digest(sorted(facts))


def personal(stream, phase):
    profiles = [r for r in reason(stream,"build") if r[4]==phase]
    items = [r for r in reason(stream,"personal") if r[4]==phase]
    require(len(set(r[2] for r in profiles))==len(profiles) and
            len(set(r[5] for r in items))==len(items), "Duplicate ownership")
    return sorted((r[2], r[3], *r[5:]) for r in profiles+items)


def verified(boot, prior, *, first_step=False):
    boot["verified"] = umbra.evidence(lab, boot, first_step=first_step)
    boot["stages"] = service(boot,first_step=first_step)
    boot["homes"] = registration(boot)
    require(boot["locked"] == umbra.reference()["locked"] and boot["timingProof"], "Incomplete boot evidence")
    if first_step and boot["firstStep"] == lab.TEST_POLICY:
        import timer_delay
        require(timer_delay.verify(boot, True) == boot["timingProof"], "Timer evidence mismatch")
    else:
        require(("beforeDequeue" in boot["timingProof"]) == (boot["index"] == 1)
                and work_boundary.verify(boot) == boot["workProof"], "Incomplete boot evidence")
    opening, close = umbra.frames(boot)
    if prior:
        old = umbra.frames(prior)[1]
        delta = boot["coldDelta"] = umbra.difference(old, opening)
        require(umbra.identity(old) == umbra.identity(opening)
                and not any(n for k,n in delta.items() if k not in ("outings", "resting"))
                and bases(rows(prior), "end") == bases(rows(boot), "opening")
                and prior["toolSeal"] == tool_cut(boot, "opening"), "Cold identity, skill, or custody change")
        boot["entryTickets"] = bills(boot, prior["book"], True)
        if boot["index"] == 2:
            require(boot["homes"] == prior["homes"], "Different cold origin")
            if boot.get("neighborhoods"):
                before, after = personal(rows(prior),"end"), personal(rows(boot),"opening")
                require(before == after and set(r[0] for r in after if r[1]=="build")==set(boot["homes"]),
                        "Changed cold kit or build")
    if boot["save"]:
        require(len(close["people"]) == len(boot["book"]["people"]) and
                boot["toolSeal"] == tool_cut(boot, "end"), "Workshop or ledger mismatch")
        boot["savedTickets"] = bills(boot, boot["book"], False)


def ready(meta):
    import workshop_trial
    pins = work_boundary.pins_for(meta)
    trace = meta["mixedTown"]
    require(town.combined(meta) and meta["args"] == town.expected(town.MIXED) and
            trace["plan"] == plan() and trace["before"] == town.COMMUNITY_PILOT and
            town.pilot(meta) == PILOT and meta["registryProof"]["files"] == 6775 and
            meta["registryProof"]["inputs"] == register.proof(lab)["inputs"] == REGISTRY and
            trace["LWSession"][0] == pins["Session"] and meta["workBoundary"]["pins"] == pins and
            meta["coreInputs"]["Timer.cs"] == pins["Timer"] and
            lab.sha(lab.here/"work_window.py") == workshop_trial.READER and
            all(b["index"] == i and b["save"] and b["verified"] and not list(umbra.alarms(b))
                and b["pair"]["sequence"] == i+1 for i,b in enumerate(meta["boots"])), "Changed mixed registration")
    root = lab.stage / lab.SCRIPT
    for name, digest in [("LWSession", trace["LWSession"][1]), ("LWUmbraGuard", umbra.GUARD),
                         ("LWTown", trace["LWTown"][1]), ("Custom/Shardfolk/ActorRoutine", trace["ActorRoutine"][1])]:
        require(lab.sha(root/(name+".cs")) == digest, "Changed stage")


def run(*, first_step=False):
    import check_lab_listener
    lab.preflight()
    if first_step:
        import population_trial
        args, meta = population_trial.enrollment()
    else:
        args, meta = enrollment()
    require(__debug__ and not lab.git("status","--porcelain") and
            not list(lab.scratch.glob(args.label + ".*")) and
            not (lab.root/"docs/living-world/evidence"/(args.label+".json.gz")).exists(), "Unavailable admission")
    out = lab.scratch/(args.label+".json")
    study = meta.setdefault("growth",{}) if first_step else meta["umbra"]
    with lab.exclusive() as used:
        meta["otherMiB"] = round(used/lab.MiB, 1)
        meta["listenerPreflight"] = check_lab_listener.check(lab)
        parent = previous = image = None
        with out.open("x", encoding="utf-8") as receipt:
            try:
                env = lab.prepare(meta, args)
                require(meta["input"] == umbra.reference()["input"], "Different frozen fixture")
                meta["stageMiB"] = round(lab.usage([lab.stage])/lab.MiB, 1)
                for index in range(3):
                    lab.continuation_room(used)
                    if first_step:
                        population_trial.ready(meta)
                    else:
                        ready(meta)
                    if index:
                        require(umbra.seal(parent) == study["admission"] and previous["sequence"] == index
                                and lab.verify_pair() == previous and umbra.stage_files(lab) == image,
                                "Changed predecessor")
                        require(index == 1 or study.get("workClean") and len(image) == 66, "Unverified work save")
                        study.setdefault("beforeLoad", []).append(sorted(image.values()))
                    lab.launch(meta, args, env, index, index < 2)
                    boot = meta["boots"][-1]
                    if first_step:
                        require(boot["rawGrowth"] == list(umbra.alarms(boot)), "Changed growth history")
                    verified(boot, meta["boots"][-2] if index else None,first_step=first_step)
                    if index:
                        boot["previous"] = lab.verify_pair(previous=True)
                        require(boot["previous"] == meta["boots"][0]["pair"], "Changed admission pair")
                    if index < 2:
                        previous = boot["pair"]
                        require(lab.verify_pair() == previous, "Unverified write")
                        if index == 0:
                            parent = umbra.Parent(lab, previous)
                            study["admission"] = umbra.seal(parent)
                            image = parent.hashes
                        else:
                            image = umbra.stage_files(lab)
                            require(len(image) == 66, "Incomplete work image")
                            study["workClean"] = True
                        boot["savedHashes"] = sorted(image.values())
                    else:
                        require(lab.verify_pair() == previous and umbra.stage_files(lab) == image,
                                "Read-only boot changed work")
                        study.update(coldFiles=len(image),finalHashes=sorted(image.values()))
                meta.update(success=True,endMiB=round(lab.usage([lab.stage])/lab.MiB,1))
            except Exception as error:
                meta["failure"] = type(error).__name__
                if (isinstance(error,RuntimeError) or first_step and isinstance(error, ValueError)) and re.fullmatch("[a-zA-Z -]{1,80}", str(error)):
                    meta["stop"] = str(error)
                if meta["boots"]:
                    boot = meta["boots"][-1]
                    study.update(blockedAt=boot["index"], suspect=True, custodyCredit=False)
                    if "rows" in boot and "queues" in boot:
                        study["alarms"] = list(umbra.alarms(boot))
                    if parent:
                        study["originalIntact"] = umbra.seal(parent) == study["admission"]
                        actual = umbra.stage_files(lab)
                        study.update(unchangedOnDisk=actual == parent.hashes,
                                     unchangedLastImage=actual == image, finalHashes=sorted(actual.values()))
                lab.diagnostics()
                raise
            finally:
                meta["end"] = lab.utc()
                json.dump(meta, receipt, indent=2)
                receipt.write("\n")
    require(not lab.stage.exists(), "Stage remains")
    lab.available(lab.port)
    print("Closed one mixed community and released stage and port", flush=True)


if __name__ == "__main__":
    require(__debug__ and sys.argv[1:] == ["--run"], "Use the one registered --run")
    run()
