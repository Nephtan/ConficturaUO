"""Offline checks of the single display registration, all observed prefixes and the real pack cuts."""
from unittest.mock import patch
from copy import deepcopy
import sys

import lab
from check_modes import Ready
import visit_display as display


def accepts(argv):
    with patch.object(sys, 'argv', ['lab', *argv]), patch.object(lab, 'preflight', side_effect=Ready):
        try:
            lab.main()
        except Ready:
            return True
        except RuntimeError:
            return False
    raise AssertionError('missing preflight')


def refused(call, *args):
    try:
        call(*args)
    except AssertionError:
        return
    raise AssertionError('accepted corrupted evidence')


def sample(field='', stride=1):
    event = dict(index=1, rows=[], guard=[], closedCounts=[], queues=[])
    n = 4 * stride + 1
    for i, kind in enumerate(['started'] + ['pulse']*(n-1) + ['end', 'saved']):
        t = i*5000
        row = {k: 0 for k in lab.fields}
        poll = kind in ('pulse', 'end')
        row.update(kind=kind, accounts=1, residents=1, bodies=1, clients=int(kind == 'pulse'),
                   healthy='True', saves=int(kind == 'saved'), loops=100, ms=t)
        q = dict(waiting=1, routes=0, reserved=int(poll))
        if poll and i % stride == 1 % stride:
            if field in q:
                q[field] = (i - 1)//stride
            elif field:
                row[field] = (i - 1)//stride
        event['rows'].append(row)
        event['closedCounts'].append('\t'.join(str(row[k]) for k in lab.fields))
        counts = list(q.values()) if poll else [0]*3
        if poll:
            event['queues'].append([t, *counts])
        event['guard'].append('\t'.join(map(str, [1, i, kind, t, row['queue'], row['handles'],
            *counts, counts[-1], int(poll), row['loops']*int(poll), 0, '-'])))
    return event


def controls():
    assert __debug__ and accepts(display.args)
    for old, new in (('lw335', 'lw336'), ('empty', 'frozen'), ('480', '960'), ('six', 'dual'),
                     ('x86', 'x64'), ('Visit', 'Town')):
        assert not accepts([new if name == old else name for name in display.args])
    assert not accepts([*display.args, '--visit-street'])
    assert not accepts([*display.args, '--keep-register'])
    assert not accepts([x for x in display.args if x != '--cold'])
    for stride in (1, 3):
        ok = sample(stride=stride)
        display.pressure(ok)
        for field in ('queue', 'handles', 'waiting', 'routes', 'reserved'):
            event = sample(field, stride)
            assert any(r['metric'] == field and r['stride'] == stride for r in display.umbra.alarms(event))
            refused(display.pressure, event)
        for key in ('closedCounts', 'queues', 'guard'):
            damaged = deepcopy(ok)
            damaged[key].pop()
            refused(display.pressure, damaged)
    rows = ['bag\tTAG\t1\t42\tTongs\t1\tTrue\t82\t-\t-1\t0\t0\t0',
            'slot\tTAG\tIronIngot\t23\t5', 'slot\tTAG\tTinkersTools\t2\t7', 'slot\tTAG\tTongs\t8\t13']

    def boot(i, names):
        cuts = []
        for tag in names:
            cuts.append(f'cut\t{tag}\t2\t1\t2\t3\t4\t0\t0\t0\t0\t5\t6\tTrue')
            cuts.extend(r.replace('TAG', tag) for r in rows)
        return dict(index=i, display=cuts)

    prior = boot(1, ('loaded', 'end', 'saved'))
    cold = boot(2, ('loaded', 'end'))
    display.custody(cold, prior)
    for old, new in (('42', '43'), ('82', '81'), ('Tongs\t8', 'Tongs\t7')):
        changed = deepcopy(cold)
        changed['display'] = [r.replace(old, new) for r in cold['display']]
        refused(display.custody, changed, prior)
    print('Registration, final growth windows, missing records and same-count cold drift verified')


if __name__ == '__main__':
    controls()
