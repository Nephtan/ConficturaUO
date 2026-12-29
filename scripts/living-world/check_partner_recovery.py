"""Replay one M3 local encounter. Never credit a lost live session from an opening or a save alone."""
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path
import subprocess
import sys

from check_first_expedition import ROOT, reconcile, pins_for, rows
from check_machine import published
import visit_display
import visit_expedition as base
import visit_recovery as case
import visit_tailor


def custody(cuts, cold):
    assert cuts['saved'] == cuts['end'] == cold['loaded']


def clocks(stream):
    """Check every logical increment and release, including each actor's four native cooldowns."""
    active, leaving, resets, joins = {}, {}, [], []
    advances = Counter()
    for r in stream:
        if r[0] in ('join', 'advance'):
            g, who = r[2:4]
            logical, delta = map(int, r[6:8])
            assert int(g) > 0 and int(who) > 0 and logical > 0
            if r[0] == 'join':
                assert who not in active and delta == 0
                joins.append((g, who))
            else:
                assert delta == 50000000 and active[who] == (g, logical - delta)
                advances[g, who] += 1
            active[who] = g, logical
        if r[0] == 'turn' and r[2] == 'turn_started':
            assert r[3] == r[6] and active[r[3]] == (r[4], int(r[7]))
        if r[0] != 'rebase':
            continue
        g, who = r[3:5]
        logical, wall = map(int, r[5:7])
        assert active[who] == (g, logical) and r[11] == '0'
        assert int(r[12]) <= int(r[13]) <= int(r[14]) and int(r[12]) >= wall
        if r[2] == 'before':
            assert who not in leaving
            leaving[who] = r
        else:
            assert r[2] == 'after' and who in leaving
            old = leaving.pop(who)
            assert r[3:7] == old[3:7] and int(old[14]) <= int(r[12])
            assert list(map(int, r[7:11])) == [wall + max(0, int(x)-logical) for x in old[7:11]]
            resets.append((who, *r[5:7]))
            del active[who]
    assert not leaving and not active and len(joins) == len(resets)
    assert Counter(resets) == Counter(tuple(x[2:]) for x in stream if x[0] == 'wall')
    return joins, advances


def actions(stream):
    """Match by lease identity, including a charge settled while a target leaves the group."""
    pending, used, done, points = {}, set(), [], {}
    for n, r in enumerate(stream):
        if r[0] == 'turn' and r[2] == 'turn_started':
            points[r[4], r[3]] = int(r[5]), r[7], 20
        if r[0] != 'ap':
            continue
        phase, key, g, rnd, who, target, kind, cost, left, logical = r[2:12]
        cost, left, rnd = map(int, (cost, left, rnd))
        assert 0 <= cost <= 20 and 0 <= left <= 20
        if phase == 'reserve':
            assert key not in used and (rnd, logical, left + cost) == points[g, who]
            assert r[13:15] == ['False', '0']
            pending[key] = n, r
            used.add(key)
        else:
            assert key in pending
            before, old = pending.pop(key)
            assert old[4:10] == r[4:10] and old[11] == logical
            assert phase in ('Commit', 'Refund', 'Cancel')
            assert left == int(old[10]) + (0 if phase == 'Commit' else cost)
            done.append((before, n, old, r))
        points[g, who] = rnd, logical, left
        assert int(r[20]) == len(pending)
    assert not pending
    return done


def withdrawal(stream):
    def single(tag):
        (pos, row), = [(n, r) for n, r in enumerate(stream) if r[0] == 'state' and r[2] == tag]
        return pos, row

    j, joined = single('joined')
    x, exposed = single('exposed')
    d, departing = single('departure')
    e, departed = single('departed')
    w, withdrawn = single('withdrawn')
    t, ending = single('disconnected')
    q, quiet = single('quiet')
    assert j < x < d < w < e < t < q
    player, ally, foe = exposed[3:6]
    assert len({player, ally, foe, '0'}) == 4 and joined[3:5] == exposed[3:5]
    assert exposed[6] == player and exposed[12:17] == ['True', '1', 'True', 'True', player]
    assert exposed[20] == joined[20] == 'True' and departing[6] == player
    assert departing[3:6] == exposed[3:6] and departing[20] == 'True'
    assert int(withdrawn[7]) > int(departing[7])
    marker, = [r for r in stream if r[0] == 'withdraw']
    assert marker[2:] == [ally, withdrawn[7], '0', 'True', 'False', 'False', 'False']
    for r in stream[w:]:
        if r[0] == 'state':
            assert r[6] == '0' and r[16:] == ['0', '0', 'False', 'False', 'False']
        if r[0] == 'ap':
            assert r[15] == '0' and r[21:26] == ['0', '0', 'False', 'False', 'False']
    assert departed[15] == 'False' and quiet[8:14] == ['0'] * 4 + ['False', '0']
    return player, ally, foe, x, d, t, q


def authority(stream):
    player, ally, foe, x, d, t, q = withdrawal(stream)
    (c, clock), = [(n, r) for n, r in enumerate(stream) if r[:1] == ['state'] and r[2] == 'clock-disconnect']
    assert x < c < t and int(clock[8]) > 0 and clock[8] == clock[9] == clock[10] and clock[12] == 'False'
    return player, ally, foe, clock[8], x, min(c, d), q


def encounter(stream):
    player, ally, foe, g, start, stop, quiet = authority(stream)
    joins, advances = clocks(stream)
    assert {who for group, who in joins if group == g} == {player, ally, foe}
    assert any(advances[g, actor] for actor in (player, ally, foe))
    attempts, committed = Counter(), Counter()
    paid = actions(stream)
    for reserve, at, old, r in paid:
        if (r[4] != g or r[7:9] != [foe, 'Attack'] or r[6] not in (player, ally) or int(r[9]) <= 0 or
                not start < reserve < at < stop):
            continue
        assert old[15:17] == [player, 'True'] and old[21] == player and old[25] == 'True'
        attempts[r[6]] += 1
        if r[2] == 'Commit' and r[13:15] == ['True', foe]:
            committed[r[6]] += int(r[9])
    assert set(committed) == {player, ally}
    assert any(r[0] == 'attempt' and r[2:4] == [player, foe] for r in stream[start:stop])
    assert any(r[0] == 'turn' and r[2] == 'group_dissolved' and r[4] == g for r in stream[stop:quiet])
    dealt = [r for r in stream if r[0] == 'strike' and r[2] in (ally, player, foe) and int(r[4]) > 0]
    assert dealt
    return dict(player=player, resident=ally, hostile=foe, group=g, attempted=dict(attempts), attackAP=dict(committed),
                leases=len(paid), releases=len(joins), turnsAfterFirst=sum(advances.values()), hits=len(dealt))


def evidence(data):
    label = data['args']['label']
    assert data['success'] and label in ('lw354', 'lw355') and data['args']['visit_recovery']
    assert data['args']['world'] == 'empty' and data['expedition']['durations'] == list(base.seconds)
    pins_for(data)
    version = data['head']
    def source(name):
        return subprocess.check_output(['git', 'show', version + ':scripts/living-world/' + name], cwd=ROOT)

    for name, key in (('visit_recovery.py', 'driver'), ('VisitRecovery.cs.txt', 'additions')):
        content = source(name)
        assert data['recovery'][key] in (sha256(content).hexdigest(), sha256(content.replace(b'\n', b'\r\n')).hexdigest())
    assert data['probes']['VisitRecovery'] == data['recovery']['additions']
    code = source('VisitExpedition.cs.txt').decode('utf-8-sig')
    seats = source('VisitParty.cs.txt').decode('utf-8-sig')
    built = code.replace('// Include stored seats', seats[seats.index('namespace Server.Custom'):seats.index('namespace LW')].rstrip())
    assert sha256(case.observer(built, label).encode('utf-8-sig')).hexdigest() == data['recovery']['observer'] == data['probes']['VisitExpedition']
    assert data['recovery']['base'] == data['expedition']['observer']
    assert data['registryProof']['files'] == 6772
    first, visit, read = data['boots']
    assert visit['previous'] == first['pair'] and published(first) and published(visit)
    assert [i[0] for i in data['display']['images']] == [43, 66, 66]
    assert data['display']['images'][1] == data['display']['images'][2]
    cuts = []
    for i, event in enumerate(data['boots']):
        visit_tailor.session(event, i, guard=visit_display.pressure)
        visit_display.edges(event)
        raw = '\r\n'.join(event['journey']) + '\r\n'
        assert sha256(raw.encode()).hexdigest() == event['journeySHA256']
        assert all(case.safe.fullmatch(s) for s in event['journey'])
        assert not rows(event, 'door', 'round', 'spawn', 'exchange')
        assert len(rows(event, 'seal')) == int(i < 2)
        cuts.append(reconcile(event))
        if i:
            custody(cuts[i-1], cuts[i])
    case.opening(first, cuts[0])
    assert base.final_custody(cuts[1]['saved'], cuts[2], read) == read['coldComparison']
    assert not rows(read, 'ap', 'join', 'strike', 'withdraw')
    for r in rows(read, 'state'):
        assert r[6] == '0' and r[8:] == ['0']*4 + ['False', '0', 'False', 'False', '0', '0', 'False', 'False', 'False']
    invite, = rows(visit, 'invite')
    opponent, = rows(visit, 'meeting')
    assert invite[4] == 'True' and invite[5] in ('menu', 'target')
    for phase in ('False', 'True'):
        tests = [r for r in rows(visit, 'access') if r[4] == phase]
        expected = ['capability', 'leader', 'owner', 'sees-owner', 'sees-leader', 'travel']
        if phase == 'True':
            expected.append('decline')
        assert [r[5] for r in tests] == expected
        assert all(r[2:4] == invite[2:4] and r[6] == 'False' for r in tests)
    assert opponent[2] == 'opponent' and opponent[16:] == ['True']*6 + ['False']*3 + ['True', '0']
    stream = [s.split('\t') for s in visit['journey']]
    for who in invite[2:4]:
        saved, = [r for r in rows(visit, 'health') if r[2:4] == ['saved', who]]
        seen, = [r for r in rows(read, 'health') if r[2:4] == ['loaded', who]]
        assert saved[4:7] == seen[4:7] and saved[21:] == seen[21:]
    assert [*invite[2:4], opponent[3]] == list(withdrawal(stream)[:3])
    return stream


def validate(data):
    stream = evidence(data)
    first, visit, read = data['boots']
    assert data['args']['label'] == 'lw355'
    origin, = rows(visit, 'opener')
    assert origin[3:6] == ['SwampDragon', 'Aggressor', 'AI_Melee']
    assert origin[6:14] == ['False'] * 4 + ['0', '0', 'False', 'False']
    outcome = encounter(stream)
    assert origin[2] == outcome['hostile']
    assert any(r[2:4] == [outcome['player'], outcome['group']] and r[5] == r[2] and int(r[6]) > 0 and
               int(r[7]) > int(r[8]) and r[11:14] == [origin[2], 'True', r[2]] for r in rows(visit, 'panel'))
    outcome['cold'] = read['coldComparison']
    outcome['logout'] = any(s.startswith('logout\t') for s in visit['visit'])
    return outcome


def after_combat(data):
    """lw354 ended before client interruption. No credit for partnered combat."""
    assert data['head'] == 'd9966d642a169c3439c1efb40191360c527a7739'
    stream = evidence(data)
    player, ally, foe, exposed, departure, disconnect, quiet = withdrawal(stream)
    joins, advances = clocks(stream)
    assert joins == [('1', ally), ('1', foe)] and list(advances.values()) == [5, 5]
    assert not any(r[0] == 'attempt' or (r[0] == 'state' and r[2] == 'clock-disconnect') for r in stream)
    dissolved, = [i for i, r in enumerate(stream) if r[0] == 'turn' and r[2] == 'group_dissolved']
    done = actions(stream)
    assert len(done) == 34 and all(record[2] == 'Commit' for _, _, _, record in done)
    before, after, _, lethal = done[-1]
    assert exposed < before < dissolved < after < departure < disconnect < quiet
    assert lethal[6:10] == [ally, foe, 'Attack', '5'] and lethal[13:15] == ['True', foe]
    damage, = [r for r in stream if r[0] == 'damage']
    assert damage[2:5] == [foe, ally, '85']
    assert [(r[2], r[3], r[4]) for r in stream if r[0] == 'death'] == [(foe, 'Ratman', ally)]
    for actor, target, count, total in ((ally, foe, 9, 85), (foe, ally, 6, 40)):
        hits = [int(r[4]) for r in stream if r[0] == 'strike' and r[2:4] == [target, actor]]
        assert len(hits) == count and sum(hits) == total
    assert [(r[2], r[5], r[22]) for r in stream if r[0] == 'health' and r[3] == ally and
            r[2] in ('departure', 'change1', 'saved')] == [
                ('departure', '108', '9'), ('change1', '108', '10'), ('saved', '140', '10')]
    assert [(r[5], r[8], r[9]) for r in stream if r[0] == 'bill' and r[2] == 'saved'] == [
        ('Grant', '1', '1000'), ('Purchase', '10', '20'), ('Purchase', '1', '32'), ('Purchase', '1', '2')]
    try:
        encounter(stream)
    except ValueError:
        return 'lw354 partial only, no player turn or active-group disconnect'
    raise AssertionError('companion-only history credited')


def example():
    """Artificial event grammar only. No script execution and no gameplay credit."""
    stream = []
    def line(*fields):
        stream.append([str(fields[0]), str(1000 + len(stream)), *map(str, fields[1:])])

    def state(tag, g, member, present):
        line('state', tag, 1, 3, 5, int(member), 1 if member else 2, g, g, g, 0, present, int(present),
             member, member, int(member), 5 if member else 0, member, False, member)

    state('joined', 0, True, True)
    state('exposed', 0, True, True)
    for actor in (1, 3, 5):
        line('join', 1, actor, 1, 1, 100, 0, 0, 1, True)
    line('attempt', 1, 5, 1, 1, 'Attack', 1, True)
    for who in (3, 1):
        line('turn', 'turn_started', who, 1, 1, who, 100)
        for phase in ('reserve', 'Commit'):
            line('ap', phase, who, 1, 1, who, 5, 'Attack', 8, 12, 100, 180 + who, phase == 'Commit',
                 5 if phase == 'Commit' else 0, 1, True, 1, 1, 1, int(phase == 'reserve'), 1, 5,
                 True, False, True, 4, 5, 60, 40)
    line('strike', 5, 3, 2, False)
    line('advance', 1, 3, 2, 1, 50000100, 50000000, 20, 1, True)
    state('clock-disconnect', 1, True, False)
    state('departure', 1, True, False)
    line('withdraw', 3, 2, 0, True, False, False, False)
    state('withdrawn', 1, False, False)
    state('departed', 1, False, False)
    state('disconnected', 1, False, False)
    for who in (3, 1, 5):
        logical = 50000100 if who == 3 else 100
        line('rebase', 'before', 1, who, logical, 1000, 1, 1, 1, logical + 60, 0, 1001, 1001, 1002, False, 0)
        line('wall', who, logical, 1000)
        line('rebase', 'after', 1, who, logical, 1000, 1000, 1000, 1000, 1060, 0, 1003, 1004, 1005, False, 0)
    line('turn', 'group_dissolved', 0, 1, 2, 0, 0)
    state('quiet', 0, False, False)
    return stream


def controls():
    from check_visit_display import accepts
    from copy import deepcopy
    assert accepts(case.args)
    invalid = [['lw353', *case.args[1:]], ['lw354', *case.args[1:]], [*case.args, '--visit-expedition'], [*case.args, '--profile'],
               [*case.args[:7], '481', *case.args[8:]], [*case.args[:-1], '--visit-community']]
    assert not any(accepts(a) for a in invalid)
    stream = example()
    assert encounter(stream)['attackAP'] == {'3': 8, '1': 8}
    n = 0
    for what, phase, index, value in (
            ('ap', 'Commit', 3, 98), ('ap', 'Commit', 7, 2), ('ap', 'Commit', 10, 20),
            ('ap', 'Commit', 13, False), ('ap', 'reserve', 25, False), ('ap', 'reserve', 11, 55),
            ('state', 'clock-disconnect', 10, 2), ('state', 'quiet', 11, 1), ('state', 'departed', 17, 5),
            ('state', 'exposed', 6, 2), ('rebase', 'after', 10, 1000), ('rebase', 'after', 13, 1050),
            ('advance', '1', 7, 10), ('wall', '3', 4, 0), ('withdraw', '3', 6, True),
            ('ap', 'Commit', None, None), ('turn', 'group_dissolved', None, None),
            ('rebase', 'after', None, None), ('attempt', '1', None, None)):
        bad = deepcopy(stream)
        pos = next(i for i, r in enumerate(bad) if r[0] == what and r[2] == phase)
        if index is None:
            del bad[pos]
        else:
            bad[pos][index] = str(value)
        try:
            encounter(bad)
        except (AssertionError, ValueError, KeyError):
            n += 1
        else:
            raise AssertionError((what, phase, index))
    refund = deepcopy(stream)
    paid = next(r for r in refund if r[0] == 'ap' and r[2] == 'Commit')
    paid[2], paid[10], paid[13] = 'Refund', '20', 'False'
    assert len(actions(refund)) == 2
    try:
        encounter(refund)
    except AssertionError:
        n += 1
    else:
        raise AssertionError('refunded strike counted')
    custody({'end': [4], 'saved': [4]}, {'loaded': [4]})
    try:
        custody({'end': [4], 'saved': [4]}, {'loaded': [5]})
    except AssertionError:
        n += 1
    else:
        raise AssertionError('substituted custody')
    print('offline only', len(invalid), 'registration exclusions,', n, 'negative controls')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1:] == ['--offline']:
        controls()
    else:
        if sys.argv[1:] == ['--closed-354']:
            raw = gzip.decompress((ROOT / 'docs/living-world/evidence/lw354.json.gz').read_bytes())
            assert sha256(raw).hexdigest() == '13c7f90e9fb2b8929aed9ed327b3bc08a8d1ac8948f189a23bcd06cf2df36418'
            print(after_combat(json.loads(raw)))
            sys.exit(0)
        assert len(sys.argv) == 2
        path = Path(sys.argv[1])
        raw = path.read_bytes()
        if path.suffix == '.gz':
            raw = gzip.decompress(raw)
        print(sha256(raw).hexdigest(), validate(json.loads(raw)))
