"""Which decisions in the closed community evidence depended on disposable code? No world loading."""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import gzip
import json
from pathlib import Path
import subprocess

from check_mvp import market
from umbra import rows
from workshop_trial import candidate, FROZEN


BASE = Path(__file__).resolve().parents[2]
LOCAL_INPUT = '718175c0'
SCRIPT = 'Data/Scripts/Custom/Shardfolk/'
ADDONS = {'OreBanks','IronAsk','IronInputs','DeferredSale','WorkFirst'}


def git(*args):
    return subprocess.check_output(['git',*args], cwd=BASE)


def sources(d):
    rev = d['head']
    assert d['success'] and d['source']==rev and not d['edits']
    assert git('rev-parse',rev+':Data').decode().strip()==d['dataTree']
    changed = git('diff','--name-only',rev,LOCAL_INPUT,'--','Data/Scripts').decode().splitlines()
    return {k for k in changed}


def archive_residents(lab):
    # Town stages from Git. Match its bytes, including Windows checkout filters,
    # only after checking that the disposable copy represents the same text.
    lab.require(not lab.git('status','--porcelain','--','Data') and
                lab.git('rev-parse','HEAD:Data')==lab.git('rev-parse',LOCAL_INPUT+':Data'),
                'Different community source revision')
    copied = 0
    with ZipFile(BytesIO(git('archive','--format=zip','HEAD','--',SCRIPT))) as tree:
        for rel in tree.namelist():
            if not rel.endswith('.cs'):
                continue
            dst = lab.safe(lab.stage/rel)
            data = tree.read(rel)
            buf = dst.read_bytes()
            lab.require(buf.replace(b'\r\n',b'\n')==data.replace(b'\r\n',b'\n'), 'Resident drift '+rel)
            if buf!=data:
                lab.atomic(dst,data)
                copied += 1
    print('Line endings matched to Git in disposable files',copied)


def workshop():
    payload = gzip.decompress((BASE/'docs/living-world/evidence/lw333.json.gz').read_bytes())
    if sha256(payload).hexdigest()!='5ac6aa1deccb6c860075cd71bdd2fd9d23ce741d1a5ea0c9a79e3f1e14222dfc':
        raise ValueError('Changed workshop source reference')
    return json.loads(payload)


def check_sources(lab, meta, files):
    """Compile-only composition. Never register an admission, restore a fixture or enable a clock."""
    old = workshop()
    lab.require(meta['toolTown']=={'compileOnly':True} and 'args' not in meta and 'boots' not in meta and
                not lab.git('status','--porcelain','--','Data') and
                lab.git('rev-parse','HEAD:Data')==lab.git('rev-parse',LOCAL_INPUT+':Data'),
                'Different community source revision')
    for section in ('choices','ironAsk','ironInputs','oreBanks','deferSale','workFirst','workCost','continuity'):
        lab.require(meta[section]==old[section], 'Workshop composition drift in '+section)
    for section in ('flow','coldGap'):
        names = set(old[section]) | set(meta[section])
        lab.require({k for k in names if meta[section].get(k)!=old[section].get(k)}=={'GatheredCloth'},
                    'Unexpected workshop delta in '+section)
    root = lab.stage / SCRIPT
    runtime = {f.name for f in (BASE/SCRIPT).rglob('*.cs')}
    staged = [f for f in files if f.is_relative_to(root)]
    lab.require(len(staged)==len(runtime)==117 and {f.name for f in staged}==runtime and
                not any(f.is_relative_to(BASE/SCRIPT) for f in files), 'Missing or repeated resident sources')
    lab.require(lab.sha(root/'GatheredCloth.cs')==meta['coldGap']['GatheredCloth'][1] and
                lab.sha(root/'StreetTradeMenu.cs')==lab.sha(BASE/SCRIPT/'StreetTradeMenu.cs'),
                'Lost cloth fix or player menu')
    signed = {f.name:lab.sha(f) for f in staged}
    for name in ADDONS:
        src = lab.stage/lab.SCRIPT/('LW'+name+'.cs')
        lab.require(src in files and lab.sha(src)==old['probes'][name], 'Changed comparison source '+name)
        signed[src.name] = lab.sha(src)
    lab.require(len(signed)==122, 'Overlapping resident inputs')
    digest = sha256(json.dumps(signed,sort_keys=True).encode()).hexdigest()
    lab.require(digest=='0dc787f76397cca47141f45a665f306b65308a0361aae559a839eeb27b4c4cef',
                'Community source composition changed')
    print('Precompile resident and comparison SHA-256', digest)


def decisions(d):
    assert candidate(d)==FROZEN and d['choices']['policy']=='access'
    work = d['boots'][1:-1]
    _,purchases,choices = market(work)
    assert len(purchases)==len(choices)==6
    for b in d['boots']:
        assert all(b[k] for k in ('access','ask','defer','remnant','paid_unit','work_first'))
        assert not b['prepared'] and b['gapCut']==0
    # Match each settlement to the latest publication in its own boot. A re-posted
    # parcel can have a different amount payable even with identical item and quantity.
    road, tools, verdicts = [], [], []
    added, receipts = 0, 0
    for b in work:
        pending, published = {}, {}
        for r in rows(b):
            if r[1:3]==['reason','521'] and r[3] in ('access-local','access-public','far-tool','tool-return'):
                road.append(r[3:])
            if r[1:3]==['iron-ask','521']:
                pending[r[3]] = r
            if r[1:3]==['listing','521'] and r[7]=='IronIngot' and r[11]=='published':
                ask = published[r[6]] = pending.pop(r[6])
                assert (r[3],r[8],r[9])==(ask[9],ask[4],ask[6])
            if r[1:4]==['direct','530','521'] and r[8]=='paid':
                ask = published.pop(r[4])
                assert [ask[4],ask[6]]==r[6:8]
                floor,chosen = map(int,ask[5:7])
                assert chosen>=floor>0
                added += chosen-floor
                receipts += chosen
            if r[1:5]==['cash','521','after','Purchase']:
                assert r[14]=='True' and r[8]=='1'
                tools.append((r[5],r[7],int(r[9]),int(r[11])+int(r[12])-1000+int(r[9]),added))
    assert road==[['access-local','DiggingTool:True'],['access-public','DiggingTool:True:True:1:2681:3268:0'],
                  ['far-tool','65603'],['tool-return','2681/3268/0']]
    assert tools[0]==('65603','Shovel',12,0,0) and len(tools)==2
    for (boot,item,units,price),(turn,ms,age,recipe,short,held) in zip(purchases,choices):
        assert boot==turn and 60000<=age<300000
        print(boot,ms,item,units,price,recipe,short,held)
        if held>0:
            verdicts.append((units,price))
    assert receipts==sum(p[-1] for p in purchases)
    print('Paid lots with inputs on hand',verdicts,'price difference',added,'tools',tools)
    return (sum(v[0] for v in verdicts),sum(v[1] for v in verdicts),len(verdicts),
            sum(v[4]==0 for v in choices),added,tools[1])


def whole_lot_reference():
    # The earlier prepared comparison used CompareParcel, never a player stall.
    # Its held-unit charge supplies a numerical check on the conservative branch.
    payload = gzip.decompress((BASE/'docs/living-world/evidence/lw214.json.gz').read_bytes())
    assert sha256(payload).hexdigest()=='645d5dfd0e066909901b855f98796559f97dfa3943b439303f4a8ed10115800b'
    attempts = json.loads(payload)['attempts']
    gain = 17 - 10 - 5 - 13/23
    for key in ('StockControl','StockBeside'):
        rows = attempts[key]['output']
        choice = 'plan=- gain=0.0000' if key=='StockControl' else f'plan=WoodenKiteShield gain={gain:.4f}'
        assert attempts[key]['accepted'] and rows.count('eight held=1 lot=8 price=10 '+choice)==1
        assert rows.count('incomplete held=1 lot=7 price=7 plan=- gain=0.0000')==1
    print('lw214 whole-lot reference only, no player stall checkout',format(gain,'.4f'))


def main():
    whole_lot_reference()
    digest = sha256()
    history = {}
    for n in (319,320,333,334,338,341,343):
        payload = gzip.decompress((BASE/'docs/living-world/evidence'/f'lw{n}.json.gz').read_bytes())
        digest.update(sha256(payload).digest())
        history[n] = json.loads(payload)
    assert digest.hexdigest()=='051f801960e80ea82dbcfc239efa9aa97a9011af144b62c3f66811080dab0d09'
    changed = {n:sources(history[n]) for n in (319,320,333,338,343)}
    assert changed[319]==changed[320] and len(changed[319])==18
    assert changed[333]=={SCRIPT+'StreetTradeMenu.cs',SCRIPT+'GatheredCloth.cs'}
    assert changed[338]=={SCRIPT+'GatheredCloth.cs'} and not changed[343]
    for n in (319,320,333):
        d = history[n]
        assert ADDONS.issubset(d['probes'])
        # The iron input source is amended twice before the runtime compiler.
        a, b = d['coldGap']['LWIronInputs']
        assert d['ironInputs']['logic']==a
        assert d['workFirst']['LWIronInputs']==[b,d['probes']['IronInputs']]
    assert history[333]['choices']['policy']=='access+inputs'
    assert decisions(history[319])==(39,36,5,1,32,('65633','Pickaxe',22,56,20))
    assert decisions(history[320])==(50,50,5,3,40,('65610','Pickaxe',22,40,16))

    # Compare each individual component source against its pinned clean revision.
    # Inputs were hashed from Windows working copies, with per-file line endings.
    for n in (334,341):
        d = history[n]
        assert d['success'] and not d['dirty'] and len(d['stockInputs'])==117
        with ZipFile(BytesIO(git('archive','--format=zip',d['head'],'--',SCRIPT))) as tree:
            assert set(d['stockInputs'])=={p for p in tree.namelist() if p.endswith('.cs')}
            for path,h in d['stockInputs'].items():
                data = tree.read(path)
                lf = data.replace(b'\r\n',b'\n')
                assert h in {sha256(s).hexdigest() for s in (lf,lf.replace(b'\n',b'\r\n'))}, path
        assert not git('diff','--name-only',d['head'],history[333 if n==334 else 343]['head'],
                       '--',SCRIPT)
    for n in (338,343):
        assert not ADDONS.intersection(history[n]['probes'])
    key = 'Custom/Shardfolk/StreetTradeMenu.cs'
    assert history[338]['display']['sources'][key]==history[343]['display']['sources'][key]
    print('Matched two miners, three Town receipts, two components and both player menu hashes.')


if __name__=='__main__':
    main()
