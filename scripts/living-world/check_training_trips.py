"""Read only. Join physical attempts to running spend, searches and approach on the same boot."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

from check_chain import leg, moves
from check_town import bill, row
from umbra import rows


def history(n):
    evidence = Path(__file__).resolve().parents[2]/'docs/living-world/evidence'
    raw = gzip.decompress((evidence/f'lw{n}.json.gz').read_bytes())
    world = json.loads(raw)
    stamps, ledger, charges, seen = [], {}, [], set()
    totals, spent = Counter(), Counter()
    for boot in world['boots']:
        if boot['workSeconds'] != 480:
            continue
        stream, local = rows(boot), set()
        stamps.extend(int(r[3]) for r in stream if r[1]=='stamp')
        for r in stream:
            if r[1]=='bill':
                tx = row(bill, r)
                assert tx['state']=='Settled'
                key = tx['id'],tx['index']
                assert dict(ledger.setdefault(key,tx),ms=tx['ms']) == tx
        errors = []
        cases = [m for m in moves(stream, errors) if m[0]['kind']=='Training']
        starts = [i for i,r in enumerate(stream) if r[1]=='cash' and r[3:5]==['before','Training']]
        assert not errors
        for i, (attempt, paid, delta, *_) in zip(starts, cases, strict=True):
            who, cost = attempt['id'], attempt['gold']
            assert attempt['ms']==int(stream[i][0]) and who==int(stream[i][2])
            assert cost>0 and delta==(-attempt['units'] if paid else 0)
            # Cash before/after and exact product movement provide the forward pass.
            assert paid == (spent[who]+cost <= 60)
            totals['paid' if paid else 'refused'] += 1
            if paid:
                charges.append(leg(attempt))
                spent[who] += cost
                continue
            prior = [(j,r) for j,r in enumerate(stream[:i]) if r[2]==str(who)]
            bound, start = next((j,r) for j,r in reversed(prior) if r[1]=='reason' and r[3:]==['bound','Shop'])
            shop = str(attempt['counterparty'])
            first = next(r for j,r in reversed(prior) if j<bound and r[1]=='primary' and r[3]=='search')
            last = next(r for j,r in reversed(prior) if j>bound and r[1]=='primary' and r[3]=='visit')
            assert first[4]==shop==last[4] and first[7]==last[7]=='input'
            refused = next(r for r in stream[i+1:] if r[1]=='cash')
            assert refused[2:5]==[str(who),'refused','Training'] and refused[5:10]==stream[i][5:10]
            duration = int(refused[0]) - int(start[0])
            totals['inCheckoutMs'] += int(refused[0])-attempt['ms']
            steps = sum(r[1]=='walk' for j,r in prior if j>bound)
            label = who,shop,attempt['product'],attempt['units'],cost
            for group, applies in [('all',True), ('tailor',who==542), ('repeat',label in local),
                                   ('acrossCut',label in seen and label not in local),
                                   ('secondary',first[9]=='-'), ('repeatSecondary',first[9]=='-' and label in local)]:
                if applies:
                    totals[group] += 1
                    totals[group+'Ms'] += duration
                    totals[group+'Walk'] += steps
            if first[9]=='-':
                assert who==542 and spent[who]==60 and attempt['product']=='Leather' and last[9]=='-'
            local.add(label)
            seen.add(label)
    # Independent reverse comparison. Restated cold bills share the actor's original index.
    assert 0 < max(stamps)-min(stamps) < 7200*10**7
    assert all(min(stamps)<=tx['utc']<=max(stamps) for tx in ledger.values())
    assert len({tx['id'] for tx in ledger.values() if tx['kind']=='Grant'})==4
    assert Counter(charges)==Counter(leg(tx) for tx in ledger.values() if tx['kind']=='Training')
    print(n, hashlib.sha256(raw).hexdigest(), dict(spent),dict(totals))
    return totals


if __name__=='__main__':
    assert __debug__
    summary = sum((history(n) for n in (300,305,306,307,311,312)), Counter())
    print(dict(summary))
    assert (summary['paid'],summary['refused'],summary['allWalk'],summary['allMs'])==(64,32,598,275472)
    assert (summary['tailor'],summary['repeat'],summary['secondary'])==(25,15,15)
    assert (summary['repeatMs'],summary['repeatSecondary'],summary['acrossCut'])==(84340,9,1)
