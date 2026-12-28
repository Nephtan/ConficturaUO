"""Offline second pass for the exact lw301 receipt. No script installation or shard access."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys

from check_openings import verify


def reverse(m):
    trace = m['skills']
    images = trace['files']

    def bundle(files, i):
        return {k.split('/', 2)[2]: v for k, v in files.items() if k.startswith('ShardfolkState/%016d-' % i)}

    for n in (4, 3, 2):
        fs = images[str(n)]
        active, prior = bundle(fs, n), bundle(fs, n-1)
        raw = {k: v for k, v in fs.items() if k.startswith('Saves/')}
        assert len(active) == len(prior) == 22 and len(raw) == 20
        assert all(active[k] == v for k, v in raw.items())
        assert active['manifest.sha256'] == m['boots'][n-2]['pair']['manifest'].lower()
        pointer = fs['ShardfolkState/PREVIOUS']
        if n > 2:
            fs = images[str(n-1)]
            assert prior == bundle(fs, n-1) and pointer == fs['ShardfolkState/HEAD']
        else:
            assert all(prior[k] == v for k, v in m['input']['retained'].items())
    cuts = []
    for b in reversed(m['boots']):
        for tag in [r['kind'] for r in reversed(b['rows'])]+['entry']:
            data = defaultdict(dict)
            for row in b['opening']:
                cut, kind, request, serial, *cells = row.split('\t')
                if cut == tag:
                    assert serial not in data[kind]
                    data[kind][serial] = request, cells
            cuts.append((b['index'], tag, data))
    final = cuts[0][2]
    assert len(cuts) == 19 and len(final['item']) == 120
    for serial, (owner, values) in final['item'].items():
        for _, _, cut in cuts:
            if owner in {name for name, _ in cut['owner'].values()}:
                assert cut['item'][serial] == (owner, values)
    assert sum(int(x[-2]) for _, x in final['item'].values() if x[1] == 'Gold') == 90638
    assert sum(int(x[4]) for _, x in final['owner'].values()) == 5
    delta = []
    for serial, (key, cells) in final['skills'].items():
        seq = [(i, tag, c['skills'][serial][1][-1].split(';')) for i, tag, c in cuts if serial in c['skills']]
        for (i, tag, after), (_, _, before) in zip(seq, seq[1:]):
            for j, (new, old) in enumerate(zip(after, before, strict=True)):
                if new != old:
                    a, cap, lock = map(int, old.split(','))
                    b, cap2, lock2 = map(int, new.split(','))
                    assert (cap, lock) == (cap2, lock2)
                    delta.append((i, tag, key, j, a, b))
    assert len(delta) == 12 and sum(x[0] == 1 for x in delta) == 8
    assert sum(b-a for *_, a, b in delta) == 2760
    print('All cuts backward, 5 historical tickets, 90638 gold. Changed bases in tenths', sorted(delta))


def perturb(m, key):
    t = m['skills']
    if key == 'torn':
        t['files']['veto']['Saves/Mobiles/Mobiles.bin'] = '0'*64
    elif key == 'partial':
        t['interruption']['partial'] = '7\t500\t500\tPending'
    elif key == 'decision':
        t['images']['3']['oldminer']['decision'] = 3
    elif key == 'identity':
        t['images']['4']['legacy3']['identity'] = '0'*64
    elif key in ('Retired', 'Transactions'):
        t['images']['3']['legacy3']['profile'][key] = '1'*64
    else:
        rows = m['boots'][3]['opening']
        for i, row in enumerate(rows):
            c = row.split('\t')
            if key == 'cash' and c[1] == 'item' and c[5] == 'Gold':
                c[8] = str(int(c[8])+1)
            elif c[1] == 'skills' and c[2] == dict(adv='oldadv', miner='new3', unhold='oldminer',
                                                  human='control', cap='legacy3', high='oldadv').get(key):
                if key == 'cap':
                    c[8] = '10000'
                else:
                    j = dict(adv=17, miner=45, unhold=45, human=1, high=40)[key]
                    vector = c[-1].split(';')
                    v = vector[j].split(',')
                    amount = -1 if key == 'high' else 1
                    v[0] = str(int(v[0])+amount)
                    vector[j] = ','.join(v)
                    c[-1], c[-2] = ';'.join(vector), str(int(c[-2])+amount)
            rows[i] = '\t'.join(c)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        sys.exit('Supply lw301.json.gz with assertions enabled')
    raw = gzip.decompress(Path(sys.argv[1]).read_bytes())
    assert sha256(raw).hexdigest() == '1d51b24925c227bd09fdbe1bd079ffcc19a0fcf9f3a7e6fc29a59b27d12a1048'
    receipt = json.loads(raw)
    verify(receipt)
    reverse(receipt)
    for case in 'torn partial decision identity Retired Transactions cash adv miner unhold human cap high'.split():
        mutated = deepcopy(receipt)
        perturb(mutated, case)
        assert mutated != receipt
        try:
            verify(mutated)
        except AssertionError:
            continue
        raise AssertionError(case)
    print('13 altered in-memory witnesses rejected')
