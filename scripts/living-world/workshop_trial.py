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
READER = "6e9b224a968b3c66a8b4556f301e020b1e67ce45df81163b42c30ed54dcafc93"
PIN = "ad0f77a1f3d4a32c18f1cc50dc6a3f5658040bfccaea0751561f58450c219187"
ORDERS = "Data/Scripts/Custom/Shardfolk/WorkshopOrders.cs"


def registration(meta):
    if "rollingReader" in meta:
        require("marketCycle" in meta and meta["rollingReader"] == READER, "Unregistered ledger reader")
    if "marketCycle" in meta:
        import market_cycle
        require(meta["marketCycle"]["plan"] == market_cycle.plan(), "Different market return")
        if "rollingReader" in meta:
            return COLD_LABEL, COLD_STUDY
        return RETURN_LABEL, RETURN_STUDY
    return LABEL, STUDY


def combined(meta):
    if "workshop" not in meta:
        require("marketCycle" not in meta and "rollingReader" not in meta, "Unbound market return")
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


def check_reader(lab, meta):
    if "rollingReader" in meta:
        require(combined(meta) and lab.sha(lab.here / "work_window.py") == READER ==
                meta["livelihood"]["drivers"]["work_window.py"] and
                all(b["book"]["reader"] == READER for b in meta["boots"]), "Ledger reader drift")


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
