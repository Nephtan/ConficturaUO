"""Developer handoff for inv08 method changes. No game, account or service is started.

--check uses only tracked objects. --archives additionally verifies each named
historical observation, session and source member against the local research store.
The rows describe evidence at its actual scope. A source match is not a UI result.
"""
from collections import Counter
import gzip
import io
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import release_methods as methods

EVIDENCE = methods.EVIDENCE
ORIGINAL = methods.image.BASE
INHERITED = "d08944ac2e3d2f0b1bafed9b5de2268011b17077"
SELECTED = methods.CURRENT
METHODS = "5e03f36fb10697784eb2d54fd01e53bdf31cbdbe9c282e316719f1b524a45a24"
ROUTES = EVIDENCE / "m4-217-routes.tsv"
HISTORY = EVIDENCE / "m4-217-history.json"
ROOT = methods.lab.root
EARLY = methods.lab.research / "Evidence"
DELTA = methods.lab.research / "Recovery/Source"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(raw):
    return sha256(raw).hexdigest()


def lines(raw):
    return raw.decode("utf-8-sig").replace("\r\n", "\n")


def objects(requests):
    """Fetch only committed sources, never a separate checkout or running shard."""
    ordered = sorted(set(requests))
    data = ("\n".join(rev+":"+p for rev,p in ordered)+"\n").encode()
    output = io.BytesIO(subprocess.check_output(["git","cat-file","--batch"], input=data, cwd=ROOT))
    result = {}
    for rev, path in ordered:
        head = output.readline().rstrip()
        if head.endswith(b" missing"):
            require(head.decode() == rev+":"+path+" missing", path)
            continue
        oid, kind, n = head.split()
        blob = output.read(int(n))
        require(kind == b"blob" and len(blob) == int(n) and output.read(1) == b"\n", path)
        result[rev,path] = oid.decode(), blob
    require(not output.read(), "unread source bytes")
    return result


def keys():
    raw = gzip.decompress((EVIDENCE/methods.NAME).read_bytes())
    require(digest(raw) == METHODS, "inv08")
    changed = methods.read(raw, SELECTED)
    groups = {}
    for line in raw.decode().splitlines():
        r = line.split("\t")
        if len(r) != 8 or (r[1],r[4]) not in changed:
            continue
        k = r[1],r[4]
        require((k,r[0]) not in groups, "unexpected overload collision")
        groups[k,r[0]] = r
    require(len(changed) == 147, "method census")
    for path, sig in sorted(changed):
        k = path,sig
        head = groups.get((k,SELECTED[:8]))
        previous = groups.get((k,ORIGINAL[:8]))
        require(head or previous, k)
        if head:
            owner = sig.split("::")[0].split(".")[-1]
        elif sig.startswith("Server.Gumps.Start") and sig.endswith("::OnResponse(NetState,RelayInfo)"):
            require(path.startswith("Data/Scripts/Custom/Invasion System/"), k)
            owner = "OldPanels"
        else:
            require(path.endswith("/ParallelSaveStrategy.cs") and "::Save(" in sig, k)
            owner = "OldWriters"
        yield path, sig, head, previous, owner


def relation(old, new, row):
    if old is None:
        return "unbound"
    prior = lines(old)
    current = lines(new)
    if prior == current:
        return "file"
    # Only reuse the exact line range. A match says nothing about calls downstream.
    section = "\n".join(current.splitlines()[int(row[5])-1:int(row[6])])
    require(row[3]+"(" in section.replace(" (","(") and len(section) > 20, row[4])
    return "span" if prior.count(section) == 1 else "different"


# Named families share a reason and observation. The generated rows preserve
# each signature, source location and file-to-observation comparison separately.
CASES = """
CharacterControlGump|08/swap-day-cz7|Staff|Administrator swap and move. Do not extend to a production account.
AssistMayorGump ConfirmLeaveCityGump RemoveMemberGump VotingStoneGump|06/council-play-ev2 06/council-after-ev3 lw456|Civic|Two-client vote, office changes and cold roster are historical. Only the resident membership, refusal, removal and creditor paths were directed on the current tree.
CityMarketGump|04/civic-play-bg8 04/office-bi0|Civic|Mayor changed terms. Compare the later office guard separately from the original menu visit.
CityManagementStone|lw456|Civic|One membership, one removal, debt retained. No treasury payment or city dissolution.
CityResFeeGump|lw450|ClassicUO|Recheck the city and fee on acceptance. Changed terms and local return were distinct.
OldPanels SettlementInvasionPanel CityInvasion InvasionWave|04/wave-ak7 11/britain-watch-eg5 11/britain-watch-eg9 11/britain-memory-eh0|Event|Administrator panel and saved Britain wave. Other sites share the panel. No payout inference from a warning.
CharacterClone DoubleTombstone ResidentMobile|lw447 lw443 lw449|Recovery|Legacy upgrade with marked ghosts and fixed sites, then populated load with no sampled unresolved death.
CloneOfflinePlayerCharacters|lw441 lw449|Recovery|Check synthetic visible body values and the selected populated cohort separately.
ResidentRegistry|lw449 lw453|Recovery|Paired startup and continuing identities. No new funding.
Acquaintance LocalTalk|10/eh2-voice 10/eh3-voice 10/eh4-voice lw455 lw457 lw458|Conversation|Private controls, two separate identities in the failed checkout and one recognized return in the corrected case.
ActorRoutine WorldActors ResidentTravel|lw454|Connected|Observed resident activity at scale. Three clients connected, one walked. Preserve unsent work.
BuilderWork|lw456|Legacy|Paid unassigned paper and titled home retained. No new purchase.
DeedOffice|lw364 lw456|Legacy|Earlier office and competing titles. The current case tests custody only.
IronCounter|06/foundry-play-cf4-1 06/foundry-play-cf4-2|Work|Stocked foundry, obstruction, removal and sales on reload. Current v0 reader also sets CantWalk. A blacksmith is a separate type.
Consent|08/patrol-ej3 08/watch-ej9|Party|The leader approved real hires for the other player. No paid hire, contract or prompt inferred for a double.
CraftChoice WorkshopVisit|lw403 lw400|Work|Five-district work and finite kit use. No guarantee of a profitable trade.
DailyLife Locality HomeQuotas|lw403 lw454|Work|Staged admission and populated continuation. Location alone does not establish usable service.
HuntRound|lw359 lw360|Hunt|The earlier combat and pickup sequence reached the cold cut but failed a later comparison. Keep the offline controls separate.
PassageIndex ResidentPortal|lw353 lw355|Travel|Preserve the accepted combined expedition scope and both raw failures.
Offer|lw370|Configured off|A trained musician refused a request. No fee is configured. No paid song or acceptance credit.
RemovalReview|11/ea1-views lw456|Staff|Historical removal and protected property checks. Current selection guards were called directly.
ResidentCommands ResidentDesk|lw409|Staff|Population menu, cancellation, addition, stale confirmation, target and cold read. Other commands need their own trace.
ResidentEconomy|lw407 lw458|Work|Grant accounting on upgrade and a zero-basis merchant buying real stock.
ResidentLootTest|lw453|Restricted|Only fresh synthetic development services can use this command. Excluded from populated startup.
ResidentLoss|lw447 lw443|Recovery|Existing marker and actual recovery survive load. Expiry is superseded.
ResidentStats ResidentWatch|11/dz3-roster 11/dz4-visits lw409|Staff|Watch and inspect guards on historical clients. Registration does not demonstrate every staff action.
Confirm|lw411|Trade|Direct bandage bid. Short stack refused, decline and fresh settlement.
RequestBow|lw455|Trade|Cancel and reopen. Only a funded visitor can submit. No completed order claimed.
XmlDialog|04/clone-quest-ar5 lw379|Quest|Quest ownership and independent quarry identity. Distinguish component and full save observations.
CTFGump TeamsGump ChallengeRegionStone|07/flag-court-cw3 07/court-reload-cw9|Event|Paid contest and a separate restored court. Unrelated player recovery terms are separate.
BaseBoat|04/fleet-an5|Transport|Ship ownership and startup in the earlier fleet case. Separate from resident boat operation.
PowerGump|07/castle-orders-329c8d6be4b7 07/castle-cold-fp333|Trade|250 mapped choices per buyer type and stored scrolls. Count the component separately from a player using a menu.
SmallBagofHolding MediumBagofHolding LargeBagofHolding SackOfHolding|lw37|Recovery|All six art and weight paths over two cold crossings. No client appearance or retroactive repair claim.
LevelItemManager|lw391 lw449|Startup|First-constructor and threshold controls in M4-89. The mixed community later stopped for reservations.
Corpse|lw447 lw446 lw450|Recovery|Old timer suppression, legitimate looting and accepted return with manual retrieval.
Bandage|lw58 lw448|Recovery|Backing hue across two saves and separate delayed treatment. No displayed enhancement colour inference.
DeathKnightSpellbookGump HolyManSpellbookGump|04/bound-play-bt6|Magic|Native spellbooks. Keep eligibility separate from cast success.
SummonFamiliarGump BaseFamiliar|04/familiar-bar-bp2 04/familiar-selection-bt9|Magic|Familiar choice and dismissal. Separate the stale menu control.
BaseVendor ShopCatalog Blacksmith DisplayCache|lw403 lw458|Trade|Shelf observation and a visible buyer. Unprofiled retail listings can change on reopening.
VendorPricePrompt|lw458|ClassicUO|Player offered one ten-ingot stack for 6g through the native prompt. Withdrawal was a transfer.
HenchmanFunctions HenchmanFighter HenchmanArcher HenchmanWizard HenchmanMonster HenchmanItem|lw362 08/watch-ej9 08/cold-ek0|Contracts|Four original items returned from temporary stabling. Earlier wizard and monster visit used real parties.
HenchmanFamiliarItem PackBeastItem FrankenPorterItem GolemPorterItem RobotItem|08/companion-stable-dc5 08/group-limit-dj7|Contracts|Delayed return and custody families. A control on a regular hire gives no automatic credit to each token.
SummonedCorpse|04/animate-bar-bq9 04/animate-load-br1|Magic|Animated corpse and lawful loot through restart. Distinct from an unclaimed player body.
AddToBankGump|04/gift-aq4|Staff|Prepared bank gifts and refusals. No real player bank used.
AdminGump InterfaceMobileGump ClientGump|lw451 lw415|Staff|Three authority and consent checks. Admin Save button 2004 uses a separate nested dispatch.
PartyGump Party|09/party-hire-dq5 08/patrol-ej3 lw397|Party|Ordinary invitation, separation and party continuity. No restored seat or hire for doubles.
MyChat|04/recall-bd7 04/recall-keep-be0|Conversation|Recalled advice and cold state. Distinct from named Shardfolk dialogue.
PetResurrectGump|07/bond-help-cv6|Recovery|Owner and helper range, stale offer and fresh approval. Separate bonded-pet route.
PlayerVendorBuyGump|06/stall-customer-fp347|Trade|Player compares, declines and buys at a resident stall. This is the opposite direction to lw458.
ResurrectGump ResurrectCostGump ResurrectNowGump|lw446 lw448 lw450|ClassicUO|Consent, revalidation, manual loot and local versus current-body return. Protocol patients in the area cast.
CharacterStatue CharacterStatueDeed CharacterStatueGump|04/statues-bc5 04/statue-play-bd0|Recovery|Established figures and a separate client interaction. No reward-system activation.
SpawnEntry|lw449|Startup|Loaded regional registrations on the full-world path. No per-entry spawn observation.
BOBGump BODBuyGump|06/book-shelf-090196c5b2eb 06/stock-price-ew8|Trade|Bulk-order book display and pricing controls. Keep earlier purchasing activity separate.
Mobile|lw449 lw453 lw454|Recovery|Native writer, preserved identities and cold paired read. No inference that every dynamic field is equal.
OldWriters ConsumableEntry ParallelSaveStrategy World AutoSave|lw415 lw454|Save|Serializer operations replaced three overloads. Actual completion means native and paired drain. No proof from enqueue.
"""

def catalog():
    cases = {}
    for line in CASES.strip().splitlines():
        actors, refs, group, note = line.split("|")
        for name in actors.split():
            require(name not in cases, name)
            cases[name] = (refs.split(), group, note)
    return cases


def name_of(key):
    return EVIDENCE/(key+".json.gz") if key.startswith("lw") else EARLY/(key+".json")


def retained(key, checkpoints, source_cache):
    file = name_of(key)
    raw = file.read_bytes()
    data = json.loads(raw.decode("utf-8-sig"))
    if key == "04/fleet-an5":
        data = data["source"]["an5"]
    revision = data["candidate"]
    sessions = data.get("sessions", [])
    # wave-ak7 keyed the three hashes by session. Later cases used pairs.
    members = dict(sessions)
    require(len(members) == len(sessions), key)
    for label, pin in members.items():
        require(Path(label).name == label and label not in (".",".."), key)
        require(digest((EARLY/"00"/label/"session.json").read_bytes()) == pin, (key,label))
    info = dict(sha256=digest(raw), revision=revision, sessions=len(members))
    if key in ("06/council-play-ev2", "06/council-after-ev3"):
        # No source claim from a session hash. Use the directed lw456 observations separately.
        return info, None
    cut = checkpoints[revision[:12]]
    record = json.loads(cut.read_text("utf-8-sig"))
    require(record["candidate"] == revision, key)
    signature = record["digest"]
    info.update(checkpoint=cut.relative_to(EARLY).as_posix(), record=digest(cut.read_bytes()), archive=signature)
    if signature not in source_cache:
        path = DELTA/revision[:12]/"delta.zip"
        require(digest(path.read_bytes()) == signature, key)
        source_cache[signature] = path
    return info, (source_cache[signature],record["delta"])


OVERLAYS = {"lw37":"efdc914ce4eac654401b76c004232295b1ee9ec9",
            "lw58":"c53cf390eac9670e774acd5705e29eaef70e8bab",
            "lw415":"f7999fb297e79b741975bd4b295cebe4d79ceabe"}


def local(key):
    raw = gzip.decompress(name_of(key).read_bytes())
    record = json.loads(raw)
    require(record["success"] == (key not in {"lw353","lw355","lw359","lw391","lw457"}), key)
    # QuestBridge contains two complete trees. Compare the upgraded side only.
    body = record["candidate"] if key == "lw379" else record
    source = body.get("source") or body["head"]
    tree = body.get("dataTree") or body["data"]
    return dict(sha256=digest(raw), revision=source, tree=tree, success=record["success"]), body.get("edits",{})


def compare_case(path, row, key, data, blobs, overlays):
    new = blobs[SELECTED,path][1]
    if path in overlays[key]:
        pin = overlays[key][path]
        prior = blobs[OVERLAYS[key],path][1]
        require(pin in (digest(prior), digest(prior.replace(b"\n", b"\r\n"))), (key,path))
        return "overlay-"+relation(prior, new, row)
    old = blobs.get((data["revision"],path))
    return relation(old[1] if old else None, new, row)


def compare_history(key, sites, package, blobs):
    result = {}
    if package is None:
        return {sig:"no package" for p,sig,row in sites}
    location, delta = package
    with ZipFile(location) as archive:
        for path, sig, row in sites:
            if path not in delta:
                result[sig] = "unbound"
                continue
            old = archive.read("TestShard/"+path)
            require(digest(old) == delta[path], (path,key))
            result[sig] = relation(old, blobs[SELECTED,path][1], row)
    return result


def history(sites, blobs):
    cache = {}
    result = {}
    checkpoints = {p.stem.removeprefix("checkpoint-"):p for p in sorted(EARLY.glob("??/checkpoint-*.json"))}
    for key, targets in sorted(sites.items()):
        if not key.startswith("lw"):
            info, package = retained(key, checkpoints, cache)
            info["comparison"] = compare_history(key, targets, package, blobs)
            result[key] = info
    return result



def prepare():
    cases = catalog()
    entries = list(keys())
    require(set(cases) == {r[4] for r in entries}, "entry family")
    source_requests = {(rev,r[0]) for r in entries for rev in (INHERITED, SELECTED, ORIGINAL)}
    sites = {}
    local_pins, overlays = {}, {}
    replacements = {r[-1]:r[:3] for r in entries if r[-1] in {"SettlementInvasionPanel","ConsumableEntry"}}
    for path, sig, row, _, family in entries:
        current = replacements[{"OldPanels":"SettlementInvasionPanel","OldWriters":"ConsumableEntry"}[family]] if row is None else (path,sig,row)
        for trial in cases[family][0]:
            group = sites.setdefault(trial, [])
            if current not in group:
                group.append(current)
    for trial, targets in sites.items():
        if trial.startswith("lw"):
            meta, edits = local(trial)
            local_pins[trial], overlays[trial] = meta, edits
            source_requests |= {(meta["revision"],p) for p,_,_ in targets}
            for p, _, _ in targets:
                if p in edits:
                    source_requests.add((OVERLAYS[trial],p))
                    meta["overlayRevision"] = OVERLAYS[trial]
    revisions = sorted(set(meta["revision"] for meta in local_pins.values()))
    trees = subprocess.check_output(["git","cat-file","--batch-check=%(objectname) %(objecttype)"], cwd=ROOT,
                                    input="".join(r+":Data\n" for r in revisions).encode()).decode().splitlines()
    bound = dict(zip(revisions, trees, strict=True))
    for trial,meta in local_pins.items():
        require(bound[meta["revision"]] == meta["tree"]+" tree", trial)
    sources = objects(source_requests)
    for path, sig, row, older, family in entries:
        for item,source in ((row,SELECTED), (older,ORIGINAL)):
            if item:
                require(sources[source,path][0] == item[2], (path,source))
    for trial,meta in local_pins.items():
        meta["comparison"] = {sig:compare_case(path, row, trial, meta, sources, overlays)
                              for path, sig, row in sites[trial]}
    return cases, entries, sources, sites, replacements, local_pins


HEADER = ("file","signature","baseLines","currentLines","inherited","currentHandler","area","evidence","scope")


def render(cases, entries, sources, replacements, pins):
    rows = ["\t".join(HEADER)]
    counts = Counter()
    for path, sig, head, previous, family in entries:
        receipt_ids, area, note = cases[family]
        if head:
            target = sig
            report = relation(sources.get((INHERITED,path), (None,None))[1], sources[SELECTED,path][1], head)
            if report == "unbound":
                report = "new"
        else:
            label = "SettlementInvasionPanel" if family == "OldPanels" else "ConsumableEntry"
            _, target, _ = replacements[label]
            report = "replaced"
        counts[report] += 1
        links = [k+"="+pins[k]["comparison"][target] for k in receipt_ids]
        for field in [path,sig,target,note]:
            require("\t" not in field and "\n" not in field, field)
        rows.append("\t".join([path, sig, "-".join(previous[5:7]) if previous else "-",
                               "-".join(head[5:7]) if head else "-", report, target, area,
                               "; ".join(links), note]))
    require(counts == {"file":69,"span":16,"new":3,"different":26,"replaced":33}, counts)
    return ("\n".join(rows)+"\n").encode()


def report(mode):
    cases, entries, sources, sites, replacements, here = prepare()
    require(mode in ("--record","--archives","--check"), "choose a comparison")
    if mode == "--check":
        pins = json.loads(HISTORY.read_bytes())["observations"]
        earlier = {k:v for k,v in pins.items() if k not in here}
    else:
        earlier = history(sites,sources)
    records = {**earlier, **here}
    require(set(records) == set(sites), "unexpected study")
    for k, targets in sites.items():
        require(set(records[k]["comparison"]) == {sig for _,sig,_ in targets}, k)
    table = render(cases, entries, sources, replacements, records)
    index = dict(base=ORIGINAL, inherited=INHERITED, selected=SELECTED, methods=METHODS,
                 observations=records, routes=digest(table))
    for p, payload in [(ROUTES,table), (HISTORY,(json.dumps(index, indent=2, sort_keys=True)+"\n").encode())]:
        if mode == "--record" and not p.exists():
            with p.open("xb") as stream:
                stream.write(payload)
        require(p.read_bytes().replace(b"\r\n",b"\n") == payload, p)
    print("Methods",len(entries),"present",sum(r[2] is not None for r in entries),
          "response handlers",sum(bool(r[2]) and r[2][3]=="OnResponse" for r in entries))
    print("Local receipts",len(here),"historical references",len(earlier),
          "sessions",sum(r["sessions"] for r in earlier.values()),
          "bound archives",len({r["archive"] for r in earlier.values() if "archive" in r}),
          "session only",len([r for r in earlier.values() if "archive" not in r]))
    print("History", "recorded pins" if mode == "--check" else "local files rechecked", "table", digest(table))


if __name__ == "__main__":
    require(__debug__ and len(sys.argv) == 2, "use --check or --archives, without -O")
    report(sys.argv[1])
