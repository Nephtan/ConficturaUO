"""Compile and compare two standalone admission projections, without a shard or saved character."""
from base64 import b64decode
from collections import Counter
from io import BytesIO
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
import json
import gzip
import os
import re
import subprocess
import sys

from starting_skills import candidate, migration

here = Path(__file__).resolve().parent
root = here.parents[1]
data = root / 'Data'
resident = data / 'Scripts/Custom/Shardfolk'
files = [resident/'DailyLife.cs', resident/'CraftChoice.cs', data/'Shardfolk/Routines.cfg']
read = lambda path: path.read_text('utf-8-sig')
baseline = tuple(map(read, files))
draft = candidate(*baseline)
weights = read(data/'Shardfolk/Crafters.cfg').splitlines()
careers = ['Adventurer', 'Mage', 'Merchant', 'Socialite', 'Miner', 'Woodcutter',
           'blacksmith', 'tailor', 'carpenter', 'tinker', 'bowyer']
pairs = dict(Miner='Mining Blacksmith', Woodcutter='Lumberjacking Carpentry', blacksmith='Blacksmith Mining',
             tailor='Tailoring ArmsLore', carpenter='Carpentry Lumberjacking', tinker='Tinkering Mining',
             bowyer='Bowcraft Lumberjacking', Merchant='Mercantile ArmsLore', Mage='Magery Meditation',
             Socialite='Musicianship Begging')
schools = ['Swords', 'Fencing', 'Bludgeoning', 'Marksmanship']
skill_dirs = dict(life=resident/'DailyLife.cs', registry=resident/'ResidentRegistry.cs',
                  admissions=resident/'ResidentAdmission.cs', plan=resident/'SettlementPlan.cs',
                  core=data/'System/Source/Skills.cs', settings=data/'Scripts/System/Misc/Settings.cs',
                  creation=data/'Scripts/System/Misc/CharacterCreation.cs')
sources = {k: read(path) for k, path in skill_dirs.items()}
original_mobile = read(resident/'ResidentMobile.cs')
mobile, registry = migration(original_mobile, sources['registry'])


def block(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def check_origins():
    plan, core = sources['plan'], sources['core']
    assert re.findall('"([a-zA-Z]+)"', block(plan, 'string[] Careers =', ';')) == careers
    assert set(re.findall('"([a-zA-Z]+)"', block(sources['admissions'], 'string[] JobOrder =', ';'))) == {
        'Socialite', 'Crafter', 'Merchant', 'Adventurer', 'Mage', 'Miner'}
    assert set(pairs) | {'Adventurer'} == set(careers)
    assert re.search(r'weights\|(.+)', read(data/'Shardfolk/Settlements.cfg'))[1].split(',') == [
        name+'=1' for name in careers]
    assert [line for line in weights if not line.startswith('#')] == [
        'blacksmith|35', 'tailor|25', 'carpenter|20', 'tinker|12', 'bowyer|8']
    calls = [(p.name, s) for p in resident.glob('*.cs') for s in
             re.findall(r'new ResidentMobile\s*\(|DailyLife\.Prepare\s*\(', read(p))]
    assert calls == [('ResidentRegistry.cs', 'new ResidentMobile('), ('ResidentRegistry.cs', 'DailyLife.Prepare(')]
    route = block(registry, 'private static string Admit(Map map, Point3D place, string occupation, string request, int craft',
                  'internal static string Walk(')
    gates = ['Requests.ContainsKey(request)', 'Array.IndexOf(JobOrder, occupation) < 0', 'new ResidentMobile(',
             'ApplyStartingCaps(body)', 'FieldWork.Choose(', 'Wardrobe.Start(body, r, DailyLife.Prepare(',
             'body.MoveToWorld(', 'Quarantine("Interrupted creation.']
    assert [route.index(k) for k in gates] == sorted(route.index(k) for k in gates)
    sequence = ['if (Bodies.Count != Loaded.Count)', 'CompanionMemory.Restore(State);',
                'ReviewSkills(body, Bodies[body.Serial]);', 'm_Bound = true;', 'body.SkillStart == 0',
                'ActorRoutine.RegisterResident(body);', 'Quarantine("Missing, duplicated']
    assert [registry.index(k) for k in sequence] == sorted(registry.index(k) for k in sequence)
    assert registry.count('DailyLife.UpgradeSkills(') == 1
    assert 'body.Opening == SkillOpening.Pending' in block(registry, 'private static bool Ready()', 'private static void Snapshot()')
    assert 'World.CheckSaveAllowed += ReadyForSave;' in registry
    assert 'if (!Ready())' in read(resident/'ResidentProfiles.cs')
    assert 'if (!VerifySaveAllowed())' in read(data/'System/Source/World.cs')
    packets = read(data/'System/Source/Network/PacketHandlers.cs')
    assert all('new SkillNameValue[%d]' % size in packets for size in (3, 4))
    assert re.search(r'SkillInfo.Table\[skillID\],\s*0,\s*1000,\s*SkillLock.Up', core)
    assert 'm_Trained = skill >= 60;' in draft[1] and 'm_Trained ? typeof(WoodenShield) : typeof(Stool)' in draft[1]
    assert '25 + DailyLife.Trait(person, 4, 51)' not in draft[1]
    assert 'role.Skill' not in block(draft[0], 'internal static Shift Schedule(', 'internal static bool Nearby(')
    assert re.search(r'setting == 86\)\s*{\s*S_SkillBoost = Int32.Parse', sources['settings'])


def program(inputs):
    life, craft, routines = inputs
    core, creation, settings = (sources[k] for k in ('core', 'creation', 'settings'))
    field = read(resident/'FieldWork.cs')
    kit = read(resident/'ExpeditionKit.cs')
    boost = int(ElementTree.parse(root/'Info/settings.xml').getroot().findall('setting')[85].text)
    assert boost == 0
    array = lambda rows: 'new string[] { ' + ', '.join(json.dumps(row) for row in rows) + ' }'
    parts = dict(
        skill_types=block(core, '    public enum SkillLock', '    [PropertyObject]'),
        skill_value=block(read(data/'System/Source/EventSink.cs'), '    public struct SkillNameValue',
                          '    public class CharacterCreatedEventArgs'),
        skill_storage=block(core, '        public Skill(Skills owner, SkillInfo info, GenericReader reader)',
                            '        [CommandProperty(AccessLevel.Counselor)]'),
        skills_storage=block(core[core.index('    public class Skills\n'):], '        public void Serialize(GenericWriter writer)',
                             '        public void OnSkillChange('),
        indexer=block(core, '        public Skill this[SkillName name]', '        public override string ToString()'),
        set_base=block(core, '        internal void SetBaseForGrant', '        public int CapFixedPoint').replace(
            '        [CommandProperty(AccessLevel.Counselor, AccessLevel.GameMaster)]\n', ''),
        grants=block(core, '        public int GetBaseTotal()', '        private void NotifyGrant'),
        decision=block(mobile, '    internal enum SkillOpening', '    public sealed partial class ResidentMobile'),
        identity=block(mobile, '        private string m_World;', '        public override bool AcceptsPlayerIdentity'),
        storage=block(mobile, '        public override void Serialize(', '\n    }'),
        legacy=block(original_mobile, '        public override void Serialize(', '\n    }')
            .replace('public override void ', 'public void Old'),
        match=block(registry, '        private static bool Match(', '        private static void Bind()'),
        review=block(registry, '        private static void ReviewSkills(', '        public static bool IsResident('),
        ready=block(registry, '        private static bool Ready()', '        private static void Snapshot()'),
        boost=str(boost), caps=block(settings, '        public static int SkillBoost()', '        public static bool RestoreSkillCap'),
        apply=block(creation, '        internal static void ApplyStartingCaps', '        private static void EventSink_CharacterCreated'),
        valid=block(creation, '        private static bool ValidSkills', '        private static Mobile m_Mobile'),
        set_skills=block(creation, '        private static void SetSkills', '        private static void EquipItem'),
        field=block(field, '        internal static bool Metalworker', '        internal static string Occupation') +
              block(field, '        internal static bool Woodworker', '        // Extra tools'),
        schools=block(kit, '        private static readonly SkillName[] Schools', '        private static readonly TownTrade'),
        school=block(kit, '        private static int School(', '        private static bool Free('),
        trades=block(craft, '        private static readonly string[] Labels', '        internal static void Load()'),
        weights=array(weights), pick=block(craft, '        internal static string Specialty(', '\n    }'),
        prepare=block(life, '        internal static int Trait(', '        // The historical timetable'),
        routines=array(row for row in routines.splitlines() if not row.startswith('#') and row.count('|') == 6))
    template = read(here/'StartProjection.cs.txt') + '\n' + read(here/'StartRecovery.cs.txt')
    if inputs == baseline:
        # Only the new body invokes the candidate's migration methods.
        parts['prepare'] += '\n        internal static void UpgradeSkills(ResidentMobile b, ResidentRecord p) { throw new Exception(); }'
    assert set(re.findall('@@(\\w+)@@', template)) == set(parts)
    return re.sub('@@(\\w+)@@', lambda m: parts[m[1]].rstrip(), template)


def run(source, cases):
    compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    with TemporaryDirectory(dir=root, prefix='starter-') as directory:
        path = Path(directory)/'Check.cs'
        path.write_text(source, encoding='utf8', newline='\n')
        subprocess.run([compiler, '/nologo', '/warnaserror+', '/optimize+', path.name], cwd=directory,
                       check=True, timeout=60)
        return subprocess.run([path.with_suffix('.exe')], cwd=directory, check=True, timeout=60, text=True,
                              input='\n'.join(cases)+'\n', stdout=subprocess.PIPE).stdout.splitlines()


def trait(identity, stream, size):
    value = 2166136261 ^ stream
    for letter in identity:
        value = ((value ^ ord(letter)) * 16777619) & 0xffffffff
    return value % size


def resolve(job, identity, mask):
    if job == 'Crafter':
        available = [k for i, k in enumerate(careers[6:]) if mask & (1 << i)
                     for _ in range([35, 25, 20, 12, 8][i])] or ['blacksmith']
        return available[trait(identity, 3, 2147483647) % len(available)]
    if job == 'Gatherer':
        return ['Miner', 'Woodcutter'][mask]
    return {'Mining': 'Miner', 'Lumberjacking': 'Woodcutter'}.get(job, job)


def expectation(job, identity, old):
    b = 25 + trait(identity, 4, 51)
    if job == 'Adventurer':
        weapon = schools[trait(identity, 45, 4)]
        if old:
            return {'Tracking': b, weapon: b-1, 'Tactics': b-2, 'Healing': b-8, 'Anatomy': b-9}
        return {weapon: 50, 'Healing': 50, 'Tactics': 20}
    main, support = pairs[job].split()
    if not old:
        return {main: 50, support: 50}
    if job in ('blacksmith', 'tinker', 'Socialite', 'Mage'):
        return {main: b, support: b-(4 if job == 'Mage' else 10)}
    if job in ('carpenter', 'bowyer'):
        return {main: max(30, b) if job == 'bowyer' else b, support: 25 + trait(identity, 5, 36)}
    return {main: b}


def verify(case, answer, old):
    job, key, mask, _ = case.split()
    role = resolve(job, key, int(mask))
    hue, trade, forecast, vector, three, four, hair, grants = answer.split('|')
    expected = expectation(role, key, old)
    skills = {s.split('=')[0]: int(s.split('=')[1]) for s in vector.split(',')}
    assert skills == {k: 10*v for k, v in expected.items()}, (case, answer, expected)
    assert trade == (pairs[role].split()[0] if role in careers[6:] or role == 'Woodcutter' else '')
    assert int(hue) == [1436, 1153, 1301, 1501, 2413, 2413, 2430][min(6, careers.index(role))] and hair == '1'
    assert int(forecast) == ((25+trait(key, 4, 51) if old else 50) if job == 'Crafter' else -1)
    legal = max(expected.values()) <= 50 and sum(expected.values()) in (100, 120)
    assert (three, four) == (str(legal and len(expected) <= 3), str(legal and len(expected) <= 4))
    if not old:
        assert legal and list(expected.values()).count(50) == 2 and int(grants) == len(expected)
    return role, expected, legal and len(expected) <= 4


def fresh_inputs():
    # Cover every earlier roll, both generic gatherer outcomes, every crafter
    # mask, and all equipment school choices. These are artificial IDs.
    identities = {}
    for n in range(1, 8193):
        key = '%032x' % n
        identities.setdefault(trait(key, 4, 51), key)
        if len(identities) == 51:
            break
    keys = list(identities.values())
    assert len(keys) == 51 and {trait(k, 45, 4) for k in keys} == set(range(4))
    rows = []
    for i, key in enumerate(keys):
        for career in [*careers, 'Mining', 'Lumberjacking', 'Gatherer', 'Crafter']:
            for mask in range({'Gatherer': 2, 'Crafter': 32}.get(career, 1)):
                check = 'cold' if i == 0 or career == 'Adventurer' else 'normal'
                rows.append('%s %s %s %s' % (career, key, mask, check))
    return rows


def negative_inputs():
    cases = ['Miner %032x 0 %s' % (1, why) for why in
             ('existing', 'lock', 'down', 'support', 'short', 'deleted', 'wrong', 'wrongThread')]
    cases += ['Adventurer %032x 0 %s' % (1, why) for why in ('tactics', 'short120', 'wrong')]
    cases += ['Builder %032x 0 normal' % 1]
    return cases


def new_cases(rows, old, fresh):
    outcomes, choices, trained = {}, Counter(), Counter()
    for row, a, b in zip(rows, old, fresh, strict=True):
        role, former, valid = verify(row, a, True)
        other, target, _ = verify(row, b, False)
        assert role == other and a.split('|')[:2] == b.split('|')[:2]
        if row.startswith('Crafter '):
            trained[int(a.split('|')[2]) >= 60] += 1
            choices[role] += 1
        if row.split()[0] != role:
            continue
        key = role if role != 'Adventurer' else role + '/' + next(iter(target))
        rec = outcomes.setdefault(key, dict(after=target, beforeMin={}, beforeMax={}, inputs=0, formerLegal=0))
        assert rec['after'] == target
        rec['inputs'] += 1
        rec['formerLegal'] += valid
        for skill, value in former.items():
            rec['beforeMin'][skill] = min(rec['beforeMin'].get(skill, value), value)
            rec['beforeMax'][skill] = max(rec['beforeMax'].get(skill, value), value)
    assert len(outcomes) == 14 and trained[True] == 16*32 and set(choices) == set(careers[6:])
    return dict(vectors=len(rows), direct=outcomes, genericFixedMasks=choices, formerShieldHints=trained[True],
                cold=sum(v.endswith('cold') for v in rows))


def migration_inputs():
    def line(key, role, flags='normal', retired=False, cap=10000, values=None, extra=''):
        if role in careers[6:]:
            job, trade = 'Crafter', pairs[role].split()[0]
        elif role == 'Woodcutter':
            job, trade = 'Miner', 'Lumberjacking'
        else:
            job, trade = role, '-'
        if flags == 'trade':
            trade = 'Unknown'
        if values is None:
            values = {'Mining': 238, 'Blacksmith': 492}
        fields = ','.join('%s:%s' % (k, str(v)+':1000:0' if type(v) == int else v) for k, v in values.items())
        return 'load %s %s %s %s %d %d %s' % (key, job, trade, flags, retired, cap, fields + extra)

    # Fixed counterexamples use one ID for each of the original weapon schools.
    identities = {}
    for i in range(1, 65):
        key = '%032x' % i
        identities.setdefault(schools[trait(key, 45, 4)], key)
    assert set(identities) == set(schools)
    key = identities['Marksmanship']
    rows = []
    for role in [*careers, 'Builder']:
        for k in (identities.values() if role == 'Adventurer' else [key]):
            first, second = primary(role, k)
            for retired in (False, True):
                for a, b in [('499:1000:0', '0:1000:0'), ('718:1100:2', '399:1000:0'),
                             ('174:1000:0', '500:500:1'), ('500:1000:2', '701:1000:1')]:
                    rows.append(line(k, role, retired=retired,
                                     values={first: a, second: b, 'Focus': '913:1010:1', 'Alchemy': '22:900:2'}))
    rows += [
        line(key, 'Adventurer', 'otherSchool', values={'Swords': '1150:1150:0', 'Marksmanship': 280,
             'Healing': 210, 'Tracking': 290, 'Anatomy': 200, 'Tactics': 270, 'Cooking': '49:1000:2',
             'Meditation': '0:1000:2', 'Focus': '0:1000:2'}),
        line(key, 'Miner', 'malformed', True, 7000),
        line(key, 'Miner', 'exact', cap=1000), line(key, 'Miner', 'room', cap=999),
        line(key, 'Miner', 'total', cap=1100, extra=',Begging:101:1000:1'),
        line(key, 'Miner', 'individual', values={'Blacksmith': '495:499:0'}),
        line(key, 'Miner', 'individual', values={'Mining': '470:490:0'}),
        line(key, 'Miner', 'lock', values={'Mining': '300:1000:2'}),
        line(key, 'Miner', 'down', values={'Blacksmith': '499:1000:1'}),
        line(key, 'Crafter', 'missing'), line(key, 'Crafter', 'trade'),
        line(key, 'Builder', 'trade', True), line(key, 'Miner', 'trade'),
        line(key, 'Merchant', 'trade'), line(key, 'Adventurer', 'trade')]
    rows.extend(line(key, 'Miner', test, test == 'custody') for test in
                ['player', 'account', 'connected', 'staff', 'deleted', 'packing', 'identity', 'incarnation',
                 'serial', 'custody', 'reused', 'interrupt', 'drift'])
    return rows


def primary(role, key):
    if role == 'Builder':
        return ['Carpentry', 'Lumberjacking']
    if role == 'Adventurer':
        return [schools[trait(key, 45, 4)], 'Healing']
    return pairs[role].split()


skill_ids = {int(index): name for name, index in re.findall(r'(\w+) = (\d+)', block(
    sources['core'], '    public enum SkillName', '    [PropertyObject]'))}
decisions = ['Pending', 'Created', 'Qualified', 'Raised', 'CheckTrade', 'TotalCap', 'SkillCap', 'Locked']


def decode(encoded, key, version, cap):
    # A second parser checks every skill slot, flags, caps, locks and the identity suffix.
    stream = BytesIO(b64decode(encoded, validate=True))

    def number(size):
        raw = stream.read(size)
        assert len(raw) == size
        return int.from_bytes(raw, 'little')

    assert (number(4), number(4), number(4)) == (3, cap, len(skill_ids))
    skills = {}
    for index in range(len(skill_ids)):
        bits = number(1)
        if bits == 255:
            continue
        assert 0 < bits < 8
        skills[skill_ids[index]] = (number(2) if bits & 1 else 0, number(2) if bits & 2 else 1000,
                                    number(1) if bits & 4 else 0)
    assert number(4) == version
    for field in ['sample', key, 'A']:
        assert number(1) == 1 and stream.read(number(1)) == field.encode()
    status = decisions[number(1)] if version else 'Pending'
    assert not stream.read()
    return skills, status


def old_adventurer():
    path = root/'docs/living-world/evidence/lw84.json.gz'
    raw = gzip.decompress(path.read_bytes())
    assert sha256(raw).hexdigest() == '92b88b2993d308158268f36245f75fe2475bf242dc764bf3f57a9921ac28de94'
    rows = json.loads(raw)['boots'][1]['progression']
    vector, = [s.split('\t')[3] for s in rows if s.startswith('skills\tentry\t0\t')]
    return {skill_ids[i]: tuple(map(int, slot.split(','))) for i, slot in enumerate(vector.split(';'))
            if slot != '0,1000,0'}


def migration_cases(rows, answers):
    totals, sample, cuts = Counter(), {}, Counter()
    roles = {(name, trade): role for role in [*careers, 'Builder']
             for name, trade in [('Crafter', pairs[role].split()[0]) if role in careers[6:] else
                                 ('Miner', 'Lumberjacking') if role == 'Woodcutter' else (role, '-')]}
    def total(values):
        return sum(v[0] for v in values.values())

    for line, raw in zip(rows, answers, strict=True):
        _, key, job, trade, case, retired, cap, detail = line.split()
        if case in {'player', 'account', 'connected', 'staff', 'deleted', 'packing', 'identity', 'incarnation',
                    'serial', 'custody', 'reused', 'interrupt', 'drift'}:
            assert raw == ('blocked|1' if case in ('interrupt', 'drift') else 'blocked|0'), (case, raw[:32])
            cuts[case] += 1
            continue
        outcome, count, old, new = raw.split('|')
        before, _ = decode(old, key, 0, int(cap))
        after, marker = decode(new, key, 1, int(cap))
        saved = {x.split(':')[0]: tuple(map(int, x.split(':')[1:])) for x in detail.split(',')}
        assert before == {k: v for k, v in saved.items() if v != (0, 1000, 0)}
        role = roles.get((job, trade))
        want = dict(before)
        if not role:
            reason = 'CheckTrade'
        else:
            missing = {}
            for skill in primary(role, key):
                n, limit, lock = before.get(skill, (0, 1000, 0))
                if n < 500:
                    missing[skill] = (500, limit, lock)
            if total(before | missing) > int(cap):
                reason = 'TotalCap'
            elif any(limit < 500 for _, limit, _ in missing.values()):
                reason = 'SkillCap'
            elif any(lock != 0 for _, _, lock in missing.values()):
                reason = 'Locked'
            else:
                reason = 'Raised' if missing else 'Qualified'
                want.update(missing)
        assert after == want and outcome == marker == reason, (line, after, want, outcome, marker, reason)
        assert sum(before.get(k) != v for k, v in after.items()) == int(count)
        if case == 'otherSchool':
            assert before == old_adventurer() and [total(before), total(after)] == [2449, 2959]
            assert after['Swords'] == before['Swords'] and after['Marksmanship'][0] == after['Healing'][0] == 500
        if case != 'normal':
            sample[case] = [reason, total(before), total(after)]
        totals[('retired' if int(retired) else 'active') + '/' + reason] += 1
    return dict(cases=len(rows), decisions=totals, selected=sample, withheld=cuts)


def digest(value):
    return sha256(value.encode()).hexdigest()


def compare():
    check_origins()
    rows = fresh_inputs()
    controls = negative_inputs()
    edges = ['Miner %032x 0 exact' % 1, 'Adventurer %032x 0 exact120' % 1]
    old_rows = migration_inputs()
    standard, proposed = program(baseline), program(draft)
    prior = run(standard, rows)
    inputs = rows + edges + controls + old_rows
    current = run(proposed, inputs)
    assert len(inputs) == len(current) and len(set(inputs)) == len(inputs)
    fresh = new_cases(rows, prior, current[:len(rows)])
    n = len(rows) + len(edges)
    for row, answer in zip(edges, current[len(rows):n], strict=True):
        verify(row, answer, False)
    for row, answer in zip(controls, current[n:n+len(controls)], strict=True):
        f = answer.split('|')
        assert f[0] == '-1' and f[3] == ('Alchemy=777' if row.endswith('existing') else '') and f[7] == '0', (row, answer)
    recovery = migration_cases(old_rows, current[n+len(controls):])
    paths = [*files, resident/'ResidentMobile.cs', resident/'ResidentRegistry.cs']
    return dict(scope='offline projection, synthetic identity and fixed market masks', admission=fresh,
                exactCaps=len(edges), rejectedAdmissions=len(controls), migration=recovery,
                canonicalSHA256={path.name: digest(read(path)) for path in paths},
                candidateSHA256={path.name: digest(text) for path, text in zip(paths, [*draft, mobile, registry], strict=True)},
                projectionSHA256=[digest(standard), digest(proposed)], answersSHA256=digest('\n'.join(
                    '\t'.join(x) for x in zip(rows+inputs, prior+current, strict=True)) + '\n'))


if __name__ == '__main__':
    if not __debug__ or sys.argv[1:] not in ([], ['--record']):
        raise SystemExit('Use assertions and no arguments for replay')
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD:Data'], cwd=root).strip() == b'aa997a85c1952fa308fd27dc8d7236f1f725f832'
    assert not subprocess.check_output(['git', 'status', '--porcelain', '--', 'Data'], cwd=root)
    result = compare()
    if sys.argv[1:]:
        with (root/'output/lw/starting-skills.json').open('x', encoding='utf8', newline='\n') as file:
            file.write(json.dumps(result, sort_keys=True, indent=2) + '\n')
    else:
        assert json.loads(read(root/'docs/living-world/evidence/starting-skills.json')) == result
    print(result['admission']['vectors'], 'new,', result['migration']['cases'], 'migration inputs')
    print(result['migration']['decisions'], result['answersSHA256'])
