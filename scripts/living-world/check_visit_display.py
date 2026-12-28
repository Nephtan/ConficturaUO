"""Offline checks of the single display registration, all observed prefixes and the real pack cuts."""
from unittest.mock import patch
from copy import deepcopy
import gzip
import json
from pathlib import Path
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
    for old, new in (('lw338', 'lw335'), ('lw338', 'lw339'), ('empty', 'frozen'), ('480', '960'), ('six', 'dual'),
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
    rows = ['bag\tTAG\t1\t42\tPickaxe\t1\tTrue\t50\t-\t-1\t0\t0\t0\t32\t32',
            *rows[1:3], 'slot\tTAG\tPickaxe\t8\t25']
    prior = boot(1, ('loaded', 'end', 'saved'))
    cold = boot(2, ('loaded', 'end'))
    display.custody(cold, prior, True)
    for old, new in (('42', '43'), ('50', '49'), ('32\t32', '31\t32'),
                     ('32\t32', '32\t33'), ('Pickaxe\t8', 'Pickaxe\t7')):
        changed = deepcopy(cold)
        changed['display'] = [r.replace(old, new) for r in cold['display']]
        refused(display.custody, changed, prior, True)
    trial = dict(rows=[dict(kind='started'), dict(kind='pulse')],
                 edges=['edge\t1\t101\t0\t428\topen\t-', 'edgecut\t0\tstarted\t2\t102\t428\t0\t0\t0\t1\t10000000',
                        'edge\t4\t210\t428\t430\tpacket\t-', 'edgecut\t1\tpulse\t6\t211\t430\t2\t1\t2\t4\t10000000'])
    assert display.edges(trial)[:4] == (6, 2, 1, 2)
    for k in range(4):
        damaged = deepcopy(trial)
        damaged['edges'].pop(k)
        refused(display.edges, damaged)
    assert display.edges(dict(trial, edges=trial['edges'][:2]), True)[0] == 2
    print('Registration, final growth windows, missing records and same-count cold drift verified')


def history():
    from collections import Counter
    evidence = Path(__file__).resolve().parents[2] / 'docs/living-world/evidence'
    connected = 0
    first, early = Counter(), Counter()
    longer, deltas, titles = [], [], set()
    no_residents = Counter()
    windows, jumps, boots, phase = Counter(), Counter(), set(), Counter()
    for n in (80, 81, 86, 90, 105, 109, 110, 129, 130, 132, 147, 202, 203, 204, 247,
              248, 257, 260, 263, 295, 303, 304, 308, 335):
        data = json.loads(gzip.decompress((evidence / f'lw{n}.json.gz').read_bytes()))
        assert data['args']['probe'] == 'Visit'
        for b in data['boots']:
            if not b.get('client', {}).get('established'):
                continue
            rows = [r for r in b['rows'] if r['kind'] in ('started', 'pulse')]
            if not rows:
                continue
            # Use the visit clock on both sides, excluding the immediate login interval.
            reports = [r.split('\t')[:2] for r in b['visit']]
            stamps = [int(t) for tag, t in reports if tag in ('started', 'pulse')]
            assert len(rows) == len(stamps)
            login, = [int(t) for tag, t in reports if tag == 'login']
            end = [int(t) for tag, t in reports if tag == 'disconnect']
            assert len(end) <= 1
            for a, z, left, right in zip(stamps, stamps[1:], rows, rows[1:]):
                if a < login + 200000000 or not 0 < z - a <= 60000000:
                    continue
                state = 'other'
                if left['clients'] and right['clients'] and (not end or z < end[0]):
                    state = 'connected'
                if not left['clients'] and not right['clients'] and end and a > end[0]:
                    state = 'after'
                windows[state] += 1
                if right['handles'] - left['handles'] == 5:
                    jumps[state] += 1
                    boots.add((n, b['index']))
                    phase[round((z-login)/10000000) % 15] += 1
            if n == 335:
                continue
            connected += 1
            if len(rows) < 13:
                continue
            # Apply today's two cadences only as a retrospective sensitivity check.
            alarms = [e for e in display.umbra.alarms(dict(rows=rows, queues=[])) if e['metric'] == 'handles']
            crossing = min((e['end'] for e in alarms), default=-1)
            first[crossing] += 1
            if len(rows) >= 14:
                early[crossing if crossing <= 13 else -1] += 1
                if all(r['residents'] == r['bodies'] == 0 for r in rows[:14]):
                    no_residents[crossing if crossing <= 13 else -1] += 1
                assert all(e['stride'] == 3 for e in alarms if e['end'] <= 13)
            if rows[-1]['ms'] >= 300000:
                deltas.append(rows[-1]['handles'] - rows[0]['handles'])
                titles.add(n)
                longer.append((rows[-1]['handles'] < max(r['handles'] for r in rows),
                               rows[-1]['gc2'] > rows[0]['gc2']))
    assert connected == 39 and sum(first.values()) == 33 and first[-1] == 2 and first[12] == 21
    assert len(longer) == 13 and all(fell and collected for fell, collected in longer)
    assert early == {12: 17, 13: 2, -1: 9}
    assert no_residents == {12: 14, 13: 2, -1: 9}
    assert windows == {'connected': 778, 'after': 586, 'other': 36}
    assert jumps == {'connected': 135} and len(boots) == 35
    assert sum(phase[i] for i in range(1, 5)) == 123
    print('Visits through lw335', dict(windows), 'net jumps of five', dict(jumps))
    assert len(titles) == 7 and min(deltas) == 12 and max(deltas) == 101
    print('Historical visits, first handle crossings', dict(first), 'longer windows', len(longer))


def stopped(data):
    from check_machine import published
    import visit_tailor
    assert data['head'] == data['source'] == '40cfbaa3b36448c01fab13594288bda7e0411a5d'
    assert not data['success'] and data['stop'] == 'Growth of handles' and not data['edits']
    assert data['args']['visit_display'] and len(data['display']['images']) == 1
    assert data['display']['images'][0][0] == 43
    parent, b = data['boots']
    visit_tailor.session(parent, 0, guard=display.pressure)
    a = display.custody(parent, None)
    assert published(parent) and parent['pair']['sequence'] == 1
    assert b['index'] == 1 and b['save'] and not b['strategies'] and not b['writeReturned']
    assert b['client']['established'] and b['client']['watchdog'] and b['audited'] > 0
    assert not b.get('incomplete') and not any(r.startswith('save\t') for r in b['steps'])
    assert [r.split('\t')[0] for r in b['visit'] if not r.startswith('pulse\t')] == ['started', 'connect', 'login']
    assert len(b['guard']) == len(b['rows']) == 14 and len(b['queues']) == 13
    assert b['closedCounts'] == ['\t'.join(str(r[k]) for k in lab.fields) for r in b['rows']]
    assert list(display.umbra.alarms(b)) == [dict(metric='handles', end=13, stride=3,
                                                  values=[446, 461, 463, 471, 476])]
    for i, row in enumerate(b['rows']):
        assert row['saves'] == row['carry'] == 0 and row['accounts'] == row['bodies'] == row['residents'] == 1
        assert row['kind'] == ('pulse' if i else 'started')
        ms, w, routes, leases = b['queues'][i-1] if i else [row['ms'], 0, 0, 0]
        assert row['ms'] == ms and routes == 0 and leases in (0, 1)
        assert b['guard'][i].split('\t') == list(map(str, (1, i, row['kind'], ms, row['queue'], row['handles'],
            w, routes, leases, leases, int(i > 0), row['loops'] if i else 0, 0, 'handles' if i == 13 else '-')))
    assert ms == 66771
    loaded, login, post = display.cuts(b)
    assert [loaded['tag'], login['tag'], post['tag']] == ['loaded', 'login', 'posted']
    for cut in (loaded, login):
        assert all(cut[k] == v for k, v in a.items() if k not in ('tag', 'clock'))
    assert post['identity'] == a['identity'] and post['shop'] == a['shop']
    player, actor = a['identity'][:2]
    shop = post['shop'][0]
    assert a['purse'] == [100, 0] and post['purse'] == [100, 988] and post['starts'] == 1
    assert [r for r in post['bag'] if r[0] == player] == a['bag']
    own, piece = ([r for r in post['bag'] if r[2] == name][0] for name in ('TinkersTools', 'Tongs'))
    assert piece[0] == own[0] == actor and piece[3:8] == ['1', 'True', '72', 'Craft', '5']
    grant, gear, goods = post['bill']
    assert grant[:7] == ['Grant', 'Settled', '0', '0', '1', '1000', '0']
    assert gear[:7] == ['Practice', 'Settled', shop, own[1], '1', '7', '0']
    assert goods == ['Practice', 'Settled', shop, piece[8], '1', '5', '0', piece[9]] and piece[10] == '5'
    assert [(r[0], int(r[1])-int(s[1])) for r,s in zip(a['slot'], post['slot'])] == [
        ('IronIngot', 1), ('TinkersTools', 1), ('Tongs', 0)]
    records = [r.split('\t') for r in b['display']]
    sale, entry, quote = [r for r in records if r[0] in ('public', 'entry', 'quote', 'reply')]
    assert sale[:2] == ['public', 'posted'] and [entry[0], quote[0]] == ['entry', 'quote']
    assert sale[3:] == [actor, sale[4], piece[1], 'Tongs', '72', '6']
    assert entry[2:] == quote[2:] == [player, *sale[3:], '0', '3003', '972', '3001', '970']
    assert int(sale[4]) <= int(sale[2]) < int(entry[1]) < int(quote[1]) < int(sale[4]) + 600000000
    assert records[-1][0] == 'stand' and records[-1][-3:] == ['988', '1', 'False']
    assert int(records[-1][1]) > int(quote[1])
    print('G1 custody, one tool posted, quote at %.6fs, no client response or G2, P13 upheld' %
          ((int(quote[1])-int(sale[4]))/1e7))


if __name__ == '__main__':
    controls()
    if len(sys.argv) == 2:
        path = Path(sys.argv[1])
        stopped(json.loads(gzip.decompress(path.read_bytes()) if path.suffix == '.gz' else path.read_bytes()))
        history()
