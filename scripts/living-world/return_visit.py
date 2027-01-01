"""Ordinary-viewer mobile return and competing human offers. Sterile invented seats only."""
import gzip
import json
import sys
from pathlib import Path

import candidate_image
import voice_offer as aid

LABEL = "lw446"
TREE = "0eea37fba9e54043e0c29347d592dd44db2d5479"
REGISTRY = "24745738ef58c3c7143ee278db9a366e2d3c95e5ccafc8a01bc6a73447ae14bc"
ARGS = [LABEL] + aid.ARGS[1:]
RECEIPT = aid.RECEIPT.with_name(LABEL + ".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == aid.peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only this private return visit")


def prepare(lab, meta, env):
    aid.prepare(lab, meta, env, LABEL, TREE)
    lab.install(meta, "ReturnVisit")
    for name in ("return_visit.py", "ReturnVisit.cs.txt"):
        meta["voiceInputs"][name] = lab.sha(lab.here/name)

    def at(path, pairs):
        f = lab.safe(lab.stage/lab.SCRIPT/path)
        initial = lab.sha(f)
        source = f.read_text("utf-8-sig")
        for line, insert in pairs:
            assert source.count(line) == 1, line
            source = source.replace(line, line + "\n" + insert)
        lab.atomic(f, source.encode("utf-8-sig"))
        meta["voiceHooks"][path] = [initial, lab.sha(f)]

    at("LWOfferJourney.cs", [
        ("            string key = e.GetString(0).ToLowerInvariant();",
         "            if (SetupReturn(hero, key)) return;"),
        ("        private static void ObserveAid(Mobile hero)\n        {",
         "            ObserveReturn(hero as PlayerMobile);")])
    meta["probes"]["OfferJourney"] = meta["voiceHooks"]["LWOfferJourney.cs"][1]
    at("System/Misc/Death.cs", [("            int choice = info.ButtonID;",
                               "            LW.Voices.SelectedPrice(from, choice);")])


class Hearing(aid.Hearing):
    WORDS = ()

    def receive(self, player, packet, stamp):
        super().receive(player, packet, stamp)
        if packet[0] != 0x78 or len(packet) < 23:
            return
        # Only the invented patient's serial, visible form and currently worn layers.
        if not hasattr(self, "subject"):
            header = self.lab.safe(self.folder/"voices.tsv").read_text("utf-8-sig").splitlines()[0].split("\t")
            aid.peer.check(header[0] == "cast" and len(header) == 11, "invented cast")
            self.subject = int(header[7])
        number = lambda i,n: int.from_bytes(packet[i:i+n], "big")
        if number(3,4) != self.subject:
            return
        i, layers = 19, []
        while i + 4 <= len(packet) and number(i,4):
            aid.peer.check(i + 7 <= len(packet), "equipment tuple")
            layers.append([number(i,4),packet[i+6]])
            i += 9 if number(i+4,2) & 0x8000 else 7
        aid.peer.check(i + 4 == len(packet) and not number(i,4), "equipment end")
        self.evidence.setdefault("incoming",[]).append([stamp, player.seat, self.subject, number(7,2),
                                                        number(9,2), number(11,2), layers])


collect = aid.collect


def evidence(event):
    hearing = event["hearing"]
    assert not hearing.get("failure") and hearing["joined"] < hearing["depart"] < hearing["ended"]
    rows = []
    for line in event["voices"]:
        key, tick, *fields = line.split("\t")
        assert not rows or rows[-1][1] <= int(tick)
        rows.append([key, int(tick), *fields])
    def get(key):
        return [r for r in rows if r[0] == key]
    assert not get("fail") and not get("unexpected")
    assert sorted(r[2] for r in get("in")) == sorted(r[2] for r in get("out")) == ["0","1","2"]
    assert get("switch")[0][2:] == ["1","Player","Owner","Owner","True","True","True","False"]
    assert get("out")[0][2:] == ["0","Owner","Owner"]
    assert all(p["replies"] and all(r[0] == "ping" and r[-1] == 1 for r in p["replies"]) for p in hearing["players"])
    before, = get("before")
    shown, = get("shown")
    grave, = get("grave")
    assert before[6] == "Player" and before[8] == "True" and before[2:6] == shown[2:6]
    assert shown[6:] == ["False","False","True","Player","True","True","True","True"]
    assert int(before[7]) > 0 and shown[4:6] == grave[4:6] != grave[6:8]
    requests, targets = get("request"), hearing["targets"]
    assert len(requests) == len(targets) == 2
    for call, target in zip(requests, targets):
        assert list(map(int,call[3:6])) == target[:3] and call[1] <= target[3]
    assert requests[0][5] == grave[3] and grave[1] < targets[0][3] <= shown[1]
    wallet, claims = get("wallet"), get("claim")
    assert len(wallet) == len(claims) and all(a[2:4] == b[2:4] for a,b in zip(wallet,claims))
    first, second = get("death")
    packets = [r for r in hearing["incoming"] if r[1] == 1 and targets[0][3] <= r[0] < first[1]
               and r[2:6] == list(map(int,before[2:6])) and int(before[7]) in [layer[0] for layer in r[6]]]
    assert packets and shown[1] < first[1] < second[1]
    assert all(r[1] > first[1] for r in get("switch")[1:])
    assert first[4] != second[4] and first[5:8] != first[8:11] and second[5:8] != second[8:11]
    a, b = [i for i,w in enumerate(wallet) if w[2] == "alive"]
    quote = [i for i,w in enumerate(wallet) if w[2] == "quote"]
    earlier = [i for i in quote if i < a]
    assert len(earlier) >= 3 and len(quote) > len(earlier)
    original, reduced, restored = earlier[:3]
    gold = lambda i: int(wallet[i][7])
    price = lambda i: int(wallet[i][9])
    assert gold(original) == gold(restored) > price(original) > gold(reduced)
    assert price(original) == price(restored) == price(reduced) and all(wallet[i][4] == "False" for i in earlier)
    assert [r[3] for r in get("submit")][:3] == ["3","3","3"]
    assert gold(a) == gold(restored)-price(restored) and wallet[a][13:15] == first[5:7]
    assert claims[a][4:9] == [first[4],first[12],"True","True","False"]
    assert [i for i,r in enumerate(wallet) if r[2] == "loss" and a < i < b and r[3] == "rival"]
    assert requests[1][5] == second[4] and requests[1][2] == "rival"
    take, = get("take")
    assert take[2:4] == [second[4],second[11]] and take[5:7] == ["True","False"]
    assert take[8:] == ["True","True","True","False","False","False"]
    share, = [i for i,r in enumerate(wallet) if r[2] == "share"]
    assert claims[share][4:] == [second[4],"0","False","False","False","True","False","False","True"]
    assert second[1] < requests[1][1] < take[1] < get("choice")[-1][1] < wallet[b][1]
    assert get("choice")[-1][4] == "3" and get("choice")[-1][9] == "False"
    assert gold(a) == gold(share) == gold(quote[-1]) and gold(b) == gold(quote[-1])-price(quote[-1])
    assert wallet[b][13:15] != second[5:7] and get("submit")[-1][3] == "1"
    assert claims[b][4:10] == [second[4],"0","False","False","False","True"]
    return dict(returnPackets=len(packets), garment=int(before[7]), cost=[price(original), price(quote[-1])],
                bank=[gold(original),gold(a),gold(b)], offers=len(quote), outsideLoot=True,
                manual=any(c[4:9] == [first[4],"0","False","False","True"] for c in claims))


def seal(lab, meta, event):
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 for r in event["rows"]) and not event.get("save"), "Viewer shutdown")
    event["returnRead"] = evidence(event)
    print("Measured", event["returnRead"], flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    meta = json.loads(gzip.decompress(RECEIPT.read_bytes()))
    assert meta["dataTree"] == TREE and meta["exe"] == candidate_image.SHA and meta["registryProof"]["inputs"] == REGISTRY
    print(evidence(meta["boots"][0]))
