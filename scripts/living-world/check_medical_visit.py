"""Reconstruct the one completed ClassicUO intervention from the frozen receipt, never a launch."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from check_handle_lifetime import EVIDENCE
from check_machine import published
import visit_care
import visit_display


def pins(run):
    root = Path(__file__).resolve().parents[2]
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root)

    assert git('rev-parse', run['head']+':Data').strip() == git('rev-parse', 'd0de97d8:Data').strip()
    assert git('rev-parse', run['head']+':Data').decode().strip() == run['dataTree']
    for name, expected in (
            ('VisitCare.cs.txt', run['probes']['VisitCare']),
            ('VisitOwnership.cs.txt', run['visitEdges']['owners']),
            ('VisitEdges.cs.txt', run['visitEdges']['source']),
            ('viewer.py', run['viewer']['driver']),
            ('visit_care.py', run['display']['careDriver']),
            ('visit_display.py', run['display']['driver'])):
        src = git('show', run['head']+':scripts/living-world/'+name)
        assert expected in {sha256(s).hexdigest() for s in (src, src.replace(b'\n', b'\r\n'))}, name
    assert all(run['coreInputs'][name] == v[1] for name, v in run['visitEdges']['sites'].items())


def records(boot, stream, kind):
    return [line.split('\t')[1:] for line in boot[stream] if line.startswith(kind+'\t')]


def safety(boots):
    windows = samples = 0
    processes = set()
    for i, boot in enumerate(boots):
        assert i == boot['index'] and boot['forceCompile'] and boot['exit'] in (0, 4294967295)
        visit_display.pressure(boot, 2)
        rows = boot['rows']
        for stride in (1, 3):
            windows += 2*max(0, len(rows)-4*stride) + 3*max(0, len(boot['queues'])-4*stride)
        edges = records(boot, 'edges', 'edgecut')
        assert [int(row[4]) for row in edges] == [r['handles'] for r in rows]
        samples += len(edges)
        hz = visit_display.edges(boot)[-1]
        info = visit_care.ledger(boot)
        assert list(info['process']) == boot['ownership']['process'] and info['events'] == (26, 40, 0)[i]
        processes.add(info['process'])
        life = records(boot, 'owners', 'life')
        if i == 1:
            closes = [int(t) for n, phase, key, t in life if phase == 'retired']
            assert len(closes) == 2 and not any(row['clients'] for row in rows[9:])
            assert int(edges[8][3]) < max(closes) <= int(edges[9][3])
            assert [row['handles'] for row in rows[8:-1]] == [466, 465] + [456]*9
        if boot['save']:
            assert published(boot) and boot['pair']['sequence'] == i+1
            assert info['closed'].count('start joined') == info['closed'].count('opened shut') == 6
            assert life[-2][1] == 'allclosed' and life[-1][1] == 'drained'
            change = records(boot, 'edges', 'edge')[-1]
            assert change[-2:] == ['post', '-'] and edges[-1][1] == 'saved'
            assert int(edges[-2][3]) < int(life[-2][-1]) <= int(life[-1][-1]) < int(change[1])
            print('after drain', i, *change[2:4], (int(change[1])-int(life[-1][-1]))*1000/hz, 'ms')
        else:
            assert not life and not boot.get('writeReturned') and 'client' not in boot
    assert (samples, windows, len(processes)) == (27, 108, 3)
    print('handle counts agree', samples, 'clear growth windows', windows)


def location(cut, serial):
    item, = [v for v in cut['bag'] if v[2] == serial]
    assert item[1] == 'pack' and item[3:7] == ['Bandage', '10', '0', 'True']
    return item[0]


def sales(boots):
    opening, visit, read = boots
    first = visit_care.continuity(opening, None)
    last = visit_care.continuity(visit, opening)
    cold = visit_care.continuity(read, visit)
    assert first['ids'] == cold['ids'] and first['ids'][:4] == ['1', '3', '4', '5']
    assert visit['previous'] == read['previous'] == opening['pair']
    assert visit['client']['established'] and visit['client']['exit'] == 0 and not visit['client'].get('watchdog')
    cuts = visit_care.history(visit)
    assert [r['tag'] for r in cuts] == ['loaded', 'login', 'posted', 'posted', 'accept', 'human-bought',
                                        'disconnect', 'posted', 'settled', 'final', 'end', 'saved']
    assert visit_care.inventory(cuts[8]) == visit_care.inventory(cold)
    assert last['internal'] == 'False' and cold['internal'] == 'True'
    assert not records(visit, 'visit', 'logout') and not any(v['clients'] for v in cuts[7:])
    assert cuts[6]['clients'] == 1 and cuts[6]['online'] == 'False'
    assert all(v['online'] == 'False' for v in cuts[6:])
    setup, = records(opening, 'care', 'public')
    bid, ask, bought, more, paid = records(visit, 'care', 'public')
    old, new = ask[5], more[5]
    assert old != new and setup[5:8] == [old, '10', '11'] and int(setup[4]) < cuts[1]['clock'] < int(ask[4])
    assert [r[0] for r in (bid, ask, bought, more, paid)] == ['posted','posted','human-bought','posted','settled']
    assert bid[2:4] == ['4','4'] and ask[2:4] == more[2:4] == ['3','3']
    assert bid[5:] == ['0','10','20','1','True','True'] and paid[2:4] == ['3','4'] and paid[4:8] == bid[4:8]
    assert paid[8:] == ['0','False','True'] and more[6:] == ['10','1','0','False','False']
    assert bought[2:] == ask[2:] and bought[6:] == ['10','11','1','True','False']
    menu = [records(visit, 'care', tag) for tag in ('entry', 'quote', 'reply')]
    stamps = []
    for (row,), button in zip(menu, ('0', '0', '1')):
        assert row[1:] == ['1', '3', ask[4], old, '10', '11', button, '3003', '973', '3001', '971']
        stamps.append(int(row[0]))
    player, buyer = [r for r in last['bill'] if r[1] == 'Sale']
    assert player[:8] == ['3', 'Sale', 'Settled', '1', old, '10', '11', '0']
    assert buyer[:8] == ['3', 'Sale', 'Settled', '4', new, '10', '20', '0']
    assert [r for r in last['bill'] if r[1] == 'Listing'] == [['4', 'Listing', 'Settled', '3', *buyer[4:]]]
    assert len(last['bill']) == 8
    assert [r[1] for r in last['bill']] == ['Grant','Practice','Practice','Sale','Sale','Grant','Purchase','Listing']
    assert last['bill'][6][5:7] == ['1', '11']
    assert any(v[2:5] == [last['bill'][6][4], 'Scissors', '1'] for v in cold['bag'] if v[0]=='4')
    assert [int(r[2])+int(r[3]) for r in cold['role']] == [89, 1011, 969]
    assert cold['slot'] == [['Bandage','0','2'],['Cloth','12','2'],['Scissors','1','11'],['SewingKit','2','9']]
    assert [location(row, old) for row in cuts[:5]] == ['3']*5
    assert [location(row, old) for row in cuts[5:] + [cold]] == ['1']*8
    assert all(new not in {v[2] for v in row['bag']} for row in cuts[:7])
    assert [location(row, new) for row in cuts[7:] + [cold]] == ['3']+['4']*5
    demand, offer, human, left, start, agreed = map(int, (bid[4], ask[4], player[-1], cuts[6]['clock'],
                                                          more[4], buyer[-1]))
    assert demand < offer < stamps[0] < stamps[1] < stamps[2] <= human <= int(bought[1]) < left
    assert 0 < human-offer < 600_000_000 and 600_000_000 <= agreed-demand < 3_000_000_000
    assert left < int(cold['shift'][-1][1]) <= start < agreed <= int(paid[1])
    assert any(left < int(s[0]) < start and s[1:4] == ['3', 'task', '0'] for s in records(visit, 'care', 'task'))
    assert len(cold['shift']) == 3 and cold['shift'][:2] == first['shift']
    assert [r['role'][1][-1] for r in (first,cuts[6],cuts[7],cold)] == ['38','38','28','28']
    assert cold['lot'][0][1:4] == [first['lot'][0][1], 'Gather', '28']
    assert cold['lot'][0][5:] == first['lot'][0][5:]
    assert len(cold['lot']) == 2 and cold['lot'][1] == first['lot'][1]
    bolt, opened, *_ = visit_care.history(opening)
    assert bolt['bag'][-2][3:5] == ['BoltOfCloth', '1'] and opened['role'][1][-1] == '50'
    kit = opened['bill'][1][4]
    assert [next(item[-1] for item in snap['bag'] if item[2] == kit)
            for snap in (opened, first, cuts[6], cold)] == ['61', '60', '60', '60']
    assert opened['lot'][0][1] == first['lot'][0][1] and opened['lot'][0][5] == first['lot'][0][5]
    assert any(r[2:5] == [cold['lot'][1][1], 'Bandana', '1'] for r in cold['bag'])
    assert any(v[1:4] == [new,'Gather','10'] for v in cuts[7]['lot'])
    assert all(row[10] == row[11] for snap in cuts for row in snap['role'])
    print('player paid at', (human-offer)/1e7, 's. Resident paid at bid/ask ages',
          (agreed-demand)/1e7, (agreed-start)/1e7, 's and', (agreed-left)/1e7, 's after disconnect snapshot')


if __name__ == '__main__':
    data = gzip.decompress((EVIDENCE/'lw343.json.gz').read_bytes())
    assert __debug__ and sha256(data).hexdigest() == 'b6be0f6f14afe056d8a9034abff6706b9f371098c58b9012fde899a0bc8f440e'
    run = json.loads(data)
    assert run['success'] and run['head'].startswith('718175c0') and not run['edits']
    g1, g2, cold = run['display']['images']
    assert g1[0] == 43 and g2[0] == 66 and cold == g2
    pins(run)
    safety(run['boots'])
    sales(run['boots'])
