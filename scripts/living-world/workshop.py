"""Reconstruct synthetic workshops and the exact gross practice test from Town receipts."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sys
from check_chain import bill, cash, made, row, state
from check_scale import read

# Current inequalities verified against TradeBook.Allows and the supplied Commerce.cfg.
practice = int(next(line.split("|")[1] for line in Path("Data/Shardfolk/Commerce.cfg").read_text().splitlines()
                    if line.startswith("Practice|")))
assert practice == 500
expiry = 7200 * 10000000


def inspect(data):
    print(data["args"]["label"], data["source"][:8], "closed", data["success"])
    for b in data["boots"]:
        rows = [x.split("\t") for x in b.get("town", [])]
        log = defaultdict(list)
        for r in rows:
            if r[1] == "bill":
                x = row(bill, r)
                if x["state"] == "Settled":
                    log[x["id"]].append(x)
        # Refusal has no receipt UTC. Use only payments seen at an earlier pulse that
        # even the controller's process end (plus slack) could not have aged out.
        elapsed = datetime.fromisoformat(b["end"]) - datetime(1, 1, 1, tzinfo=timezone.utc)
        latest = (elapsed.days * 86400 + elapsed.seconds + 10) * 10000000
        failed, durations = defaultdict(Counter), defaultdict(list)
        for t in rows:
            if t[1] != "cash" or t[3] != "refused" or t[4] not in ("Training", "Practice"):
                continue
            x = row(cash, t)
            amounts = Counter()
            for p in log[x["id"]]:
                if p["kind"] not in ("Training", "Practice", "Listing"):
                    continue
                if p["ms"] < x["ms"] and 0 < latest - p["utc"] < expiry:
                    amounts[p["kind"]] += p["gold"]
            m = failed[x["id"]]
            m["refused"] += 1
            training = x["kind"] == "Training" and amounts["Training"] + x["gold"] > 60
            workshop = sum(amounts.values()) + x["gold"] > practice
            if training or workshop:
                m["over gross minimum"] += 1
                durations[x["id"]].append(x["ms"])
            m[x["product"], x["counterparty"], x["gold"]] += 1
        for who, m in sorted(failed.items()):
            when = durations[who]
            print("period", b["index"], "actor", who, dict(m), "first/last ms", when[:1], when[-1:])

        for i, r in enumerate(rows):
            if r[1] != "direct" or r[8] != "paid":
                continue
            buyer, seller, serial, product, amount, gold = r[2:8]
            sources = [q for q in rows[:i] if q[1] == "made" and q[2:5] == [seller, serial, product]]
            merges = [q for q in rows[:i] if q[1] == "merge" and q[2:4] == [seller, serial]]
            units = int(sources[-1][5]) if sources else None
            if sources:
                for t in merges:
                    if int(t[0]) < int(sources[-1][0]):
                        continue
                    part = [p for p in rows[:i] if p[1] == "made" and p[2:5] == [seller, t[5], product]]
                    assert part and part[-1][5] == t[6] and units == int(t[4])
                    units += int(t[6])
                    assert units == int(t[9]) and t[10] == "True"
            print("settled", seller, "to", buyer, product, serial, "units/gold", amount, gold,
                  "reconstructed units", units, "merges", len(merges))
            if units is not None:
                assert int(amount) == units
            for k in range(i+1, len(rows)):
                t = rows[k]
                if t[1:6] != ["input", buyer, "try", serial, product]:
                    continue
                start = next(n for n in reversed(range(k)) if rows[n][1:4] == ["recipe", buyer, "try"])
                recipe = rows[start]
                end = next((n for n in range(k+1, len(rows)) if rows[n][1:3] == ["recipe", buyer]), None)
                if end is None:
                    print("  unfinished", recipe[4])
                    continue
                finish = rows[end]
                inputs = [x[4:] for x in rows[start+1:end] if x[1:4] == ["input", buyer, "try"]]
                after = []
                for x in rows[end+1:]:
                    if x[1:4] != ["input", buyer, finish[3]]:
                        break
                    after.append(x[4:])
                print("  recipe", recipe[4], finish[3], "before", inputs, "after", after,
                      "tool uses", recipe[6], finish[6])
                for line in rows[k:end]:
                    if line[1:3] == ["made", buyer]:
                        output = row(made, line)
                        sale = [x for x in log[int(buyer)] if x["item"] == output["item"]
                                and x["kind"] in ("Sale", "Recovery")]
                        print("  output", output["item"], output["product"], "payment",
                              [(x["counterparty"], x["kind"], x["gold"]) for x in sale])
        for r in rows:
            if r[1] == "state" and r[3] == "end" and r[5] in ("Crafter", "Miner"):
                x = row(state, r)
                print("close", x["id"], x["specialty"], x["cash"]+x["bank"], "iron", x["iron"],
                      "lots", x["lots"], "deaths", x["deaths"])


if __name__ == "__main__":
    for path in sys.argv[1:]:
        inspect(read(path))
