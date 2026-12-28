"""One closed, account-free old-writer -> price candidate -> cold read comparison."""
import hashlib
import re
import subprocess

import matched
import register


BASE = '894d604356ab4b9552720ec0b0a8cfc05270bef5'
ROOT = 'Data/Scripts/Mobiles/Base/'
PATHS = [ROOT + k + '.cs' for k in ('GenericSell', 'ShopCatalog', 'StoreSalesList')]
candidate = {}


def git_bytes(lab, rev, name):
    return subprocess.check_output(['git', 'show', rev + ':' + name], cwd=lab.root, timeout=30)


def install(lab, meta):
    assert not candidate and meta['source'] == meta['head'] and not meta['edits']
    assert meta['dataTree'] == '514feda4d78ed11a21fe2e48ffc94e0a806254b1'
    assert lab.git('diff', '--name-only', BASE, meta['source'], '--', 'Data').splitlines() == PATHS
    trace = meta['supplies'] = dict(base=BASE, prices={}, files={}, helpers={k: lab.sha(lab.here / k)
        for k in ('Supplies.cs.txt', 'Session.cs.txt', 'supply_terms.py', 'lab.py', 'matched.py', 'register.py')})
    for key in PATHS:
        p = lab.safe(lab.stage / key)
        body = p.read_bytes()
        assert body.replace(b'\r\n', b'\n') == git_bytes(lab, meta['source'], key)
        candidate[key] = body
        old = git_bytes(lab, BASE, key)
        assert old != body.replace(b'\r\n', b'\n')
        trace['prices'][key] = [hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest() for data in (old, body)]
        lab.atomic(p, old.replace(b'\n', b'\r\n') if b'\r\n' in body else old)

    # Observe the two native offer tables after filtering. Same hooks on both sides.
    path = lab.safe(lab.stage / ROOT / 'BaseVendor.cs')
    body = path.read_text('utf-8-sig')
    for site, watch in (('list.Sort(new BuyItemStateComparer());', 'List(list)'),
                        ('LimitSaleList(table, from);', 'Offers(table)')):
        assert body.count(site) == 1
        body = body.replace(site, site + '\n                LW.Supplies.' + watch + ';')
    lab.atomic(path, body.encode('utf-8'))
    trace['menus'] = lab.sha(path)


def collect(lab, folder, event):
    path = lab.safe(folder / 'supplies.tsv')
    if path.is_file():
        assert 0 < path.stat().st_size < lab.MiB
        lines = path.read_text('utf-8-sig').splitlines()
        assert all(re.fullmatch(r'(failure|screen|buy|sell|held|shelf|interest|restored)(\t[-a-zA-Z0-9_]+)+', s)
                   for s in lines)
        event['supplies'] = [line.split('\t') for line in lines]
        for row in event['supplies']:
            if row[0] == 'failure':
                print('Supply check stopped', row[1], flush=True)


def files(lab):
    return {p.as_posix(): h for p, h in sorted(matched.stage_files(lab).items())}


def finish(lab, args, meta, env, used):
    from check_machine import published
    assert __debug__ and args.world == 'empty' and args.probe == 'Supplies' and not args.overlay
    trace = meta['supplies']
    trace.update(oldRegister=meta['register'], oldProof=meta['registryProof'])
    prev = None
    for idx in range(3):
        if idx:
            lab.continuation_room(used)
            if idx == 1:
                for key in PATHS:
                    lab.atomic(lab.stage / key, candidate[key])
                register.install(lab, args, meta, env)
                assert trace['oldProof']['inputs'] != meta['registryProof']['inputs']
            assert lab.verify_pair() == prev and files(lab) == trace['files'][str(idx)]
            lab.launch(meta, args, env, idx, idx == 1)
        boot = meta['boots'][idx]
        assert boot['index'] == idx and boot['supplies'] and all(r[0] != 'failure' for r in boot['supplies'])
        assert lab.sha(lab.stage / ROOT / 'BaseVendor.cs') == trace['menus']
        for key, pair in trace['prices'].items():
            stage = lab.safe(lab.stage / key).read_bytes().replace(b'\r\n', b'\n')
            assert hashlib.sha256(stage).hexdigest() == pair[int(idx > 0)]
        image = files(lab)
        current = lab.verify_pair()
        if idx < 2:
            assert boot['save'] and published(boot) and boot['pair'] == current and current['sequence'] == idx+1
            if idx:
                assert lab.verify_pair(True) == prev
            trace['files'][str(idx+1)] = image
            prev = current
        else:
            assert not boot['save'] and current == prev and image == trace['files']['2']
            trace['files']['cold'] = image
    proof = register.proof(lab)
    assert all(meta['registryProof'][k] == proof[k] for k in ('inputs', 'files', 'driver'))
    print('Closed price comparison, both drains and unchanged cold image. Check individual terms offline.', flush=True)
