"""Single-use registered journey. Observe movement and money without supplying either."""
from hashlib import sha256
from pathlib import Path
import os
import re
import shutil
import subprocess

import smith_source

args = ['lw353', '--world', 'empty', '--probe', 'Visit', '--cold', '--seconds', '480', '--cpu', 'six',
        '--arch', 'x86', '--visit-display', '--visit-expedition']
seconds = (480, 480, 8)
root = 'Custom/Shardfolk/'
staged = tuple(root + k + '.cs' for k in (
    'HuntLoot', 'WorkRoute', 'WorkLots', 'Errands', 'ActorRoutine', 'CompanionParty', 'CompanionPassage')) + (
    'System/Misc/Party.cs', 'Mobiles/Base/PlayerMobile.cs', 'Mobiles/Base/BaseCreature.cs',
    'Items/Misc/Bodies/Corpses/Corpse.cs', 'Custom/Combat/TurnBased/TurnBasedCombatManager.cs')


def install(lab, meta, edit):
    lab.require(meta['smithCarry']['digest'] == smith_source.EXPECTED, 'Changed staged selector')
    lab.install(meta, 'ExpeditionCash')
    source = lab.here / 'VisitParty.cs.txt'
    old = source.read_text('utf-8-sig')
    seats = old[old.index('namespace Server.Custom'):old.index('namespace LW')]
    edit('LWVisitExpedition.cs', ('// Include stored seats', seats.rstrip()))
    stash = '                WorkLots.Record(m_Actor, m_Profile, item, "Spoils", 0, Spawner);'
    edit(root + 'HuntLoot.cs', ('typeof(Gold) || Gem(item.GetType())',
                               'typeof(Gold) || ExpeditionCash.Rate(item) > 0 || Gem(item.GetType())'),
         (stash, stash + '''
                if (ExpeditionCash.Rate(item) > 0)
                {
                    Collected();
                    return "coins";
                }'''))
    unit = 'return item != null && !item.Deleted && units > 0 && units <= item.Amount;'
    edit(root + 'WorkLots.cs', (unit, unit.replace('units > 0', 'ExpeditionCash.Rate(item) == 0 && units > 0')))
    due = '(parcel == null || HomeShop.CashTarget(body, person) > 0) && TownTrade.BankDue(body, person)'
    edit(root + 'WorkRoute.cs', (due, '(ExpeditionCash.Due(body, person) || (' + due + '))'))
    edit(root + 'Errands.cs', ('                if (!TownTrade.Bank(body, person, site))',
         '''                int exchanged = ExpeditionCash.Exchange(body, person, site);
                bool movedMoney = TownTrade.Bank(body, person, site);
                if (exchanged > 0)
                    return "I exchanged some coins at the bank.";
                if (!movedMoney)'''))
    death = '            c.MoveToWorld(loc, map);'
    rights = '                Server.Custom.Confictura.Shardfolk.CompanionParty.ShareRemains(owner, c);\n            }'
    edit('Items/Misc/Bodies/Corpses/Corpse.cs', (death, death + '\n            LW.VisitDisplay.Death(owner, c);'),
         (rights, rights + '\n            LW.VisitDisplay.Entitlement(owner, c);'))
    hit = 'public override void OnDamage(int amount, Mobile from, bool willKill)\n        {'
    strike = hit, hit + '\n            LW.VisitDisplay.Strike(this, from, amount, willKill);'
    edit('Mobiles/Base/BaseCreature.cs', strike)
    move = 'protected override void OnLocationChange(Point3D oldLocation)\n        {'
    edit('Mobiles/Base/PlayerMobile.cs', strike, (move, move +
         '\n            LW.VisitDisplay.Position(this, "move");'))
    crossing = 'internal static void Crossed(Item gate, Mobile leader, Map origin, Point3D departure)\n        {'
    arriving = '            m_Arrival = m_Passage.Notice;'
    edit(root + 'CompanionPassage.cs', (crossing, crossing +
         '\n            LW.VisitDisplay.Door(gate, leader, departure);'),
         (arriving, arriving + '\n            LW.VisitDisplay.Position(body, "arrived");'))
    log = 'public void Log(string eventName, TurnCombatGroup group, Mobile mobile, string detail)\n        {'
    edit('Custom/Combat/TurnBased/TurnBasedCombatManager.cs', (log, log +
         '\n            LW.VisitDisplay.Turn(eventName, group, mobile);'))
    invite = 'string reason = Refusal(leader, body, owner, group, false);'
    answer = '            if (refusal != null)\n            {\n                m_Owner.SendMessage'
    # Wrap the actual short-circuit operands. Do not ask perception or availability a second time.
    tests = [('kind == Capability.None', 'capability'), ('!ActorRoutine.Perceives(leader, body, 12)', 'leader'),
             ('!ActorRoutine.Perceives(owner, body, 12)', 'owner'), ('!body.CanSee(owner)', 'sees-owner'),
             ('!body.CanSee(leader)', 'sees-leader'), ('!ResidentTravel.CanTravel(resident, profile)', 'travel')]
    checks = [(expr, 'LW.VisitDisplay.Contact(leader, body, answering, "' + key + '", ' + expr + ')')
              for expr, key in tests]
    edit(root + 'CompanionParty.cs', (invite, invite +
         '\n            LW.VisitDisplay.Invitation(leader, body, reason == null);'),
         (answer, '            LW.VisitDisplay.Contact(m_Leader, m_Body, true, "decline", refusal != null);\n' + answer),
         *checks)
    consent = 'mi.CanLoot = canLoot;'
    edit('System/Misc/Party.cs', (consent, '{\n                    ' + consent +
         '\n                    LW.VisitDisplay.Consent(from, canLoot);\n                }'))
    handoff = 'CompanionParty.RebaseCare(actor, logical, wall);'
    edit(root + 'ActorRoutine.cs', (handoff, 'LW.VisitDisplay.Handoff(actor, logical, wall);\n            ' + handoff))
    meta['expedition'] = dict(driver=lab.sha(Path(__file__)), seats=lab.sha(source), durations=seconds,
                              observer=meta['probes']['VisitExpedition'], cash=meta['probes']['ExpeditionCash'])


kinds = ('cut|gear|stock|bill|lot|actor|action|road|travel|round|foe|death|corpse|damage|drop|exchange|seat|'
         'invite|consent|arm|clock|wall|vital|stage|seal|shop|spawn|visit|skill|access|strike|party|door|turn|camp|'
         'rally|rights|setup|approach|position|remains')
safe = re.compile(r'(' + kinds + r')(\t[-a-zA-Z0-9_./|,+:]{1,140}){1,44}')


def collect(lab, event, folder, recovery=False):
    pattern = safe
    if recovery:
        import visit_recovery
        pattern = visit_recovery.safe
    path = lab.safe(folder/'expedition.tsv')
    if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
        event['incomplete'] = True
        return
    raw = path.read_bytes()
    lines = raw.decode('utf-8-sig', 'replace').splitlines()
    event['journey'] = [line for line in lines if pattern.fullmatch(line)]
    event['journeySHA256'] = sha256(raw).hexdigest()
    if not (0 < len(lines) == len(event['journey']) <= 48000):
        event['incomplete'] = True


def history(event):
    assert not event.get('incomplete')
    cuts = {}
    for line in event['journey']:
        row = line.split('\t')
        if row[0] == 'cut':
            assert row[2] not in cuts
            cuts[row[2]] = {}
        if row[0] in ('actor', 'gear', 'stock', 'bill', 'lot', 'skill', 'remains'):
            cuts[row[2]].setdefault(row[0], []).append(row[3:])
    for key, cut in cuts.items():
        assert len(cut['actor']) == 2 and cut['stock'] and cut['skill'] and cut['gear']
        assert all(b[1] == 'Settled' for b in cut.get('bill', []))
        for name in ('actor', 'gear', 'lot', 'skill', 'remains'):
            if name in cut:
                cut[name].sort()
    return cuts


def final_custody(prior, cuts, event):
    """Never forgive an entry mismatch. Account only for the observed removal of a visitor's empty box."""
    from check_birth import property_cuts
    from copy import deepcopy

    if not __debug__:
        raise RuntimeError('Expedition verification requires assertions')
    assert event['index'] == 2 and not event['save'] and not event.get('incomplete')
    assert cuts['loaded'] == prior and not event.get('pair')
    assert event['rows'] and all(r['clients'] == r['saves'] == 0 for r in event['rows'])
    snapshots, changes = property_cuts(event)
    phases = [row.split('\t')[0] for row in event['visit']]
    assert phases[0] == 'started' and phases[-1] == 'end' and all(p == 'pulse' for p in phases[1:-1])
    assert phases == [s['phase'] for s in snapshots] == [s['kind'] for s in event['rows']]
    if cuts['end'] == prior:
        assert not changes
        return dict(match='literal')

    expected = deepcopy(prior)
    player, = [r for r in expected['actor'] if r[1] == 'player']
    owner, pack, box = player[0], player[4], player[5]
    assert len(expected['actor']) == len({r[0] for r in expected['actor']}) == 2
    assert player[2] == '-' and player[7] == '0' and int(box) > 0 and pack != box
    removed, = [r for r in expected['gear'] if r[2] == box]
    assert removed == [owner, owner, box, 'BankBox', '1', '0', '29', '-1', '-1']
    assert not any(r[1] == box for r in expected['gear'])
    change, = changes
    step, utc = map(int, change[1:3])
    assert change == ['remove', str(step), str(utc), owner, box, '0', 'True', 'False', 'True', 'Cleanup.Run']
    assert 0 < step < len(snapshots) and snapshots[step-1]['utc'] <= utc <= snapshots[step]['utc']
    for i, snap in enumerate(snapshots):
        assert (snap['actor'], snap['pack']) == (int(owner), int(pack))
        assert (snap['bank'], snap['n']) == ((int(box), 0) if i < step else (-1, -1))
        assert snap['children'] == snapshots[0]['children'] and int(box) not in snap['children']
        assert not any(child[0] == int(box) for child in snap['children'].values())
    expected['gear'].remove(removed)
    player[5] = '0'
    assert cuts['end'] == expected
    return dict(match='empty-visitor-box-removed', owner=int(owner), serial=int(box), utc=utc, after=step)


def series(lab, options, meta, env):
    from check_machine import published
    from matched import stage_files
    import visit_care
    import visit_display

    lab.require(__debug__, 'Expedition verification requires assertions')
    lab.require(meta['otherMiB'] + meta['stageMiB'] + 700 < 4096, 'Expedition media reserve')
    prior = files = parent = None
    for i in range(len(seconds)):
        if i:
            lab.require(stage_files(lab) == files and lab.verify_pair() == parent, 'Changed admission')
        lab.launch(meta, options, env, i, i < 2)
        event = meta['boots'][i]
        visit_display.edges(event)
        cuts = history(event)
        if i:
            lab.require(cuts['loaded'] == prior, 'Expedition cold custody mismatch')
        image = stage_files(lab)
        lab.require(len(image) == (43 if i == 0 else 66), 'Unexpected generation membership')
        if i < 2:
            if i:
                event['previous'] = lab.verify_pair(previous=True)
                lab.require(event['previous'] == parent, 'Previous generation drift')
            parent = event['pair']
            lab.require(published(event) and lab.verify_pair() == parent, 'Write not paired')
            prior, files = cuts['saved'], image
        else:
            lab.require(files == image and lab.verify_pair() == parent, 'Cold image changed')
            event['coldComparison'] = final_custody(prior, cuts, event)
        fingerprint = '\n'.join(path.as_posix() + ' ' + digest for path, digest in sorted(image.items()))
        meta['display']['images'].append([len(image), sha256(fingerprint.encode()).hexdigest()])
        try:
            event['ownership'] = visit_care.ledger(event)
        except (AssertionError, KeyError, ValueError, IndexError):
            event['ownership'] = dict(incomplete=True)
        print('Expedition cut', i, list(cuts), len(prior.get('bill', [])), flush=True)
        if i < 2:
            lab.require(len([s for s in event['journey'] if s.startswith('seal\t')]) == 1,
                        'No quiet expedition boundary')
        if i == 0 and getattr(options, 'visit_recovery', False):
            import visit_recovery
            visit_recovery.opening(event, cuts)
        elif i == 0:
            lab.require(any(s.split('\t')[2] == 'returned' for s in event['journey'] if s.startswith('road\t')),
                        'No witnessed solo return')


class GameClip:
    """Optional local observer footage, only from the unique owned game window after login."""
    def __init__(self, client, meta):
        self.client = client
        self.proc = None
        self.once = False
        self.path = client.lab.scratch / (meta['args']['label'] + '-visit.mp4')
        self.record = client.evidence['clip'] = dict(started=False)

    def observe(self, code):
        if code is not None or self.once:
            return
        lab = self.client.lab
        seen = lab.safe(lab.stage / '_lw' / 'visit.tsv')
        if not seen.is_file() or not self.client.evidence['established']:
            return
        try:
            data = seen.read_bytes().splitlines()
            if any(s.startswith(b'disconnect\t') for s in data) or not any(s.startswith(b'login\t') for s in data):
                return
            self.once = True
            tool = shutil.which('ffmpeg.exe')
            if not tool or self.path.exists() or self.path.resolve() != self.path:
                return
            tasklist = Path(os.environ['SystemRoot'])/'System32/tasklist.exe'
            result = subprocess.run([str(tasklist), '/fi', 'IMAGENAME eq ClassicUO.exe', '/fo', 'csv', '/nh'],
                                    stdin=subprocess.DEVNULL, capture_output=True, timeout=3,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
            ids = re.findall(rb'(?im)^"ClassicUO\.exe","(\d+)"', result.stdout)
            if result.returncode or ids != [str(self.client.process.pid).encode()] or self.client.process.poll() is not None:
                return
            # No desktop source, microphone, audio, settings, connection screen or HTML overlay.
            video = ("gfxcapture=window_exe='(?i)^ClassicUO[.]exe$':capture_cursor=1:max_framerate=24:output_fmt=bgra,"
                     'hwdownload,format=bgra,crop=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p')
            self.proc = subprocess.Popen([tool, '-hide_banner', '-loglevel', 'error', '-n', '-filter_complex',
                                         video, '-an', '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast',
                                         '-crf', '19', '-fps_mode', 'vfr', '-t', '180', '-fs', '80M', '-g', '48',
                                         '-movflags', '+frag_keyframe+empty_moov+default_base_moof', str(self.path)],
                                         cwd=lab.stage, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            self.record.update(started=True, utc=lab.utc(), uniqueClient=True)
        except (OSError, subprocess.SubprocessError):
            self.record.update(unavailable=True)

    def stop(self):
        if not self.proc:
            return
        try:
            if self.proc.poll() is None:
                try:
                    self.proc.communicate(input=b'q\n', timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    if self.proc.poll() is None:
                        self.proc.terminate()
                        self.proc.wait(5)
            self.record.update(exit=self.proc.returncode)
            if self.path.is_file():
                self.record.update(length=self.path.stat().st_size, digest=self.client.lab.sha(self.path))
        except (OSError, subprocess.SubprocessError):
            self.record.update(incomplete=True)
