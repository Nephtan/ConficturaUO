"""One sterile ClassicUO tinker display. Observe choices and preserve both native pressure checks."""
from hashlib import sha256
from pathlib import Path

from matched import stage_files
import umbra

args = ['lw335', '--world', 'empty', '--probe', 'Visit', '--cold', '--seconds', '480', '--cpu', 'six',
        '--arch', 'x86', '--visit-display']


def install(lab, meta):
    trace = meta['display'] = dict(driver=lab.sha(Path(__file__)), sources={}, images=[])
    require = lab.require
    require(lab.git('rev-parse', 'edc29652:Data') == lab.git('rev-parse', 'HEAD:Data')
            and not meta['edits'], 'Unexpected display candidate')

    def edit(name, *changes):
        target = lab.safe(lab.stage/lab.SCRIPT/name)
        old = lab.sha(target)
        body = target.read_text('utf-8-sig')
        for left, right in changes:
            body = umbra.one(body, left, right)
        lab.atomic(target, body.encode('utf-8-sig'))
        trace['sources'][name] = [old, lab.sha(target)]
        if name.startswith('LW'):
            meta['probes'][target.stem[2:]] = lab.sha(target)

    for probe in ('VisitDisplay', 'CatalogCases', 'UmbraGuard'):
        lab.install(meta, probe)
    require(meta['probes']['UmbraGuard'] == umbra.GUARD, 'Guard source')
    edit('LWCatalogCases.cs', ('public static void Initialize()', 'private static void Unused()'))
    start = '            RegenRateHandler mana = Mobile.ManaRegenRateHandler;'
    edit('LWVisit.cs', (start, '            VisitDisplay.Start(Account);\n' + start))
    entry = '                entries.Add(new StreetEntry(from, offer));'
    review = '                Viewer.SendGump(new Confirm(this));'
    reply = '                    if (info == null || info.ButtonID != 1)'
    edit('Custom/Shardfolk/StreetTradeMenu.cs',
         (entry, '            {\n' + entry +
          '\n                LW.VisitDisplay.Menu("entry", from, offer, 0);\n            }'),
         (review, review + '\n                LW.VisitDisplay.Menu("quote", Viewer, Offer, 0);'),
         (reply, '                    LW.VisitDisplay.Menu("reply", reply.Viewer, reply.Offer, '
          'info == null ? -1 : info.ButtonID);\n' + reply))

    # No Town population driver. Recount the single actual participant and all three queues
    # at the same publication point and preserve the unmodified growth and pre-write logic.
    site = '        internal static int Count { get { return Claims.Count; } }'
    edit('Custom/Shardfolk/StandingSpots.cs', (site, site + '''
        internal static void DisplayClaims(ResidentMobile maker)
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(actor == maker && ResidentRegistry.ActiveProfile(actor) != null);
        }'''))
    point = '            int[] values = { (int)line[16], (int)line[15], waiting, routes, reserved };'
    census = r'''            bool customer = Environment.GetEnvironmentVariable("LW_INDEX") == "1";
            invalid |= (int)line[8] != 1 || (int)line[9] != 1 ||
                (int)line[5] > (customer && kind == "pulse" ? 1 : 0);
            if (poll)
            {
                int w = Size(typeof(ActorRoutine), "Waiting");
                int routesNow = Size(typeof(ResidentTravel), "Pending");
                int leases = StandingSpots.Count;
                List<ResidentMobile> actors = ResidentRegistry.DirectoryBodies();
                invalid |= actors.Count != 1 || leases > 1;
                if (actors.Count == 1)
                {
                    ResidentRecord p = ResidentRegistry.ActiveProfile(actors[0]);
                    invalid |= !ToolStock.Maker(p) || p.Request != "display-maker";
                    StandingSpots.DisplayClaims(actors[0]);
                }
                Census(w, routesNow, leases, actors.Count, (int)line[20], 0);
                File.AppendAllText("_lw/queues.tsv", ms + "\t" + w + "\t" + routesNow + "\t" +
                    leases + Environment.NewLine);
            }
'''
    town = (lab.here/'Town.cs.txt').read_text('utf-8-sig')
    size = town[town.index('        private static int Size('):town.index('        private static int Amount(')]
    site = '        internal static void Record(object[] line)'
    edit('LWUmbraGuard.cs', ('using Server;', 'using Server;\nusing System.Reflection;\n'
          'using System.Collections.Generic;\nusing Server.Custom.Confictura.Shardfolk;'),
         (site, size + site), (point, census + point), ('(int)line[5] != 0 || ', ''))
    session = lab.safe(lab.stage/lab.SCRIPT/'LWSession.cs').read_text('utf-8-sig')
    edit('LWSession.cs', (session, umbra.session(session)))


def pressure(event):
    import lab
    assert event['index'] in (0, 1, 2) and not event.get('incomplete')
    rows = event['rows']
    assert event['closedCounts'] == ['\t'.join(str(row[k]) for k in lab.fields) for row in rows]
    assert len(event['guard']) == len(rows) and not list(umbra.alarms(event))
    queues = []
    for i, (line, row) in enumerate(zip(event['guard'], rows)):
        mark = line.split('\t')
        assert mark[:6] == list(map(str, (event['index'], i, row['kind'], row['ms'],
                                          row['queue'], row['handles'])))
        poll = row['kind'] in ('pulse', 'end')
        n = int(mark[8])
        assert mark[9:] == [str(n), str(int(poll)), str(row['loops'] if poll else 0), '0', '-']
        assert row['residents'] == row['bodies'] == row['accounts'] == 1 and not row['carry']
        assert row['clients'] <= int(row['kind'] == 'pulse' and event['index'] == 1) and n <= 1
        if poll:
            queues.append([row['ms'], *map(int, mark[6:9])])
        else:
            assert mark[6:9] == ['0', '0', '0']
    assert queues == event['queues'] and queues


def cuts(event):
    history = []
    for line in event['display']:
        fields = line.split('\t')
        name = fields[0]
        if name == 'cut':
            history.append(dict(tag=fields[1], clock=int(fields[2]), identity=fields[3:7],
                                purse=list(map(int, fields[7:9])), count=int(fields[9]),
                                starts=int(fields[10]), shop=fields[11:13], paused=fields[13],
                                bag=[], bill=[], goal=[], slot=[]))
        elif name in ('bag', 'bill', 'goal', 'slot'):
            assert fields[1] == history[-1]['tag']
            history[-1][name].append(fields[2:])
    for cut in history:
        assert cut['count'] == len(cut['bill']) and all(r[1] == 'Settled' for r in cut['bill'])
        assert all(r[4] == 'True' and r[0] in cut['identity'][:2] for r in cut['bag'])
        assert len({r[1] for r in cut['bag']}) == len(cut['bag'])
        for index, who in enumerate(cut['identity'][:2]):
            assert sum(int(r[3]) for r in cut['bag'] if r[0] == who and r[2] == 'Gold') == cut['purse'][index]
        cut['bag'].sort()
        cut['goal'].sort()
        assert len(cut['slot']) == 3 and sorted((r[0], int(r[2])) for r in cut['slot']) == [
            ('IronIngot', 5), ('TinkersTools', 7), ('Tongs', 13)]
    return history


def custody(event, prior):
    history = cuts(event)
    i = event['index']
    assert history[0]['tag'] == ('prepared' if i == 0 else 'loaded')
    assert history[-1]['tag'] == ('saved' if i < 2 else 'end')
    assert history[-1]['paused'] == history[0]['paused'] == 'True'
    if i:
        assert prior and prior['index'] == i-1
        parent = cuts(prior)[-1]
        assert all(history[0][k] == v for k, v in parent.items() if k not in ('tag', 'clock'))
    assert all(r['identity'] == history[0]['identity'] and r['shop'] == history[0]['shop'] for r in history)
    if i < 2:
        assert history[-2]['tag'] == 'end'
    base = history[0] if i != 1 else history[-2]
    assert all(history[-1][k] == v for k, v in base.items() if k not in ('tag', 'clock'))
    return history[-1]


def capture(lab, meta, i, image):
    from check_machine import published
    event = meta['boots'][i]
    last = custody(event, meta['boots'][i-1] if i else None)
    files = stage_files(lab)
    if i < 2:
        assert published(event) and event['pair'] == lab.verify_pair()
        image.clear()
        image.update(files)
    else:
        assert files == image
    fingerprints = '\n'.join(path.as_posix() + ' ' + digest for path, digest in sorted(files.items()))
    meta['display']['images'].append([len(files), sha256(fingerprints.encode()).hexdigest()])
    print('Verified display cut', i, len(files), last['purse'], 'bills', last['count'], flush=True)
