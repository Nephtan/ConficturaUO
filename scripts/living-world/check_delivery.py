"""Reconstruct witnessed opportunities, including first unsold stock and service cutoffs."""
from collections import Counter
from pathlib import Path
import json
import re
import sys

from check_cycle import samples
from check_offers import book, outcome
from check_scale import read
from check_work_pair import rows
from work_pair import paths


def calendar(boot):
    sales, stop, end = book(boot)
    log = rows(boot)
    result = []
    for raw in sales:
        if raw['owner'] != 521 or raw['product'] != 'IronIngot':
            continue
        a = outcome(raw, stop, end, bool(boot.get('forced')))
        assert raw['expires'] - raw['opened'] == 300 * 10**7
        calls = Counter()
        for _, actor, decision, _, age in a['contacts']:
            if actor == 530 and decision in ('order', 'noorder'):
                calls[('protected/' if age < 60000 else 'open/' if age < 300000 else 'late/') + decision] += 1
        final = [e for e in raw['events'] if e['stage'] in ('terms','absent','withdrawn','expired','unlisted')]
        # Only retain the latest observed clock. No imputed presence during closed time.
        last = final[0]['clock'] if final else end
        horizon = max(0, min(300000, (last - raw['opened']) / 10000))
        assert round(max(0, horizon - 60000), 3) == a['eligibleCeilingMs']
        result.append(dict(opened=a['openedUtc'], item=a['item'], quantity=a['units'], ask=a['gold'],
                           published=a['postedMs'], end=a['end'], final=a['closedMs'], calls=dict(calls),
                           protectedMs=round(min(60000, horizon), 3), ceilingMs=a['eligibleCeilingMs'],
                           payments=int(a['transferHook']), expiry=a['knownExpiry']))
    pubs = [r for r in log if r[1:3] == ['listing', '521'] and r[7] == 'IronIngot' and r[11] == 'published']
    assert [(int(v[3]), int(v[6]), int(v[8]), int(v[9])) for v in pubs] == [
        (o['opened'], o['item'], o['quantity'], o['ask']) for o in result]
    return result


def interruption(b):
    first, restart = calendar(b)
    assert first['expiry'] and restart['end'] == 'restartOrCutoff'
    assert first['item'] == restart['item'] and first['quantity'] == restart['quantity']
    log = rows(b)
    gap = [v for v in log if first['final'] < int(v[0]) < restart['published'] and v[2] == '521']
    # Bound exactly the ordinary delivery phase. Posting itself can quote the same shop again.
    passes = [v for v in gap if v[1] == 'purpose' and v[3:5] == ['1', 'Deliver']]
    assert passes and passes[0][6] == 'False' and all(v[6] == 'True' for v in passes[1:])
    finish, = [v for v in gap if v[1] == 'reason' and v[3:5] == ['alternate', '2']]
    start, stop = int(passes[0][0]), int(finish[0])
    bids = [v for v in gap if v[1]=='bid' and start <= int(v[0]) <= stop]
    assert not any(int(v[8]) for v in bids)
    primary = [v for v in bids if int(v[5]) == first['item']]
    assert len(primary) == len({v[3] for v in primary}) == 24
    assert not any(r[1] in ('swing', 'made', 'merge', 'cash', 'custody') for r in gap)
    before, after = (next(f for f in samples(log) if f['ms'] >= ms) for ms in (first['final'], stop))
    item = first['item']
    assert before['assets'][item] == after['assets'][item] and before['lots'][item] == after['lots'][item]
    assert after['assets'][item][:2] == ('521','pack') and after['lots'][item][3] == 'Smelt'
    assert int(after['lots'][item][4]) == int(after['assets'][item][4]) == first['quantity']
    receipts = b['book']['people']['521']['live']
    assert receipts[-1][7] < after['utc']
    proceeds = 0
    for bill in reversed(receipts):
        if bill[1] not in ('Sale','Recovery'):
            break
        proceeds += bill[5]
    cash, bank = [after['people'][521][k] for k in ('cash','bank')]
    # Observed no housing, all above half float. This is a candidate, not a route or payment.
    assert cash > max(500, proceeds) and not after['people'][521]['ore']
    due = max(cash - 1000, proceeds)
    assert cash - due >= 500
    return dict(index=b['index'], item=item, amount=first['quantity'], first=first['ask'], next=restart['ask'],
                cash=cash, bank=bank, prospectiveDeposit=due, calls=len(passes),
                resumeMs=restart['published']-first['final'], scan=[start, stop], quotes=len(bids),
                remainingMs=restart['ceilingMs'], elapsedMs=first['ceilingMs'], contacts=first['calls'])


def deposits(b):
    moved = 0
    start = None
    for value in b['town']:
        r = value.split('\t')
        if r[1:5] == ['reason', '521', 'bound', 'Bank']:
            start = int(r[0])
            moved = 0
        elif r[1:3] == ['walk','521'] and r[20] == 'True' and r[10:11]+r[14:17] == r[21:25]:
            moved += 1
        elif r[1:5] == ['cash', '521', 'after', 'Deposit']:
            yield (int(r[0])-start, moved)


def histories(cases):
    out = []
    calls = Counter()
    for i in (205, 206, 219):
        for name, trial in paths(cases[i]):
            if name == 'elapsed':
                continue
            for b in trial['boots'][3:5]:
                log = rows(b)
                for v in log:
                    if v[1:3] == ['purpose','521'] and v[4] == 'Deliver':
                        calls[(v[3],v[6])] += 1
                    if v[1:3] in (['swing','521'], ['cash','521']) or v[1]=='direct' and '521' in v[2:4]:
                        raise AssertionError(v)
                summary = interruption(b)
                assert not any(k.startswith('open/') for o in calendar(b) for k in o['calls'])
                out.append((i, name, b['physicalIndex'], summary))
    return out, calls


def work_overlap(previous, b):
    """Ceiling on a smith's usable time, given only observed clock, work limit and posting."""
    before, after = (p['book']['people']['530']['starts'] for p in (previous, b))
    assert after[:len(before)] == before and len(after) <= 12
    assert all(x <= y for x,y in zip(after, after[1:]))
    assert after[0]+7200*10**7 > b['book']['saved']
    results=[]
    for o in calendar(b):
        earliest = o['opened']+60*10**7
        ceiling = round(o['ceilingMs']*10000)
        possible = min(ceiling,max(0,after[11]-earliest)) if len(after)==12 else ceiling
        results.append((o['item'],len(before),len(after), o['quantity'], o['published'], o['ask'], o['ceilingMs'], round(possible/10000,3)))
    return results


def joint_capacity(cases):
    windows = []
    release = []
    for i in (205, 206, 219):
        for name, trial in paths(cases[i]):
            if name == "elapsed":
                continue
            bs = trial["boots"]
            live = bs[4]["book"]["people"]["530"]["starts"]
            assert len(live) == 12
            release.append(live[0] + 7200*10**7 - bs[4]["book"]["saved"])
            attempts = [(j, int(r[0])) for j in range(1,5) for r in rows(bs[j])
                        if r[1:4] == ["recipe","530","try"]]
            assert len(attempts) == 12
            for j in (3,4):
                b = bs[j]
                for v in work_overlap(bs[j-1], b):
                    at = (j, v[4] + 60000)
                    if v[-1]:
                        assert at < attempts[-1] and attempts[-1][0] == j
                        assert abs(attempts[-1][1] - at[1] - v[-1]) < 10
                    else:
                        assert at > attempts[-1]
                    windows.append((i, name, j, v[0], v[-1]))
    assert min(release) > 5200*10**7 and len(windows)==16
    assert [r for r in windows if r[-1]] == [(205, 'control', 3, 1073756210, 17784.552)]
    log = rows(cases[205]["boots"][3])
    held = {1073760218, 1073756208}
    snapshots = [s for s in samples(log) if 56000 <= s["ms"] < 91000]
    assert len(snapshots)==7 and all(
        s["assets"][k][:2] == ("530","pack") and s["assets"][k][3:5] == ("IronIngot","1") and
        s["lots"][k][3] == "Smelt" for k in held for s in snapshots)
    assert not [r for r in log if r[1:3]==["contact","530"] and 73544 < int(r[0]) < 91325 and r[3]=="521"]
    assert [r[3:7] for r in log if r[1:3]==["made","530"] and 73544 < int(r[0]) < 91325 and r[4] == "IronIngot"] == [
        ["1073756376", "IronIngot", "2", "7154"]]
    assert {int(r[4]): int(r[6]) for r in log if r[1:4]==["input","530","try"]} == {
        1073760218:1, 1073756208:1, 1073756376:2}
    return windows


def last_delivery(data):
    """Test the paid exception and work after actual breakage against both physical readbacks."""
    from check_cycle import mining
    from check_provenance import renewal_tickets
    from check_work_pair import verify
    from iron import trace
    from smith_inputs import allocate
    from work_pair import frames

    verify(data)
    bs = data['boots']
    assert data['success'] and len(bs) == 9 and data['args']['fixed_smelt']
    assert bs[2]['pair']['manifest'] == '9F06FDEA5AF87A836B19A85C227D5DAAC0BD056F37AF458A260FD6267DA050F0'
    dates = data['window']
    assert dates['basis']['held'] == [[1073761098, 8]] and len(dates['samples']) == 618
    assert [e-a for a,e in zip(dates['anchor'], dates['samples'][-1])] == [72010009194,7201001,7201000]
    delays = [interruption(bs[j]) for j in (1,3,4)]
    assert [(q['item'], q['resumeMs'], q['prospectiveDeposit']) for q in delays] == [
        (1073760822, 14430, 10), (1073761098, 16635, 20), (1073761098, 16634, 20)]
    assert [q[-1] for j in range(1,5) for q in work_overlap(bs[j-1], bs[j])] == [
        240000,0,113033.455,0,0,0,0,0]
    assert calendar(bs[1])[1]['calls'] == {'protected/order':4}
    paid, blocked = calendar(bs[2])
    assert paid['calls'] == {'open/order':2} and paid['payments'] == 1 and paid['final'] == 191883
    assert paid['item'] == 1073760822 and paid['ask'] == 10
    assert blocked['ask'] == 8 and not blocked['calls'] and blocked['item'] == 1073761098
    changed, = calendar(bs[6])
    assert changed['end'] == 'terms' and not changed['ceilingMs'] and changed['item'] == blocked['item']

    for name, arm in paths(data):
        later = name == 'elapsed'
        life = mining(arm)
        *active, cold = arm['boots']
        records = [b['book']['people']['521'] for b in active]
        assert len(active) == 5 and not renewal_tickets(records, life)
        chain = trace(dict(arm, boots=active))
        smith = allocate(dict(arm, boots=active), chain)
        assert not (life['gaps'] or chain['gaps'] or smith['gaps'])
        tool, = life['tools']
        assert (tool['item'],tool['shop'],tool['gold'],tool['uses']) == (1073757384,65603,12,50)
        assert (tool['left'],tool['misses']) == ((0,56) if later else (36,20))
        sale, = chain['transfers']
        assert (sale['item'],sale['buyer'],sale['units'],sale['gold']) == (paid['item'],530,10,10)
        used = [(r['ms'],r['product'],part['consumed'],r['settlement']['paid'] if r['settlement'] else 0)
                for r in smith['attempts'] for part in r['inputs']
                if part['source']=='peer' and part['item']==sale['item']]
        assert used == [(198979,'WoodenKiteShield',7,21)] + ([(14161,'AssassinSpike',3,0)] if later else [])
        inventory = next(samples(rows(cold)))
        assert inventory['assets'] == frames(active[-1])[1]['assets']
        assert inventory['lots'] == frames(active[-1])[1]['lots']
        # Recombine retained tickets across the real fold. Reverse both wallets independently.
        for actor, finish in [(521,(1010,66) if later else (1008,0)), (530,(890,59) if later else (915,21))]:
            cash, bank = finish
            assert (cash,bank) == tuple(inventory['people'][actor][k] for k in ('cash','bank'))
            bills = {}
            for b in active:
                for r in b['book']['people'][str(actor)]['live']:
                    assert bills.setdefault(r[0],r) == r
            for ticket in range(max(bills),0,-1):
                _, kind, _, _, _, value, tax, _ = bills[ticket]
                assert not tax
                if kind == 'Deposit':
                    cash += value
                    bank -= value
                elif kind in ('Grant','Sale'):
                    cash -= value
                else:
                    assert kind in ('Training','Practice','Listing','Purchase')
                    cash += value
                assert min(cash,bank) >= 0
            assert cash == bank == 0
        if not later:
            assert not any(v[1] in ('cash','made','swing') and v[2]=='521' for b in active[3:] for v in rows(b))
            continue
        count = Counter(v[4] for b in active for v in rows(b) if v[1:3]==['made','521'])
        assert count == dict(IronOre=46,CopperOre=4,CopperIngot=3,IronIngot=46)
        assert sum(r['units'] for r in life['sales']) == sum(r['gold'] for r in life['sales']) == 88
        shop = [r for r in life['sales'] if r['buyer']==65610]
        assert [r['units'] for r in shop] == [10,8,10,10,8,10,10,2,10]
        assert [r['fill'] for r in shop] == [10,0,5,0,0,0,0,0,0]
        assert shop[1]['item'] == blocked['item'] and shop[1]['at'] == (3,31435)
        assert shop[-1]['at'] == (3,274868) and life['statements'][-1]['netEarned'] == 76
        before = frames(bs[2])[1]['assets']
        resale = [v for b in active[3:] for v in rows(b) if v[1:5]==['cash','530','after','Sale']]
        assert len({v[6] for v in resale}) == len(resale) == 7 and sum(int(v[9]) for v in resale) == 38
        assert all(before[int(v[6])][:4] == ('530','bank',v[6],'Dagger') for v in resale)
        assert inventory['assets'][1073756160][:4] == ('530','bank','1073756160','AssassinSpike')
        assert inventory['lots'][1073756260][3:5] == ('Lesson','5')
        assert inventory['assets'][1073759843][5] == '6583'
        def worn(assets):
            return {k:v for k,v in assets.items() if v[:2]==('521','worn')}

        assert len(worn(before)) == 5 and worn(before) == worn(inventory['assets'])
        assert {k: (v[3],int(v[4])) for k,v in inventory['assets'].items() if v[0]=='521' and v[1]!='worn' and v[3]!='Gold'} == {
            1073759843:('CopperOre',1),1073759958:('CopperIngot',6),1073759971:('IronIngot',4)}

    for b in bs[6:8]:
        assert [v[4:] for v in rows(b) if v[1:4]==['retail','65603','Shovel']][-1] == ['5','12']
    after = [v for b in bs[6:8] for v in rows(b) if v[2]=='521' and (b['index']==7 or int(v[0])>274868)]
    assert not any(v[1] in ('cash','made','swing','listing') for v in after)
    selection = Counter((v[3],v[6]) for v in after if v[1]=='purpose' and v[4]=='Deliver')
    assert selection == {('0','False'):17,('0','True'):101,('1','False'):16,('1','True'):96}
    assert not any(v[1]=='purpose' and v[4]=='DiggingTool' for v in after)
    offers = [v for v in after if v[1]=='bid']
    assert all(int(v[8])==0 for v in offers)
    assert Counter(v[6] for v in offers) == dict(CopperOre=784,CopperIngot=784,IronIngot=784)
    assert Counter((v[3],v[5],v[7]) for v in offers if v[9]=='insufficientRoom') == {('65610','1073759971','4'):34}
    # New starts became available. There was no observed open-input buyer for the four.
    for b, size in zip(bs[6:8], (80, 95)):
        held = [t for t in samples(rows(b)) if b['index']==7 or t['ms']>75113]
        assert len(held)==size and b['book']['people']['530']['starts']==[639339217367025194]
        assert all(t['assets'][1073756260][:5]==('530','pack','1073756260','IronIngot','5')
                   and t['lots'][1073756260][3:6]==('Lesson','5','25') for t in held)
        assert not any(v[1:3]==['purpose','530'] and v[4]=='WorkshopSupply' for v in rows(b)
                       if b['index']==7 or int(v[0])>274868)
    return dict(expiries=delays, primary=118, alternate=112, roomChecks=34, sales=88, replenished=15,
                surplus=63, peer=10, earned=76, renewal=False)


def prepared(base):
    primer, wear, travel = [read(base / ('lw%d.json.gz' % i)) for i in (222, 223, 224)]
    for r, size in zip((primer, wear, travel), (12, 7, 5)):
        assert len(r['cases']) == size and set(r['cases']) == set(r['attempts'])
        assert not r['dirty'] and r['data'] == primer['data']
        assert {k:v for k,v in r['deferSale'].items() if k != 'driver'} == {
            k:v for k,v in primer['deferSale'].items() if k != 'driver'}
        assert [k for k,a in r['attempts'].items() if not a['accepted']] == (
            ['WearDemand'] if r is wear else [])

    def fields(case, key):
        line, = [s for s in travel['attempts'][case]['output'] if s.startswith(key+' ')]
        return dict(re.findall(r'(\w+)=([^ ]+)', line))

    for pays, case in enumerate(('ExpiryWalkQuiet', 'ExpiryWalkBuyer')):
        event, result = fields(case, 'events'), fields(case, 'result')
        assert int(fields(case, 'after deposit')['steps']) == 8
        assert (int(event['moves']), int(event['arrivals'])) == (18, 3)
        assert (result['paid'], result['owner'], int(result['units'])) == (
            str(bool(pays)), 'smith' if pays else 'miner', 10)
        assert 60000 <= float(result['ageMs']) < 300000
        assert int(event['stock']) == 1-pays and int(event['bills']) == 4+pays
        assert int(event['cash']) + int(event['bank']) == int(result['seller']) == 998+10*pays
        assert int(result['buyer']) + int(result['seller']) == 998+987

    fixture, shop, charge, final, close = [fields('WearDepletion', key) for key in
                                           ('fixture', 'replacement', 'charged', 'final', 'events')]
    assert shop['stock'] == '2->1' and int(shop['charges']) - int(charge['charges']) == 2
    assert charge['busy'] == 'False' and charge['empty'] == '1' and charge['lots'] == final['lots'] == '2'
    assert int(final['units']) == int(final['paid']) == 4 and int(final['original']) == 10
    assert final['fresh'] not in (fixture['iron'], fixture['copper'])
    start = int(fixture['cash']) + int(fixture['bank'])
    assert start - 12 + int(final['original']) + int(final['paid']) == int(final['wallet'])
    assert int(close['cash']) + int(close['bank']) == int(final['wallet']) == 1078
    return dict(passed=23, cases=24, failed='WearDemand', preparedOnly=True)


def rested(base):
    first, fixed, common, walk = [read(base / ('lw%d.json.gz' % i)) for i in range(226, 230)]
    for k in ('driver', 'stages', 'cases', 'choices', 'data', 'ironAsk', 'ironInputs', 'oreBanks'):
        assert first[k] == fixed[k]
    assert first['deferSale']['logic'] != fixed['deferSale']['logic']
    assert {**first['deferSale'], 'logic':fixed['deferSale']['logic']} == fixed['deferSale']
    for r, size in ((fixed, 3), (common, 12), (walk, 5)):
        assert r['success'] and not r['dirty'] and r['deferSale'] == fixed['deferSale']
        assert len(r['cases']) == size and set(r['attempts']) == set(r['cases'])
        assert all(a['accepted'] for a in r['attempts'].values())
    assert not first['success'] and not first['dirty'] and first['attempts']['ExpiryRestBid']['accepted']

    def fields(run, case, field):
        line, = [s for s in run['attempts'][case]['output'] if s.startswith(field + ' ')]
        return line, dict(re.findall(r'(\w+)=([^ ]+)', line))

    for paid, case in enumerate(('ExpiryRestQuiet', 'ExpiryRestBuyer')):
        assert not first['attempts'][case]['accepted']
        assert not any(s.startswith('return ') for s in first['attempts'][case]['output'])
        for run, rests in ((first, 2), (fixed, 1)):
            line, close = fields(run, case, 'events')
            assert line.count('rest/') == rests and int(close['moves']) == 0
            _, initial = fields(run, case, 'break')
            assert 44 <= int(initial['seconds']) <= 74 and int(initial['uses']) == 37
            assert int(close['cash']) == 988
            assert (int(close['bank']), int(close['bills']), int(close['stock'])) == (
                (2, 4, 1) if run is fixed and paid else (0, 2, 2))
        _, ask = fields(fixed, case, 'return')
        _, result = fields(fixed, case, 'result')
        assert int(ask['asking']) == 2 and ask['bills'] == '2/2'
        assert float(result['ageMs']) >= 60000 and float(result['ageMs']) < 300000
        assert result['paid'] == str(bool(paid)) and int(result['units']) == 10
        assert result['owner'] == ('smith' if paid else 'miner')
        assert int(result['seller']) == 988 + 2*paid and int(result['buyer']) == 987 - 2*paid
        _, trip = fields(walk, case.replace('Rest', 'Walk'), 'events')
        assert (int(trip['moves']), int(trip['arrivals'])) == (17, 2)
    _, remaining = fields(fixed, 'ExpiryRestBuyer', 'remaining')
    assert (int(remaining['quantity']), int(remaining['bank']), int(remaining['liquid'])) == (3, 2, 990)
    for r in (first, fixed):
        _, shop = fields(r, 'ExpiryRestBid', 'events')
        assert tuple(int(shop[k]) for k in ('cash', 'bank', 'bills', 'stock')) == (998, 0, 3, 1)
    return dict(oldFailures=2, controls=20, preparedOnly=True)


def mixed_return(base):
    expiry, work = [read(base / ('lw%d.json.gz' % i)) for i in (232, 233)]
    reference = read(base / 'lw229.json.gz')
    results = {}
    for r, cases in ((expiry, ('WearMixedExpiry','WearMixedBuyer')), (work, ('WearMixedOne','WearMixedTwo'))):
        assert r['success'] and not r['dirty'] and r['data']==reference['data']
        assert r['deferSale']['logic']==reference['deferSale']['logic']
        assert set(r['cases'])==set(r['attempts'])==set(cases)
        for case in cases:
            a = r['attempts'][case]
            assert a['accepted']
            def fields(key):
                line, = [s for s in a['output'] if s.startswith(key+' ')]
                return dict(re.findall(r'(\w+)=([^ ]+)', line))
            load, shop, post, room, visit, final = map(fields, ('fixture','replacement','restored','mixed','visit','events'))
            assert load['unsold']=='4/6/1' and load['iron']==post['posting']
            assert post['units']==post['ask']=='4' and post['protected']=='True' and post['paid']=='0'
            assert room['room']=='2' and room['stock']=='65' and room['copperReference']=='0'
            assert shop['stock']=='2->1' and int(shop['charges'])==50 and visit['bills']=='15/2'
            liquid = int(load['cash']) + int(load['bank']) - 12
            assert liquid==1064
            settled = case!='WearMixedExpiry'
            assert visit['capacity']==visit['waits']==str(settled)
            if settled:
                paid, after = fields('paid'), fields('afterPeer')
                assert 60000 <= float(paid['ageMs']) < 300000 and paid['owner']=='smith'
                assert int(paid['iron'],16)==int(load['iron']) and int(paid['amount'])==4
                assert int(paid['buyer'])==int(after['buyer'])==987-4 and int(paid['seller'])==liquid+4
                assert int(final['bills'])==17 and after['next']=='bound/Mountain'
                liquid += 4
            else:
                after = fields('afterExpiry')
                assert int(after['rest'])==1 and int(after['paid'])==48 and int(after['iron'])==4
                assert int(final['bills'])==16 and not any(s.startswith('paid ') for s in a['output'])
                liquid += 48
            assert (after['copper'],after['fragment'],after['uses'])==('6','1','50')
            assert int(final['cash'])+int(final['bank'])==liquid
            if r is work:
                charged, fresh = fields('yield'), fields('resolution')
                k = cases.index(case)+1
                assert charged['tool']==shop['tool'] and int(charged['charged'])==50-int(fresh['uses'])==k
                assert len(set(charged['ore'].split(',')))==len(set(fresh['born'].split(',')))==k
                assert int(fresh['held'])==2*k and fresh['raw']==fresh['paid']=='0' and fresh['room']=='2'
                assert fresh['action']==('field' if k==1 else 'advertised') and int(fresh['liquid'])==liquid
            results[case]=dict(liquid=liquid, peer=4 if settled else 0, freshPaid=0, preparedOnly=True)
    return results


def guided(data):
    """One prefix, then each physical period in execution order. Never join listings across a restart."""
    from check_work_pair import verify
    from check_cycle import mining
    from check_trade_audit import audit
    assert data['args']['defer_sale'] and data['args']['common']==1
    verify(data)
    result = dict(complete=data['success'], stop=data.get('stop'), cuts=[], arms={})
    for b in data['boots']:
        log = rows(b)
        if not log:
            result['cuts'].append(dict(boot=b['index'], incomplete=True))
            continue
        assert all(v[2]=='0' for v in log if v[1]=='flush')
        f = list(samples(log))
        period = dict(boot=b['index'], mode=b['defer'], write=b['save'], generation=b.get('pair',{}).get('sequence'))
        result['cuts'].append(period)
        if not f:
            period['incomplete'] = True
            continue
        period['start'] = f[0]['utc']
        period['last'] = f[-1]['ms']
        miner = [v for v in log if len(v)>2 and v[2]=='521']
        period['cash'] = [f[-1]['people'][521][key] for key in ('cash','bank')]
        period['tools'] = [(k,v[3],int(v[-1])) for k,v in f[-1]['assets'].items()
                           if v[0]=='521' and v[3] in ('Shovel','Pickaxe')]
        period['cargo'] = [(k,v[2].split('.')[-1],int(v[4])) for k,v in f[-1]['lots'].items() if v[0]=='521']
        period['purpose'] = dict(Counter(v[3]+'/'+v[4] for v in miner if v[1]=='purpose' and v[6]=='False'))
        period['scan'] = [(int(v[0]),v[4]) for v in miner if v[1]=='reason' and v[3]=='sale-choice']
        period['breaks'] = [int(v[0]) for v in miner if v[1]=='reason' and v[3:5]==['finish','work-break']]
        period['allCash'] = {i: p['cash'] + p['bank'] for i, p in f[-1]['people'].items()}
        period['notes'] = [v[3:] for v in miner if v[1]=='defer-note']
        price = [v for v in miner if v[1]=='ask-note' and v[3]=='opening']
        assert len(price)<=1
        if price:
            period['remainingMs'] = round((int(price[0][-1])-f[0]['utc'])/10000,3)
        period['offers'] = ads = calendar(b)
        prices = [v for v in miner if v[1]=='iron-ask']
        assert len(prices)==len(ads)
        for ask, v in zip(ads,prices):
            assert tuple(int(v[i]) for i in (3,4,6,9)) == (ask['item'],ask['quantity'],ask['ask'],ask['opened'])
            ask.update(floor=int(v[5]), personal=int(v[8]))
        period['crafts'] = [int(v[0]) for v in log if v[1:4]==['recipe','530','try']]
        period['charges'] = sum(int(v[4])-int(v[5]) for v in miner if v[1]=='swing')
    if 'workPair' in data:
        for name, trial in paths(data):
            actual = mining(trial)
            trade = audit(trial)
            if trial['success']:
                assert trade['ended'] and trade['unplaced'] == 0 and not actual['gaps']
            result['arms'][name] = dict(gaps=actual['gaps'], saved=actual['saved'], charged=actual.get('charged'),
                                        unplaced=trade['unplaced'], end=(actual.get('statements') or [None])[-1])
            if actual['saved']>=3:
                b = trial['boots'][2]
                by = work_overlap(trial['boots'][1], b)
                ads = result['cuts'][b['physicalIndex']]['offers']
                assert len(ads) == len(by)
                for ad, obs in zip(ads, by):
                    ad['capacityCeilingMs'] = obs[-1]
    return result


def replay(base):
    cases = {i: read(base / ('lw%d.json.gz' % i)) for i in (163, 205, 206, 219, 220, 221)}
    out, calls = histories(cases)
    assert len(out) == 8 and calls == {('1', 'True'):109, ('0', 'False'):16, ('1', 'False'):16}
    assert [(u['amount'],u['prospectiveDeposit']) for _, _, _, u in out[::2]] == [(6,0),(10,10),(5,0),(4,10)]
    assert all(u['calls']==7 and u['elapsedMs']==240000 for _, _, _, u in out)
    assert sum(u['quotes'] for _,_,_,u in out)==240
    assert sum(u['first']!=u['next'] for _,_,_,u in out)==2
    total = round(sum(u['remainingMs'] for _, _, _, u in out),3)
    assert total==107508.056
    costs = [p for i in (205,206,219,220) for b in cases[i]['boots'] for p in deposits(b)]
    assert len(costs)==6 and min(costs)==(17464,38) and max(costs)==(21502,46)
    early, four = [interruption(cases[206]['boots'][i]) for i in (1, 7)]
    assert (early['cash'],early['prospectiveDeposit'],early['quotes'],early['scan']) == (998,10,48,[444213,445431])
    assert (four['cash'],four['prospectiveDeposit'],four['amount'],four['scan']) == (1050,52,4,[413820,415035])
    # Counterexample. Same unsold ten at 2g. A new protected opportunity later paid.
    first, other = cases[163]['boots'][1:3]
    a,b = [o for o in calendar(first) if o['item']==1073760820]
    c, = [o for o in calendar(other) if o['item']==a['item']]
    assert a['expiry'] and b['end']=='restartOrCutoff' and not b['ceilingMs']
    assert c['payments']==1 and c['ceilingMs']==4363.736 and a['ask']==b['ask']==c['ask']==2
    assert c['calls']=={'protected/order':9, 'open/order':1}
    assert list(samples(rows(first)))[-1]['assets']==next(samples(rows(other)))['assets']
    assert not [v for v in rows(other) if v[1:3]==['made','521'] and v[3]=='1073760820' and int(v[0])<=c['final']]
    witness = [(b['index'],o) for b in cases[221]['boots'] for o in calendar(b)]
    return dict(afterWear=last_delivery(cases[221]), smithOpen=joint_capacity(cases), immediate=out, secondMs=total, depositTimesAndMoves=costs, first=early, later=four,
                late=c, current=witness, controls=prepared(base), rest=rested(base), mixed=mixed_return(base))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--choice']:
        assert len(sys.argv) == 3
        print(json.dumps(guided(read(sys.argv[2]))))
        sys.exit(0)
    print(json.dumps(replay(Path(sys.argv[1] if len(sys.argv)>1 else 'docs/living-world/evidence'))))
