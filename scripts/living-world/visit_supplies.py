"""A disposable player, an old Tinker writer, a normal login on the new reader, then a cold read."""
from hashlib import sha256

import matched
import register
from check_machine import published
from supply_terms import BASE, PATHS, git_bytes

new = {}
prior = {}


def writer(lab, meta):
    assert __debug__ and not new and not prior and meta['args']['label'] == 'lw303'
    assert not meta['edits'] and meta['dataTree'] == '514feda4d78ed11a21fe2e48ffc94e0a806254b1'
    assert meta['head'] == meta['source'] and lab.git('diff','--name-only',BASE,meta['source'],'--','Data').splitlines() == PATHS
    trace = meta['supplies'] = dict(base=BASE, prices={}, matched=[], files={k: lab.sha(lab.here/k)
        for k in ('lab.py','viewer.py','visit_supplies.py','visit_market.py','supply_terms.py','VisitMarket.cs.txt',
                  'Visit.cs.txt','BankWitness.cs.txt','Session.cs.txt','matched.py','register.py')})
    for rel in PATHS:
        path = lab.safe(lab.stage / rel)
        new[rel] = path.read_bytes()
        old = git_bytes(lab, BASE, rel)
        assert new[rel].replace(b'\r\n', b'\n') == git_bytes(lab, meta['source'], rel)
        trace['prices'][rel] = [sha256(raw.replace(b'\r\n',b'\n')).hexdigest() for raw in (old,new[rel])]
        lab.atomic(path, old.replace(b'\n',b'\r\n') if b'\r\n' in new[rel] else old)


def capture(lab, args, meta, env, index):
    trace = meta['supplies']
    event = meta['boots'][index]
    market = [r.split('\t') for r in event.get('market', [])]
    assert event['index'] == index and market and not event.get('forced')
    for rel in PATHS:
        raw = lab.safe(lab.stage / rel).read_bytes().replace(b'\r\n', b'\n')
        assert sha256(raw).hexdigest() == trace['prices'][rel][int(index > 0)]
    assert event['save'] == (index < 2)
    files = matched.stage_files(lab)
    if index < 2:
        assert published(event) and event['pair'] == lab.verify_pair()
        assert event['client']['established'] and not event['client'].get('watchdog')
        prior.clear()
        prior.update(files)
    else:
        assert files == prior and len(files) > 60
    # Byte identity is checked in memory. Never export the account file or its hash.
    if not index:
        saved, = [i for i,r in enumerate(market) if r[:2] == ['state','saved']]
        kit, = [r for r in market[saved:] if r[0] == 'article' and r[2] == 'SewingKit']
        shelf, = [r for r in market[saved:] if r[0] == 'stock' and r[2] == 'SewingKit']
        assert kit[3] == '1' and kit[-1] == 'True' and shelf[3] == '3' and int(shelf[5]) + 1 == int(shelf[6])
        assert any(r[0]=='request' and r[-1]=='True' and r[1]==shelf[1] for r in market)
        trace.update(oldRegister=meta['register'], oldProof=meta['registryProof'])
        for rel in PATHS:
            lab.atomic(lab.stage / rel, new[rel])
        register.install(lab, args, meta, env)
        assert meta['registryProof']['inputs'] != trace['oldProof']['inputs']
    assert files == matched.stage_files(lab)
    trace['matched'].append(len(files))
    print('Closed visit phase',index,'image size',len(files),flush=True)
