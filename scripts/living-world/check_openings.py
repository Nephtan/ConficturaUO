"""Check skill bases, locks, caps, custody and actual v0/v1 marker continuity without running the game."""
from collections import Counter
import json
from pathlib import Path
import sys

from check_machine import published
from check_scale import read

# Independent expected job/trade and skill indexes in staff request order, including the timber alias.
fresh = [('Adventurer', '', 17, None), ('Mage', '', 25, 46), ('Merchant', '', 3, 4),
         ('Miner', '', 45, 7), ('Miner', 'Lumberjacking', 44, 11), ('Socialite', '', 29, 6),
         ('Crafter', 'Blacksmith', 7, 45), ('Crafter', 'Carpentry', 11, 44),
         ('Crafter', 'Bowcraft', 8, 44), ('Crafter', 'Tailoring', 34, 4), ('Crafter', 'Tinkering', 37, 45)]
builders = {'legacy'+str(i) for i in range(4)}
old = builders | {'oldadv', 'oldminer'}
full = old | {'new'+str(i) for i in range(11)}
markers = {'Legacy': 0, 'Created': 1, 'Qualified': 2, 'Raised': 3, 'TotalCap': 5}


def record(boot, cut):
    owners, skills, items = {}, {}, {}
    for line in boot['opening']:
        tag, kind, key, serial, *rest = line.split('\t')
        if tag != cut:
            continue
        if kind == 'owner':
            assert key not in owners and len(rest) == 13
            owners[key] = [serial] + rest
        elif kind == 'skills':
            assert key not in skills and len(rest) == 8
            vector = [tuple(map(int, s.split(','))) for s in rest[-1].split(';')]
            assert len(vector) == 58 and all(0 <= v <= cap and 0 <= lock <= 2 for v, cap, lock in vector)
            assert sum(s[0] for s in vector) == int(rest[-2]) <= int(rest[4])
            skills[key] = (serial, rest[0], tuple(map(int, rest[1:-2])), vector)
        else:
            assert kind == 'item' and serial not in items and len(rest) == 6
            items[serial] = [key] + rest
    assert set(skills) == set(owners) | {'control'} and skills['control'][:2] == ('1', 'Excluded')
    assert len({v[0] for v in skills.values()}) == len(skills)
    for k, row in owners.items():
        assert row[0] == skills[k][0] and row[4] == str(k == 'legacy3')
        assert items[row[6]][:2] == [k, row[0]]
        assert items[row[7]][:3] == [k, row[0], 'BankBox']
    for key, parent, *_ in items.values():
        assert parent == owners[key][0] or items[parent][0] == key
    return owners, skills, items


def custody(before, after):
    # ResidentRegistry.OwnsContainers requires both roots including an empty bank.
    a, _, items = before
    b, _, later = after
    for k in a:
        assert a[k][:-1] == b[k][:-1], k
    assert {s: v for s, v in later.items() if v[0] in a} == items


def continuity(older, newer):
    for k, p in older.items():
        q = newer[k]
        for field in ('serial', 'identity', 'school', 'transactions', 'lots'):
            assert p[field] == q[field], (k, field)
        assert p['plans'][0::2] == q['plans'][0::2]
        for field, value in p['profile'].items():
            assert q['profile'].get(field) == value, (k, field)
        assert not set(q['profile']).difference(p['profile'], ['CityBills'])


def join(row, image):
    owners, skills, _ = row
    assert set(image) == set(owners)
    for key, p in image.items():
        actor = owners[key]
        assert (int(actor[0]), actor[1], int(actor[5]), int(actor[12])) == (
            p['serial'], p['identity'], p['transactions'], p['school'])
        assert p['decision'] == markers[skills[key][1]]
        assert int(p['plans'][1]) == int(actor[13]) and p['lots'] == 0
        if key in builders:
            assert actor[2:4] == ['Builder', '']
            # The owner retains the historical deed serial after placement.
            assert (int(actor[8]) > 0) == (key in ('legacy1', 'legacy2'))
            if key == 'legacy1':
                assert row[2][actor[8]][:3] == [key, actor[6], 'StonePlasterHouseDeed']
            elif key == 'legacy2':
                assert actor[8] not in row[2] or row[2][actor[8]][0] != key
            assert all((int(actor[i]) > 0) == (key == 'legacy2') for i in (9, 10, 11))


def changes(before, after, mode):
    a, skills, _ = before
    b, other, _ = after
    assert skills['control'] == other['control']
    for k, actor in a.items():
        serial, marker, caps, vector = skills[k]
        values = list(vector)
        if mode == 'upgrade':
            assert marker == 'Legacy'
            if k == 'oldminer':
                assert caps == (0, 0, 0, 7000, 225) and sum(s[0] for s in vector) == 6999
                assert (values[45][0], values[7][0], values[0][2]) == (490, 409, 1)
                # The existing H26 default-cap change follows the skill decision.
                marker, caps = 'TotalCap', (10000, 0, 0, 10000, 250)
            else:
                pair = (11, 44) if k in builders else (17, int(actor[12]))
                if k == 'oldadv':
                    assert (vector[17][0], vector[pair[1]][0]) == (210, 280)
                    assert vector[42 if pair[1] == 40 else 40] == (1150, 1150, 2)
                for i in pair:
                    v, cap, lock = vector[i]
                    if v < 500:
                        assert lock == 0 and cap >= 500
                        values[i] = 500, cap, lock
                marker = 'Raised' if values != vector else 'Qualified'
        elif mode == 'donor' and k in ('oldadv', 'new3'):
            i = 17 if k == 'oldadv' else 45
            assert vector[i][0::2] == (500, 0) and vector[0][0::2] == (0, 0)
            values[i] = (499, *vector[i][1:])
            values[0] = (1, *vector[0][1:])
        assert other[k] == (serial, marker, caps, values), (k, mode, marker)
        assert int(b[k][-1]) == int(actor[-1]) + (2 if mode == 'admit' else 0), (k, mode, 'epoch')
    custody(before, after)


def verify(meta, last=3):
    assert __debug__ and meta['args']['probe'] == 'Openings' and last in range(4)
    trace = meta['skills']
    images, copies = trace['images'], trace['files']
    assert meta['input']['originalAccounts'] == 0 and meta['input']['opened']['sequence'] == 1
    assert len(copies['2']) == 66
    previous = meta['input']['oldBodies']
    assert set(previous) == builders
    cuts = []
    for i in range(last+1):
        boot = meta['boots'][i]
        assert boot['index'] == i and boot['save'] == (i < 3) and 'opening-error' not in boot
        tags = [r['kind'] for r in boot['rows']]
        assert tags == ['started', 'pulse', 'end'] + (['saved'] if i < 3 else [])
        assert all(r['healthy'] == 'True' and r['carry'] == r['accounts'] == r['clients'] == 0 and
                   r['saves'] == int(r['kind'] == 'saved') for r in boot['rows'])
        assert len(boot['queues']) == len(tags) and all(v[2:] == [0, 0] for v in boot['queues'])
        assert set(s.split('\t')[0] for s in boot['opening']) == set(tags) | {'entry'}
        if i < 3:
            assert published(boot) and boot['pair']['sequence'] == i+2
        entry, post = record(boot, 'entry'), record(boot, 'started')
        assert set(entry[0]) == [builders, old, full, full][i]
        assert set(post[0]) == (old if not i else full)
        assert all(record(boot, t) == post for t in tags[1:])
        if i == 0:
            join(entry, previous)
        else:
            changes(cuts[-1], entry, 'upgrade' if i == 1 else 'cold')
        changes(entry, post, ('admit', 'admit', 'donor', 'same')[i])
        key = str(i+2) if i < 3 else 'cold'
        image = images[key]
        join(post, image)
        continuity(previous, image)
        assert all(p['version'] == int(i > 0) for p in image.values())
        assert len(copies[key]) == 66
        cuts.append(post)
        previous = image
    if last > 0:
        assert copies['2'] == copies['veto'] == copies['restored']
        veto = trace['interruption']
        assert veto['exit'] == 73 and veto['partial'] == str(images['2']['oldadv']['serial']) + '\t500\t280\tPending'
        assert veto['refused'] == 'unhealthy\tpaused\tsave-veto' and not veto['rows'] and not veto['strategies']
        assert not veto.get('forced') and not veto['save'] and not veto['audited'] and 'runtime' not in veto
        owners, accepted, _ = cuts[1]
        for n, (job, trade, main, partner) in enumerate(fresh):
            k = 'new'+str(n)
            assert owners[k][2:4] == [job, trade] and accepted[k][1:3] == ('Created', (10000, 0, 0, 10000, 250))
            expect = {main: 500, partner or int(owners[k][12]): 500}
            if n == 0:
                expect[27] = 200
            assert {j: v for j, (v, _, _) in enumerate(accepted[k][3]) if v} == expect
    if last == 3:
        assert images['3'] == images['4'] == images['cold'] and copies['4'] == copies['cold']
        assert len(meta['boots']) == 4
        pins = trace['pins']
        assert len({v['proof']['inputs'] for v in pins.values()}) == 3
        assert pins['candidate']['proof'] == meta['registryProof']
        for k in ('v0', 'candidate'):
            path = Path(__file__).resolve().parents[2] / 'docs/living-world/evidence/starting-skills.json'
            assert pins[k]['inputs'] == json.loads(path.read_bytes())['canonicalSHA256' if k == 'v0' else 'candidateSHA256']
        assert {k for k in pins['fault']['inputs'] if pins['fault']['inputs'][k] != pins['candidate']['inputs'][k]} == {
            'DailyLife.cs', 'ResidentRegistry.cs'}
        outcome = Counter(s[1] for s in cuts[-1][1].values())
        print('Cold native decisions', dict(outcome), 'assets', len(cuts[-1][2]))
        print('Skill deltas in tenths', {k: sum(v[0] for v in cuts[1][1][k][3]) -
              sum(v[0] for v in cuts[0][1][k][3]) for k in sorted(old)})
        print('Two donors at 49.9, cap hold retained, no duplicate grants')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        sys.exit('Supply the one retained raw or gzipped receipt with assertions enabled')
    data = read(sys.argv[1])
    assert data['success']
    verify(data)
