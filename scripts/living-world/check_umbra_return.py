"""Cross-save repeat-demand audit. Offline, with no follow-on or filtered outcomes."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

import lab
import umbra
import umbra_life as life
import work_boundary
from check_chain import moves, leg, signed
from check_cycle import samples
from check_scale import read
from check_umbra import windows
from check_walks import period


def registration(d):
    ref = umbra.reference()
    trace = d['umbra']
    assert d['head'] == d['source'] == '58ce5ba2bf44a06deaec217d1c6265920bacdf6f'
    assert d['args'] == life.options(ref, bounded=True)
    assert d['input'] == ref['input'] and d['input']['originalAccounts'] == 0
    assert not set(d).intersection(('workPair','nativeGate','window','timerDelay'))
    assert trace['starts'] == 1 and trace['roster'] == umbra.JOBS and trace['origin'] == umbra.REFERENCE
    proof = d['workBoundary']
    assert proof['study']=='Iron-50' and proof['attempt']==1 and proof['seconds']==480
    assert proof['pins']==work_boundary.PINS and proof['original']==work_boundary.BASE
    assert d['registryProof']['files']==6773 and d['livelihood']['prices']==life.PRICE
    assert d['livelihood']['reference']==life.SKILLS and d['livelihood']['authorized']=='team-Iron-50'
    p = dict(d['probes'])
    assert p.pop('UmbraGuard')==umbra.GUARD and p['Town']==life.WITNESS
    assert p['Session']==work_boundary.PINS['Session'] and d['coreInputs']['Timer.cs']==work_boundary.PINS['Timer']
    for key in ('Session','Town'):
        p[key] = trace['LW'+key][0]
    life.verify_inputs(dict(d, probes=p),ref)
    assert trace['admission']['manifest']==d['boots'][0]['pair']['manifest']
    assert trace['admission']['files']==43 and 2<=len(d['boots'])<=6
    return trace


def closure(d):
    trace = registration(d)
    adm,b = d['boots']
    assert not d['success'] and d['stop']=='Growth of queue' and trace['blockedAt']==1
    assert trace['originalIntact'] and trace['unchangedOnDisk'] and trace['unchangedLastImage']
    assert trace['suspect'] and not trace['custodyCredit'] and 'miningCut' not in d
    assert trace['beforeLoad']==[trace['finalHashes']] and len(trace['finalHashes'])==43
    assert not b['writeReturned'] and not {'pair','boundary','workProof'}.intersection(b)
    assert all(v['saves']==0 for v in b['rows'])
    counts = Counter()
    for i,x in enumerate((adm,b)):
        assert x['index']==i and x['save'] and x['workSeconds']==(6,480)[i]
        assert x['batchSurplus']==10 and x['openingSkills'] and x['forceCompile']
        assert x['locked']==d['locked'] and not x['prepared'] and not x['gapCut']
        assert x['termsHeld']==2 and all(x[k.lower()] for k in umbra.MODES)
        observed = umbra.evidence(lab,x,not i)
        assert period(umbra.rows(x), True)['complete']
        for name,k in (('queues',3),('rows',2)):
            for step in (1,3):
                counts[step] += k*max(0,len(x[name])-4*step)
        if i:
            assert windows(x)==[(3,37,'queue',[832,833,834,838,846])]
            assert list(umbra.alarms(x))==trace['alarms'] and x['guard'][-1].endswith('\tqueue')
        else:
            assert not windows(x) and x['verified']==observed and x['writeReturned']
            umbra.mining_generation(d,x)
            assert not umbra.replay([x])
            temp = dict(x)
            life.check_skills(temp,None)
            assert temp['skillCuts']==x['skillCuts']
        print('Period',i,observed,windows(x))
    assert counts=={1:167,3:127}
    clock = b['rows']
    assert len(clock)==38 and (clock[-1]['kind'],clock[-1]['ms'])==('pulse',190768)
    assert sum(r['incoming'] for r in clock)==103029 and not any(r['carry'] for r in clock)
    totals = [sum(r['incoming'] for r in clock[j-2:j+1]) for j in range(25,38,3)]
    assert totals==[4303,4123,4085,3768,4038]
    print('Windows',dict(counts),'prior three intervals',totals)
    stream = umbra.rows(b)
    frames = list(samples(stream))
    first,last = frames[0],frames[-1]
    left = umbra.frames(adm)[1]
    assert umbra.identity(left)==umbra.identity(first) and umbra.difference(left,first)=={'assets':0,'lots':0}
    assert [r[2:] for r in umbra.rows(adm) if r[1:2]==['opening-skills'] and r[3]=='end'] == [
        [r[2],'end',*r[4:]] for r in stream if r[1]=='opening-skills']
    assert last['mark']=='pulse' and stream[-1][:3]==['190751','flush','0']
    assert len(last['assets'])==32 and len(last['lots'])==5
    return b,stream,last


def balance(b,seen,expected_rows=20):
    stream = umbra.rows(b)
    images = list(samples(stream))
    start,end = images[0],images[-1]
    assert len([r for r in stream if r[1]=='bill'])==expected_rows
    gaps = []
    moveset = list(moves(stream,gaps,True))
    expected = Counter(leg(v) for v,ok,*_ in moveset if ok)
    assert not gaps
    direct = None
    trades = []
    # Independent physical transfer check before matching the two economic tickets.
    for v in stream:
        if v[1]!='direct':
            continue
        if v[8]=='before':
            assert direct is None
            direct = v
            continue
        assert direct[2:8]==v[2:8]
        buyer,seller,serial = map(int,v[2:5])
        count,price = map(int,v[6:8])
        if v[8]=='paid':
            assert direct[9:11]==['False','True'] and v[9:11]==['True','False']
            assert int(direct[11])-int(v[11])==int(v[12])-int(direct[12])==price>0
            expected.update([(buyer,'Listing',seller,serial,count,price,0),
                             (seller,'Sale',buyer,serial,count,price,0)])
            trades.append((buyer,seller,serial,v[5],count,price))
        else:
            assert direct[9:]==v[9:]
        direct = None
    assert direct is None
    actual, totals = Counter(), {}
    bills = defaultdict(list)
    for r in stream:
        if r[1]!='bill':
            continue
        assert r[5]=='Settled'
        key = (r[2],*r[4:])
        if key not in seen:
            seen.add(key)
            actual[(int(r[2]),r[4],*map(int,r[6:11]))] += 1
            bills[int(r[2])].append(r)
    assert expected==actual, (expected-actual,actual-expected)
    for actor,p in end['people'].items():
        cash, bank = p['cash'],p['bank']
        for place,value in (('pack',cash),('bank',bank)):
            assert sum(int(v[4]) for v in end['assets'].values() if v[0:2]==(str(actor),place)
                       and v[3]=='Gold')==value
        totals[actor] = (cash,bank)
        for r in reversed(bills[actor]):
            kind, gold = r[4],int(r[9])
            if kind in ('Deposit','Withdrawal'):
                change = gold if kind=='Deposit' else -gold
                bank -= change
                cash += change
            else:
                cash -= signed(kind,gold)
            assert min(cash,bank)>=0
        p0 = start['people'][actor]
        assert (cash,bank)==(p0['cash'],p0['bank'])
    print('Bills',b['index'],actual.total(),'by actor',dict(totals),'trades',trades)
    return totals,trades,moveset


def market(b, interrupted=False):
    from check_offers import book, outcome
    asks, endms, clock = book(b)
    paid = []
    for a in asks:
        if a['owner']!=521 or a['product']!='IronIngot':
            continue
        events = a['events']
        outcome(a,endms,clock,interrupted)
        checks = Counter()
        payments = [v for v in a['deals'] if v['phase']=='paid']
        for e in events:
            age = e['clock'] - a['opened']
            if e['stage']=='compare':
                checks[(e['buyer'],'protected' if age<600000000 else 'mature' if age<3000000000 else 'expired')] += 1
        assert checks == Counter({(530,'protected'):9,(547,'protected'):1,(530,'mature'):2})
        closure = next((e for e in events if e['stage'] in
                        ('terms','absent','expired','unlisted','withdrawn')),None)
        elapsed = lambda e:round((e['clock']-a['opened'])/1e7,4)
        if payments:
            u, = payments
            assert len([e for e in events if e['stage']=='qualified' and e['buyer']==u['buyer']
                        and 600000000<=e['clock']-a['opened']<3000000000])>=1
            paid.append((u['buyer'],a['item']))
        print('Parcel',b['index'],a['item'],a['units'],a['gold'],a['posted'],
              'last event age',max(elapsed(e) for e in events),
              'paid' if payments else closure['stage'] if closure else 'cut',
              'checks',dict(checks))
    return paid


def chain(d):
    from ore_inputs import extraction
    b,s,final = closure(d)
    seen = set()
    totals,deals,calls = balance(b,seen)
    assert totals=={521:(1008,0),530:(915,5),542:(1000,0),547:(968,0)}
    assert len(seen)==20 and sum(v+w for v,w in totals.values())==3896
    assert [(t['id'],t['kind'],t['gold']) for t,ok,*_ in calls if not ok]==[(530,'Training',25)]
    assert [(t['item'],t['gold'],delta,room) for t,ok,delta,room,_ in calls
            if ok and t['kind']=='Sale']==[(1073759572,10,10,14)]
    assert deals==[(530,521,1073759942,'IronIngot',10,10)]
    assert market(b,True)==[(530,1073759942)]
    assert [(r[3],r[10]) for r in s if r[1]=='shelf' and r[7]=='IronIngot' and r[3]!='before']==[
        ('after','65'),('after','60'),('after','55'),('refused','55'),('after','54'),('after','53'),
        ('after','52'),('after','51'),('after','61'),('after','60')]
    trace = extraction(d,521)
    assert trace['gaps']==[(1,'missing closing observation')]
    def events(tag,who):
        return [r for r in s if r[1]==tag and r[2]==str(who)]
    material = {}
    for i,r in enumerate(s):
        if r[2]!='521':
            continue
        if r[1]=='made' and r[7]=='Smelt':
            y = trace['ingots'][1,i]
            assert y['item']==int(r[3]) and r[4]=='IronIngot' and y['units']==int(r[5])
            material[r[3]] = [int(r[5]),list(y['charged'])]
        if r[1]=='merge':
            dst,src = material[r[3]],material.pop(r[5])
            assert (dst[0],src[0])==(int(r[4]),int(r[6])) and r[10]=='True'
            dst[0] += src[0]
            dst[1] += src[1]
            assert dst[0]==int(r[9])
    assert {k:(n,len(charges)) for k,(n,charges) in material.items()}=={
        '1073759572':(10,7),'1073759942':(10,6)}
    (serial,raw), = trace['remainingOre'].items()
    assert (serial,raw['n'],raw['art'],raw['loss'])==(1073759450,1,6583,3)
    assert final['assets'][serial][3:6]==('IronOre','1','6583')
    assert sum(x['lostHalfIngots'] for x in trace['ingots'].values())==12
    used = [q for _,charges in material.values() for q in charges]+raw['charged']
    assert len(used)==len({q[1] for q in used})==14 and {q[2] for q in used}=={1073756584}
    assert len(events('swing',521))==20 and int(final['assets'][1073756584][7])==36
    assert [r[3:] for r in events('input',530) if r[4]=='1073759942']==[
        ['try','1073759942','IronIngot','10'],['end','1073759942','IronIngot','2']]
    assert [r[3:7] for r in events('recipe',530)[-2:]]==[
        ['try','WoodenKiteShield','1073756362','70'],['end','WoodenKiteShield','1073756362','69']]
    assert final['assets'][1073766012][:5]==('530','pack','1073766012','WoodenKiteShield','1')
    assert final['assets'][1073759942][:5]==('530','pack','1073759942','IronIngot','2')
    assert len(events('recipe',547))==10 and len(events('made',547))==7
    assert all(final['assets'][k][0:2]==('547','bank') for k in (1073760260,1073762648))
    limits = [r[4] for r in events('reason',542) if r[3]=='preview-work' and ':limit:' in r[4]]
    assert len(events('primary',542))==50 and len(limits)==14 and limits[:7]==limits[7:]
    print('One supplied shield, held. No repeated order, replacement, work save or renewal credit.')


if __name__=='__main__':
    assert __debug__ and len(sys.argv)==2
    chain(read(Path(sys.argv[1])))
