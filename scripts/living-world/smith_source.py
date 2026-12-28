"""Isolate the tested local smith decision and charge tracking on a transient compile tree."""
from hashlib import sha256
from pathlib import Path
import json
import shutil

from check_community_paths import BASE, LOCAL_INPUT, SCRIPT, workshop
import iron_inputs
import work_first


EXPECTED = 'd3acdf25810991a12ba8cb1716a9b51bc184b8b307e4400e0fd62b46b59488bb'


def isolate(lab, files=None):
    # Both paths touch only a guarded scratch tree. The native path already has
    # the archived residents in it, so require a clean copy before patching.
    old = workshop()
    lab.require(lab.stage.parent == lab.scratch and lab.stage.name.startswith('run-') and
                not lab.git('status','--porcelain','--','Data') and
                lab.git('rev-parse','HEAD:Data')==lab.git('rev-parse',LOCAL_INPUT+':Data'),
                'Expected the isolated community build')
    native = files is None
    target = lab.safe(lab.stage/SCRIPT)
    if native:
        files = sorted(target.rglob("*.cs"))
        lab.require(len(files)==117 and all(
            f.read_text('utf-8-sig')==(BASE/SCRIPT/f.name).read_text('utf-8-sig')
            for f in files), 'Unexpected native resident inputs')
    else:
        target.mkdir(parents=True,exist_ok=False)
    tally = len(files)
    changed = ('DailyLife','WorkshopOrders','CraftWork','WorkLots')
    before = {}
    for name in changed:
        dest = target/(name+'.cs')
        src = BASE/SCRIPT/dest.name
        lab.require(files.count(dest if native else src)==1,'Unexpected source '+name)
        before[name] = src.read_text('utf-8-sig')
        if not native:
            shutil.copyfile(src,dest)
            files[files.index(src)] = dest

    # Use the same installers, including the current partial WorkshopOrders declaration.
    # No market traces, roster, ColdGap, failure controls, price, movement or timer changes.
    meta = {'probes':{},'toolTown':{'compileOnly':True}}
    iron_inputs.install(lab,meta,recorded=False)
    work_first.install(lab,meta)
    for field in ('ironInputs','workFirst'):
        lab.require(all(meta[field][k]==old[field][k] for k in ('driver','logic')),
                    'Different smith source '+field)
    lab.require(set(meta['probes'])=={'WorkFirst','IronInputs'},'Unexpected study code')
    keys = {'IronInputs':('LW_REMNANT','LW_PAID_UNIT'),'WorkFirst':('LW_WORK_FIRST',)}
    for name,modes in keys.items():
        template = lab.safe(lab.stage/lab.SCRIPT/('LW'+name+'.cs'))
        text = template.read_text('utf-8-sig')
        # Restore the comparison wrapper only in memory for a two-way identity check.
        projected = text
        if name=='IronInputs':
            lab.require(text.count('now - Retention')==1, 'Receipt age boundary changed')
            projected = text.replace('now - Retention','LW.ColdGap.Cutoff(now - Retention)')
        lab.require(sha256(projected.encode()).hexdigest()==old['probes'][name], 'Changed accounting basis')
        for switch in modes:
            key = 'Environment.GetEnvironmentVariable("'+switch+'") == "1"'
            lab.require(text.count(key)==1,'Unexpected decision switch')
            text = text.replace(key,'true')
        dest = lab.safe(target/(name+'.cs'))
        lab.require(not dest.exists() and not (BASE/SCRIPT/dest.name).exists(),'Conflicting type file')
        template.rename(dest)
        lab.atomic(dest,text.encode())
        files.append(dest)

    resident = [target/(key+'.cs') for key in (*changed,*keys)]
    lab.require(len(files)==len(set(files))==tally+2 and len(set(resident).intersection(files))==6 and
                set(target.rglob('*.cs'))=={p for p in files if p.is_relative_to(lab.stage)} and
                not any((lab.stage/lab.SCRIPT/('LW'+k+'.cs')).exists() for k in keys),
                'Unexpected compiler inputs')
    signed = {}
    for path in resident:
        text = path.read_text('utf-8-sig')
        lab.require(text!=before.get(path.stem) and 'LW.' not in text and 'LW_' not in text and
                    'Environment.GetEnvironmentVariable' not in text,'Leaked study dependency '+path.name)
        signed[path.name] = sha256(text.encode()).hexdigest()
    digest = sha256(json.dumps(signed,sort_keys=True).encode()).hexdigest()
    lab.require(digest==EXPECTED, 'Standalone smith source changed')
    print('Standalone comparison source SHA-256',digest)
    return dict(sources=signed,digest=digest,driver=lab.sha(Path(__file__)))


def retain(lab, event, folder):
    import re
    text = lab.safe(folder/'smith-carry.tsv').read_text('utf-8-sig')
    lab.require(len(text)<=10000 and all(re.fullmatch(
        r'(?:choice|purchase|started|end|saved|bill|reconsider)(?:\t[a-zA-Z0-9_./-]{1,90}){1,30}', line)
        for line in text.splitlines()), 'Unexpected smith fields')
    event['smithRows'] = text.splitlines()


def gain(bits):
    from struct import unpack
    return unpack('<d',int(bits).to_bytes(8,'little',signed=True))[0]


def observations(lines, write):
    """Match the item, cost, merchant and bills, including a cold pre-decision cut."""
    rows = [s.split('\t') for s in lines]
    if write:
        tags = ['choice','choice','purchase']
    else:
        tags = []
    for label in ['started','end'] + (['saved'] if write else []):
        tags.extend([label,'bill','bill','bill'])
        if not write and label=='started':
            tags.append('reconsider')
    assert [r[0] for r in rows]==tags, 'Lost custody cut'
    cuts = []
    for j, r in enumerate(rows):
        if r[0] in ('started','end','saved'):
            assert all(v[1]==r[0] for v in rows[j+1:j+4])
            cuts.append([r[1:]]+[v[2:] for v in rows[j+1:j+4]])
    assert cuts[1:]==[cuts[0]]*(len(cuts)-1), 'Inventory or ticket changed'
    image, grant, tool, paid = cuts[0]
    (person,pack,bank,stall,owner,shelf,shop,pocket,vault,funds,one,n1,own_cost,t1,
     stock,n,expense,birth,tongs,uses,unsold,left,ask,starts,bills,lots,tools,iron) = map(int,image)
    serials = {person,pack,bank,stall,owner,shelf,shop,one,stock,tongs,unsold}
    assert len(serials)==11 and min(serials)>0
    assert (pocket,vault,n1,own_cost,n,expense,uses,left,ask,starts,bills,lots)==(977,0,1,0,8,10,23,7,10,0,3,2)
    assert (tools,iron)==(5,65) and funds>=expense
    assert grant[1:3]==['Grant','Settled'] and list(map(int,grant[3:-1]))==[0,0,1,1000,0]
    assert tool[1:3]==['Purchase','Settled'] and list(map(int,tool[3:-1]))==[shop,tongs,1,13,0]
    assert paid[1:3]==['Listing','Settled'] and list(map(int,paid[3:-1]))==[stall,stock,n,expense,0]
    assert 0<int(grant[-1])<=int(tool[-1])<=t1<=int(paid[-1])<=birth
    identity = grant[0].rsplit('/',1)[0]
    assert identity and [v[0] for v in (grant,tool,paid)]==[identity+'/'+str(i) for i in (1,2,3)]
    if write:
        for j,r in enumerate(rows[:2]):
            assert list(map(int,r[1:9]))==[[unsold,stock][j],7+j,10,one,1,17,tongs,uses]
            assert r[9]==['-','WoodenKiteShield'][j] and r[11]=='WoodenKiteShield'
            assert abs(gain(r[10])-([-10-13/23,2-13/23][j]))<1e-8
            assert abs(gain(r[12])-([2,7][j]-13/23))<1e-8
            assert int(r[13])>=600_000_000 and list(map(int,r[14:]))==[pocket+expense,funds-expense,2]
        assert list(map(int,rows[2][1:-1]))==[person,stall,stock,unsold,funds-expense,funds,pocket,bills,expense,n]
        assert rows[2][-1]=='WoodenKiteShield'
    else:
        plan = rows[4]
        assert plan[1:4]==['17','Smithy','WoodenKiteShield']
        assert list(map(int,plan[4:-1]))==[stock,n,expense,n1,pocket,bills]
        assert abs(gain(plan[-1])-(7-13/23))<1e-8
    return cuts[0]


def capture(lab, meta, event, folder, write):
    import matched
    lab.require(__debug__ and meta['smithCarry']['digest']==EXPECTED and
                event['index']==int(not write) and len(event['rows'])==len(event['queues']) and
                all(q[2:]==[0,0] for q in event['queues']), 'Unexpected travel or observation gap')
    state = observations(event['smithRows'], write)
    lab.require(state==observations(meta['boots'][0]['smithRows'], True), 'Different cold settlement')
    files = {p.as_posix():h for p,h in matched.stage_files(lab).items()}
    lab.require(len(files)==43 and files==meta.setdefault('retainedFiles',files), 'Changed parent generation')
