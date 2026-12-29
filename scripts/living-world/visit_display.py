"""One sterile ClassicUO tinker display. Observe choices and preserve both native pressure checks."""
from hashlib import sha256
from pathlib import Path

from matched import stage_files
import umbra

args = ['lw338', '--world', 'empty', '--probe', 'Visit', '--cold', '--seconds', '480', '--cpu', 'six',
        '--arch', 'x86', '--visit-display']


def observe_core(lab, meta):
    # No event subscription or background reader. Only this disposable image takes counts.
    import visit_care
    community = meta['args'].get('visit_community', False)
    recovery = meta['args'].get('visit_recovery', False)
    expedition = recovery or meta['args'].get('visit_expedition', False)
    care = expedition or community or meta['args'].get('visit_care', False)
    base = 'd0de97d8' if care else '5d168e16'
    expected = visit_care.args if care else args
    if recovery:
        import visit_recovery
        expected = visit_recovery.args
    elif expedition:
        import visit_expedition
        expected = visit_expedition.args
    elif community:
        import visit_community
        expected = visit_community.args
    lab.require(meta['args']['label'] == expected[0] and not meta['edits'] and
                lab.git('rev-parse', base + ':Data') == meta['dataTree'], 'Changed display build')
    code = lab.here / 'VisitEdges.cs.txt'
    sites = {}
    meta['visitEdges'] = dict(source=lab.sha(code), sites=sites)
    for file, anchor, enter, leave in (
            ('Main.cs', '            callback();\n\n            watch.Stop();', 'name, null', '"gap"'),
            ('Timer.cs', '                    t.OnTick();', '"timer", t', '"timerQueue"'),
            ('Network/MessagePump.cs', '                            handler.OnReceive(ns, r);',
             'packetID == 0x73 ? "ping" : "packet", null', '"pump"')):
        path = lab.safe(lab.stage/'Data/System/Source'/file)
        original = lab.sha(path)
        pad = anchor[:len(anchor)-len(anchor.lstrip())]
        text = path.read_text('utf-8-sig')
        trace = pad + 'VisitEdges.Edge(' + enter + ');\n' + anchor + '\n' + pad + 'VisitEdges.Edge(' + leave + ', null);'
        text = umbra.one(text, anchor, trace)
        if file == 'Main.cs':
            text += '\n' + code.read_text('utf-8-sig')
        lab.atomic(path, text.encode('utf-8-sig'))
        sites[file] = [original, lab.sha(path)]
    if care:
        visit_care.owners(lab, meta)


def install(lab, meta):
    trace = meta['display'] = dict(driver=lab.sha(Path(__file__)), sources={}, images=[])
    require = lab.require
    community = meta['args'].get('visit_community', False)
    recovery = meta['args'].get('visit_recovery', False)
    expedition = recovery or meta['args'].get('visit_expedition', False)
    care = expedition or community or meta['args'].get('visit_care', False)
    base = 'd0de97d8' if care else '5d168e16'
    require(lab.git('rev-parse', base + ':Data') == lab.git('rev-parse', 'HEAD:Data')
            and all(meta['coreInputs'][name] == hashes[1] for name, hashes in meta['visitEdges']['sites'].items())
            and not meta['edits'], 'Unexpected display candidate')

    def edit(name, *changes):
        target = lab.safe(lab.stage/lab.SCRIPT/name)
        old = lab.sha(target)
        body = target.read_text('utf-8-sig')
        for left, right in changes:
            body = umbra.one(body, left, right)
        lab.atomic(target, body.encode('utf-8-sig'))
        trace['sources'][name] = [trace['sources'].get(name, [old])[0], lab.sha(target)]
        if name.startswith('LW'):
            meta['probes'][target.stem[2:]] = lab.sha(target)

    if care:
        import visit_care
        trace['careDriver'] = lab.sha(Path(visit_care.__file__))
    market = 'VisitExpedition' if expedition else 'VisitCommunity' if community else 'VisitCare'
    for probe in ((market, 'UmbraGuard') if care else ('VisitDisplay', 'CatalogCases', 'UmbraGuard')):
        lab.install(meta, probe)
    if expedition:
        import visit_expedition
        visit_expedition.install(lab, meta, edit)
        if recovery:
            import visit_recovery
            visit_recovery.install(lab, meta, edit)
    elif community:
        import visit_community
        visit_community.assemble(lab, meta)
    require(meta['probes']['UmbraGuard'] == umbra.GUARD, 'Guard source')
    if not care:
        edit('LWCatalogCases.cs', ('public static void Initialize()', 'private static void Unused()'))
    start = '            RegenRateHandler mana = Mobile.ManaRegenRateHandler;'
    checks = [('            ++Snapshots;', '            VisitDisplay.Inspect(kind);\n            ++Snapshots;')] if care else []
    edit('LWVisit.cs', (start, '            VisitDisplay.Start(Account);\n' + start), *checks)
    entry = '                entries.Add(new StreetEntry(from, offer));'
    review = '                Viewer.SendGump(new Confirm(this));'
    reply = '                    if (info == null || info.ButtonID != 1)'
    if not expedition:
        edit('Custom/Shardfolk/StreetTradeMenu.cs',
         (entry, '            {\n' + entry +
          '\n                LW.VisitDisplay.Menu("entry", from, offer, 0);\n            }'),
         (review, review + '\n                LW.VisitDisplay.Menu("quote", Viewer, Offer, 0);'),
         (reply, '                    LW.VisitDisplay.Menu("reply", reply.Viewer, reply.Offer, '
          'info == null ? -1 : info.ButtonID);\n' + reply))

    # No Town population driver. Recount the actual participants and all three queues
    # at the same publication point and preserve the unmodified growth and pre-write logic.
    site = '        internal static int Count { get { return Claims.Count; } }'
    claims = '''
        internal static void DisplayClaims(ResidentMobile maker)
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(actor == maker && ResidentRegistry.ActiveProfile(actor) != null);
        }'''
    if care:
        claims = claims.replace('actor == maker', 'LW.VisitDisplay.Participant(actor)')
    edit('Custom/Shardfolk/StandingSpots.cs', (site, site + claims))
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
    if care:
        people = 1 if expedition else 3 if community else 2
        census = umbra.one(census, 'line[8] != 1 || (int)line[9] != 1',
                           f'line[8] != {people} || (int)line[9] != {people}')
        a, b = census.index('                invalid |= actors.Count'), census.index('                Census(w')
        census = census[:a] + f'''                invalid |= !VisitDisplay.Pair(actors) || leases > {people};
                StandingSpots.DisplayClaims(null);
''' + census[b:]
    town = (lab.here/'Town.cs.txt').read_text('utf-8-sig')
    size = town[town.index('        private static int Size('):town.index('        private static int Amount(')]
    site = '        internal static void Record(object[] line)'
    edit('LWUmbraGuard.cs', ('using Server;', 'using Server;\nusing System.Reflection;\n'
          'using System.Collections.Generic;\nusing Server.Custom.Confictura.Shardfolk;'),
         (site, size + site), (point, census + point), ('(int)line[5] != 0 || ', ''))
    session = lab.safe(lab.stage/lab.SCRIPT/'LWSession.cs').read_text('utf-8-sig')
    observed = umbra.session(session)
    enter = '            if (Observed != null)'
    finish = '            loops = batchPeak = carried = 0;'
    observed = umbra.one(observed, enter, '            VisitEdges.Edge("report", null);\n' + enter)
    observed = umbra.one(observed, finish, '            VisitEdges.Flush(kind);\n' + finish)
    if care:
        observed = umbra.one(observed, finish, '            VisitOwnership.Flush(kind);\n' + finish)
        drain = '            World.WaitForWriteCompletion();'
        observed = umbra.one(observed, drain, drain + '\n            VisitOwnership.Record("drained", null, null);')
    if recovery:
        guard = '            UmbraGuard.BeforeWrite(name);'
        observed = umbra.one(observed, guard, '            VisitDisplay.RequireSeal();\n' + guard)
    edit('LWSession.cs', (session, observed))


def pressure(event, people=1):
    import lab
    assert people in (1, 2, 3)
    assert event['index'] in range(4 if people == 3 else 3) and not event.get('incomplete')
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
        assert mark[9:] == [str(n), str(people if poll else 0), str(row['loops'] if poll else 0), '0', '-']
        assert row['residents'] == row['bodies'] == people and row['accounts'] == 1 and not row['carry']
        assert row['clients'] <= int(row['kind'] == 'pulse' and event['index'] == 1) and n <= people
        if poll:
            queues.append([row['ms'], *map(int, mark[6:9])])
        else:
            assert mark[6:9] == ['0', '0', '0']
    assert queues == event['queues'] and queues


def cuts(event, blade=False):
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
        expect = [('IronIngot', 5), ('TinkersTools', 7), ('Pickaxe', 25) if blade else ('Tongs', 13)]
        assert sorted((r[0], int(r[2])) for r in cut['slot']) == sorted(expect)
        if blade:
            assert all(len(r) == 13 and (0 < int(r[11]) <= int(r[12]) if r[2] == 'Pickaxe'
                       else r[11:] == ['-1', '-1']) for r in cut['bag'])
    return history


def custody(event, prior, blade=False):
    history = cuts(event, blade)
    i = event['index']
    assert history[0]['tag'] == ('prepared' if i == 0 else 'loaded')
    assert history[-1]['tag'] == ('saved' if i < 2 else 'end')
    assert history[-1]['paused'] == history[0]['paused'] == 'True'
    if i:
        assert prior and prior['index'] == i-1
        parent = cuts(prior, blade)[-1]
        assert all(history[0][k] == v for k, v in parent.items() if k not in ('tag', 'clock'))
    assert all(r['identity'] == history[0]['identity'] and r['shop'] == history[0]['shop'] for r in history)
    if i < 2:
        assert history[-2]['tag'] == 'end'
    base = history[0] if i != 1 else history[-2]
    assert all(history[-1][k] == v for k, v in base.items() if k not in ('tag', 'clock'))
    return history[-1]


def edges(event, stopped=False):
    # Deliberately omit the terminal batch on a native refusal. Do not infer a release.
    cuts, prior, at, stamp = [], 0, 0, 0
    for line in event['edges']:
        row = line.split('\t')
        if row[0] == 'edge':
            assert len(row) == 7 and int(row[1]) > at and int(row[2]) >= stamp
            assert int(row[3]) == prior and int(row[4]) > 0 and int(row[4]) != prior
            at, stamp, prior = map(int, (row[1], row[2], row[4]))
        else:
            assert row[0] == 'edgecut' and len(row) == 11 and int(row[1]) == len(cuts)
            assert row[2] == event['rows'][len(cuts)]['kind']
            call, tick, value, timers, ping, other, cost, hz = map(int, row[3:])
            assert call >= at and tick >= stamp and value == prior > 0 and cost > 0 and hz > 0
            if cuts:
                assert call > cuts[-1][0] and hz == cuts[-1][-1]
                assert all(a >= b for a, b in zip((timers, ping, other, cost), cuts[-1][1:5]))
            cuts.append((call, timers, ping, other, cost, hz))
            at, stamp = call, tick
    assert len(cuts) == len(event['rows']) - int(stopped) and cuts
    assert event['edges'][-1].startswith('edgecut\t')
    return cuts[-1]


def capture(lab, meta, i, image):
    from check_machine import published
    event = meta['boots'][i]
    last = custody(event, meta['boots'][i-1] if i else None, blade=True)
    edges(event)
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
