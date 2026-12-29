"""Offline P13-H5 only. Never build or launch either program."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess
import sys

from check_handle_lifetime import boots, ramps

ROOT = Path(__file__).resolve().parents[2]
NAME = 'connection-lifetime.json'
HEAD = '3a194ea7c0dfad12068d97f3c47a1413a305fc5e'


def check_sources(data):
    assert data['revision'] == HEAD and data['exit'] == 0 and data['portReleased']
    assert not data['watchdog'] and not {'stop', 'error', 'unavailable'}.intersection(data)
    assert data['exe'] == '73318cd42efb96d81e7caba00601aef0e7edc911095f4fff4d0496f2817a4b41'
    assert data['composed'] == '3b4947181f9fcdcc3980ccac88b8aae88c2e56484f42407640bc91cd33f624ce'
    assert set(data['source']) == {'HandleLifetime.cs.txt', 'ConnectionLifetime.cs.txt',
                                   'handle_lifetime.py', 'connection_lifetime.py', 'lab.py'}
    for name, digest in data['source'].items():
        raw = subprocess.check_output(['git', 'show', HEAD + ':scripts/living-world/' + name], cwd=ROOT)
        assert sha256(raw).hexdigest() == digest
    prior = (ROOT / 'docs/living-world/evidence/handle-lifetime.json').read_bytes()
    assert sha256(prior).hexdigest() == 'f5616627cf6eae2085efac502f2721c91cdb2117c874655072734deab359e5ad'
    base = json.loads(prior)
    assert all(data[k] == base[k] for k in ('flags', 'compiler', 'libraries'))
    old = next(test for test in base['cases'] if test['mode'] == 'apm')
    readings = [int(s.split()[3]) for s in old['lines'] if s.startswith(('sample ', 'stop '))]
    assert readings[::3] == [272, 283, 284, 289, 294] and old['lines'][-1].startswith('stop ')
    current = [int(s.split()[3]) for s in data['lines'] if s.startswith('sample ')]
    assert [a-b for a, b in zip(current[:7], readings)] == [0, 0, 0, 15, 15, 15, 13]
    return [s.split() for s in old['lines'] if s.startswith('done ')]


def matched_traffic(previous, marks, lines):
    # Same byte sequence and dispatch schedule. Compare completed echoes,
    # keeping callback identity local to each process and role.
    assert len(previous) == 29
    current = marks[1:21]
    elapsed = []
    for i, (a, b) in enumerate(zip(previous, current), 1):
        assert int(a[1]) == int(b[2]) == i
        assert int(b[5]) - int(a[7]) == 13
        elapsed.append(abs(int(b[3]) - int(a[2])))
    assert len(elapsed) == 20 and max(elapsed) == 14
    first = [i for i, t in enumerate(previous[:20], 1) if t[3] != t[4]]
    workers = {int(r[2]): int(r[6]) for r in lines if r[0] == 'io' and r[4] == 'callback'}
    second = [i for i in range(1, 21) if workers[3 if i == 1 else i*2] != workers[2*i+3]]
    assert first == [1] and second == [1, 16]
    assert previous[15][3] == previous[15][4] != previous[16][3]
    assert list(map(int, previous[15][5:])) == [289, 294, 295]
    print('H2 and H5, 20 matched echo totals differ by 13, max timing difference (ms)', max(elapsed))


def envelope(data):
    lines = [r.split() for r in data['lines']]
    assert lines[0][:2] == ['process', 'apm'] and lines[1][0] == 'epoch'
    pid, birth, frequency, main = map(int, lines[0][2:])
    assert (pid, birth) == (data['pid'], data['birth'])
    zero, upper = map(int, lines[1][1:])
    assert 0 < zero <= upper and frequency > 0
    assert [int(r[1]) for r in lines if r[0] == 'send'] == list(range(1, 21))
    assert len(data['rttNs']) == data['exchanges'] == 20 and min(data['rttNs']) > 0
    assert sum(r[0] == 'connect' for r in lines) == sum(r[0] == 'halfclose' for r in lines) == 1
    marks = [r for r in lines if r[0] == 'point']
    assert [r[1] for r in marks] == ['accepted'] + ['done'] * 20 + ['eof', 'closed', 'retiring', 'released', 'settled', 'finished']
    assert [int(r[2]) for r in marks[1:21]] == list(range(1, 21))
    assert all(1000 * (30 + i) <= int(r[3]) < 1000 * (31 + i) for i, r in enumerate(marks[1:21], 1))
    assert len(lines) == 244 and lines[-1] == marks[-1] and marks[-1][2] == '43'
    assert all(1000 * (int(r[4])-zero) // frequency == int(r[3]) for r in marks)
    assert [int(r[5]) for r in marks[-6:]] == [307, 306, 306, 305, 312, 311]

    samples = [r for r in lines if r[0] in ('sample', 'stop')]
    assert [s[1] for s in samples] == ['alone']*3 + ['idle']*4 + ['traffic']*4 + ['quiet']*7 + ['released']*3
    assert all(r[0] == 'sample' and 5000*i <= int(r[2]) < 5000*i+1000 and
               int(r[12]) + 256 * 2**20 < 2**31 for i,r in enumerate(samples))
    counts = [int(r[3]) for r in samples]
    assert all(r[3] == r[4] == r[5] and r[9:12] == ['0'] * 3 for r in samples)
    assert not list(ramps(counts))
    assert counts == [272]*3 + [298]*3 + [297] + [302]*3 + [307] + [306]*7 + [311]*3
    print('handles', counts, '| threads', [int(r[6]) for r in samples])
    print('guard windows', sum(max(0, len(samples)-4*k) for k in (1, 3)), '| echo median ms',
          statistics.median(data['rttNs'])/1e6)
    return lines, marks, samples, zero, frequency, main


def operations(lines, marks, main):
    records = defaultdict(list)
    generations = {}
    pending = set()
    pending_at_meter = []
    sequence = 0
    last = 0
    for r in lines:
        if r[0] == 'sample':
            pending_at_meter.append(len(pending))
        if r[0] != 'io':
            continue
        sequence += 1
        number, key = map(int, r[1:3])
        kind, phase = r[3:5]
        tick, tid, born, managed, pool, sync, value, count = map(int, r[5:])
        assert tick >= last and number == sequence and count > 0
        last = tick
        assert generations.setdefault(tid, (born, managed)) == (born, managed)
        assert pool == int(tid != main) and sync == (-1 if phase == 'issue' else 0)
        if phase == 'issue':
            assert not records[key] and key not in pending
            pending.add(key)
        if phase in ('end', 'end_error'):
            pending.remove(key)
        records[key].append((kind, phase, tick, tid, value))
    assert sequence == 172 and not pending and list(records) == list(range(1, 44))
    assert pending_at_meter == [0]*3 + [2]*8 + [1]*7 + [0]*3
    # The second accept was issued early and completed last. Index worker
    # generations by callback time rather than socket operation number.
    callbacks = Counter(int(r[6]) for r in lines if r[0] == 'io' and r[4] == 'callback')
    for i, steps in records.items():
        kind = {1: 'accept', 2: 'rearm', 3: 'receive'}.get(i, 'receive' if i % 2 == 0 else 'send')
        assert [s[0] for s in steps] == [kind] * 4
        assert [s[1] for s in steps] == ['issue', 'returned', 'callback', 'end_error' if i == 2 else 'end']
        begin, returned, callback, end = steps
        assert begin[4] == returned[4] == callback[4] == 0
        assert begin[3] == returned[3] == (records[1][-1][3] if i == 2 else main)
        assert callback[3] == end[3] != main
        assert end[4] == {2: -1, 42: 0}.get(i, 1)
    assert list(callbacks.values()) == [1, 1, 30, 11]
    assert records[1][-1][3] != records[3][-1][3]
    assert records[3][-1][3] != records[5][-1][3] == records[32][-1][3]
    assert records[32][-1][3] != records[35][-1][3] == records[2][-1][3]
    assert records[1][-1][2] < records[2][0][2] < records[3][0][2] <= int(marks[0][4])
    for i in range(1, 21):
        read, following, send = (3 if i == 1 else 2*i), 2*i+2, 2*i+3
        assert (int(marks[i-1][4]) < records[read][-1][2] <= records[following][0][2]
                < records[send][0][2] < records[send][-1][2] <= int(marks[i][4]))
    eof, closed, retiring, released, settled, final = marks[-6:]
    assert (int(marks[20][4]) < records[42][-1][2] <= int(eof[4]) < int(closed[4]) <
            int(retiring[4]) < int(released[4]) < records[2][2][2] <= records[2][-1][2] <=
            int(settled[4]) < int(final[4]))
    print('43 submissions, all deferred, 41 data or accept results, EOF and disposed rearm')
    print('callback counts by generation', list(callbacks.values()), '| pending by guard', pending_at_meter)
    return {tid: generations[tid][0] for tid in callbacks}


def types(cut):
    return Counter(h[1] for h in cut['handles'])


def difference(a, b):
    counts = types(b)
    counts.subtract(types(a))
    return {k: v for k, v in counts.items() if v}


def snapshots(data, lines, samples, zero, frequency, callbacks):
    cuts = data['cuts']
    expected = [i for i, r in enumerate(lines) if
                (r[0] == 'sample' and r != samples[-1]) or
                (r[0] == 'point' and r[1] in ('accepted', 'done', 'closed', 'settled'))]
    assert len(cuts) == 43 and [c['line'] for c in cuts] == expected
    meters, pairs, seen, stopped = [], [], {}, set()
    first_retired = {}
    last = zero
    for cut in cuts:
        r = lines[cut['line']]
        assert last < cut['start'] <= cut['capture'] <= cut['end']
        last = cut['end']
        handles, threads = cut['handles'], cut['threads']
        assert len(handles) == len({h[0] for h in handles})
        assert len(threads) == len({t[0] for t in threads})
        states = {tid: flag for tid, birth, flag in threads}
        references = Counter(tid for _, kind, flags, tid in handles if kind == 2 and flags & 8)
        assert all(not (h[2] & 2) for h in handles)
        assert sum(references.values()) == types(cut)[2] and set(references) <= states.keys()
        for tid, born, flag in threads:
            assert flag in (0, 1) and born >= data['birth']
            assert seen.setdefault(tid, born) == born and (tid not in stopped or flag)
            if flag:
                stopped.add(tid)
        sample = r[0] == 'sample'
        if sample:
            assert int(r[2]) * frequency <= 1000 * (cut['start'] - zero)
        else:
            assert int(r[4]) <= cut['start']
        if sample:
            meters.append(cut)
        if r[:2] == ['point', 'done']:
            pairs.append(cut)
        # The external capture overlaps the disposal callback, after Close.
        if sample and len(meters) == 18:
            assert (cut['before'], len(handles), cut['after']) == (305, 310, 312)
            released, callback, result = lines[cut['line']+2:cut['line']+5]
            assert released[:2] == ['point', 'released']
            assert callback[2:5] == ['2', 'rearm', 'callback'] and result[2:5] == ['2', 'rearm', 'end_error']
            assert int(released[4]) < cut['start'] < int(callback[5]) < cut['capture'] <= cut['end'] < int(result[5])
            continue
        assert cut['before'] == len(handles) == cut['after'] == int(r[3 if sample else 5])
        for tid in stopped:
            assert states[tid] == 1 and references[tid] == 1 and seen[tid] == callbacks[tid]
            first_retired.setdefault(tid, cut['capture'])
        if sample:
            assert sum(t[2] == 0 for t in threads) == int(r[6])
        if sample and len(meters) == 20:
            assert {tid: seen[tid] for tid in callbacks} == callbacks
            assert stopped == set(list(callbacks)[:3]) and len(stopped) == 3
            assert set(first_retired) == stopped
    assert len(meters) == 20 and len(pairs) == 20
    assert difference(meters[0], meters[-1]) == {0: 2, 2: 8, 4: 27, 6: 2}
    for left, right in ((meters[6], meters[7]), (pairs[14], pairs[17]),
                        (meters[9], meters[10]), (meters[16], meters[18])):
        assert difference(left, right) == {2: 1, 4: 4}
    def targets(cut):
        return Counter(h[3] for h in cut['handles'] if h[1] == 2)
    for start, end, worker in [(6, 7, list(callbacks)[2]), (9, 10, list(callbacks)[3])]:
        assert targets(meters[end]) == targets(meters[start]) + Counter([worker])
    closing = list((targets(meters[18]) - targets(meters[16])).elements())
    assert len(closing) == 1 and closing[0] not in callbacks
    # One observed slot changed its target. Its number cannot identify an object.
    def linked(cut):
        return {h[0]: h[3] for h in cut['handles'] if h[1] == 2}
    previous, current = linked(meters[5]), linked(meters[6])
    assert any(previous[k] != current[k] for k in previous.keys() & current.keys())
    assert difference(pairs[14], pairs[15]) == {2: 1, 4: 4, 0: 1}
    assert difference(pairs[15], pairs[17]) == {0: -1}
    assert samples[-1][3:9] == ['311', '311', '311', '7', '4', '0']
    print('95 s vs startup, by kind (0 unknown, 2 thread, 4 event, 6 semaphore)', difference(meters[0], meters[-1]))
    print('terminated thread IDs, first observed terminated (s), span to final typed reading (s)',
          [(tid, round((stamp-zero)/frequency, 3), round((meters[-1]['capture']-stamp)/frequency, 3))
           for tid, stamp in first_retired.items()], '| last poll untyped')
    print('ms inside meters', sum(int(r[-1]) for r in samples)*1000/frequency,
          '| observer cuts', sum(c['end']-c['start'] for c in cuts)*1000/frequency)


def verify(data):
    previous = check_sources(data)
    lines, marks, samples, zero, frequency, main = envelope(data)
    callbacks = operations(lines, marks, main)
    matched_traffic(previous, marks, lines)
    snapshots(data, lines, samples, zero, frequency, callbacks)


def collection_context():
    """Retrospective only. Use H2's late connected intervals through lw338."""
    rows = {}
    for n, _, boot, readings in boots():
        if not any(r['clients'] for r in readings):
            continue
        tags = [line.split('\t')[:2] for line in boot['visit']]
        times = [int(t) for name, t in tags if name in ('started', 'pulse')]
        login, = [int(t) for name, t in tags if name == 'login']
        left = [int(t) for name, t in tags if name == 'disconnect']
        rs = [r for r in readings if r['kind'] in ('started', 'pulse')]
        assert len(left) <= 1 and len(times) == len(rs)
        for i, (x, y, a, b) in enumerate(zip(times, times[1:], rs, rs[1:])):
            if x < login + 1200000000 or not 0 < y-x <= 60000000 or (left and y >= left[0]):
                continue
            if a['clients'] == b['clients'] == 1 and a['saves'] == b['saves']:
                assert a['kind'] == b['kind'] == 'pulse'
                counts = tuple(b['gc%d' % g] - a['gc%d' % g] for g in range(3))
                key = (n, boot['index'], i)
                assert key not in rows and min(counts) >= 0
                rows[key] = (counts, b['handles'] - a['handles'], b['handles'] - rs[0]['handles'])

    assert len(rows) == 307 and len({key[:2] for key in rows}) == 16
    events = sorted(key for key, r in rows.items() if r[0][2])
    assert len(events) == len({key[:2] for key in events}) == 8
    checks = []
    for n, boot, index in events:
        # Same connection, two earlier intervals versus collection and the
        # following interval. A collection counter is not a finalizer trace.
        a, b, c, d = [rows[n, boot, index+j] for j in (-2, -1, 0, 1)]
        assert a[0] == b[0] == d[0] == (0, 0, 0) and c[0][2] == 1
        assert d[2] > 0
        checks.append((n, boot, index, a[1]+b[1], c[1]+d[1], d[2], c[0]))
    assert [r[3] for r in checks] == [5, 5, 1, 5, 2, -1, 2, -2]
    assert [r[4] for r in checks] == [2, -70, -50, -64, -82, -65, -66, -85]
    assert [r[5] for r in checks] == [71, 25, 25, 41, 20, 55, 66, 59]
    assert [r[6] for r in checks] == [(1, 1, 1)] + [(2, 1, 1)]*7
    # Overlapping comparison windows in the same historical subset. Require
    # both earlier intervals and the next one. Exclude generation 2 in the
    # interval immediately before the pair or either interval of that pair.
    others = []
    for n, boot, i in rows:
        series = [rows.get((n, boot, i+j)) for j in (-2, -1, 0, 1)]
        if all(series) and not any(r[0][2] for r in series[1:]):
            others.append(series[2][1] + series[3][1])
    assert (len(others), min(others), max(others)) == (237, -5, 12)
    print('Overlapping comparisons without nearby generation 2', len(others), min(others), max(others))
    print('Older visits (ID, boot, prior pulse index, preceding delta, event delta, above startup, GC increments)')
    for record in checks:
        print(*record)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    raw = (ROOT / 'docs/living-world/evidence' / NAME).read_bytes()
    assert sha256(raw).hexdigest() == '22b18411eedcb8e09447752e9194061b5e4ba03a602364c1b75da1895ea0f6de'
    verify(json.loads(raw))
    if sys.argv[1:] == ['--history']:
        collection_context()
    else:
        assert not sys.argv[1:]
