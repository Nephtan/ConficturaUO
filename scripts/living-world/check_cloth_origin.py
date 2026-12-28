"""Read the old textile cases in place. Neither a server launch nor a combined-build claim."""
import argparse
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path

from check_textile import run


EVIDENCE = Path(__file__).resolve().parents[2] / "docs/living-world/evidence"


def dusk():
    raw = gzip.decompress((EVIDENCE / "lw126.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "0d26e7a853afa93a2d9e85bbc519ef003563bced2847827051441364fac0a4b0"
    _, work, later, cold = run(json.loads(raw))
    made = [r for r in work["made"] if r["id"] == 542]
    assert [(r["product"], r["units"]) for r in made if r["source"] == "Lesson"] == [("UncutCloth", 1)] * 4
    assert [(r["product"], r["units"]) for r in made if r["source"] == "Gather" and r["cost"] == 0] == [
        ("Flax", 1), ("SpoolOfThread", 6), ("SpoolOfThread", 1), ("BoltOfCloth", 1),
        ("Cloth", 50), ("Cloth", 38), ("Bandage", 10)]
    bolt_cloth, garment, rest, dressings = made[-4:]
    assert (garment["product"], garment["source"]) == ("Bandana", "Craft")
    assert [(r["phase"], r["units"]) for r in work["ingredients"] if r["item"] == bolt_cloth["item"]] == [
        ("try", 50), ("end", 48)]
    assert bolt_cloth["item"] != rest["item"]  # Before the later remainder correction.
    assert dressings["item"] == 1073778875 and 50 == 2 + rest["units"] + dressings["units"]
    bid, offer = work["notices"]
    assert (bid["owner"], bid["side"], bid["outcome"]) == (547, "bid", "expired")
    assert offer["opened"] - bid["opened"] - 300 * 10_000_000 == 1_258_540_192
    asks = [offer] + later["notices"] + cold["notices"]
    assert all((r["owner"], r["item"], r["side"], r["paid"]) == (542, dressings["item"], "ask", False)
               for r in asks)
    assert [r["gold"] for r in asks] == [11, 11, 10, 10]
    assert [r["buyers"][547]["bandages"] for r in later["notices"]] == [{10: 47}, {10: 20}]
    for cut in (work, later, cold):
        assert cut["closing"][1073778875][:5] == ("542", "pack", "1073778875", "Bandage", "10")
        assert cut["closing"][1073777086][:5] == ("547", "pack", "1073777086", "Bandage", "10")
    print("lw126: one gathered parcel, four publications, zero payments. Customer already held a different ten.")


def composition():
    # The same Data tree does not imply the same compiled population or an uninterrupted history.
    receipts = {n: json.loads(gzip.decompress((EVIDENCE / f"lw{n}.json.gz").read_bytes()))
                for n in (341, 343, 346, 347, 348)}
    component = receipts.pop(341)
    assert component["success"] and not component["dirty"] and len(component["stockInputs"]) == 117
    assert component["data"] == "3712450c70331c921a398b2d011ec381239a9465"
    for number, trial in receipts.items():
        assert trial["success"] and trial["args"]["label"] == f"lw{number}" and not trial["edits"]
        assert trial["dataTree"] == component["data"]
    assert len({trial["registryProof"]["inputs"] for trial in receipts.values()}) == 4
    assert receipts[346]["smithCarry"] == receipts[348]["smithCarry"]
    assert receipts[346]["smithCarry"]["digest"] == "d3acdf25810991a12ba8cb1716a9b51bc184b8b307e4400e0fd62b46b59488bb"
    assert "smithCarry" not in receipts[343] and "viewer" not in receipts[347]
    additions = {"IronAsk", "IronInputs", "WorkFirst", "OreBanks", "DeferredSale"}
    assert not additions.intersection(receipts[343]["probes"])
    assert additions.issubset(receipts[347]["probes"])
    print("lw341/343/346/347/348: shared Data. Four distinct server input digests. Same smith subset in 346/348.")


def earlier_player(root):
    # Prepared restore of an unsold parcel, distinct from both the local Dusk observation and Barako.
    def data(name):
        return (root / (name + ".json")).read_bytes()

    provenance = json.loads(data("dusk-parcel-fj2"))
    assert sha256(data("dusk-trade-session-fj2")).hexdigest() == provenance["session"]
    parcel, = provenance["parcels"]
    assert parcel["cut"] == [1073777384, 48, 1073779801, 38, 1073779802, 1073767959, 11]
    assert parcel["transfer"] is None and parcel["custody"] == [[2, 542, 10], [3, 542, 10]]
    response = json.loads(data("dusk-response-fk0"))
    event, = response["actions"]
    assert event[:2] == [513, "human-bought"] and event[3:] == [11, 1073779802]
    assert any(s.endswith("Bought 10 bandages for 11 gold.") for s in response["visible"]["player"])
    candidates, payments = set(), set()
    for cut in (2, 3, 4, 5):
        raw = data(f"dusk-market-{'fj2' if cut < 4 else 'fk0'}-{cut}")
        market = json.loads(raw)
        candidates.add(market["candidate"])
        goods = market["items"]
        retained = [r for r in goods["children"] if r[0] == 1073779802]
        if cut < 4:
            pack, = [r[0] for r in goods["roots"] if r[1:3] == ["Server.Items.Backpack", 542]]
            assert retained == [[1073779802, "Server.Items.Bandage", pack, 10, []]]
            assert not market["direct"]
            continue
        assert not retained
        payment, = market["direct"]
        assert payment[1:8] == [542, 513, 1073779802, 10, 11, "fromHuman", "human-bought"]
        payments.add(tuple(payment))
        report = data(f"dusk-customers-fk0-{cut}")
        assert sha256(report).hexdigest() == dict(response["inventory"])[cut]
        customer = json.loads(report)
        assert sha256(raw).hexdigest() == customer["market"] and customer["ledger"]["events"] == [event]
        assert [r[1:] for r in customer["world"]["items"] if r[0] == 513] == [
            [1073761270, "Gold", 25], [1073779802, "Bandage", 10]]
    assert len(candidates) == len(payments) == 1
    print("fj2 to fk0: same unsold ten, one directed client purchase, same ten after restart.")


def barako(root):
    # Older retained anonymous summaries. Read only these four files, never a save or account.
    handoff = json.loads((root / "handoff-fp171-1073767542.json").read_bytes())
    with gzip.open(root / "shift-trips-fp171-8.csv.gz", "rt", encoding="utf-8-sig", newline="") as f:
        journey, = [r for r in csv.DictReader(f) if r["serial"] == "2269"]
    assert journey["clients"] == "0" and journey["role"] == "Tailoring"
    assert "stop=Inspecting Wheel stop=Inspecting Loom" in journey["activity"]
    assert journey["seenInBags"].split()[-8:] == [
        "Flax#1073790300=1", "SpoolOfThread#1073761369=6", "SpoolOfThread#1073765034=1",
        "Cloth#1073765036=50", "Cloth#1073765036=48", "Bandana#1073766383=1",
        "Cloth#1073767535=38", "Bandage#1073767542=10"]
    paid, seller, buyer, stack, quantity, price = handoff["payment"]
    assert (seller, buyer, stack, quantity, price) == (2269, 2330, 1073767542, 10, 11)
    listing = handoff["listing"]
    other, = handoff["competingVisits"]
    assert other["actor"] == 1123 and other["offer"] == listing["offer"] and other["result"] == "missed"
    assert listing["actor"] == buyer and 600_000_000 <= paid - listing["opened"] < 3_000_000_000
    assert all(r["road"][1] == "road-arrived" and r["road"][0] < paid and r["clients"] == 0
               for r in (listing, other))
    assert not handoff["crossedRestart"]
    for sequence, owner, balances in [(7, seller, [986, 1000, 1000]), (8, buyer, [998, 989, 1000])]:
        path = root / f"shift-wealth-fp171-{sequence}.json.gz"
        state = json.loads(gzip.decompress(path.read_bytes()))
        actors = [r[0] for r in state["members"]]
        assert len(actors) == len(set(actors)) == 400
        bills = dict(zip(actors, state["state"]["data"]["receipts"], strict=True))
        inv = state["inventory"]
        packs = {r[0]: r[2] for r in inv["roots"] if r[1] == "Server.Items.Backpack"}
        assert [(packs[r[2]], r[1], r[3]) for r in inv["children"] if r[0] == stack] == [
            (owner, "Server.Items.Bandage", quantity)]
        assert [sum(state["people"][str(k)][1:3]) for k in (seller, buyer, 1123)] == balances
        assert [r[3] for r in inv["children"] if r[0] == 1073767535 and packs[r[2]] == seller
                and r[1] == "Server.Items.Cloth"] == [38]
        assert [r for k in (seller, buyer, 1123) for r in bills[k] if r[4] == paid] == (
            [] if sequence == 7 else [["Sale", 11, 10, 0, paid], ["Listing", 11, 10, 0, paid]])
        assert [(r[0], r[1]) for r in bills[seller]] == (
            [("Grant", 1000), ("Practice", 3), ("Practice", 11)] +
            ([] if sequence == 7 else [("Sale", 11), ("Sale", 1)]))
    print("fp171: two arrivals, one transfer, age %.7fs. Tailor net -2g. No subsequent use established." %
          ((paid - listing["opened"]) / 10_000_000))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions are required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", type=Path, help="Optional archived Evidence/11 directory")
    args = parser.parse_args()
    dusk()
    composition()
    if args.history:
        barako(args.history)
        earlier_player(args.history)
