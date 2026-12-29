"""Offline cases for an unsaved observer. Never open a client, start a server or change a stop."""
import gzip
import json
import re
import sys
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from itertools import chain
from random import Random
from statistics import median

from check_handle_lifetime import EVIDENCE, ramps
from observer_policy import (BLOCK, EXIT, GIB, MIB, REQUIRED, SLOTS, CountHistory, ManualExit,
                             Meter, Observer, Operations, State, comparable, custody, reserves, slot)

WATCH = 'e7dd7f1d6fa6d6c5fd4fe810d28d3b0fd1307ccadc0a72efe294310d8c5f570b'
FIELDS = 'kind ms handles threads private virtual gc2 queue loops carry clients saves bodies residents working managed processorTicks'.split()
ARCHIVE = '2e4550616809edca07819bb8062d63a87a518318b6d28014ae6ebe9f5c387c10'
PIN = '91cd7bb90a3b6221ea9a4748cec18a279278a8f492338bcd4b0d3f67e2943f8a'


def redact(source):
    assert sha256(source).hexdigest() == WATCH
    record = json.loads(source)
    boot, = record['boots']
    assert not record['success'] and record['stop'] == 'Growth of handles'
    assert len(boot['rows']) == len(boot['guard']) == len(boot['closedCounts']) == 13
    for row, line, guard in zip(boot['rows'], boot['closedCounts'], boot['guard']):
        assert line.split('\t') == list(map(str, row.values()))
        assert guard.split('\t')[2:6] == [row['kind'], str(row['ms']), str(row['queue']), str(row['handles'])]
    assert [line.split('\t')[-1] for line in boot['guard']] == ['-']*12 + ['handles']
    assert not boot['save'] and not boot['writeReturned'] and not boot['stalls']
    return dict(sha256=WATCH, revision=record['head'], stop=record['stop'],
                fields=FIELDS, rows=[[r[k] for k in FIELDS] for r in boot['rows']], queues=boot['queues'])


def observation():
    compact = (EVIDENCE / 'watch1-health.json').read_bytes().replace(b'\r\n', b'\n')
    assert sha256(compact).hexdigest() == PIN
    witness = json.loads(compact)
    assert witness['fields'] == FIELDS and witness['sha256'] == WATCH
    raw = EVIDENCE.parents[2] / 'output/lw/watch1.json'
    if raw.exists():
        assert redact(raw.read_bytes()) == witness
        print('Original watch1 SHA and reduced record matched')
    else:
        print('Pinned health extract only, local original unavailable')
    rows = [dict(zip(FIELDS, a, strict=True)) for a in witness['rows']]
    queues = witness['queues']
    assert [r['ms'] for r in rows[1:]] == [q[0] for q in queues]
    assert [r['handles'] for r in rows[::3]] == [406, 424, 436, 461, 464]
    values = [[r[k] for r in rows] for k in ('handles', 'queue')] + [list(a) for a in zip(*queues)][1:]
    assert sum(max(0, len(v)-4*step) for v in values for step in (1, 3)) == 44
    assert [list(ramps(v)) for v in values] == [[(12, 3)], [], [], [], []]
    assert rows[-1]['ms'] == 61866 and all(r['saves'] == r['carry'] == 0 for r in rows)
    # No new PID/birth or ownership proof in this archive. Do not synthesize it.
    assert Observer(None).pulse(None, 0, meter(rows[0]), None, {}).state == State.UNKNOWN
    return rows


def archives():
    index = sha256()
    for f in sorted(EVIDENCE.glob('lw*.json.gz')):
        m = re.fullmatch(r'lw(\d+)\.json\.gz', f.name)
        if not m or int(m[1]) > 389:
            continue
        data = f.read_bytes()
        index.update((f.name + ' ' + sha256(data).hexdigest() + '\n').encode('ascii'))
        for boot in json.loads(gzip.decompress(data)).get('boots', []):
            rows = boot.get('rows', [])
            if rows and isinstance(rows[0], dict) and 'handles' in rows[0]:
                yield f'lw{m[1]}.{boot["index"]}', rows
    assert index.hexdigest() == ARCHIVE


def meter(r):
    return Meter(**{k: r[k] for k in Meter.__annotations__})


def replay(watch):
    openings, alerts, peaks, rises, blocks, queues = Counter(), Counter(), Counter(), [], [], []
    for tag, rows in chain(archives(), [('watch1', watch)]):
        if len(rows) >= 13 and all(r['kind'] in ('started', 'pulse') for r in rows[:13]):
            opening = rows[:13]
            openings[any(x['clients'] for x in opening),
                     bool(list(ramps([x['handles'] for x in opening])))] += 1
        # Truncate BEFORE the first observed save or sampled disconnect. Never stitch separate boots.
        samples, online = [], False
        for r in rows:
            if r['kind'] not in ('started', 'pulse') or r['saves'] or (online and not r['clients']):
                break
            samples.append(r)
            online |= r['clients'] == 1
        if not online:
            continue
        samples = [meter(r) for r in samples]
        profile = CountHistory()
        for i, v in enumerate(samples):
            older = [p.handles for p in samples[:i+1] if v.ms-p.ms <= 60_000]
            for name, amount in dict(handles=v.handles, start=samples[0].handles,
                                     delta=v.handles-samples[0].handles, minute=v.handles-min(older),
                                     jump=v.handles-samples[max(0,i-1)].handles, threads=v.threads,
                                     virtual=v.virtual, private=v.private).items():
                peaks[name] = max(peaks[name], amount)
            assert profile.add(v.ms, v.handles) == ([], []), (tag, i)
            assert v.threads < 48 and v.private < 192*MIB and v.virtual < 512*MIB
            assert not v.carry and (i == 0 or v.loops)
        raw = list(ramps([v.handles for v in samples]))
        assert profile.crossings == len(raw)
        queues.extend((tag, i, stride) for i, stride in ramps([v.queue for v in samples]))
        alerts.update(boots=1, alerts=bool(raw), readings=len(samples),
                      windows=profile.windows, hits=profile.crossings)
        blocks.extend((tag, low - samples[0].handles) for low in profile.floors)
        if len(samples) >= 25 and all(v['clients'] == 1 for v in rows[12:25]):
            rises.append((any(i <= 12 for i, _ in raw), samples[24].handles - samples[12].handles))
    assert openings == {(True, True): 29, (True, False): 18, (False, False): 242}
    assert alerts == dict(boots=58, readings=1335, alerts=35, hits=350, windows=1793), alerts
    assert queues == [('lw263.0', 12, 3)], queues
    assert blocks == [('lw132.0', 17), ('lw147.0', 22), ('lw263.0', 52)]
    assert [peaks[k] for k in ('start', 'handles', 'delta', 'jump', 'minute', 'threads')] == [436,552,146,55,77,28]
    assert len(rises) == 18 and min(v for _, v in rises) == 14
    assert [median(v for hit, v in rises if hit == k) for k in (True, False)] == [14, 16]
    print('Opening raw alarms 29/47 with and 0/242 without a sampled client')
    print('Unsaved prefixes', dict(alerts), '| observed peaks', dict(peaks))
    print('New handle stops projected 0, non-handle queue signals', queues, '| complete blocks', blocks)
    print('58/58 incomplete for prospective operation. No historical stop reclassified.')


def mechanisms():
    for name, digest in (
        ('handle-lifetime', 'f5616627cf6eae2085efac502f2721c91cdb2117c874655072734deab359e5ad'),
        ('connection-lifetime', '22b18411eedcb8e09447752e9194061b5e4ba03a602364c1b75da1895ea0f6de'),
        ('handle-ownership', '6f74aecd35af70167ec21aee77681c61d7e35fd1d20c0eeb59d41f028b617e4e')):
        data = (EVIDENCE / (name+'.json')).read_bytes()
        assert sha256(data).hexdigest() == digest
        record = json.loads(data)
        if name == 'handle-ownership':
            totals = []
            for variant in ('clean', 'retained'):
                trajectory = record[variant]['checkpoints']
                totals.append([c['total'] for c in trajectory])
                for i, c in enumerate(trajectory):
                    issued = list(range(4 + 2*((i+1)//2)))
                    actual = custody(issued, c['live'], c['retired'], c['due'])
                    assert actual is (variant == 'clean' or i < 2)
            assert totals[0] == totals[1] and not list(ramps(totals[0]))
        else:
            for c in record.get('cases', [record]):
                h = CountHistory()
                for entry in c['lines']:
                    if entry.startswith(('sample ', 'stop ')):
                        assert h.add(*map(int, entry.split()[2:4])) == ([], [])
                assert h.crossings == int(c.get('mode') == 'apm')
    print('H2 and H6 raw signals retained. H3 equal totals separated by custody at first overdue checkpoint.')


def synthetic_trends(watch):
    # All post-history samples, including the continuation of watch1, are artificial.
    def project(name, fn, seconds, expected=None, prefix=()):
        h = CountHistory()
        for r in prefix:
            assert h.add(r['ms'], r['handles']) == ([], [])
        base = prefix[-1]['ms'] + 5000 if prefix else 0
        findings = []
        for i in range(seconds//5+1):
            t = base + i*5000
            bad, gaps = h.add(t, fn(i))
            assert not gaps
            if bad:
                findings = bad
                break
        assert (expected is None and not findings) or expected in findings, (name, findings, t)
        assert len(h.raw) <= 13 and len(h.bucket) <= 72 and len(h.floors) <= 288
        print(f'{name}: {findings or "within envelope"} at {t/1000:g}s, raw windows hit {h.crossings}')
        return h, t

    def churn(i):
        return 460 + 5*(i % 12)

    h, _ = project('watch1 then plateau', lambda i: 464, 24*3600, prefix=watch)
    # One in the real prefix. A flat first artificial sample still completes an overlapping rise.
    assert list(ramps([x['handles'] for x in watch] + [464])) == [(12,3), (13,3)]
    assert h.crossings == 2
    project('cyclic recovery', churn, 48*3600)
    project('one permanent step', lambda i: 420 + 32*(i >= 165), 24*3600)
    project('bounded variation', lambda i: churn(i) + (i//60)%5 - 2, 24*3600)
    _, t = project('one per ten minutes', lambda i: churn(i)+i//120, 2*3600, 'slow-drift')
    assert t == 18*BLOCK
    _, t = project('one per twenty minutes', lambda i: 460 + i//240, 24*3600, 'slow-drift')
    assert t == 36*BLOCK
    _, t = project('one per hour', lambda i: 460 + i//720, 24*3600, 'slow-drift')
    assert t == 144*BLOCK
    _, t = project('one per two hours', lambda i: 460 + i//1440, 48*3600, 'slow-drift')
    assert t == 288*BLOCK
    _, t = project('drift after a day', lambda i: churn(i)+max(0,i-17280)//120, 26*3600, 'slow-drift')
    assert 24*3600_000 < t <= 24*3600_000 + 18*BLOCK
    _, t = project('step (+4/3min)', lambda i: 460+4*(i//36), 2*3600, 'slow-drift')
    assert t <= 18*BLOCK
    project('noisy climbing floor', lambda i: 450+i//120-(i//60)%2, 2*3600, 'slow-drift')
    _, t = project('one low each block', lambda i: 460 if i%60 == 59 else 460+12*(i//60),
                   1800, 'rising-floor')
    assert t == 3*BLOCK
    project('accelerating', lambda i: 460+(i*i)//144, 1800, 'handle-budget')
    project('sustained high', lambda i: 410+min(128, 4*i), 900, 'high-floor')
    project('spike then drop', lambda i: 410 + 64*(i == 2), 600, 'handle-jump')
    project('dip then fast rise', lambda i: (470, 410, 461, 506)[min(i,3)], 60, 'handle-minute')
    for last, expect in [(511, []), (512, ['startup'])]:
        assert CountHistory().add(0, last) == (expect, [])
    for first, boundary in [(400, 592), (490, 640)]:
        h = CountHistory()
        assert h.add(0, first) == ([], [])
        for i in range(1, 41):
            assert h.add(i*5000, first+(boundary-first-1)*i//40) == ([], [])
        assert h.add(205000, boundary) == (['handle-budget'], [])
    for at, expected in [(60_000, ['handle-minute']), (60_001, [])]:
        h = CountHistory()
        for i in range(12):
            assert h.add(i*5000, 410+8*i) == ([], [])
        assert h.add(at, 506) == (expected, [])
    h = CountHistory()
    for i in range(30):
        assert h.add(i*10000, 410) == ([], [])
    assert h.add(BLOCK, 410) == ([], ['incomplete-block'])


def jitter():
    # Fixed seeds. Vary report alignment, cycle length and noise independently of observer clocks.
    elapsed = []
    for bounded in (True, False):
        for shape in range(6 if bounded else 5):
            for seed in range(12 if bounded else 8):
                rng = Random(seed)
                h = CountHistory()
                t = 0
                while t < 86_400_000:
                    s = t//1000
                    if bounded:
                        variants = (s%230//15*5, s%300//15*5, s%365//15*5,
                                    s%300//15*5 + rng.randrange(-1,2), rng.randrange(-8,9),
                                    s%230//15*5 + rng.randrange(-2,3))
                    else:
                        variants = (s%270//15*5 + s//600, s%233//15*5 + s//600, s%16//4*2 + s//1200,
                                    s%270//15*5 + rng.randrange(-3,4) + s//600,
                                    s%230//15*5 + rng.randrange(-3,4) + s//1200)
                    bad, gaps = h.add(t, 460 + variants[shape])
                    assert not gaps
                    if bad:
                        assert not bounded and bad == ['slow-drift'], (shape, seed, bad)
                        elapsed.append(t)
                        break
                    t += rng.randrange(5000,5300)
                else:
                    assert bounded, (shape, seed)
    assert len(elapsed) == 40
    print('Jittered synthetic days 72/72 bounded, 40/40 drifting caught at',
          min(elapsed)//60000, 'to', max(elapsed)//60000, 'minutes')


def storage():
    floor = [2*GIB, 2*GIB, 102*GIB+1, 4*GIB+1, 4*GIB-1, 64*MIB-1]
    assert reserves(*floor).state == State.NORMAL
    for i in range(len(floor)):
        wrong = floor.copy()
        wrong[i] += -1 if i < 4 else 1
        assert reserves(*wrong).state == State.UNHEALTHY
        wrong[i] = None
        assert reserves(*wrong).state == State.UNKNOWN
    mixed = reserves(None, 0, *floor[2:])
    assert mixed.state == State.UNHEALTHY and mixed.why == ('commit', 'physical')
    # Verify every byte interval is disjoint and rotation rewrites only its own oldest slot.
    end = 0
    for key, (capacity, width) in SLOTS.items():
        for j in range(capacity):
            assert slot(key, j, width) == end
            assert slot(key, j+365*capacity, width) == (None if key == 'pilot' else end)
            end += width
        assert slot(key, -1, 1) is None and slot(key, 0, width+1) is None
    assert slot('pilot', 0, 1) == 3104*1024 and slot('pilot', 512, 1) is None
    assert end == 3360*1024 < 4*MIB and slot('chat', 0, 1) is None
    print('Host/disk boundaries and circular slot arithmetic passed:', end//1024, 'KiB')


def recovery_gate():
    def log(*changes):
        return [(i, i*5000, sum(t <= i*5000 for t in changes)) for i in range(241)]

    first = (180000, 210000, 214000, 460, (30, 100, 100, 20, 10, 200), 460)
    later = (600000, 630000, 631000, 467, (29, 108, 100, 20, 10, 200), 467)
    good = log(60000, 180000, 600000)
    assert comparable(406, 1_200_000, good, [first, later])
    assert not comparable(406, 1_199_999, good, [first, later])
    assert not comparable(406, 1_200_000, good, [first])
    # Five minutes between GC reports, only 296 s between actual captures.
    for ms, expected in [(510000, False), (514000, True)]:
        assert comparable(406, 1_200_000, log(180000, 480000),
                          [first, (480000, 510000, ms, *later[3:])]) is expected
    assert not comparable(406, 1_200_000, log(180000,185000,600000),
                          [first, (185000,215000,215000,*first[3:]), later])
    for witness in (good[:85]+good[86:], log(180000,400000,600000), log(180000,600000,1195000),
                    log(180000,600000,600000), good[:-4]):
        assert not comparable(406, 1_200_000, witness, [first, later])
    for other in [first, None, (600000, 635000, 635000, *later[3:]), (600000,630000,640000,*later[3:]),
                  (*later[:5],468), (*later[:3],460,(30,109,91,20,10,200),460),
                  (*later[:3],503,(30,143,100,20,10,200),503)]:
        assert not comparable(406, 1_200_000, good, [first, other])


def synthetic_lifecycle():
    server = (50, 9001)
    t = Meter(0, 420, 21, 100*MIB, 360*MIB, 1, 0, 0, 0)
    u = replace(t, ms=5000, handles=470, loops=10, queue=1)
    town = (4, 0, 1)
    complete = dict.fromkeys(REQUIRED, True)
    ended = dict.fromkeys(EXIT, True)
    good, bad, unknown = State.NORMAL, State.UNHEALTHY, State.UNKNOWN
    departed = ManualExit(True, True, 0, 0)

    def start():
        s = Observer(server)
        assert s.pulse(server, 0, t, None, complete).state == good
        return s

    for key in REQUIRED:
        for value, state in [(False, bad), (None, unknown), (1, unknown)]:
            s = start()
            result = s.pulse(server, 1, u, town, {**complete, key:value})
            assert result.state == state and key in result.why
            assert s.pulse(server, 2, replace(u, ms=10000), town, complete) == result
            assert s.finish('safety-stop', 1, ended) == result
        assert start().pulse(server, 1, u, town, {k:True for k in REQUIRED-{key}}).state == unknown
    for key in EXIT:
        for value, state in [(False, bad), (None, unknown)]:
            assert start().finish('owner-close', 6000, {**ended, key:value}, departed).state == state
    for absent in [None, replace(departed, owner_requested=None), replace(departed, guest_logged_in=False),
                   ManualExit(True, True, 5500, 5500), ManualExit(True, True, 0, 1)]:
        assert start().finish('owner-close', 6000, ended, absent).state == unknown
    assert start().finish('owner-close', 11500, ended, ManualExit(True, True, 5500, 5500)).state == good
    assert start().finish('validation-limit', 6000, ended, departed).state == unknown
    for s, limit in [(Observer(server), 150_000), (start(), 20_000)]:
        assert s.silence(limit-1) is None
        assert s.silence(limit).state == unknown
        assert s.pulse(server, 1, u, town, complete).state == unknown
    for owner, number, value, census in [
            ((51, 9001), 1, u, town), ((50, 9002), 1, u, town), (None, 1, u, town),
            (server, 0, u, town), (server, 2, u, town), (server, 1, None, town),
            (server, 1, replace(u, ms=0), town), (server, 1, replace(u, handles=True), town),
            (server, 1, replace(u, ms=20000), town), (server, 1, replace(u, gc2=0), town),
            (server, 1, u, None), (server, 1, u, (4, 0, 5))]:
        assert start().pulse(owner, number, value, census, complete).state == unknown
    for change in [dict(threads=48), dict(private=192*MIB), dict(virtual=512*MIB),
                   dict(carry=1), dict(loops=0), dict(handles=484)]:
        assert start().pulse(server, 1, replace(u, **change), town, complete).state == bad
    result = start().pulse(server, 1, replace(u, ms=20000, handles=640), town, complete)
    assert result.state == bad and set(result.why) == {'handle-budget', 'cadence'}
    result = start().pulse(server, 1, replace(u, gc2=None, handles=640), town, complete)
    assert result.state == bad and {'handle-budget', 'meter'} <= set(result.why)
    assert start().pulse(server, 1, replace(u, handles=483, threads=47,
                                             private=192*MIB-1, virtual=512*MIB-1), town, complete).state == good
    for field in ('timers', 'waiting', 'routes', 'reserved'):
        for stride in (1, 3):
            s = start()
            for i in range(1, 4*stride + (1 if field == 'timers' else 2)):
                queues = [1, 1, 1]
                if field != 'timers':
                    queues[('waiting','routes','reserved').index(field)] = (i-1)//stride
                m = replace(u, ms=i*5000, queue=i//stride if field == 'timers' else 1)
                decision = s.pulse(server, i, m, tuple(queues), complete)
            assert decision.why == (field,) and decision.state == bad
    s = start()
    for i in range(1,5):
        facts = complete if i < 4 else dict(complete, no_write=False, ownership=None)
        result = s.pulse(server, i, replace(u, ms=i*5000, handles=t.handles+i), town, facts)
    assert result.state == bad and set(result.why) == {'no_write', 'ownership'} and s.counts.flags == (1,)
    assert custody([1,2], [1], [2], [2]) is True
    assert custody([1,2], [1], [2], [1]) is False
    for args in [([1],[1],[],[2]), ([1],[1],[1],[]), ([1],[],[],[]),
                 ([1,1],[1],[],[]), ([],[],[1],[]), ([1],[],[1,1],[])]:
        assert custody(*args) is None
    ops = Operations()
    assert ops.check([1,2], [1,2], [], []) is True
    assert ops.check([3,4], [1,4], [2,3], [2,3]) is True
    assert ops.check([], [], [1,4], [1,4]) is True
    for new in ([4], [6], [5,5]):
        assert ops.check(new, new, [], []) is None
    assert ops.check([5], [5], [], [5]) is False
    for why, delay, answer in [('owner-close', 6000, good), ('owner-close', 5999, unknown),
                               ('owner-close', 20001, bad),
                               ('disconnect', 6000, bad), ('supervisor-fault', 1, bad),
                               ('child-fault', 0, bad), ('unobserved', 0, unknown)]:
        s = start()
        assert s.pulse(server, 1, u, town, complete).state == good
        assert s.finish(why, delay, ended, departed).state == answer
        try:
            s.pulse(server, 2, replace(u, ms=10000), town, complete)
        except ValueError:
            pass
        else:
            raise AssertionError('reopened terminal session')
    print('Synthetic resource, identity, missing-evidence, both-stride and teardown controls passed')


if __name__ == '__main__':
    if not __debug__ or sys.argv[1:] != ['--offline']:
        raise SystemExit('Use python -B scripts/living-world/check_observer_policy.py --offline with assertions on')
    case = observation()
    replay(case)
    mechanisms()
    synthetic_trends(case)
    synthetic_lifecycle()
    storage()
    recovery_gate()
    jitter()
    print('Offline proposal only. No native authorization, readiness or gameplay credit.')
