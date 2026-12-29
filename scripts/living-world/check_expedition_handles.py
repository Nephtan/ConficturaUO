"""Read only the existing process, connection and phase records. No game or client."""
from collections import Counter
from hashlib import sha256
import gzip
import json
import subprocess
import xml.etree.ElementTree as ET

from check_first_expedition import ROOT
from check_handle_lifetime import ramps
import lab
import visit_display


def cohort():
    # All visits from the first ownership overlay through the last expedition.
    visits = {}
    for n in range(342, 354):
        path = ROOT / 'docs/living-world/evidence' / f'lw{n}.json.gz'
        case = json.loads(gzip.decompress(path.read_bytes()))
        if 'owners' not in case.get('visitEdges', {}):
            continue
        assert case['args']['label'] == f'lw{n}' and case['args']['world'] == 'empty'
        if len(case['boots']) < 2:
            assert n in (342, 351) and not case['success']
            continue
        visits[n] = case
    assert list(visits) == [343, 349, 350, 352, 353]
    ref = visits[353]
    assert len(ref['coreInputs']) == 123
    for key, file in [('source', 'VisitEdges.cs.txt'), ('owners', 'VisitOwnership.cs.txt')]:
        source = (lab.here / file).read_bytes().replace(b'\r\n', b'\n')
        assert ref['visitEdges'][key] == sha256(source).hexdigest()
    assert all(v['coreInputs'] == ref['coreInputs'] and v['visitEdges'] == ref['visitEdges']
               for v in visits.values())
    return visits


def builds(visits):
    # The accepted marker in these records runs only after EndAccept.
    # The older standalone asynchronous case used synchronous Accept.
    for data in visits.values():
        image = data['images']['x86']
        host = image['hostProfile']
        assert (host['build'], host['machine'], host['magic']) == ('Release|x86', 0x14c, 0x10b)
        assert image['exe'] == data['boots'][1]['exe']
        assert {'/p:Configuration=Release', '/p:Platform=x86', '/p:PlatformTarget=x86'} <= set(image['flags'])
        assert not any('defineconstants' in flag.lower() for flag in image['flags'])

    ref = visits[353]
    assert ref['head'] == '22e00700f12ebe5723459385704eaeb0f1556798'
    # The visits all have the same inputs. Preserve CRLF as staged on Windows.
    def original(name):
        path = ref['head'] + ':Data/System/Source/' + name
        return subprocess.check_output(['git', 'show', path], cwd=ROOT).replace(b'\n', b'\r\n')

    project = original('Server.csproj')
    assert sha256(project).hexdigest() == ref['coreInputs']['Server.csproj']
    tree = ET.fromstring(project)
    assert tree.find('{*}PropertyGroup/{*}TargetFrameworkVersion').text == 'v4.8'
    release, = [g for g in tree.findall('{*}PropertyGroup') if 'Release|x86' in g.get('Condition', '')]
    assert release.find('{*}DefineConstants').text == 'TRACE'
    for name in ('Network/Listener.cs', 'Network/NetState.cs'):
        assert ref['visitEdges']['sites'][name] == [sha256(original(name)).hexdigest(), ref['coreInputs'][name]]
    listener = original('Network/Listener.cs').decode('utf-8-sig')
    arm = listener.index('#else', listener.rindex('#if Framework_4_0'))
    assert (arm < listener.index('accepted = listener.EndAccept(') < listener.index('if (VerifySocket(accepted))')
            < listener.index('listener.BeginAccept(m_OnAccept') < listener.index('#endif', arm))
    print('Five Release x86 visits | .NET Framework 4.8, TRACE | asynchronous accept')


def history(n, boot, increases, decreases):
    # Native refusal publishes the process count but skips the two later flushes.
    rows = boot['rows']
    stopped = n in (350, 353)
    assert boot['index'] == 1 and rows[0]['kind'] == 'started'
    assert all(r['kind'] == 'pulse' and not r['saves'] for r in rows[1:13])
    assert ['\t'.join(str(r[key]) for key in lab.fields) for r in rows] == boot['closedCounts']
    guards = [v.split('\t') for v in boot['guard']]
    assert [int(g[1]) for g in guards] == list(range(len(rows)))
    assert [int(g[5]) for g in guards] == [r['handles'] for r in rows]
    assert [(int(g[1]), g[-1]) for g in guards if g[-1] != '-'] == ([(12, 'handles')] if stopped else [])
    assert list(ramps([r['handles'] for r in rows])) == ([(12, 3)] if stopped else [])
    visit_display.edges(boot, stopped)
    edges = [v.split('\t') for v in boot['edges']]
    cuts = [v for v in edges if v[0] == 'edgecut']
    owners = [v.split('\t') for v in boot['owners'] if v.startswith('owner\t')]
    assert [int(c[5]) for c in cuts] == [r['handles'] for r in rows[:len(cuts)]]
    assert [int(v[1]) for v in owners] == list(range(len(cuts)))
    assert len({tuple(v[3:5]) for v in owners}) == 1
    assert all(v[2] == c[2] and int(v[3]) > 0 and int(v[4]) > 0 for c, v in zip(cuts, owners))
    assert all(int(c[4]) <= int(v[7]) for c, v in zip(cuts, owners))
    assert all(int(p[7]) <= int(q[7]) for p, q in zip(owners, owners[1:]))
    events = [v.split('\t') for v in boot['owners'] if v.startswith('life\t')]
    assert [int(v[1]) for v in events] == list(range(1, len(events)+1))
    retired = 'accepted verified member dispose closed queueing retired'.split()
    assert [v[2] for v in events if v[3] == '1'] == retired
    assert [v[2] for v in events if v[3] == '2'] == (retired[:3] if stopped else retired)
    assert all(int(v[5]) == sum(int(t[4]) <= int(v[7]) for t in events) for v in owners)
    assert all(v[5:7] == ['10', '2'] for v in owners[1:9])
    assert all(r['clients'] == 1 for r in rows[1:9])
    assert len({(r['gc0'], r['gc1'], r['gc2']) for r in rows[:12]}) == 1
    accepted, hz = int(events[0][4]), int(cuts[0][10])
    assert events[0][2:4] == ['accepted', '1'] and int(events[9][4]) < int(cuts[1][4])
    assert int(cuts[0][4]) < accepted and events[9][2:4] == ['retired', '1']
    assert all(r['handles'] == rows[1]['handles'] for r in rows[2:4])
    changes = []
    # Locate the adjacent reports straddling each elapsed offset. Use the same
    # monotonic clock as the listener. A phase marker is not an allocation site.
    for sec in (15, 30):
        pivot = accepted + sec*hz
        k = next(i for i, c in enumerate(cuts) if int(c[4]) >= pivot)
        assert k == {15: 4, 30: 7}[sec]
        batch = [(int(v[2]), int(v[4])-int(v[3]), v[5]) for v in edges if v[0] == 'edge'
                 and int(cuts[k-1][3]) < int(v[1]) <= int(cuts[k][3])]
        assert sum(d for t, d, phase in batch) == rows[k]['handles'] - rows[k-1]['handles'] > 0
        for tick, delta, phase in batch:
            (increases if delta > 0 else decreases)[phase] += abs(delta)
        after = [(t, d) for t, d, phase in batch if t >= pivot]
        assert after[0][1] < 0
        rise = next(t for t, d in after if d > 0)
        changes.append((round((after[0][0]-accepted)/hz, 6), round((rise-after[0][0])/hz, 6)))
    print(n, 'stride 3', [r['handles'] for r in rows[:13:3]], 'last four (handles, threads)',
          [(r['handles'], r['threads']) for r in rows[9:13]], 'first fall and wait to rise (s)', changes)
    return len(cuts), tuple(owners[0][3:5])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    up, down = Counter(), Counter()
    cases = cohort()
    builds(cases)
    processed = [history(n, v['boots'][1], up, down) for n, v in cases.items()]
    assert len({identity for count, identity in processed}) == 5
    assert sum(len(v['boots'][1]['rows']) for v in cases.values()) == 79
    assert sum(count for count, identity in processed) == 77
    assert (sum(up.values()), sum(down.values()), up['gap'], down['gap']) == (130, 51, 104, 46)
    assert up['packet'] == 1 and not down['packet'] and not up['ping'] and not down['ping']
    print('Changes between phase samples', dict(up), dict(down))
    for n in (350, 352, 353):
        solo = cases[n]['boots'][0]
        prefix = solo['rows'][:13]
        assert len(prefix) == 13 and all(not r['clients'] and not r['saves'] for r in prefix)
        assert not list(ramps([r['handles'] for r in prefix]))
        print(n, 'solo, different process and workload', [r['handles'] for r in prefix[::3]])
