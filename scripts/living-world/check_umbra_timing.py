"""Verify the closed P13-B receipt. The strict work window and native close differ."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
from collections import Counter
from math import ceil
from statistics import median
from check_queue_audit import reconstruct
from timer_delay import RECORD, decode, verify

def quantiles(xs):
    xs = sorted(xs)
    if not xs:
        return {}
    return dict(n=len(xs), median=round(median(xs),4), p95=round(xs[ceil(.95*len(xs))-1],4),
                p99=round(xs[ceil(.99*len(xs))-1],4), maximum=round(xs[-1],4))


def distribution(records, hz):
    def delta(i,j):
        return quantiles((r[i]-r[j])*1000/hz for r in records if r[i] and r[j])
    def wall(i,j):
        return quantiles((r[i]-r[j])/10000 for r in records if r[i] and r[j])
    return dict(dueScan=wall(1,0), scanSelected=delta(12,11), selectedTry=delta(2,12), lock=delta(3,2),
                placed=delta(16,3), afterPlacement=delta(7,16), selectedStart=delta(7,12),
                dueStart=wall(6,0), service=delta(8,7), reportStart=delta(7,14), reportReturn=delta(17,8))


def inspect(b):
    proof = verify(b, b.get('verified') is not None)
    hz, done, marks, veto = reconstruct(b, False)
    heads, data = decode(b)
    records = list(RECORD.iter_unpack(data))
    terminal = heads[-1]
    def ms(t):
        return round(t*1000/hz,4)
    # Age only for pending work published before this observation. The trace can extend beyond it.
    pending = records[terminal[3]:terminal[2]]
    waiting = [r for r in pending if not r[3]]
    locked = [r for r in pending if r[3]]
    def age(items,col):
        return None if not items else ms(terminal[8]-min(r[col] for r in items))
    active = records[terminal[3]-1]
    final = dict(unstartedAtSample=len(pending), queued=len(locked),
                 oldestSinceEnqueue=age(locked,16), waiting=len(waiting), oldestWait=age(waiting,2),
                 afterMarker=len(records)-terminal[2], activeOrdinal=active[13],
                 activeEntry=active[4], activeAge=ms(terminal[8]-active[7]),
                 overdueAtSample=max(((terminal[9]-r[0])/10000 for r in pending), default=None),
                 pulseBefore=terminal[11])
    # Intervals are grouped by selection ordinal at reporting. Each row counted once.
    split = heads[min(6,len(heads)-1)][2]
    prefix, later = records[:split], records[split:]
    polls = {h[1] for h,m in zip(heads,marks) if m[0]=='pulse' and h[1] <= len(done)}
    heavy = {i for i,n,*_ in done if n >= 500}
    owners = {h[3] for h in heads[1:]}
    def durations(group):
        return quantiles(ms(d[3]-d[2]) for d in group)
    returned = [records[o-1] for o in owners if records[o-1][8]]
    audit = dict(through=ms(terminal[14]-heads[0][6]), queueReport=ms(sum(h[7]-h[6] for h in heads)),
                 header=ms(sum(h[14]-h[8] for h in heads)), queueDone=ms(terminal[13]),
                 selection=ms(sum(r[2]-r[12] for r in records)),
                 insideEnqueue=ms(sum(r[16]-r[3] for r in records if r[16])),
                 dispatch=ms(sum(r[7]-r[14] for r in records if r[7])),
                 result=ms(sum(r[17]-r[8] for r in records if r[17])),
                 pulse=quantiles(ms(r[8]-r[7]) for r in returned))
    complete = dict(slices=len(done), calls=sum(d[1] for d in done), empty=sum(d[1]==0 for d in done),
                    peaks=max(d[1] for d in done), heavy=len(heavy), polls=len(polls),
                    pollHeavy=len(polls & heavy), zeroResidual=True, pulls=sum(b['pullCounts']),
                    inPulses=sum(b['pullCounts'][i-1] for i in polls), duration=durations(done),
                    reportDuration=durations([d for d in done if d[0] in polls]))
    print('Timing', b['index'], proof, complete, final, audit)
    if b['index'] != 1:
        return
    # Independently match each physical FIFO cut. Empty slices must have no dispatched rows.
    count = 0
    for seq, depth, lo, hi in done:
        stop = count + depth
        assert all(r[15] == seq and r[16] <= lo and lo <= r[8] <= hi and r[5] == depth-j-1
                   for j,r in enumerate(records[count:stop]))
        assert stop == len(records) or not records[stop][3] or records[stop][3] >= hi
        count = stop
    assert count == sum(s['incoming'] for s in b['rows']) == 174440
    assert len(polls) == 93 and polls <= heavy and all(b['pullCounts'][i-1] == 797 for i in polls)
    assert len(records)==175536 and proof['queued']==238 and proof['waiting']==1 and proof['returned']==175296
    assert terminal[3] == heads[-2][3] and terminal[4] == heads[-2][4] and terminal[2] == heads[-2][2]+1
    assert all(r[16] <= terminal[8] for r in locked) and waiting[0][2] <= terminal[8]
    # The last pulse before 480 s returned. Use that complete boundary, with no interpolated observations.
    last = heads[-4]
    assert last[2] == last[3] == 174288 and split == 51166
    assert [x['ms'] for x in b['rows'][-4:]] == [479517,484718,484729,485457]
    assert ms(records[last[3]-1][8]-heads[0][6])+b['rows'][0]['ms'] < 480000
    assert active[9] == 6 and terminal[1] == heads[-3][1] == len(done)+1
    assert sum(r[6]>=active[0] for r in records) == 1004
    print('End due to scan, previous bucket bound past due, lock, selected to dispatch (ms)',
          (active[1]-active[0])/1e4, (active[10]-active[0])/1e4, ms(active[3]-active[2]), ms(active[7]-active[12]))
    print('Opening',distribution(prefix,hz),'earlier than first observation',
          sum(r[0] < heads[0][9] for r in prefix))
    normal = later[:last[2]-split]
    print('After pulse 6 through pulse 93',distribution(normal,hz))
    print('Over 1 s at scan by priority',Counter(r[9] for r in normal if r[1]-r[0] > 10**7))
    for p in sorted({r[9] for r in normal}):
        group = [r for r in normal if r[9]==p]
        print('priority',p,'due to scan',quantiles((r[1]-r[0])/1e4 for r in group),
              'after later of due or known bucket bound',quantiles((r[1]-max(r[0],r[10]))/1e4 for r in group))
    for lo,hi in ((7,37),(38,65),(66,92)):
        segment = b['rows'][lo:hi+1]
        ticks = b['ticks'][heads[lo-1][1]:heads[hi][1]]
        print('Loop gaps',lo,hi,quantiles(ms(t) for t in ticks),'throughput',
              sum(s['incoming'] for s in segment)*1000/(segment[-1]['ms']-b['rows'][lo-1]['ms']))



def confirm(d):
    import lab, umbra, umbra_life
    from timer_delay import PINS, ORIGINAL
    from check_umbra import windows
    from check_cycle import samples
    from check_walks import period
    ref = umbra.reference()
    trace = d['umbra']
    assert d['head'] == d['source'] == '3e954133297e4d68baf8695076b2d2652e637ae1'
    assert d['args'] == umbra_life.options(ref, True) and d['args']['periods'] == 1
    assert d['input'] == ref['input'] and d['input']['originalAccounts'] == 0
    assert d['timerDelay']['pins'] == PINS and d['timerSite']['original'] == ORIGINAL
    assert d['timerSite']['instrumented'] == d['coreInputs']['Timer.cs'] == PINS['Timer']
    assert d['pullSite']['observed'] == PINS['pull'] and d['pullSite']['recorder'] == PINS['QueueAudit']
    assert trace['origin'] == umbra.REFERENCE and trace['roster'] == umbra.JOBS and trace['starts'] == 1
    assert d['registryProof']['files'] == 6774 and 'miningCut' not in d and 'nativeGate' not in d
    p = dict(d['probes'])
    assert p.pop('UmbraGuard') == umbra.GUARD and p.pop('QueueAudit') == PINS['QueueAudit']
    assert p['Session'] == PINS['Session'] and p['Town'] == umbra_life.WITNESS
    for key in ('Session','Town'):
        p[key] = trace['LW'+key][0]
    umbra_life.verify_inputs(dict(d, probes=p),ref)
    assert trace['admission']['manifest'] == d['boots'][0]['pair']['manifest']
    assert trace['admission']['files'] == 43 and 2 <= len(d['boots']) <= 3
    last, counts = None, Counter()
    for i,b in enumerate(d['boots']):
        assert b['index'] == i and b['save'] == (i < 2) and b['workSeconds'] == (6,480,8)[i]
        assert b['locked'] == ref['locked'] and b['timed'] and not b['prepared'] and not b['gapCut']
        assert b['openingSkills'] and b['forceCompile'] and all(b[k.lower()] for k in umbra.MODES)
        clean = 'verified' in b
        seen, faults = umbra.evidence(lab,b,clean), windows(b)
        if clean:
            assert b['verified'] == seen and not faults and b['timingProof'] == verify(b,True)
            prior = b.get('skillCuts')
            umbra_life.check_skills(b,d['boots'][i-1] if i else None)
            assert prior == b['skillCuts']
        else:
            assert not d['success'] and i == trace['blockedAt'] and trace['suspect'] and not trace['custodyCredit']
            assert trace['originalIntact'] and list(umbra.alarms(b)) == trace['alarms']
        for field,weight in (('queues',3),('rows',2)):
            for step in (1,3):
                counts[step] += weight * max(0,len(b[field])-4*step)
        print('boot',i,seen,faults)
        points = list(samples(umbra.rows(b)))
        assert period(umbra.rows(b), True)['complete']
        inspect(b)
        if last:
            assert umbra.identity(last) == umbra.identity(points[0])
            assert not any(n for k,n in umbra.difference(last,points[0]).items() if k not in ('outings','resting'))
        last = points[-1]
    assert d['success'] and counts == {1:459,3:419}
    if d['success']:
        assert len(d['boots']) == 3 and trace['coldFiles'] == 66 and trace['workClean']
        assert [b.get('pair',{}).get('sequence') for b in d['boots']] == [1,2,None]
        assert d['boots'][2]['previous'] == d['boots'][0]['pair'] and not d['boots'][2]['writeReturned']
    print('checked windows by stride',dict(counts))


def business(b):
    import umbra
    from check_cycle import samples
    from check_chain import leg, moves, signed
    stream = umbra.rows(b)
    cut = list(samples(stream))[-1]
    gaps = []
    calls = list(moves(stream,gaps,True))
    assert not gaps
    paid = [t for t,ok,*_ in calls if ok]
    refused = [t for t,ok,*_ in calls if not ok]
    dues = Counter(leg(t) for t in paid)
    before = None
    for r in stream:
        if r[1] != 'direct':
            continue
        buyer,seller,item = map(int,r[2:5])
        units,gold = map(int,r[6:8])
        k = (buyer,seller,item,r[5],units,gold)
        if r[8] == 'before':
            assert before is None
            before = (k,r)
        else:
            assert before[0] == k
            if r[8] == 'paid':
                dues[(seller,'Sale',buyer,item,units,gold,0)] += 1
                dues[(buyer,'Listing',seller,item,units,gold,0)] += 1
                print('Peer settlement',before[1],r)
            before = None
    assert before is None
    bills = [r for r in stream if r[1]=='bill']
    assert all(r[5]=='Settled' and r[10]=='0' for r in bills)
    assert dues == Counter((int(r[2]), r[4], *map(int,r[6:11])) for r in bills)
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
            if kind in ('Deposit','Withdrawal'):
                x = gold if kind == 'Deposit' else -gold
                bank -= x
                cash += x
            else:
                cash -= signed(kind,gold)
            assert min(cash,bank)>=0
        assert cash==bank==0
    print('Verified bills',len(bills),'liquid net',results,'total',sum(results.values()),
          'other refusals', Counter((t['id'],t['kind']) for t in refused))
    assert results == {521:16,530:-59,542:-65,547:-67} and len(bills)==38
    assert len(refused)==16 and all(t['kind']=='Training' for t in refused)
    assert not any(int(r[0]) >= 480000 and r[1] in ('bill','made','direct','recipe','swing','cash') for r in stream)


def materials(d):
    import umbra
    from check_cycle import samples, mining
    b = d['boots'][1]
    stream = umbra.rows(b)
    inside = [r for r in stream if int(r[0]) < 480000]
    after = [r for r in stream if int(r[0]) >= 480000]
    assert sum(r[1]=='act' for r in after) == 5
    opening = umbra.frames(d['boots'][2])[0]
    snap = list(samples(inside))[-1]
    assert snap['ms'] == 479501 and len(snap['assets'])==46 and len(snap['lots'])==16
    assert snap['assets']==opening['assets'] and snap['lots']==opening['lots']
    assert not any(v for k,v in umbra.difference(snap,opening).items() if k not in ('resting','outings'))
    m = mining(d)
    assert not m['gaps'] and len(m['tools'])==1
    t = m['tools'][0]
    assert (t['gold'], t['uses'], t['left'], t['misses'],t['earnedReplacement']) == (12,50,22,26,False)
    assert all(s['traced'] for s in m['sales'])
    assert [(s['item'],s['buyer'],s['units'],s['gold'],s['fill'],s['charges'][0]) for s in m['sales']] == [
        (1073760345,65610,10,10,10,6),(1073760370,65610,8,8,8,8),(1073769939,530,10,10,None,8)]
    def events(kind, actor):
        return [r for r in inside if r[1:3]==[kind,str(actor)]]
    assert sum(int(r[5]) for r in events('made',521) if r[4]=='IronIngot') == 37
    assert snap['lots'][1073770174][4] == '9' and snap['assets'][1073768071][5] == '6583'
    assert Counter(r[4] for r in events('recipe',530) if r[3]=='try') == dict(Dagger=3,Leafblade=2,WoodenKiteShield=1)
    assert Counter(r[4] for r in events('recipe',547) if r[3]=='try') == dict(Hammer=12)
    assert Counter(r[4] for r in events('recipe',542) if r[3]=='try') == dict(Skirt=2)
    assert len([r for r in events('made',547) if r[4]=='Hammer' and r[7]=='Sample'])==4
    assert [r[3:7] for r in events('input',530) if int(r[0])>340000] == [
        ['try','1073769939','IronIngot','10'],['end','1073769939','IronIngot','2'],
        ['try','1073769939','IronIngot','2'],['try','1073775345','IronIngot','1']]
    assert [(r[3],r[4],r[7]) for r in events('made',530) if int(r[0])>340000] == [
        ('1073773776','WoodenKiteShield','Craft'),('1073775345','IronIngot','Smelt'),('1073775759','Dagger','Craft')]
    assert [(r[3], r[10], r[11]) for r in events('shelf',530) if r[5]=='1073773776' and r[7]=='WoodenKiteShield'] == [
        ('before','13','13'),('after','13','13')]
    assert any(r[3:10]==['after','Sale','65609','1073773776','-','1','21'] for r in events('cash',530))
    assert snap['lots'][1073775759][2] == 'Server.Items.Dagger'
    assert [r[3:6] for r in events('shop-veto',521)] == [['65610','1073760370','material']]
    listings = [r for r in events('listing',521) if r[11]=='published']
    assert [r[6] for r in listings] == ['1073760370','1073769939','1073770174']
    for lot in listings:
        finish = [r for r in events('listing',521) if r[3]==lot[3] and r[11]=='withdrawn']
        until = int(finish[0][5]) if finish else snap['utc']
        print('Listing',lot[6],'elapsed to closure or last complete in-window census',(until-int(lot[3]))/1e7)
        for actor in (530,547):
            calls = [r for r in events('contact',actor) if r[4]==lot[3] and r[6]=='compare']
            ages = [(int(r[5])-int(r[4]))/1e7 for r in calls]
            assert sum(age>=60 for age in ages)==(2 if actor==530 and lot[6]=='1073769939' else 0)
            print('  comparison ages', actor, ages)
    shelf = [r for r in inside if r[1]=='shelf' and r[4]=='65610' and r[7]=='IronIngot']
    assert len(shelf)%2==0
    balance = 65
    denied = []
    for x,y in zip(shelf[::2],shelf[1::2]):
        assert x[3]=='before' and x[2]==y[2] and x[4:10]==y[4:10] and int(x[10])==balance
        assert x[11:]==y[11:]
        if y[3]=='refused':
            assert x[10]==y[10]
            denied.append((x[0],x[2],balance))
        else:
            assert y[3]=='after'
        balance = int(y[10])
    assert denied==[('88525','530',52)] and balance==61


if __name__ == '__main__':
    assert __debug__ and len(sys.argv)==2
    raw = Path(sys.argv[1]).read_bytes()
    if raw.startswith(b'\x1f\x8b'):
        raw = gzip.decompress(raw)
    assert hashlib.sha256(raw).hexdigest()=='0e8ac2dec8fe4bd8ef64d4ca346030464eed8ff04b0ed9d534b69eb00c801546'
    d = json.loads(raw)
    confirm(d)
    business(d['boots'][1])
    materials(d)
    print('Observed only. Nominal 480 s, actual end report 484.729 s. No extension credit or renewal.')
