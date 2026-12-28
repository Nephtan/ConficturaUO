"""One ordinary linear life on the reviewed workshop candidate, original pressure rules."""
import hashlib
import json
from pathlib import Path

import umbra
from umbra import require

TREE = "b885751c3b8ede47cfc11b472c7b621e27d63dd7"
LABEL = "lw314"
STUDY = "Iron-65"
PIN = "ad0f77a1f3d4a32c18f1cc50dc6a3f5658040bfccaea0751561f58450c219187"
ORDERS = "Data/Scripts/Custom/Shardfolk/WorkshopOrders.cs"


def combined(meta):
    if "workshop" not in meta:
        require("timerDelay" not in meta or "workBoundary" not in meta, "Unregistered combined observer")
        return False
    require("timerDelay" in meta and "workBoundary" in meta and meta["args"]["label"] == LABEL
            and meta["workshop"].get("input") == PIN
            and meta["livelihood"]["authorized"] == "team-" + STUDY
            and "saleWatch" in meta and "nativeTown" in meta and meta["workBoundary"].get("seconds") == 480
            and all(meta[k].get("study") == STUDY and meta[k].get("attempt") == 1 for k in ("workBoundary","timerDelay")),
            "Unregistered combined observer")
    return True


def manifest(meta):
    path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence/workshop-inputs.json"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(meta["workshop"]["input"] == PIN == hashlib.sha256(raw).hexdigest()
            and meta["timerDelay"]["study"] == STUDY and meta["timerDelay"]["attempt"] == 1,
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
