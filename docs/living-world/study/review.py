"""Independent left join, offline contrasts and omission controls for the three final receipts."""
import hashlib,json,math
from pathlib import Path
from collections import Counter
base=Path(__file__).resolve().parent
keys='transfer forced low stay idle interrupt poison stock cloth empty hungry'.split()
def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
def percentile(values,q):
    return sorted(values)[math.ceil(len(values)*q)-1]
def census(rows):
    return {k:[x for x in rows if x[1]==k] for k in keys}
def missing(groups):
    return [k for k,g in groups.items() if not any(x[2]=='decision' for x in g)]
reference={}
for case in ['r1','n1','d1']:
    path=base/(case+'.json')
    data=json.loads(path.read_text())
    print(case,digest(path))
    assert data['probe']==digest(base/'Cohort.cs.txt') and data['runner']==digest(base/'run.py')
    assert data['released'] and data['closed']=='shutdown'
    rows=[s.split('\t') for s in data['rows']]
    assert rows[-1][0]=='summary' and rows[-1][1]=='11' and rows[-1][-2:]==['0','0']
    groups=census(rows[:-1])
    assert sum(map(len,groups.values()))==len(rows)-1
    print('summary',rows[-1],'stalls',sum('STALL:' in l for l in data['log']))
    total=Counter()
    detected=set()
    recovered=0
    hp=0
    for k,g in groups.items():
        c=Counter(x[2] for x in g)
        assert c['need']==c['open']==c['end']==1 and c['sample']==int(rows[-1][2])
        a,b=g[0],g[-1]
        assert a[2]=='need' and b[2]=='end' and int(a[3])<int(a[9])
        assert all(x[7]=='True' for x in g if len(x)==23)
        initial={i:a[i] for i in range(3,23) if i!=5}
        ref=reference.setdefault(k,initial)
        differences={i:v for i,v in initial.items() if ref[i]!=v}
        samples=[x for x in g if x[2] in ('open','sample','end')]
        transitions=[int(y[0])-int(a[0]) for x,y in zip(samples,samples[1:]) if x[6]=='False' and y[6]=='True']
        if transitions: detected.add(k)
        recovered+=int(b[3]==b[9])
        if k=='transfer':
            intervals=[int(y[0])-int(x[0]) for x,y in zip(samples,samples[1:])]
            print('sample gaps ms p50 p95 p99 max',*[percentile(intervals,q) for q in (.5,.95,.99,1)])
            print('transfer snapshots',[(x[2],x[4],x[6],x[20]) for x in g if x[2] in ('prejoin','join','preleave','leave')])
        if k=='stay':
            assert all(x[15]=='Stay' and x[21:]==['True','True'] for x in samples)
        if k=='poison':
            print('poison first clear',next((x[0] for x in samples if x[8]=='False'),None))
        if k=='idle': assert all(x[13]=='False' for x in samples)
        if k in ('cloth','empty','hungry'): assert any(x[2:] == ['threat','True'] for x in g)
        effects=[int(y[3])-int(x[3]) for x,y in zip(g,g[1:]) if x[2]=='before' and y[2]=='after']
        assert len(effects)==c['before']==c['after'] and all(n>0 for n in effects)
        hp+=sum(effects)
        if data['arm']=='recording':
            assert len(transitions)==c['registered']+c['direct']
            assert not (c['direct'] and a[14]!='OmniAI')
        total.update(c)
        print(k,'start deltas',differences,'HP',a[3],b[3],'cloth',a[12],b[12],'detected ms',transitions,
              'events',*[c[n] for n in ('decision','consider','road','direct','registered')],'restored',effects)
    print('detected',sorted(detected),'full',recovered,'hook HP',hp)
    if data['arm']=='recording':
        print('counts',dict(total),'no decision',missing(groups))
        # Adversarial copy only. Simulate a fully missing controller and one absent end observation.
        masked=census([x for x in rows if not (x[1]=='forced' and x[2]=='decision')])
        assert set(missing(masked))==set(missing(groups))|{'forced'}
        incomplete=census([x for x in rows if not (x[1]=='empty' and x[2]=='end')])
        assert [k for k,g in incomplete.items() if not any(x[2]=='end' for x in g)]==['empty']
        # A supply-aware alternative can only rule out these bandage choices, never infer a cure.
        for k in ['cloth','hungry','empty']:
            g=groups[k]
            blocked=0
            for i,x in enumerate(g):
                if x[2]!='road': continue
                prior=next(y for y in reversed(g[:i]) if len(y)==23)
                if int(prior[10])<6 or int(prior[12])==0: blocked+=1
            print(k,'prior snapshot rules out ordinary self-bandage at',blocked,'of',sum(x[2]=='road' for x in g),'considerations')
    else:
        assert total['decision']==total['direct']==total['registered']==0
    print('turn completions',sum('event=bandage_completed' in l for l in data['log']))
