"""Read-only evidence by resident for a Town run. Scale has no item transfer hooks.

Run with --offline or a retained .json[.gz]. Complements the runner's source,
pressure and save checks. Neither a populated roster nor a clean replay awards credit.
"""
from collections import Counter
import json
from pathlib import Path
import sys

from check_chain import cash, direct, fixed, goods, internal, leg, made, moves, signed
from check_cycle import samples
from check_scale import read, row
from check_town import bill, state
from rung_summary import frame


# ResidentRegistry.Create, FieldWork.TimberTrade and CraftChoice.Requested.
roles = {'Miner': ('Miner', '-'), 'Woodcutter': ('Miner', 'Lumberjacking'),
         'blacksmith': ('Crafter', 'Blacksmith'), 'tailor': ('Crafter', 'Tailoring'),
         'carpenter': ('Crafter', 'Carpentry'), 'tinker': ('Crafter', 'Tinkering'),
         'bowyer': ('Crafter', 'Bowcraft')}
roles.update({job: (job, '-') for job in ('Adventurer', 'Merchant', 'Mage', 'Socialite')})


def kit_openings(rows, final, prior, opening):
    """Each new body has one pre-admission observation and one matching settled first ticket."""
    kits = {}
    admissions = set()
    grants = Counter()
    for r in rows:
        if r[1] == 'admission' and r[4] == 'True':
            admissions.add('lw-' + r[2])
        if r[1] == 'bill' and r[4] == 'Grant':
            assert r[3] == '0' and r[5] == 'Settled'
            grants[int(r[2])] += 1
        if r[1] != 'kit-open':
            continue
        k = row('ms event id request gold basis cash bank utc'.split(), r)
        who = k['id']
        assert who in final and who not in kits and k['request'] == final[who]['request']
        assert k['request'] not in admissions and k['utc'] > 0
        assert k['gold'] == 1000 and 0 <= k['basis'] <= 750 and k['bank'] == 0
        assert k['cash'] + k['basis'] == k['gold'], 'opening allocation drift'
        if who in opening:  # Initial boot can take its first snapshot after creation.
            assert all(k[f] == opening[who][f] for f in ('cash', 'bank'))
        kits[who] = k
    assert kits.keys() == final.keys() - prior.keys()
    assert {k['request'] for k in kits.values()} == admissions
    assert grants == Counter(final.keys()), 'missing or repeated grant ticket'
    return kits


def transfers(rows, seen, article, kits=None):
    """Match fresh settled bills to cash and item custody, including both sides of a street sale."""
    bills, matched, result, fresh = Counter(), Counter(), [], []
    pending = None
    for r in rows:
        if r[1] == 'bill':
            ticket = row(bill, r)
            key = ticket['utc'], leg(ticket)
            if ticket['state'] == 'Settled' and key not in seen:
                seen.add(key)
                assert min(ticket['gold'], ticket['units'], ticket['utc']) > 0
                fresh.append(ticket)
                bills[leg(ticket)] += 1
    if kits is not None:
        grants = [t for t in fresh if t['kind'] == 'Grant']
        assert Counter(t['id'] for t in grants) == Counter(kits.keys())
        for t in grants:
            k = kits[t['id']]
            assert t['index'] == 0 and t['utc'] == k['utc']
            assert leg(t) == (k['id'], 'Grant', 0, 0, 1, k['gold'], 0)
            matched[leg(t)] += 1
    for r in rows:
        if r[1] != 'direct':
            continue
        sale = row(direct, r)
        if sale['phase'] == 'before':
            pending = sale
            continue
        assert sale['phase'] == 'paid' and pending and all(
            pending[k] == sale[k] for k in ('buyer', 'seller', 'item', 'product', 'units', 'gold'))
        buyer, seller = sale['buyer'], sale['seller']
        item, units, gold = sale['item'], sale['units'], sale['gold']
        assert buyer != seller and min(item, units, gold) > 0
        assert pending['sold'] == sale['bought'] == 'True' and pending['bought'] == sale['sold'] == 'False'
        assert pending['left'] - sale['left'] == sale['right'] - pending['right'] == gold
        # DirectReceipts.Direct stamps both legs together. A sample returns Recovery.
        debit = buyer, 'Listing', seller, item, units, gold, 0
        credits = [(seller, k, buyer, item, units, gold, 0) for k in ('Sale', 'Recovery')]
        credit, = [k for k in credits if bills[k] > matched[k]]
        assert sorted(t['utc'] for t in fresh if leg(t) == debit) == sorted(
            t['utc'] for t in fresh if leg(t) == credit)
        matched[debit] += 1
        matched[credit] += 1
        if credit[1] == 'Sale':
            result.extend([(buyer, 'peerBuy', item, gold), (seller, 'peerSale', item, gold)])
        pending = None
    faults, bank = [], Counter()
    ends = (row(cash, r) for r in rows if r[1] == 'cash' and r[3] != 'before')
    for (start, paid, *_), end in zip(moves(rows, faults, article), ends, strict=True):
        kind = start['kind']
        if not paid:
            continue
        matched[leg(start)] += 1
        # ShopOrder can also take payment from the bank. Direct rows observe pack transfers.
        bank[start['id']] += end['bank'] - start['bank']
        if kind not in goods | {'Sale', 'Recovery'}:
            continue
        if kind == 'Sale' and start['shop'] == '-':
            # Recital.Collect leaves the instrument with the singer.
            assert start['product'] == end['product'] == 'Lute' and start['held'] == end['held'] == 'True'
            continue
        assert start['shop'] not in ('-', 'IronCounter') and start['counterparty'] > 0
        assert min(start['units'], start['gold'], start['item']) > 0
        if kind in goods:
            assert start['held'] == 'False' and end['held'] == 'True' and end['amount'] == start['units']
        else:
            assert start['held'] == 'True'  # moves checks units removed and liquid change
        if kind in ('Sale', 'Purchase'):
            result.append((start['id'], kind, start['item'], start['gold']))
    assert not faults, faults
    assert matched == bills, (matched-bills, bills-matched)
    return result, fresh, bank


def reconcile(opening, final, fresh, bank, kits=None):
    """TradeBook.Earnings excludes grants and sample recoveries. Bank transfers conserve liquid gold."""
    accounts = {}
    for who, end in final.items():
        start = opening.get(who, Counter())
        losses = {k: end[k] - start[k] for k in ('lost', 'fees', 'forfeited')}
        assert min(losses.values()) >= 0
        own = [t for t in fresh if t['id'] == who]
        gold = Counter()
        for t in own:
            gold[t['kind']] += t['gold']
        before, after = start['cash'] + start['bank'], end['cash'] + end['bank']
        change = sum(signed(k, g) for k, g in gold.items()) - sum(losses.values())
        if kits and who in kits:
            # Only a mid-boot grant adds cash after the opening snapshot.
            change -= kits[who]['gold' if who in opening else 'basis']
        assert before + change == after, ('liquid drift', who, before, change, after)
        # RevivalTerms.Revive withdraws the gold portion of return fees through Banker.
        assert start['bank'] + bank[who] - losses['fees'] == end['bank'], ('bank drift', who)
        accounts[who] = dict(openingLiquid=before, closingLiquid=after, closingBank=end['bank'], losses=losses,
            paidCount=sum(t['kind'] not in internal | {'Grant'} for t in own),
            earnedRevenue=sum(gold[k] for k in ('Sale', 'Spoils', 'Expedition')), goldByKind=gold)
    return accounts


def report(data):
    args = data['args']
    size = args['people']
    summary = dict(trial=args['label'], source=data['source'], requested=size, runnerComplete=data['success'],
                   stop=data.get('stop') or data.get('failure'), windows=[])
    assert 'comparison' not in data, 'Supply one arm at a time'
    if args['probe'] == 'Scale':
        for boot in data['boots']:
            facts, roster, records = frame(data, boot)
            summary['windows'].append(dict(boot=boot['index'], census=facts['latestCensus'],
                terminalRoles=Counter(p['trade'] if p['trade'] != '-' else p['job'] for p in roster.values()) or None,
                visibleBills=Counter(k[2] for k in records.elements() if k[3] == 'Settled'),
                workAndCustody='unobserved'))
        return summary
    assert args['probe'] == 'Town' and 0 < size <= 25
    requests, prior, seen = {}, {}, set()
    assets = None
    for index, boot in enumerate(data['boots']):
        assert boot['index'] == index
        rows = [s.split('\t') for s in boot.get('town', [])]
        opening, final, decisions = {}, {}, Counter()
        for r in rows:
            if r[1] == 'admission' and r[4] == 'True':
                key = 'lw-' + r[2]
                assert key not in requests and 0 <= int(r[2]) < size
                requests[key] = r[3]
            if r[1] == 'state':
                person = row(state, r)
                who, key = person['id'], person['request']
                assert who > 0 and roles[requests[key]] == (person['job'], person['specialty'])
                if person['mark'] in ('opening', 'end'):
                    cut = opening if person['mark'] == 'opening' else final
                    assert who not in cut
                    cut[who] = person
            if r[1] == 'act':
                decisions[int(r[2])] += 1
        window = dict(boot=index, admitted=len(requests), openingRoster=len(opening), endRoster=len(final),
                      observedDecisions=sum(decisions.values()), actorsWithDecision=len(decisions),
                      refused=Counter(r[4] for r in rows if r[1:2] == ['cash'] and r[3] == 'refused'))
        summary['windows'].append(window)
        flush = [r for r in rows if r[1] == 'flush']
        if not flush or flush[-1][-1] != 'True' or boot.get('forced') or boot.get('incomplete'):
            window['missing'] = 'complete observation'
            window['endRoster'] = None
            assert not data['success']
            break
        assert all(r[2] == '0' for r in flush) and sum(int(r[4]) for r in flush) == len(boot['ticks'])
        assert {p['request'] for p in final.values()} == requests.keys() and len(final) == len(requests)
        assert decisions.keys() <= final.keys() and all(decisions[i] == p['trace'] for i, p in final.items())
        if index:
            assert prior.keys() == opening.keys()
            assert all(prior[i][k] == opening[i][k] for i in prior for k in fixed), 'cold state drift'
        assert all(i in final and p['request'] == final[i]['request'] for i, p in opening.items())
        kits = None
        assert ('PersonalKit' in data.get('flow', {})) == ('KitWitness' in data.get('flow', {}))
        if 'PersonalKit' in data.get('flow', {}):
            kits = kit_openings(rows, final, prior, opening)
            window['kitOpenings'] = kits
            window['kitBasis'] = sum(k['basis'] for k in kits.values())
            window['grantCash'] = sum(k['cash'] for k in kits.values())
        else:
            assert not any(r[1] == 'kit-open' for r in rows), 'unregistered kit observation'
        prior = final
        window['roleCounts'] = Counter(requests[p['request']] for p in final.values())
        window['absentRoles'] = sorted(roles.keys() - window['roleCounts'].keys())
        window['zeroDecisions'] = sorted(final.keys() - decisions.keys())
        window['savedPair'] = bool(boot.get('pair'))
        window['coldItems'] = 'unobserved'
        if args.get('cycle'):
            cuts = list(samples(rows))
            assert cuts[0]['mark'] == 'opening' and cuts[-1]['mark'] == 'end'
            if assets is not None:
                assert assets == cuts[0]['assets'], 'cold item drift'
                window['coldItems'] = len(assets)
            assets = cuts[-1]['assets']
        if not args.get('chain') or not {'WorkLots', 'ResidentEconomy', 'StreetOffers'} <= data.get('flow', {}).keys():
            window['missing'] = 'work and transfer hooks'
            continue
        trades, fresh, bank = transfers(rows, seen, data['flow'].get('articleAfterSale', False), kits)
        assert all(t['id'] in final for t in fresh)
        accounts = reconcile(opening, final, fresh, bank, kits)
        window['grants'] = sorted(t['id'] for t in fresh if t['kind'] == 'Grant')
        window['settlements'] = fresh
        window['countsByKind'] = Counter(t['kind'] for t in fresh)
        window['goldByKind'] = sum((a['goldByKind'] for a in accounts.values()), Counter())
        for field in ('openingLiquid', 'closingLiquid', 'closingBank', 'earnedRevenue', 'paidCount'):
            window[field] = sum(a[field] for a in accounts.values())
        if not index:
            window['excluded'] = 'admission'
            continue
        window['observedOnly'] = not window['savedPair']
        window['withoutPaidActivity'] = sorted(i for i, a in accounts.items() if not a['paidCount'])
        work = [row(made, r) for r in rows if r[1] == 'made']
        # WorkLots.Record can also describe a sample, lesson input or acquired stock.
        output = [(x['id'], x['source'], x['item']) for x in work
                  if x['source'] in ('Gather', 'Smelt', 'Craft') and x['packed'] == 'True'
                  and x['units'] > 0 and x['item'] > 0]
        assert all(x[0] in final for x in output)
        window['packedLots'] = Counter(x[1] for x in output)
        window['transfers'] = [dict(actor=i, kind=k, item=item, gold=g) for i, k, item, g in trades]
        window['withoutPackedLotOrTrade'] = sorted(final.keys() - {x[0] for x in output + trades})
        window['byActor'] = {i: dict(accounts[i], role=requests[p['request']], decisions=decisions[i], endFacet=p['facet'],
            lots=Counter(x[1] for x in output if x[0] == i), trades=Counter(t[1] for t in trades if t[0] == i))
            for i, p in final.items()}
    if data['success']:
        assert len(prior) == size and summary['windows']
    return summary


def kit_controls():
    from copy import deepcopy
    trial = dict(args=dict(label='synthetic', people=4, probe='Town', chain=True), success=True,
                 source='synthetic', flow=dict.fromkeys(('WorkLots', 'ResidentEconomy', 'StreetOffers',
                                                          'PersonalKit', 'KitWitness')), boots=[])
    # A pre-clock admission, three staged entrants, one paid restock and a cold reread.
    for boot in range(3):
        lines = []
        def add(*cells):
            lines.append('\t'.join(map(str, (0, *cells))))
        for who, (role, basis) in enumerate((('Mage', 139), ('Adventurer', 76),
                                             ('Socialite', 77), ('Merchant', 0)), 1):
            birth = int(who > 1)
            if boot < birth:
                continue
            key = 'lw-' + str(who-1)
            if boot == birth:
                add('kit-open', who, key, 1000, basis, 1000-basis, 0, who)
                add('admission', who-1, role, True)
            if who == 2 and boot == birth:
                for phase, pack, held in [('before', 924, False), ('after', 920, True)]:
                    add('cash', who, phase, 'Purchase', 88, 77, 'Arrow', 2, 4, 0, pack, 0, 2, held, 0, 'Bowyer')
            for mark in (('opening', 'end') if not birth or boot > birth else ('end',)):
                add('state', who, mark, key, *roles[role], 0, 1, 1, 1, 0, True, 140, 140,
                    20, 920 if who == 2 else 1000-basis, 0, 0, 0, 0, 0, False, False, False,
                    0, 0, 0, 0, 0, 2 if who == 2 else 1, 0)
            add('bill', who, 0, 'Grant', 'Settled', 0, 0, 1, 1000, 0, who)
            if who == 2:
                add('bill', who, 1, 'Purchase', 'Settled', 88, 77, 2, 4, 0, 9)
        add('flush', 0, 1000, 0, True)
        trial['boots'].append(dict(index=boot, town=lines, ticks=[]))
    first, work, cold = report(trial)['windows']
    assert first['openingLiquid'] == first['closingLiquid'] == first['grantCash'] == 861
    assert work['kitBasis'] == 153 and work['grantCash'] == 2847 and work['closingLiquid'] == 3704
    assert work['paidCount'] == 1 and work['earnedRevenue'] == 0 and work['withoutPaidActivity'] == [1, 3, 4]
    assert cold['openingLiquid'] == cold['closingLiquid'] == 3704 and not cold['settlements'] and not cold['kitOpenings']
    for field, value in ((2, 3), (3, 'lw-0'), (4, 999), (5, 75), (6, 1000), (7, 1), (8, 8),
                         (None, 'omit'), (None, 'repeat'), (None, 'replay'), (None, 'bill')):
        bad = deepcopy(trial)
        rows = bad['boots'][1]['town']
        i = next(i for i, line in enumerate(rows) if '\tkit-open\t2\t' in line)
        if field:
            cells = rows[i].split('\t')
            cells[field] = str(value)
            rows[i] = '\t'.join(cells)
        elif value == 'omit':
            rows.pop(i)
        elif value == 'bill':
            rows.insert(i, next(line for line in rows if '\tbill\t2\t0\tGrant\t' in line))
        else:
            bad['boots'][2 if value == 'replay' else 1]['town'].insert(0, rows[i])
        try:
            report(bad)
        except AssertionError:
            continue
        raise AssertionError(('opening substitution accepted', field, value))
    print('Synthetic kit allocations, paid restock, cold replay and 11 negative controls passed.')


def controls():
    # Artificial admission and funding only. No gameplay or capacity inference.
    from copy import deepcopy
    trial = dict(args=dict(label='synthetic', people=25, probe='Town', chain=True), success=True,
                 source='synthetic', flow=dict.fromkeys(('WorkLots', 'ResidentEconomy', 'StreetOffers')), boots=[])
    for index in range(2):
        rows = []
        def add(*cells):
            rows.append('\t'.join(map(str, (0, *cells))))
        for i in range(25 if index else 0):
            who = i + 1
            name = list(roles)[i % len(roles)]
            add('admission', i, name, True)
            for phase, pack in (('before', 0), ('after', 1000)):
                add('cash', who, phase, 'Grant', 0, 0, '-', 1, 1000, 0, pack, 0, 0, False, 0, '-')
            add('made', who, 100+who, 'Hammer', 1, 1, 'Sample', 0, True, 1, 1, 1, 0)
            add('state', who, 'end', 'lw-'+str(i), *roles[name], 0, 1, 1, 1, 0, True, 140, 140,
                20, 1000, 0, 0, 0, 0, 0, False, False, False, 0, 0, 0, 0, 0, 1, 0)
            add('bill', who, 0, 'Grant', 'Settled', 0, 0, 1, 1000, 0, who)
        add('flush', 0, 1000, 0, True)
        trial['boots'].append(dict(index=index, town=rows, ticks=[]))
    windows = report(trial)['windows']
    assert windows[0]['excluded'] == 'admission' and not windows[1]['absentRoles']
    assert len(windows[1]['grants']) == len(windows[1]['withoutPackedLotOrTrade']) == 25
    assert len(windows[1]['withoutPaidActivity']) == 25 and windows[1]['earnedRevenue'] == 0
    assert not windows[1]['transfers'] and not windows[1]['packedLots']
    kit_controls()
    missing = deepcopy(trial)
    del missing['flow']['WorkLots']
    assert report(missing)['windows'][1]['missing'] == 'work and transfer hooks'
    receipts = Path(__file__).resolve().parents[2] / 'docs/living-world/evidence'
    town = read(receipts / 'lw22.json.gz')
    community = read(receipts / 'lw347.json.gz')
    for n, data in [(22, town), (347, community), (44, read(receipts / 'lw44.json.gz'))]:
        result = report(data)
        first = result['windows'][1] if n != 44 else None
        if n == 22:
            assert Counter(t['kind'] for t in first['transfers']) == dict(
                Purchase=6, Sale=1, peerBuy=1, peerSale=1)
            assert first['withoutPackedLotOrTrade'] == [4, 6, 7, 8, 9, 10]
            assert first['withoutPaidActivity'] == [6, 7, 8, 9]
            assert first['earnedRevenue'] == 23 and first['closingLiquid'] == 9565
        if n == 347:
            assert first['countsByKind'] == dict(Grant=4, Purchase=1, Practice=13, Training=6, Recovery=3, Deposit=3)
            assert first['goldByKind'] == dict(Grant=4000, Purchase=25, Practice=77, Training=148, Recovery=14, Deposit=14)
            assert first['paidCount'] == 23 and not first['withoutPaidActivity'] and len(first['transfers']) == 1
            assert first['openingLiquid'] == first['earnedRevenue'] == 0
            assert first['closingLiquid'] == 3764 and first['closingBank'] == 14
            assert result['windows'][2]['earnedRevenue'] == 29 and result['windows'][2]['closingLiquid'] == 3778
            assert result['windows'][-1]['coldItems'] and not result['windows'][-1]['settlements']
        if n == 44:
            assert not result['runnerComplete'] and result['windows'][0]['workAndCustody'] == 'unobserved'
        print('lw'+str(n), 'runner complete', result['runnerComplete'], 'windows', len(result['windows']))
    for tag, field, value, match in (
            ('admission', 3, 'Mage', 'Miner'), ('direct', 9, 'False', 'paid'), ('state', 16, '777', 'opening'),
            ('bill', 5, 'Pending', 'Purchase'), ('bill', 5, 'Pending', 'Practice'), ('bill', 9, '1', 'Training'),
            ('bill', 4, 'Sale', 'Recovery'), ('bill', 5, 'Pending', 'Deposit'), ('state', 16, '888', 'end'),
            ('state', 17, '5', 'end')):
        bad = deepcopy(town if match in ('Miner', 'paid', 'opening', 'Purchase') else community)
        stream = bad['boots'][int(tag != 'admission')]['town']
        i, cells = next((i, s.split('\t')) for i, s in enumerate(stream)
                        if s.split('\t')[1] == tag and match in s.split('\t'))
        if field == 17:  # Preserve total gold while moving one coin across custody.
            assert cells[17] == '4'
            cells[16] = str(int(cells[16])-1)
        cells[field] = value
        stream[i] = '\t'.join(cells)
        try:
            report(bad)
        except AssertionError:
            continue
        raise AssertionError(('substitution accepted', tag, match))
    print('Offline only. Checked setup exclusions, custody, every settled leg and resident balances.')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    path, = sys.argv[1:]
    if path == '--offline':
        controls()
    else:
        result = report(read(path))
        print(json.dumps(result, indent=2))
        sys.exit(int(not result['runnerComplete']))
