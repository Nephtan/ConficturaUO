"""Reconcile paid sellers, their next ordinary decision and carrying time. No simulation or world access."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import gzip
import json

from check_chain import moves
from check_cycle import samples
from check_offers import book
from umbra import rows

root = Path(__file__).resolve().parents[2]
evidence = root / 'docs/living-world/evidence'
crew = (300, 305, 306, 307)


def returns(stream):
    """Link both bills and the physical item. Never infer payment from the public closure reason."""
    for j, paid in enumerate(stream):
        if paid[1] != 'direct' or paid[8] != 'paid' or paid[5] not in ('IronIngot', 'Log'):
            continue
        ms, buyer, seller, item = int(paid[0]), paid[2], paid[3], paid[4]
        before = next(x for x in reversed(stream[:j]) if x[1] == 'direct')
        assert before[2:8] == paid[2:8]
        assert before[8:11] == ['before', 'False', 'True'] and paid[9:11] == ['True', 'False']
        assert int(before[11])-int(paid[11]) == int(paid[12])-int(before[12]) == int(paid[7])
        listing, = [x for x in stream[:j] if x[1:3] == ['listing', seller] and x[6:10] == paid[4:8]
                    and x[10:12] == ['False', 'published']]
        times = set()
        for who, kind, other in ((buyer, 'Listing', seller), (seller, 'Sale', buyer)):
            bill, = [x for x in stream[j:] if x[1:3] == ['bill', who] and x[4:8] == [kind, 'Settled', other, item]]
            assert bill[8:11] == paid[6:8] + ['0']
            times.add(int(bill[11]))
        when, = times
        assert int(listing[3]) + 600000000 <= when < int(listing[4])
        following = [x for x in stream[j+1:] if len(x) >= 4 and x[2] == seller]
        end = next((k for k,x in enumerate(following)
                    if x[1:4] in (['reason', seller, 'finish'], ['notice', seller, 'task'])), None)
        finish = following[end] if end is not None else None
        until = following[:end]
        assert not any(x[1] in ('market', 'cash') for x in until)
        if finish:
            assert finish[1:] == ['reason', seller, 'finish', 'visit']
        decisions = [x for x in until if x[1] == 'purpose']
        task = next((x for x in following if x[1:4] == ['notice', seller, 'task']), None)
        poll = next((x for x in following if x[1] == 'skills' and finish and int(x[0]) >= int(finish[0])), None)
        gap = int(task[0])-int(finish[0]) if task else None
        yield dict(paid=ms, actor=int(seller), units=int(paid[6]), item=int(item), product=paid[5],
                   first=decisions[0][3:6] if decisions else None, last=decisions[-1][3:6] if decisions else None,
                   visit=int(finish[0]) if finish else None, wait=gap, rest=poll[-1] if poll else None)


def group(boot, stream):
    # Keep the recorded end separate from the 480 s comparison. Includes censored work.
    deals = list(returns(stream))
    assert len(deals) == 1
    sale, = deals
    asks, end, clock = book(boot)
    pair = next(a for a in asks if any(x['phase'] == 'paid' for x in a['deals']))
    assert pair['item'] == sale['item']
    later = [a for a in asks if a['owner'] == sale['actor'] and a['posted'] > sale['paid']]
    assert len(later) <= 1
    out = dict(sale=sale, end=end, later=None)
    if later:
        lot, = later
        before = [s for s in samples(stream) if s['ms'] <= lot['posted']]
        material = (str(sale['actor']), str(lot['item']), 'Server.Items.IronIngot',
                    'Smelt', str(lot['units']), '0', str(lot['units']), 'True', 'False')
        start = next(i for i,s in enumerate(before) if s['lots'].get(lot['item']) == material)
        assert all(s['lots'].get(lot['item']) == material for s in before[start:])
        assert before[start]['ms'] < pair['posted'] and lot['item'] != pair['item']
        assert sale['last'][:2] == ['4', 'None'] and sale['rest'] == 'False'
        contacts, tail = {}, {}
        for actor in (530, 547):
            seen = [e for e in lot['events'] if e['stage'] == 'compare' and e['buyer'] == actor]
            assert all(e['clock']-lot['opened'] < 600000000 for e in seen)
            for bucket, late in ((contacts, False), (tail, True)):
                bucket[actor] = [round((e['clock']-lot['opened'])/1e7, 6) for e in seen if (e['ms'] >= 480000) == late]
        assert not lot['deals']
        visible = max(0, min(240, (clock-lot['opened'])/1e7-60))
        out['later'] = dict(held=before[start]['ms'], posted=lot['posted'], item=lot['item'], units=lot['units'],
                            afterMs=lot['posted']-sale['paid'], contacts=contacts, after480=tail,
                            matureToEndSeconds=round(visible, 6), maturityMs=lot['posted']+60000)
    inside = [r for r in stream if int(r[0]) < 480000]
    errors, spent, costs = [], Counter(), Counter()
    for r, ok, change, *_ in moves(inside, errors, True):
        if r['kind'] != 'Training':
            continue
        if ok:
            spent[r['id']] += r['gold']
            assert spent[r['id']] <= 60
        else:
            assert spent[r['id']]+r['gold'] > 60 and change == 0
            costs[r['id']] += 1
    assert not errors and 0 <= clock-int(next(x[3] for x in stream if x[1] == 'stamp')) < 3600*10**7
    out['trainingSpent'], out['unfundedCalls'] = dict(spent), dict(costs)
    return out


def analyse():
    results, focus, inputs = [], {}, {}
    paths = sorted(evidence.glob('lw[1-3][0-9][0-9].json.gz'))
    for path in paths:
        n = int(path.name[2:5])
        if not 120 <= n <= 307:
            continue
        raw = gzip.decompress(path.read_bytes())
        if b'\\tdirect\\t' not in raw or b'\\tpaid\\t' not in raw:
            continue
        data = json.loads(raw)
        if data['args']['probe'] != 'Town' or data['args']['people'] != 4:
            continue
        for b in data['boots']:
            stream = rows(b)
            for case in returns(stream):
                inputs[n] = sha256(raw).hexdigest()
                results.append(dict(case, trial=n, boot=b['index']))
                if n in crew:
                    assert n not in focus
                    focus[n] = group(b, stream)
    assert len(results) == 60 and len(inputs) == 28 and set(focus) == set(crew)
    assert [x['trial'] for x in results if not x['visit']] == [305, 307]
    assert [x['trial'] for x in results if x['wait'] is None] == [155, 267, 305, 307]
    assert all(x['product'] == 'IronIngot' for x in results)
    assert len({(x['trial'], x['boot']) for x in results}) == 45
    assert Counter((x['last'][0], x['wait'] > 40000, x['rest']) for x in results
                   if x['wait'] is not None) == {('3', False, 'False'): 38, ('4', True, 'False'): 18}
    return dict(inputs=inputs, transfers=results, umbra=focus)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    result = analyse()
    receipt = evidence / 'sale-return.json'
    if receipt.is_file():
        assert json.loads(receipt.read_bytes()) == json.loads(json.dumps(result))
    print('Paid iron observations', len(result['transfers']), 'across receipts', len(result['inputs']))
    print('Last fallback', Counter(x['last'][0] if x['last'] else '-' for x in result['transfers']))
    print('Wait seconds by floor', Counter(x['wait']//1000 if x['wait'] else None for x in result['transfers']))
    for i, row in result['umbra'].items():
        print(i, json.dumps(row))
