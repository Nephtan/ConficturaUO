"""Closed seller follow-through only. No launcher, save access, clock adjustment or promotion."""
from collections import Counter
import sys

import lab
import seller_trial
import umbra
import umbra_life as life
import work_boundary
from check_cycle import samples, mining
from check_offers import book, outcome
from check_scale import read
from check_umbra import windows
from check_umbra_return import balance
from check_walks import period


def registration(d):
    ref = umbra.reference()
    trace = d['umbra']
    assert d['head']==d['source']=='dc3504a2af417338fa381f33b5eb651d16a615e8'
    assert d['input']==ref['input'] and d['input']['originalAccounts']==0
    assert trace['starts']==1 and trace['roster']==umbra.JOBS and trace['origin']==umbra.REFERENCE
    assert not set(d).intersection(('workPair','nativeGate','window','timerDelay'))
    pin = seller_trial.registration(d)
    assert d['livelihood']['reference']==life.SKILLS
    assert d['saleWatch']['recorded']==d['livelihood']['after']['DailyLife.cs']==pin['recorded']
    assert d['workBoundary']['pins']==work_boundary.PINS and d['coreInputs']['Timer.cs']==work_boundary.PINS['Timer']
    assert d['registryProof']['files']==6773
    p = dict(d['probes'])
    assert p.pop('UmbraGuard')==umbra.GUARD and p['Town']==life.WITNESS and p['Session']==work_boundary.PINS['Session']
    for key in ('Session','Town'):
        p[key] = trace['LW'+key][0]
    life.verify_inputs(dict(d, probes=p),ref)
    assert trace['admission']['manifest']==d['boots'][0]['pair']['manifest']
    assert trace['admission']['files']==43 and len(trace['beforeLoad'][0])==43
    return trace


def inspect_boot(d, i):
    b = d['boots'][i]
    assert b['index']==i and b['workSeconds']==(6 if not i else 480)
    assert b['locked']==d['locked'] and not b['prepared'] and not b['gapCut']
    assert b['batchSurplus']==10 and b['openingSkills'] and b['forceCompile'] and b['save']
    assert b['termsHeld']==2 and all(b[k.lower()] for k in umbra.MODES)
    physical = umbra.evidence(lab,b)
    stream = umbra.rows(b)
    assert period(stream,True)['complete']
    counts = {s:sum(k*max(0,len(b[key])-4*s) for key,k in (('rows',2),('queues',3))) for s in (1,3)}
    signals = windows(b)
    assert physical==b['verified'] and not signals and b['writeReturned']
    umbra.mining_generation(d,b)
    trial = dict(b)
    life.check_skills(trial,d['boots'][i-1] if i else None)
    assert trial['skillCuts']==b['skillCuts']
    images = list(samples(stream))
    first,last = images[0],images[-1]
    if i:
        left = umbra.frames(d['boots'][i-1])[1]
        assert umbra.identity(left)==umbra.identity(first)
        assert not any(n for k,n in umbra.difference(left,first).items() if k not in ('outings','resting'))
    print('period',i,physical,'stride 1 and 3',counts,signals)
    return b,stream,last,counts


def listings(b):
    stream = umbra.rows(b)
    notices, ms, utc = book(b)
    sales = []
    for a in notices:
        o = outcome(a,ms,utc)
        actor = str(a['owner'])
        opening = str(a['opened'])
        edges = [(i,r) for i,r in enumerate(stream) if r[1:3]==['reason',actor] and r[3].startswith('delivery-')]
        (at,record), = [(i,r) for i,r in edges if r[3]=='delivery-ad' and r[4].split('/')[-1]==opening]
        trip,opened = record[4].rsplit('/',1)
        assert opened==opening and int(trip.split('/')[-1])>=2
        assert int(record[0])>=a['posted'] and at < a['announcement']
        last = next(r for r in reversed(stream[:at]) if r[1:4]==['reason',actor,'sale-choice'])
        assert last[4]=='finished/24' and int(last[0])<a['posted']
        matched = [(i,r) for i,r in edges if r[3:]==['delivery-sale',record[4]]]
        age = lambda e:(e['clock']-a['opened'])/10**7
        compared = Counter((e['buyer'],'protected' if age(e)<60 else 'open' if age(e)<300 else 'expired')
                           for e in a['events'] if e['stage']=='compare')
        print('offer',b['index'],a['posted'],a['item'],a['units'],a['gold'],trip,o['end'],o['closedMs'],o['eligibleCeilingMs'],
              'checks',dict(compared))
        paid = [x for x in a['deals'] if x['phase']=='paid']
        if not paid:
            assert not matched
            continue
        deal, = paid
        buyer = str(deal['buyer'])
        whom = [str(a[k]) for k in ('item','product','units','gold')]
        j, = [i for i,r in enumerate(stream) if i>at and r[1:9]==['direct',buyer,actor,*whom,'paid']
              and int(r[0])==deal['ms']]
        assert any(e['buyer']==deal['buyer'] and 60<=age(e)<300 and e['stage']=='qualified' for e in a['events'])
        stamps = set()
        for party,kind,other in ((buyer,'Listing',actor),(actor,'Sale',buyer)):
            bill, = [x for x in stream[j:] if x[1:3]==['bill',party] and
                     x[4:11]==[kind,'Settled',other,whom[0],*whom[2:],'0']]
            stamps.add(int(bill[11]))
        stamp, = stamps
        assert a['opened']+600000000<=stamp<a['expires']
        assert any(e['stage']=='qualified' and e['buyer']==deal['buyer'] and e['clock']==stamp
                   for e in a['events'])
        for k,r in matched:
            assert k>j and r[4]==record[4]
        follow = [(i,r) for i,r in enumerate(stream) if i>j and len(r)>3 and r[2]==actor]
        finish = next(((i,r) for i,r in follow if r[1:4]==['reason',actor,'finish']),None)
        task = next(((i,r) for i,r in follow if r[1:4]==['notice',actor,'task']),None)
        used = [(i,r) for i,r in edges if i>j and r[3:]==['delivery-paid',trip]]
        if used:
            (k,_), = matched
            (p,_), = used
            assert j<k<p<finish[0] and finish[1][4]=='delivered' and (not task or finish[0]<task[0])
            assert not any(r[1] in ('cash','market','purpose') for i,r in follow if i<finish[0])
        sales.append((b['index'],deal['ms'],deal['buyer'],a['item'],a['units'],a['gold'],bool(matched),
                      bool(used),int(finish[1][0]) if finish else None,int(task[1][0]) if task else None))
    assert len(sales)==sum(r[1]=='direct' and r[8]=='paid' and r[5] in ('IronIngot','Log') for r in stream)
    assert sum(x[7] for x in sales)==sum(r[1]=='reason' and r[3]=='delivery-paid' for r in stream)
    return sales


def shield(b, sales):
    s = umbra.rows(b)
    traded, = [r for r in sales if r[:4]==(2,201641,530,1073770596)]
    assert traded[4:]==(6,6,True,True,206510,211594)
    inv = list(samples(s))
    paid, = [im for im in inv if im['ms']==206433]
    assert paid['assets'][1073770596][:5]==('530','pack','1073770596','IronIngot','6')
    assert paid['assets'][1073756375][:5]==('530','pack','1073756375','IronIngot','2')
    first = next(i for i,r in enumerate(s) if r[:4]==['208740','recipe','530','try'])
    end = next(i for i,r in enumerate(s[first:], first) if r[1:4]==['recipe','530','end'])
    assert s[first][4:]==['WoodenKiteShield','1073756644','19','1073770596','6','6','6']
    assert s[end][4:]==['WoodenKiteShield','1073756644','18','1073770596','6','0','6']
    items = [r[3:] for r in s if r[1:3]==['input','530'] and 208740<=int(r[0])<=210029]
    assert items==[['try','1073756375','IronIngot','2'],['try','1073770596','IronIngot','6']]
    product, = [r for r in s[first:end] if r[1:3]==['made','530']]
    assert product[3:10]==['1073756387','WoodenKiteShield','1','7033','Craft','6','True']
    assert next(r for r in s[end:] if r[1:3]==['bill','530'])[4:11]==['Sale','Settled','65609','1073756387','1','21','0']
    shelves = [r for r in s[end:] if r[1:3]==['shelf','530'] and r[5]=='1073756387' and r[7]=='WoodenKiteShield']
    assert [(r[3],r[10],r[11]) for r in shelves]==[('before','13','13'),('after','13','13')]
    image = next(im for im in inv if im['ms']>=211191)
    assert any(r[:8]==['201016','made','530','1073756375','IronIngot','2','7154','Smelt'] for r in s)
    assert [r[:5] for r in s if r[1:3]==['purpose','521'] and 206510<int(r[0])<=230736]==[
        ['211594','purpose','521','0','Cash'],['228913','purpose','521','0','Cash'],['230736','purpose','521','0','Mine']]
    later = [r for r in s if r[1:3]==['swing','521']]
    assert all(int(r[0])>230736 and r[3]=='1073757879' for r in later)
    assert sum(int(r[4])-int(r[5]) for r in later)==13
    assert sum(int(r[5]) for r in s if r[1:3]==['made','521'] and r[7]=='Smelt' and int(r[0])>230736)==17
    assert not set(image['assets']) & {1073770596,1073756375,1073756387}


def audit(d):
    z = registration(d)
    assert not d['success'] and d['failure']=='AssertionError' and 'miningCut' not in d
    assert z['blockedAt']==2 and z['originalIntact'] and not z['alarms'] and z['suspect']
    assert z['unchangedLastImage'] and not z['unchangedOnDisk'] and not z['custodyCredit'] and 'coldFiles' not in z
    assert len(d['boots'])==3
    adm,one,two = d['boots']
    assert len(z['beforeLoad'])==2 and z['beforeLoad'][1]==one['savedHashes']
    assert z['finalHashes']==two['savedHashes'] and len(one['savedHashes'])==len(two['savedHashes'])==66
    baseline = life.options(umbra.reference(),bounded=True)
    assert baseline['label']=='lw307' and d['args']==dict(baseline,label='lw311')
    tickets = umbra.replay(d['boots'])
    seen, payments, counts = set(), [], Counter()
    refusals = []
    for i,b in enumerate(d['boots']):
        _,s,last,windows_checked = inspect_boot(d,i)
        counts.update(windows_checked)
        if not i:
            continue
        assert all(int(r[0])<480000 for r in s if r[1] in ('act','direct','cash','swing','recipe'))
        totals,trades,orders = balance(b,seen,(29,34)[i-1])
        assert trades==([] if i==1 else [(530,521,1073770596,'IronIngot',6,6)])
        payments.extend(listings(b))
        passed = [o for o,ok,*_ in orders if ok]
        refusals += [(o['id'],o['kind'],o['gold']) for o,ok,*_ in orders if not ok]
        if i==1:
            assert totals=={521:(988,18),530:(925,10),542:(1000,0),547:(933,0)}
            assert [(r[0],r[8],r[9]) for r in s if r[1:4]==['bid','521','65610'] and
                    r[5]=='1073761270' and 151000<int(r[0])<158000]==[
                        ('152244','0','insufficientRoom'),('157353','8','refillLine')]
            assert any(r[:5]==['155098','shelf','547','after','65610'] and
                       r[7]=='IronIngot' and r[10:12]==['57','65'] for r in s)
            assert [(o['item'],o['units'],o['gold'],delta,space) for o,ok,delta,space,_ in orders
                    if ok and o['kind']=='Sale']==[(1073761111,10,10,10,16),(1073761270,8,8,8,12)]
            assert sum(o['units'] for o in passed if o['kind']=='Training' and o['product']=='IronIngot')==22
        else:
            assert totals=={521:(988,24),530:(919,31),542:(1000,0),547:(933,0)}
            assert [(o['id'],o['kind'],o['gold']) for o in passed if o['kind']!='Deposit']==[(530,'Sale',21)]
        primary = [r for r in s if r[1:3]==['primary','542']]
        assert len(primary)==200 and len({r[4] for r in primary})==25
        assert set(tuple(r[7:]) for r in primary)=={('tool','2','-','0')}
        order = [r[4] for r in primary]
        assert len(set(order[:25]))==25 and order==order[:25]*8
        assert sum(r[1:4]==['reason','521','sale-choice'] and r[4]=='finished/24' for r in s)==2
    assert counts=={1:908,3:828} and seen==set(tickets) and len(tickets)==34
    assert refusals==[(530,'Training',25)]*2
    assert len(payments)==1
    shield(two,payments)
    assert last['assets'][1073756655][3:5]==('IronIngot','10') and last['assets'][1073757361][3:5]==('IronIngot','7')
    assert sum(v[:2]==('530','bank') and v[3]=='Dagger' for v in last['assets'].values())==9
    assert sum(v[:2]==('547','bank') and v[3]=='Hammer' for v in last['assets'].values())==2
    assert len(last['assets'])==44 and len(last['lots'])==16
    asks = book(two)[0]
    a,b = asks
    assert a['item']==1073770596 and a['opened']!=book(one)[0][-1]['opened']
    assert b['item']==1073756655 and b['posted']==306083
    assert not any(r['stage']=='compare' for r in b['events']) and not b['deals']
    for actor in ('530','547'):
        starts = two['book']['people'][actor]['starts']
        assert len(starts)==12 and starts[-1]<b['opened']<last['utc']<starts[0]+7200*10**7
        print(actor,'12th start preceded second lot by',round((b['opened']-starts[-1])/1e7,3),'s')
    miner = mining(d)
    assert not miner['gaps'] and miner['saved']==3 and miner['charged']==30 and miner['chargesInSales']==14
    tool, = miner['tools']
    assert (tool['item'],tool['gold'],tool['uses'],tool['left'])==(1073757879,12,50,20)
    assert not tool['earnedReplacement'] and miner['statements'][-1]['netEarned']==12
    assert [(s['item'],s['units'],s['gold'],s['charges'][0]) for s in miner['sales'] if s['traced']]==[
        (1073761111,10,10,5),(1073761270,8,8,6),(1073770596,6,6,3)]
    print('One handoff',payments[0],'one customer use, no repeat or renewal. No final cold credit.')


if __name__=='__main__':
    assert __debug__ and len(sys.argv)==2
    audit(read(sys.argv[1]))
