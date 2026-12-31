"""Check all G31 settlement rows against their XML and first deserialized state."""
from collections import Counter
from hashlib import sha256
import struct
import xml.etree.ElementTree as ET

import check_backup_package as package

KEYS = ("Id", "Kind", "State", "BookedAt", "Counterparty", "Item", "Quantity", "Gold", "Tax", "CreatedUtc",
        "Hunt/Version", "Hunt/Spawner")


def signature(values):
    digest = sha256()
    for value in values:
        raw = value.encode("utf8") if value is not None else b""
        digest.update(struct.pack("<i", -1 if value is None else len(raw)))
        digest.update(raw)
    return digest.hexdigest().upper()


def bill(owner, row):
    assert row.tag == "SettlementRecord"
    fields = [row.findtext(k) for k in KEYS]
    return "\t".join(("bill", owner, fields[1], fields[2], *fields[6:9], signature(fields)))


def ledger(path, files, key, sequence=31):
    # Called only after the ordinary, pinned package and profile checks.
    name = package.STATE+key+"/profiles.xml"
    raw = (path/name).read_bytes()
    assert len(raw) <= 67108864 and sha256(raw).hexdigest() == files[name]
    assert b"<!DOCTYPE" not in raw and b"\0" not in raw
    state = ET.fromstring(raw.decode("utf-8-sig"))
    assert sequence in (25, 31)
    assert state.tag == "ResidentState" and state.findtext("Sequence") == str(sequence)
    assert key == "%016d-" % sequence+state.findtext("Generation")
    people = state.find("People")
    rows = []
    count = 0
    for actor in people:
        assert actor.tag == "ResidentRecord"
        serial = actor.findtext("Serial")
        tx = actor.find("Transactions")
        rows.append("\t".join(("balance", serial, actor.findtext("Id"), actor.findtext("Incarnation"), str(len(tx)))))
        rows.extend(bill(serial, r) for r in tx)
        count += len(tx)
    book = state.find("Ledger")
    rows.extend(bill("0", r) for r in book)
    rows.append("\t".join(("ledger", str(sequence), key[17:], state.findtext("SavedUtc"), str(len(people)),
                           str(count), str(len(book)))))
    return rows


def validate(rows, fixed, key, sequence=31):
    entries, actors = [], {}
    for line in rows[:-1]:
        k, serial, *data = line.split("\t")
        if k == "balance":
            account, incarnation, count = data
            assert int(serial) in fixed and serial not in actors and fixed[int(serial)][:2] == [account, incarnation]
            actors[serial] = int(count)
        else:
            assert k == "bill" and (serial == "0" or serial in actors)
            kind, state, quantity, gold, tax, pin = data
            assert len(pin) == 64 and bytes.fromhex(pin).hex().upper() == pin
            entries.append((serial, kind, state, quantity, gold, tax))
    k, seq, generation, when, n, direct, total = rows[-1].split("\t")
    assert sequence in (25, 31)
    assert k == "ledger" and seq == str(sequence) and "%016d-" % sequence+generation == key and int(when) > 0
    assert set(map(int,actors)) == set(fixed) and int(n) == len(fixed)
    counts = Counter(r[0] for r in entries)
    assert all(counts[k] == v for k,v in actors.items())
    assert int(total) == counts["0"] and int(direct) == sum(actors.values()) == len(entries)-int(total)
    return Counter(r for r in entries if r[0] != "0")


def verify(arm, fixed, key):
    def saved(boot):
        return [s for s in boot["automatic"] if s.split("\t",1)[0] in ("balance", "bill", "ledger")]
    rows = arm["cutBills"]
    assert rows == saved(arm["boots"][0]) == saved(arm["boots"][1])
    return validate(rows, fixed, key)


def controls():
    from copy import deepcopy
    pair = "0000000000000031-" + "a"*32
    fixed = {37:["b"*32, "c"*32]}
    source = ET.fromstring("""<SettlementRecord><Id>local</Id><Kind>Purchase</Kind>
      <State>Settled</State><Counterparty>42</Counterparty><Item>100</Item><Quantity>1</Quantity>
      <Gold>40</Gold><Tax>0</Tax><CreatedUtc>1700</CreatedUtc></SettlementRecord>""")
    record = bill("37", source)
    assert signature([None]) != signature([""]) and signature(["a", "bc"]) != signature(["ab", "c"])
    # Two otherwise identical summaries still retain independent receipt identities.
    source.find("Id").text = "other"
    other = bill("37", source)
    assert record[:-64] == other[:-64] and record[-64:] != other[-64:]
    rows = ["balance\t37\t" + "\t".join(fixed[37]) + "\t2", record, other,
            "ledger\t31\t" + pair[17:] + "\t1800\t1\t2\t0"]
    data = dict(cutBills=rows, boots=[dict(automatic=rows[:]), dict(automatic=rows[:])])
    assert verify(data, fixed, pair) == {("37","Purchase","Settled","1","40","0"):2}
    assert validate(["ledger\t31\t" + pair[17:] + "\t1800\t0\t0\t0"], {}, pair) == {}
    for i in range(3):
        for mode in ("omitted", "repeat", "price", "identity"):
            example = deepcopy(data)
            target = example["cutBills"] if i==2 else example["boots"][i]["automatic"]
            if mode == "omitted":
                target.pop(1)
            elif mode == "repeat":
                target[1] = target[2]
            elif mode == "price":
                target[1] = target[1].replace("\t40\t", "\t41\t")
            else:
                target[0] = target[0].replace("b"*32, "d"*32)
            try:
                verify(example, fixed, pair)
            except AssertionError:
                continue
            raise AssertionError((i, mode))
    print("Zero and repeated purchase summaries, 12 changed transaction cuts rejected")
