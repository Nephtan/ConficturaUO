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


def reject_prepared(data):
    from contextlib import redirect_stdout
    import io
    import check_cost

    path = dict(paths(data))['prepared']
    first = path['boots'][3]
    with redirect_stdout(io.StringIO()):
        assert check_cost.check(path, True)
    # Change exactly one independent witness at a time, retaining the original.
    def reject():
        try:
            with redirect_stdout(io.StringIO()):
                check_cost.check(path, True)
        except AssertionError:
            return
        raise AssertionError("Damaged spend proof was accepted")
    for j, val in ((10, '49'), (11, '30'), (13, '82'), (14, '80'), (12, '750'), (9, '65')):
        original = first['checkout'][5]
        r = original.split('\t')
        assert r[j] != val
        r[j] = val
        first['checkout'][5] = '\t'.join(r)
        reject()
        first['checkout'][5] = original
    idx, = [i for i, x in enumerate(first['town']) if '\tcash\t530\tafter\tTraining\t' in x]
    original = first['town'][idx]
    first['town'][idx] = original.replace('\t892\t', '\t893\t')
    reject()
    first['town'][idx] = original
    total = first['book']['people']['530']['total']['Training']
    total[1] += 1
    reject()
    total[1]-=1
    first['gapCut'] += 1
    reject()
    first['gapCut']-=1
    assert check_cost.prepared_spend(path) == {(3, 5):(0, 0), (3, 6):(0, 0), (3, 14):(18, 0), (3, 21):(36, 0)}
    # Consistent but illegal 61g training spend. Cash, receipt, retained book
    # and cost row now agree. Only the unchanged limit can reject it here.
    for b in path['boots'][3:]:
        for i, v in enumerate(b['town']):
            if '\tbill\t530\t' in v and '\t1073756163\t' in v:
                b['town'][i] = v.replace('\t5\t25\t', '\t5\t61\t')
            if '\tcash\t530\t' in v and '\t1073756163\t' in v:
                b['town'][i] = v.replace('\t5\t25\t', '\t5\t61\t').replace('\t892\t', '\t856\t')
        if 'book' in b:
            b['book']['people']['530']['live'][1][5] = 61
    first['checkout'][5] = first['checkout'][5].replace('Training\t25\t', 'Training\t61\t')
    assert check_cost.prepared_spend(path)[3, 5] == (0, 0)
    reject()
    return 10


def recovered(data):
    """One parcel through expiration, a real alternative, cold recheck, payment and final use."""
    from check_window import orders
    from work_pair import frames
    a, b = data['boots'][1:3]
    assert a['pair'] == b['previous'] and a['pair']['sequence'] == 2 and b['pair']['sequence'] == 3
    ar, br = rows(a), rows(b)
    (first, ) = calendar(a)
    second = calendar(b)[0]
    code = first['item']
    assert (code, first['quantity'], first['ask']) == (1073761492, 8, 8) == (second['item'], second['quantity'], second['ask'])
    assert first['expiry'] and first['ceilingMs'] == 240000 and first['payments'] == 0
    assert second['payments'] == 1 and first['opened']+300*10**7<second['opened']
    assert first['calls'] == {'protected/noorder':2}
    assert second['calls'].get('open/order') == 1
    assert [int(v[8]) for v in ar if v[1:4] == ['ironorder', 'after', '65610']] == [65, 60, 55, 65]
    cuts = frames(a)[-1], frames(b)[0]
    assert cuts[0]['assets'] == cuts[1]['assets'] and cuts[0]['lots'] == cuts[1]['lots']
    assert cuts[0]['assets'][code][:5] == ('521', 'pack', str(code), 'IronIngot', '8')
    locator = str(code)
    notes = []
    for r, stage, finished, repeat in ((ar, 'end', 466242, 471322), (br, 'opening', 28594, 45233)):
        note, = [v for v in r if v[1:5] == ['defer-note', '521', stage, 'work/expired-offer']]
        notes.append(note[4:])
        assert note[5:7] == [locator, '8']
        assert [v[4:] for v in r if v[1:4] == ['defer-match', '521', stage]] == [[locator, 'True']]
        before = [v for v in r if v[1:4] == ['reason', '521', 'sale-choice'] and int(v[0])<=repeat]
        assert [(int(v[0]), v[4]) for v in before[-2:]] == [(finished, 'finished/24'), (repeat, 'repeat/'+locator)]
        start = max(int(v[0]) for v in r if v[1:5] == ['purpose', '521', '1', 'Deliver'] and v[6] == 'False' and int(v[0])<=finished)
        quotes = [v for v in r if v[1:3] == ['bid', '521'] and v[5] == locator and start<=int(v[0])<=finished]
        assert len(quotes) == len({v[3] for v in quotes}) == 24 and all(v[8] == '0' for v in quotes)
    assert notes[0] == notes[1] and int(notes[0][3]) == first['opened']+300*10**7
    assert sum(v[1:3] == ['walk', '521'] and v[20] == 'True' and v[10:11]+v[14:17] == v[21:25]
               for v in ar if int(v[0])>471524) == 27
    deposits = [v for v in br if v[1:5] == ['cash', '521', 'after', 'Deposit']]
    assert [(v[9], v[11], v[12]) for v in deposits[:2]] == [('10', '988', '10'), ('8', '988', '18')]
    assert 45233 < int(deposits[0][0]) < second['published'] < int(deposits[1][0])
    paid = [v for v in br if v[1:5] == ['direct', '530', '521', locator]]
    assert [v[8:] for v in paid] == [['before', 'False', 'True', '925', '988'], ['paid', 'True', 'False', '917', '996']]
    assert all(v[5:8] == ['IronIngot', '8', '8'] for v in paid)
    billed = []
    for actor, kind, host in [('521', 'Sale', 530), ('530', 'Listing', 521)]:
        line, = [v for v in b['book']['people'][actor]['live'] if v[1:4] == [kind, host, code]]
        assert line[4:7] == [8, 8, 0]
        billed.append(line[-1])
    assert billed[0] == billed[1] and 60*10**7 <= billed[0]-second['opened'] < 300*10**7
    calls = [v for v in orders(b, True)['calls'] if v['owner'] == 521 and v['buyer'] == 530 and
             v['opened'] == second['opened'] and v['inWindow']]
    assert len(calls) == 2 and calls[0]['caller'] != 'settlement' and calls[1]['caller'] == 'settlement'
    assert all(x['result'] == 'chosen' and x['decision']['recipe'] == 'WoodenKiteShield' for x in calls)
    stock = [v for v in br if v[1:3] == ['input', '530'] and 155265<=int(v[0])<=156569]
    assert [v[3:7] for v in stock] == [['try', '1073756242', 'IronIngot', '1'], ['try', locator, 'IronIngot', '8'],
                                         ['end', locator, 'IronIngot', '1']]
    assert any(v[1:6] == ['made', '530', '1073756263', 'WoodenKiteShield', '1'] for v in br)
    assert any(v[1:7] == ['cash', '530', 'after', 'Sale', '65609', '1073756263'] and v[9] == '21' for v in br)
    resumed = [v for v in br if v[1:4] == ['swing', '521', '1073758010'] and v[10] == 'False']
    assert resumed and int(resumed[0][0])>int(deposits[1][0]) and resumed[0][4:6] == ['36', '35']
    return dict(item=code, paidAgeMs=(billed[0]-second['opened'])/10000, overlapMs=first['ceilingMs'],
                gapMs = (second['opened']-first['opened'])/10000-300000, recall=True,
                resumedMs = int(resumed[0][0]), usedInShield=7, receipt=21)


def retained_input(data):
    """Contrast the two purchases. A mature decision can have a real supply but no new order."""
    from check_window import orders
    a, b, c, d = [data['boots'][i] for i in (2, 6, 7, 8)]
    early, after, later = [rows(k) for k in (a, b, c)]
    last = list(samples(early))[-1]
    assert [v[4:] for v in early if v[1:4] == ['input', '530', 'try'] and int(v[0]) == 221661] == [
        ['1073761492', 'IronIngot', '1'], ['1073756406', 'IronIngot', '2']]
    assert last['assets'][1073756535][0:5] == ('530', 'bank', '1073756535', 'Dagger', '1')
    assert last['lots'][1073756590][3:7] == ('Smelt', '9', '0', '9')
    assert [v[8] for v in after if v[1:4] == ['ironorder', 'after', '65610']][:2] == ['78', '82']
    assert [v[8:] for v in after if v[1:8] == ['direct', '530', '521', '1073756590', 'IronIngot', '9', '9']] == [
        ['before', 'False', 'True', '892', '992'], ['paid', 'True', 'False', '883', '1001']]
    assert [v[3:7] for v in after if v[1:3] == ['input', '530'] and 108186<=int(v[0])<=109471] == [
        ['try', '1073756590', 'IronIngot', '9'], ['end', '1073756590', 'IronIngot', '1']]
    assert any(v[1:9] == ['made', '530', '1073756383', 'WoodenKiteShield', '1', '7033', 'Craft', '9'] for v in after)
    assert any(v[1:7] == ['cash', '530', 'after', 'Sale', '65610', '1073756383'] and v[9] == '21' for v in after)
    assert [v[4:6] for v in after if v[1:4] == ['swing', '521', '1073758010'] and v[10] == 'False'] == [
        [str(n), str(n-1)] for n in range(28, 15, -1)]
    # All original positions, before and after each comparison. No imputed value or profit.
    offers = [s for boot in (b, c) for s in calendar(boot) if s['item'] == 1073757391]
    assert [(o['quantity'], o['ask'], o['end']) for o in offers] == [
        (10, 10, 'restartOrCutoff'), (10, 10, 'expired'), (10, 10, 'restartOrCutoff')]
    missed = []
    for boot in (b, c):
        survey = list(samples(rows(boot)))
        for call in orders(boot, True)['calls']:
            if call['owner'] != 521 or call['buyer'] != 530 or call['opened'] not in {x['opened'] for x in offers}:
                continue
            assert call['caller'] == 'valuation' and call['steps'] == [('begin', 3), ('basic', 2), ('unmixed', 1)]
            assert call['result'] == 'alreadyHeld'
            if not call['inWindow']:
                continue
            before = [f for f in survey if f['ms']<call['ms']][-1]
            beyond = next(f for f in survey if f['ms']>call['ms'])
            for s in (before, beyond):
                assert s['lots'][1073756590] == ('530', '1073756590', 'Server.Items.IronIngot', 'Listing', '1', '0', '1', 'True', 'False')
                assert s['assets'][1073756543][3:] == ('Tongs', '1', '4027', '0', '18')
                assert s['assets'][1073757391][0:5] == ('521', 'pack', '1073757391', 'IronIngot', '10')
            missed.append((boot['index'], call['ms']))
    assert missed == [(6, 353768), (6, 432898), (7, 130638), (7, 209627)]
    assert len(c['book']['people']['530']['starts']) == 2
    assert [v[0] for v in later if v[1:5] == ['reason', '521', 'finish', 'work-break']] == ['351044']
    cold = next(samples(rows(d)))
    assert cold['assets'] == list(samples(later))[-1]['assets']
    assert cold['assets'][1073758430][0:5] == ('521', 'pack', '1073758430', 'IronIngot', '3')
    assert cold['assets'][1073758010][-1] == '15' and cold['assets'][1073756535][1] == 'bank'
    return dict(held=1073756590, blocked=1073757391, eligibleChecks=missed,
                openMsCeilings = [x['ceilingMs'] for x in offers], remaining=15)


def delayed_customer(data):
    """A paid remnant need not stall the buyer. Separate calls from orders and orders from payment."""
    from check_window import orders
    boot = data['boots'][1]
    log = rows(boot)
    first, second = calendar(boot)[:2]
    assert [(v['item'], v['quantity'], v['ask'], v['payments']) for v in (first, second)] == [
        (1073760884, 9, 9, 1), (1073761151, 10, 10, 1)]
    ages = []
    for offer in (first, second):
        q, code = offer['quantity'], offer['item']
        bill, = [x for x in boot['book']['people']['530']['live'] if x[1:4] == ['Listing', 521, code]]
        sale, = [x for x in boot['book']['people']['521']['live'] if x[1:4] == ['Sale', 530, code]]
        assert sale[4:] == bill[4:] and bill[4:7] == [q, q, 0]
        times = (bill[-1]-offer['opened'])/10000
        assert 60000<=times<300000
        ages.append(times)
        before, after = [v for v in log if v[1:5] == ['direct', '530', '521', str(code)]]
        assert before[8:11] == ['before', 'False', 'True'] and after[8:11] == ['paid', 'True', 'False']
        assert int(before[11])-int(after[11]) == int(after[12])-int(before[12]) == q
    comparisons = [v for v in orders(boot, True)['calls'] if v['owner'] == 521 and v['buyer'] == 530 and
                   v['opened'] == second['opened']]
    assert [(v['caller'], v['inWindow'], v['result']) for v in comparisons] == [
        ('valuation', False, 'alreadyHeld'), ('valuation', True, 'chosen'), ('valuation', True, 'chosen'),
        ('settlement', True, 'chosen')]
    assert comparisons[0]['steps'][-1] == ('unmixed', 1) and comparisons[1]['steps'][-1] == ('unmixed', 0)
    assert comparisons[0]['ms'] < 252444 < 253753 < comparisons[1]['ms']
    assert [r[4:7] for r in log if r[1:4] == ['input', '530', 'try'] and int(r[0]) == 252444] == [
        ['1073760884', 'IronIngot', '1'], ['1073770166', 'IronIngot', '2']]
    assert [r[3:9] for r in log if r[1:3] == ['made', '530'] and 251228<=int(r[0])<=253753] == [
        ['1073770166', 'IronIngot', '2', '7154', 'Lesson', '10'], ['1073770196', 'Dagger', '1', '3922', 'Sample', '0']]
    assert [(x[3], x[4], x[8]) for x in log if x[1:3] == ['made', '530'] and x[3] in ('1073766574', '1073773249')] == [
        ('1073766574', 'WoodenKiteShield', '9'), ('1073773249', 'WoodenKiteShield', '10')]
    assert [x[6] for x in log if x[1:6] == ['cash', '530', 'after', 'Sale', '65609'] and
            x[9] == '21' and int(x[0])<=313785] == ['1073766574', '1073773249']
    deposit, = [x for x in log if x[1:5] == ['cash', '521', 'after', 'Deposit'] and int(x[0]) == 347721]
    assert deposit[9:13] == ['25', '0', '988', '25']
    first_use = next(v for v in log if int(v[0])>347721 and v[1:4] == ['swing', '521', '1073758000'] and v[10] == 'False')
    assert first_use[4:6] == ['37', '36']
    return dict(paidAgeMs=ages, retainedUsedInSample=1, shieldReceipts=42, resumedMs=int(first_use[0]))


def saved_attempt(data):
    """Keep the original reconciliation stop. Distinguish saved assets from a closed recipe."""
    from check_cycle import through_save, follow_miner
    from stock import cuts
    from smith_inputs import allocate
    from iron import trace
    from work_window import replay
    p = through_save(data)
    first, second = p['boots'][1:3]
    assert first['pair'] == second['previous']
    replay(p['boots'][:3])
    previous, current = [b['book']['people']['530']['starts'] for b in (first, second)]
    done = list(samples(rows(first)))[-1]
    cold = next(samples(rows(second)))
    assert done['people'][530]['crafting'] == 'True' and cold['people'][530]['crafting'] == 'False'
    assert done['assets'] == cold['assets'] and done['lots'] == cold['lots']
    assert done['assets'][1073756583][3:] == ('Tongs', '1', '4027', '0', '63')
    assert done['lots'][1073761151][3:7] == ('Listing', '2', '0', '2')
    assert done['lots'][1073777957][3:7] == ('Lesson', '1', '5', '1')
    assert previous == current[:len(previous)]
    starts = []
    for b, at in ((first, 480575), (second, 25345)):
        log = rows(b)
        i, = [j for j, v in enumerate(log) if int(v[0]) == at and v[1:5] == ['recipe', '530', 'try', 'Dagger']]
        lo = [int(v[3]) for v in log[:i] if v[1] == 'stamp'][-1]
        hi = next(int(v[3]) for v in log[i+1:] if v[1] == 'stamp')
        stamp, = [x for x in current if lo<=x<=hi]
        starts.append(stamp)
    assert starts == [previous[-1], current[len(previous)]] and starts[0]<first['book']['saved']<starts[1]
    result = trace(p)
    old = [v for v in result['attempts'] if v['boot'] == 1][-1]
    new = next(v for v in result['attempts'] if v['boot'] == 2)
    assert (old['state'], new['state']) == ('open', 'end') and 'output' not in old
    assert old['tool'] == new['tool'] == 1073756583 and old['startUses'] == new['startUses'] == 63
    assert old['before'] == new['before'] == new['consumed'] == {1073761151:2, 1073777957:1}
    assert new['endUses'] == 62 and new['output'] == 1073756187 and new['after'] == {}
    assert any(v[1:8] == ['made', '530', '1073756187', 'Dagger', '1', '3922', 'Sample'] for v in rows(second))
    assert follow_miner(data) == data['miningCut'] and data['miningCut']['reason'] == 'reconcile'
    assert cuts(p)['gaps'] == [(1, '530', 'open production', ['1073756583'], None),
                              (1, '530', 'no closing input snapshot', 'IronIngot', 3)]
    assert allocate(p)['gaps'] == [(1, 'unresolved production')]
    return dict(cutStarts=len(previous), allStarts=len(current), savedStarts=starts,
                missingClosure = True, usesAtCut=63, usesAfterNewWork=62, restored=3)


def shelf_room(data):
    """A failed peer order and later shop room are different observations."""
    from check_window import orders
    b = data['boots'][2]
    lines = rows(b)
    first, nine, last = calendar(b)
    assert (first['item'], first['payments'], nine['item'], nine['payments']) == (1073776609, 1, 1073777054, 1)
    original = calendar(data['boots'][1])[-1]
    assert original['item'] == first['item'] and original['ceilingMs'] == 0 and original['protectedMs'] == 49833.346
    assert first['opened']-original['opened']<300*10**7 and first['protectedMs'] == 60000
    assert (last['item'], last['quantity'], last['ask'], last['payments']) == (1073777086, 6, 6, 0)
    shop = [v for v in lines if v[1:3] == ['shop', '65610']][0]
    assert shop[5:7] == ['2691', '3267']
    bids = [v for v in lines if v[1:4] == ['bid', '521', '65610'] and v[5] == '1073777086']
    assert [int(v[0]) for v in bids] == [22880, 101103, 217948]
    assert all(v[7:10] == ['6', '0', 'insufficientRoom'] for v in bids)
    assert [(v[0], v[8], v[9]) for v in lines if v[1:4] == ['ironorder', 'after', '65610']] == [
        ('143584', '61', '65'), ('250021', '59', '65')]
    assert 217948 < last['published'] < 250021 < last['published']+60000
    coords = {(int(v[9]), int(v[10])) for v in lines if v[1:3] == ['state', '521'] and int(v[0])>250021}
    assert coords == {(2665, 3253)}
    visit = [p for p in lines if nine['final'] < int(p[0]) < last['published'] and p[2] == '521']
    assert [(p[3], p[4], p[7], p[9], p[10]) for p in visit if p[1] == 'leg'] == [
        ('start', '15', '0', '2687', '3273'), ('arrived', '15', '31', '2665', '3253')]
    steps = [p for p in visit if p[1:4] == ['walk', '521', '15']]
    assert len(steps) == 31 and all(p[20] == 'True' and p[14:17] == p[22:25] for p in steps)
    assert any(p[0] == '212468' and p[1:6] == ['counter', '521', '64475', 'Elementalist', 'browse'] for p in visit)
    assert [p[3:5] for p in visit if p[1] == 'reason'][-2:] == [['sale-choice', 'finished/24'], ['alternate', '2']]
    calls = [v for v in orders(b, True)['calls'] if v['buyer'] == 530 and v['owner'] == 521 and v['opened'] == last['opened']]
    assert [(v['ms'], v['inWindow'], v['result']) for v in calls] == [
        (250020, False, 'alreadyHeld'), (301591, True, 'noPlanAfterEmpty'), (303212, True, 'noPlanAfterEmpty')]
    assert all(v['steps'] == [('begin', 3), ('basic', 3), ('unmixed', 0)] for v in calls[1:])
    assert sum(v[5] for v in b['book']['people']['530']['live'] if v[1] == 'Training') == 60
    assert any(v[1:6] == ['cash', '530', 'refused', 'Training', '65610'] and v[8:10] == ['3', '15'] for v in lines)
    assert any(v[1:6] == ['cash', '530', 'after', 'Practice', '65603'] and v[7:10] == ['Shovel', '1', '12'] for v in lines)
    assert [v[3:6] for v in lines if v[1:3] == ['made', '530'] and v[7] == 'Smelt'] == [
        ['1073758025', 'IronIngot', '2'], ['1073758029', 'IronIngot', '1']]
    assert [v[4:7] for v in lines if v[1:4] == ['input', '530', 'try'] and int(v[0]) == 417600] == [
        ['1073758025', 'IronIngot', '2'], ['1073758029', 'IronIngot', '1']]
    assert any(v[1:8] == ['made', '530', '1073758030', 'Dagger', '1', '3922', 'Craft'] for v in lines)
    assert [v[4:6] for v in lines if v[1:4] == ['swing', '530', '1073757386'] and v[10] == 'False'] == [
        [str(n), str(n-1)] for n in range(50, 40, -1)]
    return dict(postings=1, roomBefore=4, roomLater=6, contact=0, peerComparisons=2,
                cappedSpend = 60, openMsCeiling=last['ceilingMs'])


def market_sites(a, b):
    """Physical postings, not replicated paths. Range is necessary, never sufficient, for the bid."""
    from check_window import orders

    result = Counter()
    for data in (a, b):
        for boot in data['boots']:
            offers = calendar(boot)
            if not offers:
                continue
            log = rows(boot)
            calls = orders(boot, True)['calls']
            for shop, xy in [('65609', ['2685', '3273']), ('65610', ['2691', '3267'])]:
                assert [v[4:7] for v in log if v[1:3] == ['shop', shop]] == [['1', *xy]] * 2
                assert all(v[12:15] == ['1', *xy] for v in log if v[1] == 'counter' and v[3] == shop)
            for ad in offers:
                start, end = ad['published'], ad['final']
                here = [v for v in log if start <= int(v[0]) < end and v[2] == '521']
                (facet, x, y), = {(p[4], int(p[5]), int(p[6])) for p in here if p[1] == 'act'}
                assert facet == '1' and {(p[8], int(p[9]), int(p[10])) for p in here if p[1] == 'state'} == {(facet, x, y)}
                # Together allows at most two tiles on both axes. Include even impassable tiles.
                bounds = []
                for sx, sy in [(2685, 3273), (2691, 3267)]:
                    ranges = [max(abs(px-sx), abs(py-sy)) for px in range(x-2, x+3) for py in range(y-2, y+3)]
                    distance = max(abs(x-sx), abs(y-sy))
                    assert (min(ranges), max(ranges)) == (max(0, distance-2), distance+2)
                    bounds.append((min(ranges), max(ranges)))
                payments = [p for p in log if start <= int(p[0]) <= end and
                            p[1:6] == ['direct', '530', '521', str(ad['item']), 'IronIngot'] and p[8] == 'paid']
                settled = [c for c in calls if c['caller'] == 'settlement' and c['buyer'] == 530 and
                           c['owner'] == 521 and c['opened'] == ad['opened']]
                assert len(payments) == len(settled) == ad['payments']
                if payments:
                    check, = settled
                    assert check['inWindow'] and check['result'] == 'chosen' and check['decision']['recipe'] == 'WoodenKiteShield'
                    assert payments[0][6:8] == [str(ad['quantity']), str(ad['ask'])] and check['ms'] <= int(payments[0][0])
                if ad['item'] == 1073777086:
                    assert (x, y) == (2665, 3253) and bounds == [(18, 22), (24, 28)] and not payments
                    result['outside'] += 1
                else:
                    assert max(hi for lo, hi in bounds) <= 12
                    result['insidePaid' if payments else 'insideUnpaid'] += 1
                    if ad['item'] == 1073757391:
                        assert (x, y) == (2684, 3273) and bounds == [(0, 3), (5, 9)]
    assert result == {'outside': 1, 'insidePaid': 6, 'insideUnpaid': 10}
    return result


def renewal_check(base):
    from hashlib import sha256
    import gzip
    from check_walks import analyze
    from check_work_pair import audit_path, verify
    from check_trade_audit import audit
    from check_cycle import mining, through_save
    from check_provenance import renewal_tickets

    def load(num, digest):
        name = base / ('lw%d.json.gz' % num)
        assert sha256(gzip.decompress(name.read_bytes())).hexdigest() == digest
        m = read(name)
        assert m['source'] == '7b74a44446eca7ac7f577572cd5ec6bc08b8dd0f'
        assert m['dataTree'] == 'e18b28be45cae4ae2166545a12609f943df58495'
        verify(m)
        return m

    a = load(235, '47d1060724cee88c68c3a2248bc9c24e38412d5d882d4b64035142aa416c1db9')
    b = load(236, 'c31ae922cffe3b2fe5223903bc42195b0ff129ec29a3e8cd27412073ed76008a')
    assert a['success'] and not b['success'] and b['failure'] == 'KeyError'
    assert len(a['boots']) == 9 and len(b['boots']) == 3 and 'workPair' not in b
    for k in ['deferSale', 'coldGap', 'ironInputs']:
        assert a[k]['logic'] == b[k]['logic']
    assert {k:v for k, v in a['args'].items() if k != 'label'} == {k:v for k, v in b['args'].items() if k != 'label'}
    result = {}
    for m in (a, b):
        walks = analyze(m)
        assert all(v['complete'] for v in walks)
        n = sum((v['totals'] for v in walks), Counter())
        result[m['args']['label']] = dict(passed=n['passed'], verified=n['verified'])
    for label, p in list(paths(a))+[('stopped', b)]:
        checked = audit_path(p)
        if label == 'stopped':
            assert set(checked['gaps']) == {'stock', 'smith'}
        else:
            assert not checked['gaps'] and not p['boots'][-1]['save']
        t = audit(p)
        assert not t['unplaced']
        ore = [x for w in t['stages'] for x in w['ironOrder']['receipts'] if x['actor'] == 521]
        assert all(x['liquid'] == x['units'] == x['fill'] and x['surplus'] == 0 for x in ore)
        miner = mining(p)
        saved = through_save(p)['boots']
        assert not miner['gaps'] and not renewal_tickets([v['book']['people']['521'] for v in saved], miner)
        tool, = miner['tools']
        assert tool['gold'] == 12 and tool['product'] == 'Shovel'
        end = miner['statements'][-1]
        inputs = checked['consumedBySmith']
        used = Counter()
        paid = 0
        for project in inputs['attempts']:
            peer = sum(v['consumed'] for v in project['inputs'] if v['source'] == 'peer')
            used[project['product']] += peer
            if peer and project['settlement']:
                paid += project['settlement']['paid']
        result[label] = (miner['charged'], tool['misses'], tool['left'], miner['chargesInSales'],
                         sum(x['fill'] for x in ore), inputs['acquired']['peer'], used['WoodenKiteShield'],
                         used['Dagger'], paid, end['cash'], end['bank'], end['netEarned'])
    assert result['control'] == (22, 34, 28, 11, 10, 8, 7, 1, 21, 988, 18, 6)
    assert result['prepared'] == (35, 47, 15, 18, 14, 17, 15, 1, 42, 988, 31, 19)
    assert result['stopped'] == (27, 30, 23, 23, 6, 38, 32, 6, 84, 1007, 25, 32)
    return dict(audit=result, damaged=reject_prepared(a), cold=recovered(a), input=retained_input(a),
                late = delayed_customer(b), interruption=saved_attempt(b), unsold=shelf_room(b),
                sites=market_sites(a, b), safeClosures=1, qualified=0, enrolled=2)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--renewal']:
        assert __debug__ and 2 <= len(sys.argv) <= 3
        print(json.dumps(renewal_check(Path(sys.argv[2] if len(sys.argv) == 3 else 'docs/living-world/evidence'))))
        sys.exit(0)
    if sys.argv[1:2] == ['--choice']:
        assert len(sys.argv) == 3
        print(json.dumps(guided(read(sys.argv[2]))))
        sys.exit(0)
    print(json.dumps(replay(Path(sys.argv[1] if len(sys.argv)>1 else 'docs/living-world/evidence'))))
