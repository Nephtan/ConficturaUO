"""Offline only. Check lw355's measured handoff and run the candidate on synthetic terrain."""
from collections import Counter
import gzip
from hashlib import sha256
import json

from check_expedition_turns import MANAGER, ROOT, member
from umbra import one


def distance(a, b):
    return max(abs(int(x) - int(y)) for x, y in zip(a, b, strict=True))


def boundaries():
    raw = gzip.decompress((ROOT / 'docs/living-world/evidence/lw355.json.gz').read_bytes())
    assert sha256(raw).hexdigest() == '5f9809579eaf4c22b266230b2d3b7ba597d105d52d43c8880bc6b526be5498c3'
    stream = [line.split('\t') for line in json.loads(raw)['boots'][1]['journey']]
    turns = []
    for n, row in enumerate(stream):
        if row[0] == 'turn' and row[2] == 'turn_started':
            start = n
        if row[0] == 'turn' and row[2] in ('turn_ended', 'turn_exhausted'):
            assert stream[start][3:6] == row[3:6]
            turns.append(stream[start:n+1])

    ap, caught = Counter(), Counter()
    for acting, following in zip(turns, turns[1:]):
        if acting[0][3] != '3':
            continue
        choices = [r for r in acting if r[0] == 'clock' and r[2] == '3']
        if [r[3] for r in choices[-2:]] != ['flee', 'watch']:
            continue
        step = [r for r in acting if r[0] == 'position' and r[2:4] == ['move', '3']][-1]
        if step[12] != '17':
            continue
        # The move's reservation and completion bracket the position observation.
        i = acting.index(step)
        spend, commit = acting[i-2], acting[i+1]
        assert spend[0] == commit[0] == 'ap' and spend[2] == 'reserve' and commit[2] == 'Commit'
        assert spend[3:11] == commit[3:11] and spend[6:10] == ['3', '0', 'Movement', '2']
        assert step[7] == '5' and step[13:] == ['True', '3', '0']
        assert distance(spend[26:28], step[8:10]) == 16
        assert commit[26:28] == step[4:6] == choices[-1][4:6] and step[4:6] != spend[26:28]
        assert distance(commit[26:28], step[8:10]) == 17
        assert choices[-1][15:] == [commit[10], '0'] and choices[-1][8] == '0'
        assert following[0][3:5] == ['5', '1']
        assert next(r for r in following if r[0] == 'clock')[8] == '3'
        last = [r for r in following if r[0] == 'ap' and r[2] == 'Commit' and r[8] == 'Movement'][-1]
        assert last[6] == '5'
        ap[int(commit[10])] += 1
        caught[distance(step[4:6], last[26:28])] += 1
    assert ap == {16: 402, 14: 34, 12: 5, 18: 2, 4: 1, 2: 1} and caught == {15: 443, 16: 2}
    print('lw355 | remaining AP', dict(sorted(ap.items())), '| next separation', dict(sorted(caught.items())))


def run(lab, compiler, settings):
    lab.require(__debug__, 'Assertions must be enabled')
    boundaries()
    routine = (lab.stage / 'ActorRoutine.cs').read_text('utf-8-sig')
    defense = (lab.stage / 'ResidentDefense.cs').read_text('utf-8-sig')
    original = (ROOT / lab.SCRIPT / 'Custom/Shardfolk/ResidentDefense.cs').read_text('utf-8-sig')
    native = (ROOT / MANAGER).read_text('utf-8-sig')
    graph = (ROOT / lab.SCRIPT / 'Custom/Shardfolk/RoadGraph.cs').read_text('utf-8-sig')
    config = (ROOT / 'Data/TurnBasedCombat/TurnBasedCombat.cfg').read_text('utf-8-sig').splitlines()
    assert {'EscapeRange=18', 'ActionPoints=20', 'ActorSeconds=5'} <= set(config)

    def method(src, name):
        return '\n'.join(member(src.splitlines(), name))

    def block(src, start, end):
        assert src.count(start) == 1
        a = src.index(start)
        return src[a:src.index(end, a)]

    # Use the actual selection through the flee branch. Do not simulate choosing attacks.
    def respond(src):
        flee, _ = method(src, 'React').split('            if (body.Combatant != other)')
        return flee + '            return "combat";\n        }'

    assert 'FleeStep(body, other, ref retreat)' in respond(defense)
    hook = block(routine, '                    string response = ResidentDefense.React(', '                }\n                if (actor.Combatant')
    assert hook.index('entry.Due =') < hook.index('Trace(') < hook.index('TryLeave(')
    assert 'RebaseCooldowns(participant);' in method(native, 'RemoveParticipant')
    assert 'ActorRoutine.ReturnToWallTime(' in method(native, 'RebaseCooldowns')
    release = block(method(routine, 'ReturnToWallTime'), '                entry.Retreat = null;', '            }')
    fixture = (lab.here / 'RetreatCheck.cs.txt').read_text('utf-8-sig')
    for key, value in {
            'escape': method(native, 'TryEscape'),
            'cooldown': method(native, 'ComputeRebasedCooldown'),
            'release': release,
            'owner': method(native, 'OwnsAIPulse') + '\n' + method(native, 'IsCurrentActor'),
            'distance': method(graph, 'Distance'),
            'perceives': method(routine, 'Perceives'),
            'step': block(defense, '        private static readonly int[] Angles', '        // Only use supplies'),
            'threat': method(defense, 'Attacker'),
            'candidate': block(defense, '        internal sealed class RetreatLine', '        internal static string React('),
            'original': one(respond(original), 'string React(', 'string Original('),
            'react': respond(defense),
            'decide': hook,
    }.items():
        fixture = one(fixture, '/*' + key + '*/', value)
    target = lab.safe(lab.stage / 'RetreatCheck.cs')
    target.write_text(fixture, encoding='utf-8-sig', newline='\n')
    print('RetreatCheck.cs', lab.sha(target), flush=True)
    lab.command([str(compiler), '/nologo', '/target:exe', '/platform:x86', '/reference:Core.exe',
                 '/out:RetreatCheck.exe', target.name], 'retreat-build.log', settings)
    lab.command([str(lab.stage / 'RetreatCheck.exe')], 'retreat.log', settings)
    print((lab.stage / 'retreat.log').read_text().strip())
