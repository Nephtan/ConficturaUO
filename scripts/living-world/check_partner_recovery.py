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


def opportunity(stream, paid):
    """One local weapon encounter. References are one-based journey rows and UTC ticks
    (VisitExpedition.Row), never differences between actors' logical clocks.
    VisitRecovery.Encounter proves initial geometry only. Client visibility, input,
    CheckAttack failures and the initiative roll itself are unobserved.
    """
    player, ally, foe, exposed, departure, disconnect, quiet = withdrawal(stream)

    def find(kind, *fields):
        return next((i for i, r in enumerate(stream) if r[0] == kind and
                     r[2:2+len(fields)] == list(fields)), None)

    def ref(i):
        return None if i is None else [i+1, int(stream[i][1])]

    def elapsed(a, b):
        if a is not None and b is not None:
            return (int(stream[b][1]) - int(stream[a][1])) / 10000

    group = next((r[2] for r in stream[exposed:quiet] if r[0] == 'join' and r[3] == foe), None)
    dissolved = find('turn', 'group_dissolved', '0', group)
    death = find('death', foe)
    clock = find('state', 'clock-disconnect')
    end = min(i for i in (death, dissolved, quiet) if i is not None)
    loss = min(i for i in (clock, departure, find('state', 'sample-disconnect')) if i is not None)
    stop = min(end, loss)
    live = (clock is not None and exposed < clock < end and stream[clock][3:6] == [player, ally, foe]
            and stream[clock][8:11] == [group]*3 and stream[clock][12] == 'False')
    invite, joined = find('invite', player, ally, 'True'), find('state', 'joined')
    meeting = find('meeting', 'opponent', foe)
    assert invite is not None and meeting is not None and invite < joined < meeting < exposed
    assert stream[meeting][16:] == ['True']*6 + ['False']*3 + ['True', '0']
    leases = {i: (j, result) for i, j, _, result in paid}

    def member(who):
        # BeginAttack can open combat or admit an outsider for the next round.
        # Only a fresh request on the current turn reaches ExecuteWeaponAttack.
        # ProcessAITurn can call it directly without a BeginAttack observation.
        events = dict(attempted=0, attackAP=0)
        current = request = first = None
        refunds = []
        for i in range(exposed+1, stop):
            r = stream[i]
            if r[0] == 'join' and r[2:4] == [group, who]:
                events['join'] = ref(i)
                events['round'], events['eligibleRound'] = map(int, r[4:6])
            if r[0] == 'turn' and r[4] == group:
                if (r[2:4] == ['initiative', who] and 'join' in events and
                        int(r[5]) == events['round']):
                    events['initiative'] = ref(i)
                if r[2] in ('turn_started', 'turn_ended', 'turn_exhausted'):
                    if first is not None:
                        events.setdefault('firstTurnMs', elapsed(first, i))
                    current = request = None
                    if (r[2:4] == ['turn_started', who] and r[6] == who and 'initiative' in events
                            and int(r[5]) >= events['eligibleRound']):
                        current = i
                        if first is None:
                            first = i
                            events.update(turn=ref(i), turnRound=int(r[5]))
            if r[0] == 'attempt' and r[2] == who:
                request = None
                if r[3] == foe and r[6:] == ['Attack', player, 'True']:
                    events.setdefault('request', ref(i))
                    if current is not None and r[4] == group and r[5] in ('0', group):
                        request = i
                        events.setdefault('turnRequest', ref(i))
            if i not in leases or r[4] != group or r[6:9] != [who, foe, 'Attack']:
                continue
            j, result = leases[i]
            if j >= loss or int(r[9]) <= 0:
                continue
            assert r[15:17] == [player, 'True'] and r[21] == player and r[25] == 'True'
            if (current is None or r[5] != stream[current][5] or r[11] != stream[current][7]
                    or (who == player and request is None)):
                continue
            events['attempted'] += 1
            request = None
            events.setdefault('reserve', ref(i))
            if result[2] != 'Commit':
                refunds.append([result[2], r[3], ref(j)])
            elif result[13:15] == ['True', foe]:
                # The lethal swing can settle after release. Bound its reservation, not settlement, by death.
                events['attackAP'] += int(r[9])
                action = dict(lease=r[3], round=int(r[5]), reserve=ref(i), settled=ref(j))
                events.setdefault('commit', action)
                if j > end:
                    events['finalSettlement'] = action
        required = ['join', 'initiative', 'turn']
        if who == player:
            if 'join' not in events:
                required.insert(0, 'request')
            required.append('turnRequest')
        required.extend(['reserve', 'commit'])
        if first is not None:
            events.setdefault('firstTurnMs', elapsed(first, stop))
        released = find('rebase', 'after', group, who)
        missing = next((k for k in required if k not in events), None)
        if not missing and (not live or (released is not None and released < clock)):
            missing = 'interruption'
        if not missing and released is None:
            missing = 'release'
        return dict(actor=who, firstMissing=missing, refunds=refunds, release=ref(released), **events)

    return dict(target=foe, group=group, invite=ref(invite), joined=ref(joined), exposed=ref(exposed),
                exposureToGroupMs=elapsed(exposed, find('join', group)), exposureToDeathMs=elapsed(exposed, death),
                death=ref(death), dissolved=ref(dissolved),
                clockDisconnect=ref(clock), interruptedInCombat=live, withdrawal=ref(find('state', 'withdrawn')),
                disconnected=ref(disconnect), clientOpportunity='unknown', player=member(player), ally=member(ally))


def encounter(stream):
    paid = actions(stream)
    trace = opportunity(stream, paid)
    members = trace['player'], trace['ally']
    assert all(m['firstMissing'] is None for m in members), trace
    player, ally, foe, g, _, stop, quiet = authority(stream)
    joins, advances = clocks(stream)
    assert {who for group, who in joins if group == g} == {player, ally, foe}
    assert any(advances[g, actor] for actor in (player, ally, foe))
    attempts = {m['actor']: m['attempted'] for m in members}
    committed = {m['actor']: m['attackAP'] for m in members}
    assert any(r[0] == 'turn' and r[2] == 'group_dissolved' and r[4] == g for r in stream[stop:quiet])
    dealt = [r for r in stream if r[0] == 'strike' and r[2] in (ally, player, foe) and int(r[4]) > 0]
    assert dealt
    return dict(player=player, resident=ally, hostile=foe, group=g, attempted=attempts, attackAP=committed,
                leases=len(paid), releases=len(joins), turnsAfterFirst=sum(advances.values()), hits=len(dealt),
                opportunity=trace)


def observed(data):
    """Reconstruct the three observed boots, including exact entry before the read-only tail."""
    label = data['args']['label']
    assert label in ('lw354', 'lw355') and data['args']['visit_recovery']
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
    assert [*invite[2:4], opponent[3]] == list(withdrawal(stream)[:3])
    return stream, cuts


def evidence(data):
    assert data['success']
    assert [i[0] for i in data['display']['images']] == [43, 66, 66]
    assert data['display']['images'][1] == data['display']['images'][2]
    stream, cuts = observed(data)
    _, visit, read = data['boots']
    assert base.final_custody(cuts[1]['saved'], cuts[2], read) == read['coldComparison']
    invite, = rows(visit, 'invite')
    for who in invite[2:4]:
        saved, = [r for r in rows(visit, 'health') if r[2:4] == ['saved', who]]
        seen, = [r for r in rows(read, 'health') if r[2:4] == ['loaded', who]]
        assert saved[4:7] == seen[4:7] and saved[21:] == seen[21:]
    return stream


def paired(data, stream):
    visit = data['boots'][1]
    assert data['args']['label'] == 'lw355'
    origin, = rows(visit, 'opener')
    assert origin[3:6] == ['SwampDragon', 'Aggressor', 'AI_Melee']
    assert origin[6:14] == ['False'] * 4 + ['0', '0', 'False', 'False']
    outcome = encounter(stream)
    assert origin[2] == outcome['hostile']
    assert any(r[2:4] == [outcome['player'], outcome['group']] and r[5] == r[2] and int(r[6]) > 0 and
               int(r[7]) > int(r[8]) and r[11:14] == [origin[2], 'True', r[2]] for r in rows(visit, 'panel'))
    outcome['logout'] = any(s.startswith('logout\t') for s in visit['visit'])
    return outcome


def validate(data):
    outcome = paired(data, evidence(data))
    outcome['cold'] = data['boots'][2]['coldComparison']
    return outcome


def tail_355(saved, cold, read):
    """Account for this read-only interval only. Compare the actual entry before projecting anything."""
    from check_birth import property_cuts
    from copy import deepcopy

    assert saved == cold['loaded'] and not read['save'] and not read.get('pair')
    assert all(r['clients'] == r['saves'] == 0 for r in read['rows'])
    assert [r[2:] for r in rows(read, 'cut')] == [[k, '2', 'True', '0', '0'] for k in ('loaded', 'end')]
    # Replay the original check. It must reach the last assertion, including every
    # native Cleanup.Run predicate for the visitor's otherwise empty bank box.
    try:
        base.final_custody(saved, cold, read)
    except AssertionError as exc:
        import linecache
        at = exc.__traceback__.tb_next
        assert at.tb_frame.f_code is base.final_custody.__code__ and not at.tb_next
        assert linecache.getline(at.tb_frame.f_code.co_filename, at.tb_lineno).strip() == "assert cuts['end'] == expected"
    else:
        raise AssertionError('lw355 original failure not reproduced')

    snapshots, (removal,) = property_cuts(read)
    expected = deepcopy(saved)
    player, hunter = expected['actor']
    assert removal[3:] == ['1', '1073741866', '0', 'True', 'False', 'True', 'Cleanup.Run']
    assert player[5] == removal[4] and [(x['bank'], x['n']) for x in snapshots] == [(1073741866, 0), (-1, -1), (-1, -1)]
    expected['gear'].remove(['1', '1', player[5], 'BankBox', '1', '0', '29', '-1', '-1'])
    player[5] = '0'

    # No resident decisions here. The native stamina timer is still running.
    # Account for exactly the observed +4 fixed points, never a general tolerance.
    assert not rows(read, 'clock', 'action', 'turn', 'attempt', 'advance', 'death', 'rebase')
    health = [r for r in rows(read, 'health') if r[3] == '3']
    assert [(r[2], r[5], r[7]) for r in health] == [
        ('loaded', '121', '85'), ('sample-started', '121', '85'), ('sample-pulse', '122', '86'),
        ('sample-end', '123', '86'), ('end', '123', '86')]
    assert all(r[3:5] + r[6:7] + r[8:] == health[0][3:5] + health[0][6:7] + health[0][8:] for r in health)
    focus, = [r for r in expected['skill'] if r[:2] == ['3', 'Focus']]
    assert focus[2:] == ['60', '1000', 'Up'] and hunter[0] == '3' and hunter[11] == '1356'
    focus[2], hunter[11] = '64', '1360'
    assert cold['end'] == expected


def consequence_355(stream, visit, read, before, saved):
    """Join the two attacks per partner, deaths, player belongings and live equipment."""
    player, ally, foe, _, departure, _, _ = withdrawal(stream)
    assert [player, ally, foe] == ['1', '3', '5']
    hit = []
    for i, j, held, result in actions(stream):
        if j < departure and held[7:9] == [foe, 'Attack']:
            assert result[2] == 'Commit' and result[13:15] == ['True', foe] and result[12] == held[12]
            damage = [int(r[4]) for r in stream[i+1:j] if r[0] == 'strike' and r[2:4] == [foe, held[6]]]
            hit.append((held[3], held[6], held[12], damage))
    assert hit == [('1', player, '1073741842', [13]), ('5', player, '1073741842', []),
                   ('10', ally, '1073741858', [10]), ('11', ally, '1073741858', [10])]
    lost, killed = rows(visit, 'death')
    assert lost[2:10] == [player, 'PlayerMobile', foe, '1073741968', foe, player, '1', '5']
    assert killed[2:10] == [foe, 'SwampDragon', ally, '1073742174', ally, foe, '0', '0']
    assert [r[2:] for r in rows(visit, 'rights')] == [
        [foe, killed[5], who, 'False', 'True', 'True', 'False'] for who in (player, ally)]
    leave, logout = [int(r.split('\t')[1]) for r in visit['visit'] if r.split('\t')[0] in ('disconnect', 'logout')]
    last, = rows(visit, 'seal')
    assert leave < int(lost[1]) < logout < int(killed[1]) < int(last[1])
    assert last[6:] == ['0', '0', '0', 'False', 'False', 'True']
    assert all(r[14:16] == ['False', 'False'] for r in rows(visit, 'seat'))
    contents = {tuple(r[2:6]) for r in before['gear'] if r[0] == player and r[3] != 'Backpack'}
    assert len(contents) == 5 and {tuple(r[7:]) for r in saved['remains'] if r[8] != 'Corpse'} == contents
    assert ('1073741841', 'Gold', '100', '0') in contents and ('1073741842', 'Broadsword', '1', '0') in contents
    assert len(saved['remains']) == 6 and sum(r[7:9] == [lost[5], 'Corpse'] for r in saved['remains']) == 1
    assert all(r[:7] == [player, lost[5], '1', *lost[14:17], '5'] for r in saved['remains'])
    assert {tuple(r[:3]) for r in contents} == {tuple(r[3:6]) for r in rows(visit, 'corpse') if r[2] == lost[5]}
    assert not {r[0] for r in contents}.intersection(g[2] for g in saved['gear'])
    assert before['bill'] == saved['bill'] and before['stock'] == saved['stock']
    for cut, units, durability in ((before, '10', '36'), (saved, '5', '35')):
        gear = {r[2]: r for r in cut['gear'] if r[0] == ally}
        assert gear['1073741858'][1:] == [ally, '1073741858', 'Club', '1', '0', '1', durability, '36']
        assert gear['1073741857'][3:5] == ['Bandage', units] and gear['1073741856'][3:5] == ['Gold', '964']
    vitals = rows(visit, 'vital')
    assert [r[14] for i, r in enumerate(vitals) if not i or r[14] != vitals[i-1][14]] == [
        '10', '9', '8', '7', '6', '5']
    assert sum(r[2:4] == ['bandage_completed', ally] for r in rows(visit, 'turn')) == 4
    # Mobile.Weapon returns the boot's default Fists when both hand layers are empty.
    # The broadsword must instead be the same real item in the original corpse.
    assert not any(r[0] == player and r[6] in ('1', '2') for r in saved['gear'])
    for actor in (ally, player):
        old, = [r for r in rows(visit, 'health') if r[2:4] == ['saved', actor]]
        new, = [r for r in rows(read, 'health') if r[2:4] == ['loaded', actor]]
        assert old[3:21] + old[22:] == new[3:21] + new[22:]
        if actor == ally:
            assert old[21] == new[21] == '1073741858'
        else:
            assert old[4:6] == ['False', '0'] and (old[21], new[21]) == ('1073741863', '1073741834')
            assert all(r[21] == old[21] for r in rows(visit, 'health') if r[3] == foe)
            assert not {old[21], new[21]}.intersection({r[2] for r in saved['gear']} | {r[0] for r in contents})


def closed_355(raw):
    """Receipt-specific accounting, never a successful runner result or permission to continue it."""
    assert sha256(raw).hexdigest() == '5f9809579eaf4c22b266230b2d3b7ba597d105d52d43c8880bc6b526be5498c3'
    data = json.loads(raw)
    assert data['head'] == '3c328816786070eafe1a21857a88bb45d9b26148'
    assert data['success'] is False and data['failure'] == 'AssertionError'
    assert [n for n, _ in data['display']['images']] == [43, 66]
    _, visit, read = data['boots']
    assert 'coldComparison' not in read
    stream, (opening, game, cold) = observed(data)
    outcome = paired(data, stream)
    assert outcome['attackAP'] == {'1': 26, '3': 14} and outcome['leases'] == 2180 and outcome['logout']
    assert Counter((r[2], r[6], r[8]) for r in stream if r[0] == 'ap' and r[2] not in ('reserve', 'Commit')) == {
        ('Refund', '5', 'Movement'): 24}
    last = [r for r in stream if r[0] == 'ap'][-1]
    assert last[2:9] == ['Commit', '2180', '1', '537', '3', '5', 'Attack']
    assert int(last[1]) > outcome['opportunity']['dissolved'][1]
    assert {r[4]: int(r[10]) - int(r[6]) for r in rows(visit, 'rebase') if r[2] == 'after'} == {
        '1': 25000000, '3': 0, '5': 0}
    consequence_355(stream, visit, read, opening['saved'], game['saved'])
    tail_355(game['saved'], cold, read)
    outcome.update(runner='failed post-load assertion', entryRows=[sum(map(len, x['loaded'].values())) for x in (game, cold)],
                   tail='empty visitor box removed, resident Focus 60 to 64 fixed points, no write')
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
    trace = opportunity(stream, done)
    assert trace['player']['firstMissing'] == 'request' and 'join' not in trace['player']
    assert trace['ally']['firstMissing'] == 'interruption' and trace['ally']['commit']['lease'] == '1'
    assert trace['exposureToDeathMs'] == 4580.5637 and not trace['interruptedInCombat']
    assert len(done) == 34 and all(record[2] == 'Commit' for _, _, _, record in done)
    before, after, _, lethal = done[-1]
    assert exposed < before < dissolved < after < departure < disconnect < quiet
    assert trace['ally']['finalSettlement']['lease'] == lethal[3] and trace['ally']['attackAP'] == 105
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
    except AssertionError as error:
        assert error.args == (trace,)
        return 'lw354 partial only, no player turn or active-group disconnect\n' + json.dumps(trace, indent=2)
    raise AssertionError('companion-only history credited')


def example():
    """Artificial event grammar only. No script execution and no gameplay credit."""
    stream = []
    def line(*fields):
        stream.append([str(fields[0]), str(1000 + len(stream)), *map(str, fields[1:])])

    def state(tag, g, member, present):
        line('state', tag, 1, 3, 5, int(member), 1 if member else 2, g, g, g, 0, present, int(present),
             member, member, int(member), 5 if member else 0, member, False, member)

    line('invite', 1, 3, True, 'menu')
    state('joined', 0, True, True)
    line('meeting', 'opponent', 5, 40, 40, 4, 5, 0, 16, 4, 4, 5, 5, 1, 1,
         *([True]*6), False, False, False, True, 0)
    state('exposed', 0, True, True)
    for actor in (3, 5):
        line('join', 1, actor, 1, 1, 100, 0, 0, 1, True)
        line('turn', 'initiative', actor, 1, 1, 0, 0)
    line('turn', 'turn_started', 5, 1, 1, 5, 100)
    for who in (3, 1):
        rnd = 1 if who == 3 else 2
        if who == 1:
            line('strike', 5, 3, 2, False)
            line('advance', 1, 5, 2, 1, 50000100, 50000000, 20, 1, True)
            line('turn', 'turn_started', 5, 1, 2, 5, 50000100)
        line('turn', 'turn_started', who, 1, rnd, who, 100)
        if who == 3:
            line('attempt', 1, 5, 0, 1, 'Attack', 1, True)
            line('join', 1, 1, 1, 2, 100, 0, 0, 1, True)
            line('turn', 'initiative', 1, 1, 1, 3, 100)
        else:
            line('attempt', 1, 5, 1, 1, 'Attack', 1, True)
        for phase in ('reserve', 'Commit'):
            line('ap', phase, who, 1, rnd, who, 5, 'Attack', 8, 12, 100, 180 + who, phase == 'Commit',
                 5 if phase == 'Commit' else 0, 1, True, 1, 1, 1, int(phase == 'reserve'), 1, 5,
                 True, False, True, 4, 5, 60, 40)
    state('clock-disconnect', 1, True, False)
    state('departure', 1, True, False)
    line('withdraw', 3, 2, 0, True, False, False, False)
    state('withdrawn', 1, False, False)
    state('departed', 1, False, False)
    state('disconnected', 1, False, False)
    for who in (3, 1, 5):
        logical = 50000100 if who == 5 else 100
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
    good = encounter(stream)
    assert good['attackAP'] == {'3': 8, '1': 8}
    player = good['opportunity']['player']
    assert player['request'] < player['join'] < player['turn'] < player['turnRequest']
    assert player['round'] == 1 and player['eligibleRound'] == player['turnRound'] == 2
    retry = player['turnRequest'][0] - 1
    n = 0
    for what, phase, index, value in (
            ('ap', 'Commit', 3, 98), ('ap', 'Commit', 7, 2), ('ap', 'Commit', 10, 20),
            ('ap', 'Commit', 13, False), ('ap', 'reserve', 25, False), ('ap', 'reserve', 11, 55),
            ('state', 'clock-disconnect', 10, 2), ('state', 'quiet', 11, 1), ('state', 'departed', 17, 5),
            ('state', 'exposed', 6, 2), ('rebase', 'after', 10, 1000), ('rebase', 'after', 13, 1050),
            ('advance', '1', 7, 10), ('wall', '3', 4, 0), ('withdraw', '3', 6, True),
            ('ap', 'Commit', None, None), ('turn', 'group_dissolved', None, None),
            ('rebase', 'after', None, None)):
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
    for row, index, value, missing in (
            (retry, None, None, 'turnRequest'), (retry, 3, 3, 'turnRequest'),
            (player['initiative'][0]-1, 3, 5, 'initiative'),
            (player['join'][0]-1, 5, 3, 'turn')):
        bad = deepcopy(stream)
        if index is None:
            del bad[row]
        else:
            bad[row][index] = str(value)
        assert opportunity(bad, actions(bad))['player']['firstMissing'] == missing
        n += 1
    late = deepcopy(stream)
    loss = good['opportunity']['clockDisconnect'][0]-1
    late.insert(loss, ['death', late[loss][1], '5', 'Ratman', '1'])
    assert opportunity(late, actions(late))['player']['firstMissing'] == 'interruption'
    n += 1
    refund = deepcopy(stream)
    paid = next(r for r in refund if r[0] == 'ap' and r[2] == 'Commit')
    paid[2], paid[10], paid[13] = 'Refund', '20', 'False'
    assert len(actions(refund)) == 2
    refunded = opportunity(refund, actions(refund))['ally']
    assert refunded['firstMissing'] == 'commit' and refunded['refunds'][0][:2] == ['Refund', paid[3]]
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
    elif sys.argv[1:] == ['--closed-355']:
        raw = gzip.decompress((ROOT / 'docs/living-world/evidence/lw355.json.gz').read_bytes())
        print(json.dumps(closed_355(raw), indent=2))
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
