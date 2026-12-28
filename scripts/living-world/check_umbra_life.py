"""Registration controls and the closed lw305 record. No launch or reconstructed save."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys

import lab
from check_scale import read
import umbra
import umbra_life as life


def refuse(method, *args):
    try:
        method(*args)
    except (AssertionError, RuntimeError):
        return
    raise AssertionError('Admitted invalid evidence')


def sample():
    lines = []
    for phase in ('opening', 'end'):
        lines.append('0\tstamp\t' + phase + '\t1')
        for i, (job, trade) in enumerate(umbra.CREW):
            body = str(10+i)
            lines.append('\t'.join(['0', 'state', body, phase, 'lw-'+str(i), job, trade]+['0']*25))
            pair = [500,500,0,0,0] if i in (0,1) else [0,0,500,0,0] if i == 2 else [500,0,0,0,500]
            lines.append('\t'.join(['0','opening-skills',body,phase,'1',str(1000-sum(pair)),'1000']))
            lines.append('\t'.join(['0','skills',body,phase,*map(str, pair),'0','False']))
    b = dict(openingSkills=True)
    lab.town_observations(b, Path('.'), lines, [])
    life.check_skills(b, None)
    return b


def controls():
    b = sample()
    life.check_skills(b, b)
    bad = deepcopy(b)
    bad['town'][2] = bad['town'][2].replace('\topening\t1\t','\topening\t0\t')
    refuse(lab.town_observations, dict(openingSkills=True), Path('.'), bad['town'], [])
    refuse(lab.town_observations, {}, Path('.'), b['town'], [])
    for i in (2,5,8,11):
        changed = deepcopy(b)
        changed['town'][i] = changed['town'][i][:-4]+'999'
        refuse(life.check_skills, changed, None)
        refuse(life.check_skills, changed, b)
    changed = deepcopy(b)
    changed['town'][8] = changed['town'][8].replace('\t500\t', '\t499\t')
    refuse(life.check_skills, changed, None)
    for n in range(3):
        assert life.limit({'boots':[{}]*n}) == 3
    parent = dict(sequence=3, manifest='same')
    m = dict(boots=[{}, {}, dict(pair=parent)])
    refuse(life.limit, m)
    m['miningCut'] = {'continue':True, 'parent':dict(parent), 'charges':1, 'tools':1, 'ore':1,
                      'reason':'follow production', 'possibleLink':False, 'problems':0}
    assert life.limit(m) == 5
    for k, v in (('charges',0), ('tools',0), ('ore',0), ('possibleLink',True), ('problems',1),
                 ('parent',dict(sequence=3,manifest='other')), ('reason','check renewal')):
        bad = deepcopy(m)
        bad['miningCut'][k] = v
        refuse(life.limit, bad)
    m['miningCut'].update({'continue':False, 'reason':'check mixed renewal'})
    assert life.limit(m) == 3
    print('Two opening boundaries and reload, 11 altered skill inputs rejected')
    print('G3 cold or continue, missing cut and seven ineligible continuations rejected')


def inspect(d):
    from check_umbra import windows
    ref, trace, reg = umbra.reference(), d['umbra'], d['livelihood']
    assert d['head'] == 'd274a3a286941da97aedba93a0003a9826ce81e0' and trace['starts'] == 1
    assert trace['origin'] == umbra.REFERENCE and trace['roster'] == umbra.JOBS
    assert d['input'] == ref['input'] and d['input']['originalAccounts'] == 0
    assert 'workPair' not in d and 'nativeGate' not in d and 'window' not in d
    assert d['registryProof']['files'] == 6773 and reg['authorized'] == '109c1af1'
    assert trace['StandingSpots'][0] == ref['journey']['StandingSpots'][1]
    assert all(trace[k][1] == v for k, v in umbra.STAGED.items())
    # Undo only the three recorded observation hashes when comparing the pre-observer inputs.
    p = dict(d['probes'])
    assert p.pop('UmbraGuard') == umbra.GUARD and p['Town'] == reg['witness'] == life.WITNESS
    assert p['Session'] == umbra.STAGED['LWSession']
    for k in ('Session','Town'):
        p[k] = trace['LW'+k][0]
    life.verify_inputs(dict(d, probes=p), ref)
    starts = Path(life.__file__).resolve().parents[2] / 'docs/living-world/evidence/starting-skills.json'
    raw = starts.read_bytes().replace(b'\r\n', b'\n')
    assert life.sha256(raw).hexdigest() == reg['reference'] == life.SKILLS
    pins = life.json.loads(raw)
    assert reg['before'] == {**pins['canonicalSHA256'], 'DailyLife.cs':d['workFirst']['DailyLife'][1],
                             'ResidentRegistry.cs':d['coldGap']['ResidentRegistry'][1]}
    assert reg['after'] == {**pins['candidateSHA256'], **life.COMPOSED}
    admission, work = d['boots']
    assert not d['success'] and d['stop'] == 'Growth of queue' and trace['blockedAt'] == 1
    assert trace['suspect'] and not trace['custodyCredit'] and 'miningCut' not in d
    assert trace['originalIntact'] and trace['unchangedOnDisk'] and trace['unchangedLastImage']
    assert trace['admission']['files'] == 43 and trace['admission']['manifest'] == admission['pair']['manifest']
    assert 'pair' not in work and not work['writeReturned'] and all(r['saves']==0 for r in work['rows'])
    counts = Counter()
    for i, boot in enumerate(d['boots']):
        assert boot['index'] == i and boot['save'] and boot['workSeconds'] == (6,480)[i]
        assert not boot['prepared'] and not boot['gapCut'] and boot['termsHeld'] == 2
        assert boot['batchSurplus'] == 10 and boot['openingSkills'] and boot['forceCompile']
        assert boot['locked'] == ref['locked'] and all(boot[k.lower()] for k in umbra.MODES)
        seen = umbra.evidence(lab, boot, not i)
        alarms = windows(boot)
        if i == 0:
            assert seen == boot['verified'] and not alarms
        else:
            assert alarms == [(1,37,'queue',[832,833,835,858,870])]
            assert list(umbra.alarms(boot)) == trace['alarms']
            assert boot['guard'][-1].endswith('\tqueue') and len(boot['rows']) == 38
        for field,weight in (('queues',3),('rows',2)):
            for step in (1,3):
                counts[step] += weight * max(0,len(boot[field])-4*step)
        print('boot',i,seen,alarms)
    assert counts == {1:167,3:127}
    print('Windows by stride',dict(counts),'prior / pulse peak',[(r['peak'],r['queue']) for r in work['rows'][-5:]])
    umbra.mining_generation(d, admission)
    assert not umbra.replay([admission])
    before = dict(admission)
    life.check_skills(before, None)
    assert before['skillCuts'] == admission['skillCuts']
    prev = umbra.frames(admission)[1]
    stream = umbra.rows(work)
    frames = list(life.samples(stream))
    start, cut = frames[0], frames[-1]
    assert umbra.identity(prev) == umbra.identity(start)
    assert umbra.difference(prev, start) == {'lots':0,'assets':0}
    assert [r[2:] for r in umbra.rows(admission) if r[1:2]==['opening-skills'] and r[3]=='opening'] == [
        r[2:] for r in stream if r[1]=='opening-skills']
    assert cut['mark'] == 'pulse' and stream[-1][0:3] == ['191606','flush','0']
    assert not any(r['carry'] for r in work['rows'])
    return stream, cut


def balances(stream, cut):
    from check_chain import leg, moves, signed
    gaps = []
    calls = list(moves(stream,gaps,True))
    assert len(calls)==31 and not gaps
    paid = [t for t,ok,*_ in calls if ok]
    refused = [t for t,ok,*_ in calls if not ok]
    assert len(refused)==10 and all(t['id']==542 and t['kind']=='Training' for t in refused)
    due = Counter(leg(t) for t in paid)
    # Reverse every ticket, including the two sides of the one physical transfer.
    item = 1073760316
    due.update([(521,'Sale',530,item,9,9,0), (530,'Listing',521,item,9,9,0)])
    bills = [r for r in stream if r[1]=='bill']
    assert len(bills)==23 and all(r[5]=='Settled' and r[10]=='0' for r in bills)
    assert due == Counter((int(r[2]), r[4], *map(int,r[6:11])) for r in bills)
    results = {}
    for actor,p in cut['people'].items():
        cash, bank = p['cash'], p['bank']
        for place,value in (('pack',cash),('bank',bank)):
            assert sum(int(v[4]) for v in cut['assets'].values() if v[0:2]==(str(actor),place)
                       and v[3]=='Gold') == value
        rows = [r for r in bills if int(r[2])==actor]
        assert len(rows)==p['receipts'] and [int(r[3]) for r in rows]==list(range(len(rows)))
        assert rows[0][4]=='Grant' and int(rows[0][9])==1000
        results[actor] = cash+bank-1000
        for r in reversed(rows):
            kind, gold = r[4], int(r[9])
            if kind=='Deposit':
                bank -= gold
                cash += gold
            else:
                assert kind != 'Withdrawal'
                cash -= signed(kind,gold)
            assert min(cash,bank)>=0
        assert cash==bank==0
    assert results=={521:7,530:-62,542:-69,547:-27}
    print('Liquid after grants',results,'total',sum(results.values()))
    return calls


def goods(d, stream, cut, calls):
    from ore_inputs import extraction
    from check_offers import book, outcome
    # There is deliberately no closing observation. Trace births only through the last pulse.
    trail = extraction(d,521)
    assert trail['gaps'] == [(1,'missing closing observation')] and not trail['missingLinks']
    swings = [r for r in stream if r[1]=='swing']
    assert len(swings)==31 and sum(r[10]=='True' for r in swings)==17
    tool, = [t for t,ok,*_ in calls if ok and t['kind']=='Purchase']
    assert (tool['product'],tool['uses'],tool['gold'])==('Shovel',50,12)
    left = 50
    for r in swings:
        assert int(r[3])==tool['item'] and int(r[4])==left and r[7]=='Mining'
        left -= int(r[10]=='False')
        assert left==int(r[5]) and r[6]=='False'
    assert int(cut['assets'][tool['item']][7])==left==36
    assert len(trail['ingots'])==11 and len(trail['remainingOre'])==1
    fragment, = trail['remainingOre'].items()
    serial, residue = fragment
    assert cut['assets'][serial][3:6]==('IronOre','1','6583')
    losses = sum(v['lostHalfIngots'] for v in trail['ingots'].values()) + residue['loss']
    assert losses == 17 and 4*(50-left) == 2*19 + 1 + losses
    inventory = {}
    for i,r in enumerate(stream):
        if (1,i) in trail['ingots']:
            v = trail['ingots'][1,i]
            assert v['item'] not in inventory
            inventory[v['item']] = (v['units'],len(v['charged']))
        elif r[1]=='merge' and r[2]=='521':
            keep, n, give, m = map(int,r[3:7])
            amount, born = inventory.pop(give)
            assert inventory[keep][0]==n and amount==m and n+m==int(r[9]) and r[10]=='True'
            inventory[keep] = (n+m,inventory[keep][1]+born)
    assert inventory == {1073760012:(10,6),1073760316:(9,5)}
    iron = [(t['id'],t['item'],delta,room) for t,ok,delta,room,_ in calls if ok and
            t['product']=='IronIngot' and t['counterparty']==65610]
    assert iron[3] == (521,1073760012,10,11)
    assert [v[2] for v in iron] == [-5,-5,-1,10,-1,-1,-1]
    assert [int(r[10]) for r in stream if r[1]=='shelf' and r[4]=='65610' and r[7]=='IronIngot'] == [
        65,65,65,60,60,55,55,54,54,64,64,63,63,62,62,61]
    print('Miner',len(swings),'swings, 14 charges, 17 half units lost, one half held, paid lots',inventory)
    posts, end, clock = book(d['boots'][1])
    post, = posts
    result = outcome(post,end,clock,True)
    assert result['end']=='settled' and result['qualifyingChecks']==[(191104,530)]
    assert post['owner']==521 and post['item']==1073760316 and post['gold']==post['units']==9
    checks = Counter((x['buyer'],x['clock']-post['opened']>=600000000) for x in post['events'] if x['stage']=='compare')
    assert checks == {(530,False):10,(547,False):3,(542,False):6,(530,True):2}
    before, after = post['deals']
    assert (before['phase'],before['bought'],before['sold'],before['left'],before['right'])==('before','False','True',937,998)
    assert (after['phase'],after['bought'],after['sold'],after['left'],after['right'])==('paid','True','False',928,1007)
    assert after['buyer']==530 and cut['assets'][post['item']][:5]==('530','pack','1073760316','IronIngot','9')
    assert cut['lots'][post['item']][3:7]==('Listing','9','9','9')
    assert not any(int(r[0])>after['ms'] and r[1] in ('recipe','input') and r[2]=='530' for r in stream)
    print('One sale. Comparisons by actor and maturity',dict(checks),'last flush after payment',end-after['ms'],'ms')


def practice(stream, cut, calls):
    purchases = {str(t['item']):t for t,ok,*_ in calls if ok and t['kind']=='Training'}
    tools = {str(t['item']):t for t,ok,*_ in calls if ok and t['kind']=='Practice'}
    assert sorted((t['id'],t['product'],t['gold']) for t in tools.values()) == [
        (530,'Tongs',13),(542,'SewingKit',9),(547,'TinkersTools',7)]
    inputs = {r[4]:r for r in stream if r[1]=='input'}
    assert len(inputs)==8 and inputs.keys()==purchases.keys()
    tries, goods, complete = {}, {}, {}
    used = Counter()
    for r in stream:
        if r[1]=='made' and r[7]=='Sample':
            assert r[2] in tries and tries[r[2]][4]==r[4]
            goods[r[3]] = r[4]
        if r[1]!='recipe':
            continue
        actor,tool,item = r[2],r[5],r[7]
        n,t = purchases[item],tools[tool]
        assert n['id']==t['id']==int(actor) and inputs[item][5:]==[n['product'],str(n['units'])]
        if r[3]=='try':
            assert actor not in tries and item not in complete
            assert int(r[9])==n['units'] and int(r[10])==n['gold'] and n['ms']<=int(r[0])
            assert used[tool]+int(r[6])==t['uses']
            tries[actor]=r
        else:
            start=tries.pop(actor)
            assert r[3]=='end' and r[4:6]==start[4:6] and r[7:9]==start[7:9]
            assert r[9]=='0' and int(start[6])-int(r[6])==1
            used[tool]+=1
            complete[item]=int(r[0])
    assert not tries and complete.keys()==purchases.keys()
    assert all(int(cut['assets'][int(k)][7])+used[k]==t['uses'] for k,t in tools.items())
    for actor in (530,542,547):
        pairs = [(t['ms'],complete[k]) for k,t in purchases.items() if t['id']==actor]
        assert len(pairs)==(4 if actor==547 else 2) and all(x[1]<y[0] for x,y in zip(pairs,pairs[1:]))
    assert Counter(goods.values())=={'Leafblade':2,'Skirt':2,'Hammer':2}
    for serial,product in goods.items():
        if product=='Leafblade':
            assert any(ok and t['item']==int(serial) and t['kind']=='Recovery' and t['gold']==5
                       for t,ok,*_ in calls)
        else:
            assert cut['assets'][int(serial)][1]=='bank' and cut['lots'][int(serial)][3]=='Sample'
    print('Training input purchases and full uses',len(complete),'sample products',dict(Counter(goods.values())))


def receipt(path):
    import gzip
    raw = Path(path).read_bytes()
    if raw.startswith(b'\x1f\x8b'):
        raw = gzip.decompress(raw)
    assert life.sha256(raw).hexdigest() == 'a8dc30d13d02ede75d0658dfc32815e7e9424a4589f375702c77ec64c2cacdd2'
    d = read(path)
    stream, cut = inspect(d)
    calls = balances(stream,cut)
    goods(d,stream,cut,calls)
    practice(stream,cut,calls)
    print('STOP preserved. No work save, no renewal or further enrollment.')


if __name__ == '__main__':
    assert __debug__
    if sys.argv[1:] == ['--controls']:
        controls()
    elif len(sys.argv) == 2:
        receipt(sys.argv[1])
    else:
        raise SystemExit('Use --controls or the lw305 receipt path')
