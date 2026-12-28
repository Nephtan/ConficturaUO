"""Bounded read-only controls for the two-resident visit. No shard or new connection."""
from copy import deepcopy
import gzip
from hashlib import sha256
import json

import visit_care
import visit_display
from check_handle_lifetime import EVIDENCE


def refuses(check, *values):
    try:
        check(*values)
    except (AssertionError, KeyError, IndexError, ValueError):
        return
    raise AssertionError("damaged history accepted")


def owner_cases():
    phases = [(1, "accepted verified member dispose closed queueing retired")]
    phases.extend((key, "opened shut") for key in range(2, 8))
    phases.extend([(8, "start joined"), (0, "allclosed drained")])
    raw = [(name, key) for key, steps in phases for name in steps.split()]

    def owned(events):
        n = len(events)
        header = ["owner", "0", "saved", "100", "123000", str(n), "8", str(n+1), "8"]
        return visit_care.ledger(dict(index=1, save=True, rows=[dict(kind="saved")],
            owners=[f"life\t{i}\t{step}\t{key}\t{i}" for i, (step, key) in enumerate(events, 1)]
                   + ["\t".join(header)]))

    assert len(owned(raw)["closed"]) == 8
    for skip in range(len(raw)):
        refuses(owned, raw[:skip]+raw[skip+1:])
    wrong = raw.copy()
    wrong[4] = ("closed", 2)
    refuses(owned, wrong)
    early = raw.copy()
    early[-3], early[-2] = early[-2], early[-3]
    refuses(owned, early)
    print("ownership", len(raw)+2, "refusals")


def custody_cases():
    # Two saved endpoints with the same synthetic receipt and an empty cold viewer.
    def cut(tag):
        words = [
            "cut T 1 1 3 4 5 20 True 0 False True",
            "role T 1 101 100 0 0 0 1 0 0 0 100 100 0 0", "bag T 1 pack 104 Gold 100 0 True -1",
            "role T 3 102 980 0 3 1 1 1 0 0 100 100 0 48", "bag T 3 pack 105 Gold 980 0 True -1",
            "bag T 3 pack 110 Cloth 48 0 True -1", "lot T 3 110 Gather 48 0 20 True", "shift T 3 30",
            "bill T 3 Grant Settled 0 0 1 1000 0 1", "bill T 3 Practice Settled 5 111 1 9 0 2",
            "bill T 3 Practice Settled 5 112 1 11 0 3",
            "role T 4 103 1000 0 1 0 1 0 1 0 100 100 0 0", "bag T 4 pack 106 Gold 1000 0 True -1",
            "bill T 4 Grant Settled 0 0 1 1000 0 4",
            "slot T Bandage 0 2", "slot T Cloth 12 2", "slot T Scissors 2 11", "slot T SewingKit 2 9"]
        return [line.replace(" T ", " "+tag+" ").replace(" ", "\t") for line in words]

    parent = dict(index=1, save=True, care=cut("saved"))
    child = dict(index=2, save=False, care=cut("loaded")+cut("end"))
    visit_care.continuity(child, parent)
    changes = [("110", "108"), ("111", "112"), ("980", "981"), ("True", "False"),
               ("Gather", "Sample"), ("Practice", "Purchase"), ("Scissors", "SewingKit"), ("Grant", "Sale")]
    for old, new in changes:
        sample = deepcopy(child)
        sample["care"] = [r.replace(old, new) for r in child["care"]]
        refuses(visit_care.continuity, sample, parent)
    for field in ("bill", "bag", "role", "shift", "lot", "slot"):
        sample = deepcopy(child)
        sample["care"] = [r for r in child["care"] if not r.startswith(field+"\t")]
        refuses(visit_care.continuity, sample, parent)
    print("custody", len(changes)+6, "refusals")


def pressure_cases():
    saved = json.loads(gzip.decompress((EVIDENCE/"lw338.json.gz").read_bytes()))
    for b in saved["boots"]:
        visit_display.pressure(b)
        changed = deepcopy(b)
        changed["guard"] = [r.replace("\tpulse\t", "\tend\t") for r in b["guard"]]
        refuses(visit_display.pressure, changed)
        refuses(visit_display.pressure, b, 2)
    print("guard", len(saved["boots"])*2, "refusals")


def opening_cases():
    # First check only what the failed boot actually recorded. No synthetic rows enter that receipt.
    raw = gzip.decompress((EVIDENCE/"lw342.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "fc1c929c3834318813efcb6cbf8c8aed9830a4fcbcd4f3bac42e9f5d335561ab"
    receipt = json.loads(raw)
    event, = receipt['boots']
    assert not receipt['success'] and not event['writeReturned'] and receipt['display']['images'] == []
    assert [r['kind'] for r in event['rows']] == ['started'] and event['rows'][0]['clients'] == 0
    lines = event['care']
    cut = next(i for i, r in enumerate(lines) if r.startswith('cut\tprepared\t'))
    bolt, opened = visit_care.history(dict(care=lines[:cut]))
    assert [c['tag'] for c in (bolt, opened)] == ['bolt', 'opened']
    assert len(opened['bill']) == 4 and not any(r.startswith('bill\t') for r in lines[cut:])
    assert not any(r.startswith('public\t') for r in lines)
    refuses(visit_care.history, event)
    refuses(visit_care.continuity, event, None)

    # Independent mock with an opening publication, a pause and two identical custody cuts.
    # Use the complete first ledger as a template. No reconstruction of the lost profiles.
    def row(tag, fields):
        return '\t'.join([tag, 'prepared', *fields])

    blank = lines[cut:]
    assert len(blank) == 16
    tags = [v.split('\t') for v in blank]
    for v in tags:
        if v[:3] == ['role', 'prepared', '3']:
            v[6:8] = ['3', '2']
        if v[:3] == ['role', 'prepared', '4']:
            v[6] = '1'
    model = ['\t'.join(v) for v in tags] + [row('bill', b) for b in opened['bill']]
    model += [row('shift', ['3', stamp]) for stamp in ('100', '110')]
    model += [row('lot', ['3', '1073741869', 'Gather', '10', '0', '110', 'True'])]
    when = opened['clock'] + 1
    def mock(messages):
        data = lines[:cut] + ['\t'.join(m.split()) for m in messages]
        for name in ('prepared', 'end', 'saved'):
            data += [r.replace('\tprepared\t', '\t'+name+'\t') for r in model]
        b = dict(index=0, care=data, save=True)
        visit_care.continuity(b, None)
        return visit_care.admission(b, visit_care.history(b))

    ask = f'public posted {when} 3 3 {when} 1073741869 10 11 0 False False'
    bid = f'public posted {when} 4 4 {when} 0 10 20 0 False True'
    assert not mock([]) and mock([ask]) == {'3'} and mock([bid, ask]) == {'3', '4'}
    failures = [[ask, ask], ['invalid sealing False False False activity'],
                [ask.replace('posted', 'settled')], [ask.replace('3 3', '3 4')],
                [ask.replace('1073741869', '1073741866')], [ask.replace('10 11', '9 11')],
                [ask.replace('0 False', '1 True')], [ask.replace(str(when), '1')],
                [bid.replace('False True', 'False False')], [ask.replace('11 0', '21 0')]]
    for sample in failures:
        refuses(mock, sample)
    print("lw342 incomplete, opening controls 3 accepted,", len(failures), "refused")


if __name__ == "__main__":
    owner_cases()
    custody_cases()
    pressure_cases()
    opening_cases()
