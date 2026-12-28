"""Replay the closed offline Tailor prefix only. Never open a world or infer a published generation."""
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path

import lab
import viewer
import visit_tailor


class MissingPair(Exception):
    pass


class Boundary:
    require = staticmethod(lab.require)

    @staticmethod
    def verify_pair():
        # Exactly where the retained prefix ends. Never stand in for a returned manifest.
        raise MissingPair()


def status(event, tailor=True):
    try:
        viewer.seal(Boundary, deepcopy(event), event['index'], tailor=tailor)
    except MissingPair:
        return 'needs pair'
    except (RuntimeError, AssertionError):
        return 'refused'
    return 'read only'


def flag(event, i, value):
    saved, = [n for n, r in enumerate(event['steps']) if r.startswith('save\t')]
    row = event['steps'][saved].split('\t')
    row[i] = value
    event['steps'][saved] = '\t'.join(row)


def controls(parent):
    # Protocol controls only. The middle and final visits never occurred.
    online = deepcopy(parent)
    online.update(index=1, client=dict(established=1))
    online['guard'] = ['1' + r[1:] for r in parent['guard']]
    flag(online, 5, 'True')
    for name in ('disconnect', 'login', 'connect'):
        online['visit'].insert(1, name + '\t' + online['visit'][0].split('\t', 1)[1])
    assert status(online) == status(online, False) == 'needs pair'
    child = deepcopy(parent)
    child.update(index=2, save=False, writeReturned=False, strategies=[], steps=[])
    for k in ('visit', 'rows', 'closedCounts', 'guard'):
        child[k].pop()
    child['guard'] = ['2' + r[1:] for r in child['guard']]
    assert status(child) == 'read only'
    refused = 0
    for source, key, value in (
            (parent, 'client', dict(established=1)), (parent, 'forced', True),
            (parent, 'exit', 0), (parent, 'writeReturned', False), (parent, 'audited', 0),
            (parent, 'visit', parent['visit'][1:]), (parent, 'visit', online['visit']),
            (parent, 'guard', parent['guard'][:-1]), (parent, 'strategies', []),
            (online, 'client', dict(established=0)), (online, 'client', dict(established=1, watchdog=True)),
            (online, 'visit', parent['visit']), (child, 'writeReturned', True), (child, 'steps', parent['steps'])):
        assert status(dict(source, **{key: value})) == 'refused', key
        refused += 1
    for source in (parent, online):
        for column in range(2, 7):
            bad = deepcopy(source)
            flag(bad, column, {2: 'True', 3: 'True', 4: '2', 5: str(source is parent), 6: 'False'}[column])
            assert status(bad) == 'refused', column
            refused += 1
    return refused


def check():
    src = Path(__file__).resolve().parents[2] / 'docs/living-world/evidence/lw308.json.gz'
    raw = gzip.decompress(src.read_bytes())
    assert sha256(raw).hexdigest() == '16cfd546437c47f57399bc9f845bc912a885955fa2233a0efc781f75831ad0f4'
    data = json.loads(raw)
    assert not data['success'] and data['stop'] == 'Unattributed client visit save'
    assert data['args']['visit_tailor'] and data['tailor']['images'] == []
    parent, = data['boots']
    assert parent['index'] == 0 and not {'pair', 'publication', 'client', 'drainMs'} & parent.keys()
    assert status(parent, False) == 'refused' and status(parent) == 'needs pair'
    observed = visit_tailor.snapshots(parent)
    assert [r['stage'] for r in observed] == ['arrival', 'end', 'saved']
    assert len({(r['id'], r['ticks'], r['bag'], r['person']) for r in observed}) == 1
    assert all((r['stock'], r['visible'], r['cash'], r['contents']) ==
               ([13, 13], 13, 100, [['Cloth', 1073741842, 2, 0]]) for r in observed)
    assert not any(r.startswith(('draw\t', 'request\t', 'ask\t')) for r in parent['market'])
    print('lw308 closed before pair. Offline replay reaches pair boundary only.',
          'Synthetic refusals:', controls(parent), 'Client boots: 0. Reopens: 0.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    check()
