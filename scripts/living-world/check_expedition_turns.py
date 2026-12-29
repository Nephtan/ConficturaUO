"""Read the expedition openings and reuse separate native combat controls.

Requires the named git revisions. Pass the old Shardfolk research directory to
compare older party controls too. No shard, client, or imported archive code.
"""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import zipfile

from check_first_expedition import ROOT, rows
from check_passage import load


MANAGER = 'Data/Scripts/Custom/Combat/TurnBased/TurnBasedCombatManager.cs'
ACTOR = 'Data/Scripts/Custom/Shardfolk/ActorRoutine.cs'
DEP = 'Data/Scripts/Custom/Shardfolk/ResidentDefense.cs'
TICKS = 10_000_000


def source(head, name):
    return subprocess.check_output(['git', 'show', head + ':' + name], cwd=ROOT).decode('utf-8-sig').splitlines()


def distance(a, b):
    return max(abs(int(a[i]) - int(b[i])) for i in (0, 1))


def opening(visit):
    # Use only the interval after both crossed. Position records sample both
    # ends together. The native decision hook observes the Ratman BEFORE Think.
    _, crossing = rows(visit, 'door')
    assert crossing[3] == '3'
    positions = [s for s in rows(visit, 'position') if int(s[1]) >= int(crossing[1])]
    assert len(positions) == 16 and {s[3] for s in positions} == {'1', '3'}
    assert all(s[7:12] == ['6', '7020', '59', '0', '16'] and
               distance(s[4:6], s[8:10]) == int(s[12]) for s in positions)
    assert {int(s[12]) for s in positions} == {16, 17, 18, 19}
    clocks = [s for s in rows(visit, 'clock') if int(s[1]) >= int(crossing[1])]
    assert Counter((s[2], s[3]) for s in clocks) == {
        ('3', 'party-follow'): 12, ('3', 'party-wait'): 38, ('6', 'native'): 37}
    assert all(s[8] == '0' and s[9] == s[10] and s[11] == '-1' and s[16] == '1' for s in clocks)
    wait, rat = clocks[-2:]
    assert wait[2:4] == ['3', 'party-wait'] and rat[2:7] == ['6', 'native', '7020', '59', '0']
    assert all(s[4:7] == rat[4:7] for s in clocks if s[2] == '6')
    assert all(distance(s[4:6], rat[4:6]) >= 16 for s in clocks if s[2] == '3')

    before, after = rows(visit, 'vital')[-2:]
    assert before[2:] == after[2:] and before[2:5] == wait[4:7]
    assert after[10:13] == ['0'] * 3 and after[15] == '10'
    assert after[28:31] == ['6', '60', '0']
    assert [distance(after[i:i+2], rat[4:6]) for i in (2, 21)] == [16, 16]
    assert rows(visit, 'seat')[-1][10] == 'Aggressive'
    weapon = [s for s in rows(visit, 'gear') if s[5] == after[20]][-1]
    assert weapon[3:7] == ['3', '3', after[20], 'Bow']

    start, intent, end, next_actor = rows(visit, 'turn')[-4:]
    assert [s[2:4] for s in (start, intent, end, next_actor)] == [
        ['turn_started', '3'], ['combatant_intent_opened', '6'], ['turn_exhausted', '3'], ['turn_started', '6']]
    assert all(s[4:] == ['1', '1', '3', start[7]] for s in (start, intent, end))
    assert next_actor[4:7] == ['1', '1', '6']
    assert not any(s[2].startswith('action_') or s[2] == 'effect_clock_advanced' for s in rows(visit, 'turn'))
    assert not rows(visit, 'strike', 'wall') and not visit['writeReturned']
    stamps = [int(s[1]) for s in (before, wait, rat, start, intent, end, next_actor, after)]
    assert stamps == sorted(stamps)
    # Within-domain subtraction only. Clock samples are local ticks and row
    # publication uses UTC. Neither supplies the private entry.Due field.
    actor_elapsed = int(end[7]) - int(wait[10])
    wall_elapsed = int(end[1]) - int(wait[1])
    assert actor_elapsed == 2_225_203 < 4_000_000 < wall_elapsed == 4_059_857
    print('lw353 | 16 simultaneous positions, 50 hunter and 37 native observations | nearest 16 tiles')
    print('last wait to exhaustion ms | actor', actor_elapsed / 10000, 'wall', wall_elapsed / 10000,
          '| no attack or release observed')


def interruption(visit):
    # Party authority and time ownership end at different events.
    turns = rows(visit, 'turn')
    started = [s for s in turns if s[2] == 'turn_started']
    assert len(started) == 55 and {s[3] for s in started} == {'1', '6'}
    assert sum(s[2:4] == ['action_committed', '1'] for s in turns) == 1
    assert {s[2] for s in rows(visit, 'wall')} == {'1', '6'}
    disconnected, = [line.split('\t') for line in visit['visit'] if line.startswith('disconnect\t')]
    left = next(s for s in rows(visit, 'seat') if s[3] == 'none' and int(s[1]) >= int(disconnected[1]))
    assert left[13] == '0' and not any(line.startswith('logout\t') for line in visit['visit'])
    death, = rows(visit, 'death')
    assert death[2:5] == ['1', 'PlayerMobile', '6']
    for _, stamp, actor, logical, wall in rows(visit, 'wall'):
        ticks = [int(s[7]) for s in started if s[3] == actor]
        assert ticks == [ticks[0] + i * 5 * TICKS for i in range(len(ticks))]
        assert int(left[1]) < int(death[1]) <= int(stamp) and int(logical) == ticks[-1] > int(wall)
    assert turns[-2][2] == 'group_dissolved' and turns[-1][2:4] == ['action_committed', '6']
    print('lw352 | disconnect, withdrawal, death, both clock handoffs | no companion in those 55 turns')


def care(head):
    raw = gzip.decompress((ROOT / 'docs/living-world/evidence/lw79.json.gz').read_bytes())
    assert sha256(raw).hexdigest() == 'e5cd79dc85745ff8dcf631066c7a4a44369c203945b098a340aa28e966a13943'
    history = json.loads(raw)
    assert history['args']['probe'] == 'Recovery' and history['success']
    assert source(history['head'], MANAGER) == source(head, MANAGER)
    event, = history['boots']
    samples = [line.split('\t') for line in event['observations'] if '\ttransfer\t' in line]
    joined, left = [s for s in samples if s[2] in ('join', 'leave')]
    assert joined[4] == joined[6] == 'True' and left[4] == left[6] == 'False'
    pre = [s for s in samples if s[2] == 'before']
    post = [s for s in samples if s[2] == 'after']
    for i, (a, b) in enumerate(zip(pre, post)):
        assert a[4:6] == b[4:6] and int(a[0]) <= int(b[0])
        if i < 2:
            assert a[4] == 'True' and int(a[5]) - int(joined[5]) == (i+1) * 5 * TICKS
        else:
            assert a[4] == 'False' and int(left[0]) < int(a[0])
    assert len(pre) == len(post) == 3 and [int(b[3]) - int(a[3]) for a, b in zip(pre, post)] == [174, 197, 172]
    assert any(s[2] == 'direct' and int(left[0]) < int(s[0]) < int(pre[2][0]) for s in samples)
    print('lw79 | separate prepared care, +174/+197 at 5/10 logical seconds | forced release then fresh +172')


def member(lines, name):
    # These fixed, Allman-formatted methods each have a unique declaration.
    start, = [i for i, line in enumerate(lines)
              if re.match(r'        (?:internal|public|private|protected) .*? ' + name + r'\(', line)]
    return lines[start:lines.index('        }', start) + 1]


def historical(head, directory):
    # Only compare files with their own digests in BOTH source inventories.
    def checked(name, digest):
        data = (directory / name).read_bytes()
        assert sha256(data).hexdigest() == digest, name
        return json.loads(data)

    data = checked('Evidence/09/party-initiative-dw4.json',
                   '87abf5c0314ea7fea11c812befd9ed1a7565d39edb66804782114e1c545953b0')
    inventory = checked('Evidence/00/dw4-source.json',
                        'e8533ce0214e0f95d8bbed3a808518297785d4b6d819d7e6480460c32814bd61')
    checkpoint = checked('Evidence/09/checkpoint-dcb35b1f0946.json',
                         'af36997465863f166183d8f50c992c77377edc6710e5de8f06142337abccdfa4')
    assert data['candidate'] == inventory['logicalSha256'] == checkpoint['candidate']
    assert inventory['changes'] == checkpoint['delta']
    (session, digest), = data['sessions']
    checked('Evidence/00/' + session + '/session.json', digest)
    assert sha256((directory / 'Lab/PartyInitiative.cs').read_bytes()).hexdigest() == data['probe']
    archive = directory / checkpoint['archive']
    assert sha256(archive.read_bytes()).hexdigest() == checkpoint['digest']
    full = ['Data/System/Source/Mobile.cs', 'Data/Scripts/Items/Weapons/Bows/BaseRanged.cs',
            'Data/Scripts/System/Misc/Party.cs', 'Data/Scripts/Custom/Shardfolk/CompanionCombat.cs',
            'Data/Scripts/Custom/Shardfolk/CompanionStance.cs']
    same = {
        MANAGER: ['GetCombatantChangeMode', 'DecideCombatantChange', 'StartNextActor', 'ProcessAITurn',
                  'ExecuteWeaponAttack', 'OnSchedulerTick', 'EndTurn', 'RebaseCooldowns', 'DissolveGroup'],
        ACTOR: ['Turn', 'MayDefend', 'OwnsClock', 'CanAct', 'Perceives'],
        DEP: ['React'],
    }
    with zipfile.ZipFile(archive) as bundle:
        for name in full + list(same):
            raw = bundle.read('TestShard/' + name)
            assert sha256(raw).hexdigest() == inventory['changes'][name]
            a, b = raw.decode('utf-8-sig').splitlines(), source(head, name)
            if name in full:
                assert a == b, name
            else:
                for method in same[name]:
                    assert member(a, method) == member(b, method), method
            if name == ACTOR:
                assert member(a, 'ReturnToWallTime') != member(b, 'ReturnToWallTime')
                previous, current = member(a, 'Decide'), member(b, 'Decide')
                assert previous != current
                # Compare through the delay test, before new signal accounting.
                assert previous[:previous.index('                return false;')+1] == current[
                    :current.index('                return false;')+1]
    print('dw4 -> lw353 | five complete files, 15 methods and the initial Decide gate match by line')
    ordered(data)
    aided(head, directory, checked)
    restart(directory, checked)


def ordered(data):
    # Pair every AP reservation, including the fatal attack whose commitment
    # was logged AFTER the defeated participant and the group were removed.
    pending = None
    paid = Counter()
    refunded = Counter()
    ends = []
    turn, actor = 0, None
    archer = []
    for event, group, who, detail in data['actions']:
        if event == 'turn_started':
            assert pending is None
            turn += 1
            actor = who
            if int(who, 16) == 4:
                archer.append([])
        elif event == 'turn_ended':
            ends.append(int(who, 16))
        elif event == 'action_reserved':
            assert pending is None and actor == who
            pending = (group, who, detail)
        elif event in ('action_committed', 'action_refunded'):
            assert pending == (group, who, detail)
            pending = None
            if event == 'action_committed':
                paid[int(who, 16), detail] += 1
            else:
                refunded[int(who, 16), detail] += 1
            if int(who, 16) == 4:
                archer[-1].append((event, detail))
    assert pending is None and turn == 33 and ends == [1, 2, 1, 2, 1, 2, 1]
    assert sum(paid.values()) == 41 and refunded == {(4, 'Attack AP=14'): 1, (7, 'Attack AP=8'): 1}
    shot = ('action_committed', 'Attack AP=14')
    assert archer == [[('action_committed', 'Movement AP=2')] * 2 +
                      [('action_refunded', 'Attack AP=14'), shot]] + [[shot]] * 5

    snapshots = data['rows']
    order, = [r for r in snapshots if r[1] == 'order/1/4/spoken/Attack']
    assert order[8].split(',')[20] == '8'
    assert distance(order[8].split(',')[1:3], order[12].split(',')[1:3]) == 8
    charges = [b for a, b in zip(snapshots, snapshots[1:]) if a[13] != b[13]]
    assert [int(r[13]) for r in [order] + charges] == list(range(70, 63, -1))
    mira = [r[8].split(',') for r in charges]
    for i, m in enumerate(mira):
        assert m[0] == '4' and m[12:14] == ['1', str(i + 1)] and m[19:21] == ['4', '8']
        assert int(m[16]) - int(mira[0][16]) == i * 5 * TICKS
    assert mira[0][15] == '2' and charges[0][14] == '4:22;'
    assert charges[-1][12].split(',')[3] == '0'
    terminal, = [r for r in snapshots if r[1] == 'before']
    assert terminal[3] == '0' and terminal[8].split(',')[12:15] == ['0'] * 3
    print('dw4 | ordered archer at 8 | round one 20 - 2 - 2 - 14 = 2, one refunded attempt')
    print('six arrows in six rounds, seven player turn ends | 41 commitments and two refunds')


def aided(head, directory, checked):
    # The older archer trial predates care rebasing. Check the later resident
    # aid path directly, including the waiting period before the actor's turn.
    data = checked('Evidence/09/party-arcane-dx0.json',
                   '363c135a3c957b86c9e828b7964a20292f225458a433245439a393fe3545588e')
    record = checked('Evidence/09/checkpoint-2bf6f4abc8e4.json',
                     '5fa675eab65f72669535ef9c0a3979fbae815c796ed75002345c924572194fbd')
    inventory = checked('Evidence/00/dx0-source.json',
                        '24777f857823aa7000473fe1de11303fabbce85fa4d23eaf382dee3b22e856e6')
    assert record['candidate'] == inventory['logicalSha256'] == data['candidate']
    assert sha256((directory / 'Lab/PartyArcane.cs').read_bytes()).hexdigest() == data['probe']
    archive = directory / record['archive']
    assert sha256(archive.read_bytes()).hexdigest() == record['digest']
    with zipfile.ZipFile(archive) as bundle:
        for name in (ACTOR, 'Data/Scripts/Custom/Shardfolk/CompanionAid.cs'):
            raw = bundle.read('TestShard/' + name)
            assert sha256(raw).hexdigest() == record['delta'][name] == inventory['changes'][name]
            a, b = raw.decode('utf-8-sig').splitlines(), source(head, name)
            if name == ACTOR:
                assert member(a, 'ReturnToWallTime') == member(b, 'ReturnToWallTime')
            else:
                assert a == b
    request, = [i for i, r in enumerate(data['rows']) if r[1] == 'order/1/5/spoken/Heal']
    asked, active, healed = data['rows'][request:request+3]
    assert healed[1] == 'routine/5/party-spell/True' and int(healed[0]) - int(asked[0]) == 170_296_914
    assert [r[6].split(',')[3] for r in (asked, active, healed)] == ['134', '134', '180']
    views = [r[9].split(',') for r in (asked, active, healed)]
    assert all(v[0] == '5' and v[12:15] == ['1', '2', '2'] and v[16] == views[0][16] for v in views)
    assert [(v[19], v[15], v[4]) for v in views] == [('1', '0', '200'), ('5', '20', '200'), ('5', '8', '189')]
    assert active[-1] == '8,8,8,8,12,8' and healed[-1] == '7,7,7,7,12,8'
    assert data['actions'].count(['action_committed', '1', '0x00000005', 'Spell AP=12']) == 1
    print('dx0 | player 134 -> 180 after 17.0296914 wall seconds, zero healer-clock advance | 12 AP, 11 mana')


def restart(directory, checked):
    # dv7 saved a different active party. Use the actual restored input,
    # never dv8's own later save, to bind the two sides of this observation.
    after = checked('Evidence/09/lessons-return-dv8.json',
                    '364efe72aef82c78743c2ab17228d4b683301cae4f09b0ecc79525495e56a12a')
    before = checked('Evidence/09/limits-dv7.json', after['prior'])
    restored = checked('Evidence/00/dv8-restored.json', after['restore'])
    assert restored['digest'] == before['snapshot'] and restored['session'] == before['sessions'][0][0]
    saved = checked('Evidence/09/lessons-active-dv7.json', before['snapshot'])
    assert saved['candidate'] == before['candidate'] == restored['targetCandidate'] == after['candidate']
    assert saved['pair'] == restored['pair'] and saved['pair']['matchedLive']
    assert sha256((directory / 'Lab/LessonReturn.cs').read_bytes()).hexdigest() == after['probe']
    assert all(who.split(',')[5:7] == ['True', 'True'] for who in saved['row'][4:6])
    mira = saved['row'][8].split(',')
    assert mira[1:3] == ['Party', '1'] and saved['row'][10] == '4:20:False;'
    order = [(phase, who) for phase in ('boot', 'save', 'waiting', 'finished', 'save')
             for who in ('1', '2', '4', '5', 'foe')]
    assert [tuple(r[:2]) for r in after['rows']] == order
    for row in after['rows']:
        if row[1] == 'foe':
            assert row[2] == saved['row'][9].split(',')[0] and row[5:7] == ['0', '0']
            continue
        assert row[2:7] == ['False'] * 4 + ['0'] and row[19:] == ['0', 'False']
        if row[1] in ('4', '5'):
            assert row[7] == 'Rest'
        if row[1] == '4':
            assert row[8:17] == mira[3:12] and row[15] == '136'
    print('dv7 -> dv8 | active party to two resting residents, no controller, 136 arrows, no repeated award')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history', type=Path, help='read-only Shardfolk research root')
    args = parser.parse_args()
    final = load(353, '5af89e783b64edc64ecfe3e804532db6dfc7bdff0e82fe7f6aaa5a15dee8dacf')
    previous = load(352, 'a7540fde06c9c92b890c0f8313b259ed03f868d912e2540d492e49281c2ab4fe')
    assert final['dataTree'] == previous['dataTree'] and final['coreInputs'] == previous['coreInputs']
    opening(final['boots'][1])
    interruption(previous['boots'][1])
    care(final['head'])
    if args.history:
        historical(final['head'], args.history)
    else:
        print('Historical controls not requested')
    print('Distinct histories | integrated M3 remains open')
