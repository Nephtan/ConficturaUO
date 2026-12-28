"""Reconstruct the sole player checkout and failed second visit in lw304. Never certifies a clean run."""
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
import sys

from check_birth import property_cuts
from check_machine import published
from check_scale import read
from check_supply import BASE, PATHS, read_blob
from check_visit_market import disconnected_save, state
import viewer

SOURCE = 'bc183a4f0aa7e796932e490ecf20e447c5c93ad4'


def provenance(data):
    args, trace, v = data['args'], data['supplies'], data['viewer']
    assert not data['success'] and data['failure'] == 'RuntimeError' and data['stop'] == 'Growth of handles'
    assert data['head'] == data['source'] == SOURCE and not data['edits']
    assert (args['label'], args['world'], args['probe'], args['arch'], args['cpu']) == (
        'lw304', 'empty', 'Visit', 'x86', 'six')
    assert args['cold'] and args['visit_supplies'] and args['seconds'] == 480 and data['port'] == 39274
    assert v['engine'] == viewer.engine_pin and v['assets'] == viewer.assets_pin
    assert (v['access'], v['count'], v['files'], v['originalProfiles'], v['plugins']) == ('Player', 282, 270, 0, 0)
    assert trace['base'] == BASE and trace['matched'] == [43] and len(trace['files']) == 11
    assert trace['oldProof']['files'] == data['registryProof']['files'] == 6766
    assert trace['oldProof']['inputs'] != data['registryProof']['inputs']
    for name, pin in trace['files'].items():
        blob = read_blob(SOURCE, 'scripts/living-world/' + name)
        assert pin in [sha256(b).hexdigest() for b in (blob, blob.replace(b'\n', b'\r\n'))]
    assert trace['prices'] == {p: [sha256(read_blob(v, p)).hexdigest() for v in (BASE, SOURCE)] for p in PATHS}


def pressure(boots):
    found, windows = [], 0
    for i, b in enumerate(boots):
        rows = b['rows']
        assert b['index'] == i and b['forceCompile'] and b['audited'] > 0
        assert len(rows) == (19, 13)[i] and all(0 < z['ms'] - a['ms'] <= 20000 for a, z in zip(rows, rows[1:]))
        assert all(r['accounts'] == 1 and 0 <= r['clients'] <= 1 and r['healthy'] == 'True' and
                   r['carry'] == r['residents'] == r['bodies'] == 0 for r in rows)
        for stride in (1, 3):
            for end in range(4 * stride, len(rows)):
                cut = rows[end-4*stride:end+1:stride]
                for key in ('handles', 'queue'):
                    windows += 1
                    if all(r[key] < s[key] for r, s in zip(cut, cut[1:])):
                        found.append((i, stride, key, [(r['ms'], r[key]) for r in cut]))
    assert windows == 64 and found == [(1, 3, 'handles', [(5, 429), (15477, 462), (30948, 472),
                                                         (46112, 477), (61702, 480)])]
    return found


def visit(boots):
    first, stopped = boots
    records, disconnect = disconnected_save(first)
    assert not disconnect['completed'] and published(first) and first['pair']['sequence'] == 1
    assert first['rows'][-1]['saves'] == 1 and first['strategies'] == ['parallel']
    client = stopped['client']
    assert stopped['forced'] and client['watchdog'] and client['audits'] >= client['established'] > 0
    assert client['held'] == 282 and client['started'] and stopped['rows'][-1]['clients'] == 1
    assert not any(k in stopped for k in ('publication', 'pair', 'drainMs', 'property'))
    assert all(r['saves'] == 0 for r in stopped['rows'])
    callbacks = [line.split('\t') for line in stopped['visit']]
    assert [r[0] for r in callbacks] == ['started', 'connect', 'login'] + ['pulse'] * 12
    assert all(r[4:10] == ['1','True','1','2999','1030','0'] for r in callbacks[2:])

    rows = [[r.split('\t') for r in b['market']] for b in boots]
    assert [r[1:5] for group in rows for r in group if r[0] == 'fixture'] == [
        ['0','4','2','Tinker'], ['1','0','4','Bowyer'], ['2','0','5','Herbalist'], ['3','1','6','Mage']]
    frames, terms = [], []
    for visit_id, events in enumerate(rows):
        for line in events:
            if line[0] == 'state':
                rec = state(line, ('Tinker', 'Bowyer', 'Mage', 'Herbalist'))
                frames.append((rec, []))
            elif line[0] in ('customer', 'stock', 'article'):
                frames[-1][1].append(line)
            elif line[0] not in ('prepared', 'fixture', 'sample', 'public'):
                assert visit_id == 0, 'candidate service would change the evidence boundary'
                terms.append((frames[-1][0]['stage'], ' '.join(line)))
    assert terms == [('buyAfter', 'supply 1073741861 SewingKit'), ('buyAfter', 'ask 2 1073741861 3 14 19585 2913'),
                     ('buyAfter', 'retail 2 25 1'), ('buyReply', 'request 2 1073741861 1 True'),
                     ('sellAfter', 'window False -1'), ('sellAfter', 'bid 2 1073741876 1 1 True'),
                     ('sellAfter', 'purchase 2 1 1')]
    assert [r['stage'] for r, _ in frames] == ('arrival buyBefore buyAfter buyReply buyDone sellBefore '
        'sellAfter disconnect end saved loaded login ready ready ready ready').split()
    assert [r['role'] for r, _ in frames] == ['Tinker'] * 13 + ['Bowyer', 'Herbalist', 'Mage']
    assert all(r['utc'] <= s['utc'] for (r, _), (s, _) in zip(frames, frames[1:]))
    kit = 'article 1073741876 SewingKit 1 1073741840 40 True'
    for i, (r, lines) in enumerate(frames):
        assert (r['player'], r['bag'], r['gold'], r['bank']) == (1, 1073741840, 100 if i < 4 else 97, 0)
        assert (r['x'], r['y'], r['z']) == (2999, 1030, 0)
        assert r['live'] == str(i not in (7, 8, 9, 10)) and r['pmap'] == (127 if i == 10 else 1)
        assert lines[0] == ['customer', r['stage'], '1', '500', '50', 'None', str(i != 10)]
        articles = [' '.join(x) for x in lines if x[0] == 'article']
        expected = [kit] if i >= 4 else []
        if i >= 12:
            expected += ['article 1073741883 Garlic 1 1073741882 0 True',
                         'article 1073741884 Bloodmoss 1 1073741882 0 True']
        assert sorted(articles) == sorted(expected)
        shelves = [x for x in lines if x[0] == 'stock']
        if i < 13:
            assert (r['shop'], r['sx'], r['sy'], r['last']) == (2, 3001, 1029, frames[0][0]['last'])
            assert r['local'] - r['last'] < r['special']
            assert shelves == [['stock','2','SewingKit','3' if i < 10 else '9','0' if i < 3 else '100',
                                '14' if i < 4 else '13','14','19585','2913']]
        else:
            assert len(shelves) == (1, 6, 3)[i-13] == len(set(x[2] for x in shelves))
            assert all(int(x[1]) == r['shop'] and int(x[5]) > 0 and int(x[3]) ==
                {'FletcherTools':11, 'Bloodmoss':5, 'Garlic':3, 'Ginseng':3, 'MandrakeRoot':3,
                 'Nightshade':3, 'SpidersSilk':3}[x[2]] for x in shelves)
    cuts, _ = property_cuts(first)
    assert [cut['phase'] for cut in cuts] == [r['phase'] for r in records]
    for cut in cuts:
        assert cut['actor'] == 1 and cut['pack'] == 1073741840
        assert cut['utc'] < frames[3][0]['utc'] or cut['utc'] >= frames[4][0]['utc']
        expected = {1073741841: (1073741840, 'Gold', 100, 0)}
        if cut['utc'] >= frames[4][0]['utc']:
            expected = {1073741841: (1073741840, 'Gold', 97, 0), 1073741876: (1073741840, 'SewingKit', 1, 2913)}
        assert cut['children'] == expected
    return disconnect


def challenge(boots):
    # Each edit is on a fresh in-memory copy, including a fictitious paid reply and a flattened alarm.
    trials = [(0, 'request', 4, 'False'), (0, 'bid', 3, '2'), (1, 'state\tloaded', 20, '1'),
              (1, 'state\tloaded', 21, '1'),
              (1, 'state\tlogin', 27, '98'), (1, 'article', 5, '39'), (1, 'stock', 3, '3'),
              (1, 'stock', 5, '14'), (1, 'state\tloaded', 10, '639339972929523515'),
              (1, 'extra', 0, ''), (1, 'handles', 0, '')]
    for i, key, col, value in trials:
        changed = deepcopy(boots)
        lines = changed[i]['market']
        if key == 'extra':
            lines.append('offer\t2\t1073741876\t1\tTrue')
        elif key == 'handles':
            changed[i]['rows'][-1]['handles'] = 477
        else:
            j = next(j for j, line in enumerate(lines) if line.startswith(key + '\t'))
            parts = lines[j].split('\t')
            assert parts[col] != value
            parts[col] = value
            lines[j] = '\t'.join(parts)
        try:
            with redirect_stdout(io.StringIO()):
                pressure(changed)
                visit(changed)
        except AssertionError:
            continue
        raise AssertionError((i, key, col))
    return len(trials)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    data = read(sys.argv[1])
    provenance(data)
    print('Stopped as required', pressure(data['boots']))
    print('G1 only', visit(data['boots']))
    print('Rejected altered histories', challenge(data['boots']))
    print('Old kit paid 3, bid 1 unaccepted. Same kit on login. New shelf base 9, no new checkout or G2.')
