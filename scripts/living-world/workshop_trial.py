"""One ordinary linear life on the reviewed workshop candidate, original pressure rules."""
import hashlib
import json
from pathlib import Path

import umbra
from umbra import require

TREE = "b885751c3b8ede47cfc11b472c7b621e27d63dd7"
LABEL = "lw314"
STUDY = "Iron-65"
RETURN_LABEL = "lw317"
RETURN_STUDY = "Iron-70"
COLD_LABEL = "lw318"
COLD_STUDY = "Iron-72"
EVIDENCE_LABEL = "lw319"
EVIDENCE_STUDY = "Iron-75"
REPLICA_LABEL = "lw320"
REPLICA_STUDY = "Iron-77"
FIRST_LIFE = "b4e09914ded0652c21dd6a97aa7b578d43902f44aee37ca10cf75a78a3ffa82d"
FROZEN = "4d6bded61936e41fcbee7a1912bf55c5f951e04654491095d6b5dfcd9f940610"
OBSERVER = "8935bfab3b9629e02cfe840366aae85ef3c98f33bcaaed89e63c774ecb0deb58"
READER = "6e9b224a968b3c66a8b4556f301e020b1e67ce45df81163b42c30ed54dcafc93"
PIN = "ad0f77a1f3d4a32c18f1cc50dc6a3f5658040bfccaea0751561f58450c219187"
ORDERS = "Data/Scripts/Custom/Shardfolk/WorkshopOrders.cs"


def registration(meta):
    if "replicationOf" in meta:
        require("deadlineObserver" in meta and meta["replicationOf"] == FIRST_LIFE,
                "Unregistered independent life")
    if "deadlineObserver" in meta:
        require("rollingReader" in meta and meta["deadlineObserver"] == OBSERVER,
                "Unregistered deadline observer")
    if "rollingReader" in meta:
        require("marketCycle" in meta and meta["rollingReader"] == READER, "Unregistered ledger reader")
    if "marketCycle" in meta:
        import market_cycle
        require(meta["marketCycle"]["plan"] == market_cycle.plan(), "Different market return")
        if "deadlineObserver" in meta:
            if "replicationOf" in meta:
                return REPLICA_LABEL, REPLICA_STUDY
            return EVIDENCE_LABEL, EVIDENCE_STUDY
        if "rollingReader" in meta:
            return COLD_LABEL, COLD_STUDY
        return RETURN_LABEL, RETURN_STUDY
    return LABEL, STUDY


def combined(meta):
    if "firstStep" in meta:
        import population_trial
        return population_trial.registered(meta)
    if "toolTown" in meta:
        import tool_town
        return tool_town.combined(meta)
    if "workshop" not in meta:
        require(not {"marketCycle", "rollingReader", "deadlineObserver", "replicationOf"}.intersection(meta),
                "Unbound market return")
        require("timerDelay" not in meta or "workBoundary" not in meta, "Unregistered combined observer")
        return False
    label, study = registration(meta)
    require("timerDelay" in meta and "workBoundary" in meta and meta["args"]["label"] == label
            and meta["workshop"].get("input") == PIN
            and meta["livelihood"]["authorized"] == "team-" + study
            and "saleWatch" in meta and "nativeTown" in meta and meta["workBoundary"].get("seconds") == 480
            and all(meta[k].get("study") == study and meta[k].get("attempt") == 1 for k in ("workBoundary","timerDelay")),
            "Unregistered combined observer")
    return True


def candidate(meta):
    # Compare gameplay, fixture and composed sources. Exclude run IDs, build timestamps
    # and recorder results. The new driver may only register a separate admission.
    fields = umbra.LOCK + ("nativeTown", "configuration", "config", "dependencies", "hostProfile",
                           "input", "register", "rollingReader", "deadlineObserver")
    frozen = {k: meta[k] for k in fields}
    frozen["args"] = {k: v for k, v in meta["args"].items() if k != "label"}
    frozen["registry"] = {k: meta["registryProof"][k] for k in ("files", "inputs", "driver")}
    frozen["livelihood"] = {k: meta["livelihood"][k] for k in ("after", "prices", "reference", "witness")}
    frozen["plan"] = meta["marketCycle"]["plan"]
    normalized = json.loads(json.dumps(frozen))
    return hashlib.sha256(json.dumps(normalized, sort_keys=True).encode("ascii")).hexdigest()


def same_candidate(meta):
    require(combined(meta) and registration(meta) == (REPLICA_LABEL, REPLICA_STUDY)
            and candidate(meta) == FROZEN, "Changed ordinary replication inputs")


def check_reader(lab, meta):
    if "deadlineObserver" in meta:
        require(lab.sha(lab.here / "deadline_evidence.py") == OBSERVER, "Observer drift")
    if "rollingReader" in meta:
        require(combined(meta) and lab.sha(lab.here / "work_window.py") == READER ==
                meta["livelihood"]["drivers"]["work_window.py"] and
                all(b["book"]["reader"] == READER for b in meta["boots"]), "Ledger reader drift")


def cold_book(boots, community=False):
    """Match the published live suffix in order. Archived money stays in the saved history."""
    import work_window
    cold = boots[-1]
    require(__debug__ and len(boots) in ((3,) if community else (4,6)) and not cold["save"] and not cold["writeReturned"]
            and cold["workSeconds"] == 8 and cold["index"] == len(boots)-1,
            "Not a read-only work closure")
    tickets = work_window.replay(boots[:-1])
    people = boots[-2]["book"]["people"]
    live, archived = 0, 0
    for actor,p in people.items():
        old = sum(t[0] for t in p["total"].values())
        order = sorted(i for k,i in tickets.items() if k[0]==actor)
        require(order == list(range(1,1+old+len(p["live"]))), "Missing settled ticket")
        live += len(p["live"])
        archived += old
    require(live+archived==len(tickets), "Unassigned trade history")
    # Town emits an active position only once per process. Never let a
    # later pulse supply a row missing from the original cold census.
    owner = mark = None
    actual = {}
    for v in umbra.rows(cold):
        if v[1]=="stamp":
            require((mark is None)==(v[2]=="opening"), "Wrong cold opening")
            mark, owner = v[2], None
        elif v[1]=="state" and mark=="opening":
            owner = v[2]
            require(v[3]==mark and owner in people and owner not in actual
                    and v[4]==people[owner]["request"] and int(v[-2])==len(people[owner]["live"]),
                    "Different cold owner or balance")
            actual[owner] = []
        elif v[1]=="bill":
            require(mark=="opening" and v[2]==owner and owner in actual, "Unexpected cold bill")
            actual[owner].append((int(v[3]), *v[4:]))
    expected = {a:sorted(work_window.fingerprints(p["live"])) for a,p in people.items()}
    require(mark=="end" and actual==expected, "Changed cold ticket or position")
    return dict(live=live, archived=archived, total=len(tickets))


def manifest(meta):
    path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence/workshop-inputs.json"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(meta["workshop"]["input"] == PIN == hashlib.sha256(raw).hexdigest()
            and meta["timerDelay"]["study"] == registration(meta)[1] and meta["timerDelay"]["attempt"] == 1,
            "Missing workshop registration")
    return json.loads(raw)


def witness(source):
    # Observe only decisions already made, once, at the existing short circuits.
    source = umbra.one(source, """            return PracticeLine(body, person, shop, ref order) != null &&
                (order.Outlay <= TradeBook.TrainingLeft(person, DateTime.UtcNow.Ticks) ||
                PaysForMaterials(body, person, order, order.Outlay));""",
        """            if (PracticeLine(body, person, shop, ref order) == null)
                return false;
            int room = TradeBook.TrainingLeft(person, DateTime.UtcNow.Ticks);
            bool enough = order.Outlay <= room;
            bool accept = enough || PaysForMaterials(body, person, order, order.Outlay);
            DailyLife.Notice(body, enough ? "training-fit" : accept ? "training-paying" : "training-skip", "");
            return accept;""")
    if "DeclinedLesson previous = body.LastLessonRefusal;" in source:
        record = "                if (over && site != null && site.Entity == shop && TownTrade.AtCounter(body, person, site))"
        source = umbra.one(source, record,
            '                if (over) DailyLife.Notice(body, "training-over", "");\n' + record)
        return umbra.one(source, "                return !over;",
            '                if (over) DailyLife.Notice(body, "training-repeat", shop.Serial.Value.ToString());\n'
            '                return !over;')
    return umbra.one(source, """            if (!CanLearn(body, order) || person.Lots.Count >= WorkLots.Limit - 1 ||
                amount > TradeBook.TrainingLeft(person, DateTime.UtcNow.Ticks) / price)
                return false;""",
        """            if (!CanLearn(body, order) || person.Lots.Count >= WorkLots.Limit - 1)
                return false;
            if (amount > TradeBook.TrainingLeft(person, DateTime.UtcNow.Ticks) / price)
            {
                DailyLife.Notice(body, "training-over", "");
                return false;
            }""")


def observe(lab, meta):
    path = lab.safe(lab.stage/ORDERS)
    pins = manifest(meta)
    require(lab.sha(path) == pins["files"][ORDERS] == meta["workFirst"]["terms"][1],
            "Unverified work selection")
    lab.atomic(path, witness(path.read_text("utf-8-sig")).encode())
    require(lab.sha(path) == pins["observed"], "Different workshop witness")
    meta["workshop"]["recorded"] = lab.sha(path)
