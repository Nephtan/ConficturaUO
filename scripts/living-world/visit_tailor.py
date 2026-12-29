"""One sterile ordinary Tailor saved before one client. No seeded catalog or prepared return."""
from pathlib import Path

from check_tailor_books import kit, marker, study
from matched import stage_files
import umbra


def install(lab, meta):
    trace = meta['tailor'] = dict(driver=lab.sha(Path(__file__)), sources={}, images=[])
    require = lab.require
    require(lab.git('rev-parse', '1dc1f864:Data') == lab.git('rev-parse', 'HEAD:Data')
            and not meta['edits'], 'Unexpected Tailor candidate')

    def edit(name, changes):
        target = lab.safe(lab.stage/lab.SCRIPT/name)
        old = lab.sha(target)
        body = target.read_text('utf-8-sig')
        for left, right in changes:
            body = umbra.one(body, left, right)
        lab.atomic(target, body.encode('utf-8-sig'))
        trace['sources'][name] = [old, lab.sha(target)]
        if name.startswith('LW'):
            meta['probes'][target.stem[2:]] = lab.sha(target)

    # The real book roll happens when the ordinary merchant is placed on the map.
    # No use of the prior supply fixture's seed, other counters or sample bag.
    source = (lab.here/'VisitMarket.cs.txt').read_text('utf-8-sig')
    start = source.index('                if (Supplies)\n                {\n                    Array.Resize')
    stop = source.index('                return;', start)
    header = source.index('        private static readonly Type[] Shops =')
    end = source.index('        private static void SupplyState', header)
    arrival = source.index('            if (Supplies)\n            {\n                Verify(Shopper == e.Mobile')
    finish = source.index('            Verify(Shopper == null', arrival)
    customer = '            Shopper = p;'
    observed = '            if (Supplies)\n                SupplyState(shop, player, stage);'
    edit('LWVisitMarket.cs', [
        (source[start:stop], ''),
        ('            Shopper = existing;', '''            Shopper = existing;
            Verify((Index == 0) == (Opening == null));
            if (Opening != null)
                Write(Opening);'''),
        (source[arrival:finish], ''),
        ('            p.Skills[SkillName.Anatomy].Base = 50;',
         '            p.Skills[SkillName.Tailoring].Base = 50;\n            p.Backpack.DropItem(new Cloth(2));'),
        (customer, customer + '''
            Point3D stand = new Point3D(3001, 1029, 0);
            Verify(p.LogoutMap.CanFit(stand, 16, true, true));
            Tailor vendor = new Tailor();
            vendor.Home = stand;
            vendor.RangeHome = 1;
            vendor.MoveToWorld(stand, p.LogoutMap);
            Counters[0] = vendor;
            Write("fixture", vendor.Serial.Value, vendor.GetType().Name, vendor.X, vendor.Y, vendor.Z);
            Both("arrival");'''),
        (source[header:end], '''        private static readonly Type[] Shops = { typeof(Tailor) };
        private static readonly Type[] Goods = { typeof(SewingKit), typeof(Cloth), typeof(SkullCap) };

        private static object[] Opening;

        internal static void Roll(Serial owner, List<GenericBuyInfo> rows, bool? active,
            Dictionary<string, int> positions, Dictionary<string, ShopShortages.Shelf> ledger)
        {
            Verify(Opening == null && ledger != null);
            GenericBuyInfo kit = rows.Find(delegate(GenericBuyInfo r) { return r.Type == typeof(SewingKit); });
            int book, pos, scissors;
            ShopShortages.Shelf found;
            positions.TryGetValue("STUDY", out book);
            positions.TryGetValue("KIT", out pos);
            positions.TryGetValue("MARKER", out scissors);
            bool saved = ledger.TryGetValue("KIT", out found);
            Opening = new object[] { "draw", owner.Value, kit == null ? -1 : kit.Amount,
                active.HasValue ? active.ToString() : "unknown", book, pos, scissors,
                saved ? found.Amount : -1, saved ? found.Limit : -1 };
        }

'''.replace('STUDY', study).replace('KIT', kit).replace('MARKER', marker)),
        (observed, observed + '''
            if (Supplies)
            {
                int kits = 0;
                foreach (GenericBuyInfo line in TownTrade.Listed(shop.GetBuyInfo(), shop.ShelfLimit))
                    if (line.Type == typeof(SewingKit))
                        kits += line.Amount;
                Write("visible", shop.Serial.Value, stage, kits);
            }''')])
    hook = '            if (!active.HasValue)'
    edit('Mobiles/Base/ShopShortages.cs', [
        (hook, '            LW.VisitMarket.Roll(serial, rows, active, order.Positions, saved);\n'+hook)])
    # Use the original five-field growth code. Zero residents have no Town rows.
    # Require empty native occupation/route/holder queues, no clients outside the
    # middle boot, and none connected at the save boundary.
    lab.install(meta, 'UmbraGuard')
    require(meta['probes']['UmbraGuard'] == umbra.GUARD, 'Guard source')
    point = '            int[] values = { (int)line[16], (int)line[15], waiting, routes, reserved };'
    empty = '''            bool customer = Environment.GetEnvironmentVariable("LW_INDEX") == "1";
            invalid |= (int)line[8] != 0 || (int)line[9] != 0 ||
                (int)line[5] > (customer && kind == "pulse" ? 1 : 0);
            if (poll)
            {
                int w = Size(typeof(ActorRoutine), "Waiting");
                int routesNow = Size(typeof(ResidentTravel), "Pending");
                int leases = StandingSpots.Count;
                invalid |= w != 0 || routesNow != 0 || leases != 0;
                Census(w, routesNow, leases, 0, (int)line[20], 0);
                File.AppendAllText("_lw/queues.tsv", ms + "\\t" + w + "\\t" + routesNow + "\\t" +
                    leases + Environment.NewLine);
            }
'''
    town = (lab.here/'Town.cs.txt').read_text('utf-8-sig')
    size = town[town.index('        private static int Size('):town.index('        private static int Amount(')]
    site = '        internal static void Record(object[] line)'
    edit('LWUmbraGuard.cs', [
        ('using Server;', 'using Server;\nusing System.Reflection;\nusing Server.Custom.Confictura.Shardfolk;'),
        (site, size+site), (point, empty + point), ('rows < 1', 'rows != 0'),
        ('(int)line[5] != 0 || ', '')])
    session = lab.safe(lab.stage/lab.SCRIPT/'LWSession.cs').read_text('utf-8-sig')
    edit('LWSession.cs', [(session, umbra.session(session))])


def pressure(event):
    assert event['index'] in (0, 1, 2) and not event.get('incomplete')
    rows = event['rows']
    import lab
    assert event['closedCounts'] == ['\t'.join(str(row[k]) for k in lab.fields) for row in rows]
    assert len(event['guard']) == len(rows)
    assert not list(umbra.alarms(event))
    q = []
    for ordinal, (line, row) in enumerate(zip(event['guard'], rows)):
        mark = line.split('\t')
        assert mark[:6] == list(map(str, (event['index'], ordinal, row['kind'], row['ms'],
                                               row['queue'], row['handles'])))
        poll = row['kind'] in ('pulse', 'end')
        count = row['loops'] if poll else 0
        assert mark[6:] == ['0']*5 + [str(count), '0', '-'], mark
        assert row['residents'] == row['bodies'] == row['carry'] == 0 and row['accounts'] == 1
        assert row['clients'] <= int(row['kind'] == 'pulse' and event['index'] == 1)
        if poll:
            q.append([row['ms'], 0, 0, 0])
    assert q == event['queues'] and q


def snapshots(event):
    history = []
    for row in event['market']:
        r = row.split('\t')
        if r[0] == 'state':
            assert r[4:6] == ['Tailor', '1'] and r[9] == 'Local'
            history.append(dict(stage=r[1], id=r[3], ticks=int(r[10]), age=int(r[2])-int(r[10]),
                                person=r[19], bag=r[26], cash=int(r[27]), contents=[],
                                stock=None, visible=None))
        elif r[0] == 'stock' and r[2] == 'SewingKit':
            assert r[1] == history[-1]['id'] and r[3] == '9' and r[7:9] == ['19585', '2913']
            assert history[-1]['stock'] is None
            history[-1]['stock'] = [int(r[5]), int(r[6])]
        elif r[0] == 'article':
            assert r[4] == history[-1]['bag'] and r[6] == 'True'
            history[-1]['contents'].append([r[2], int(r[1]), int(r[3]), int(r[5])])
        elif r[0] == 'visible':
            assert r[1:3] == [history[-1]['id'], history[-1]['stage']]
            history[-1]['visible'] = int(r[3])
    for row in history:
        row['contents'].sort()
        assert 0 <= row['age'] < 900*10**7 and row['visible'] == (row['stock'] or [0])[0]
    return history


def session(event, i, guard=pressure, last=2):
    # Session.End uses Core.Kill(false) on Windows. Exit alone never proves shutdown.
    assert last in (2, 3) and i in range(last + 1) and event['index'] == i and event['audited'] > 0
    assert not event.get('forced') and event['exit'] == 0xffffffff
    assert event['save'] == event['writeReturned'] == (i < last)
    assert ('client' in event) == (i == 1)
    visits = [r.split('\t') for r in event['visit']]
    reports = [r[0] for r in visits if r[0] in ('started', 'pulse', 'end', 'saved')]
    assert reports == [r['kind'] for r in event['rows']]
    assert all(int(r[1]) <= int(s[1]) for r, s in zip(visits, visits[1:]))
    names = [r[0] for r in visits if r[0] != 'pulse']
    if i == 1:
        assert event['client']['established'] and not event['client'].get('watchdog')
        normal = ['started', 'connect', 'login', 'disconnect']
        assert names[:-2] in (normal, normal + ['logout']) and names[-2:] == ['end', 'saved']
    else:
        assert names == ['started', 'end'] + ['saved'] * int(i < last)
        assert all(r[2:4] == ['1', '0'] for r in visits)
    guard(event)


def capture(lab, meta, i, image):
    from check_machine import published
    event = meta['boots'][i]
    observed = snapshots(event)
    assert observed and observed[0]['stage'] == ('arrival' if i == 0 else 'loaded')
    assert observed[-1]['stage'] == ('saved' if i < 2 else 'end')
    assert sum(r.startswith('draw\t') for r in event['market']) == int(i > 0)
    if i > 0:
        prior = snapshots(meta['boots'][i-1])[-1]
        assert all(v == observed[0][k] for k, v in prior.items() if k not in ('age', 'stage'))
    assert len({(r['id'], r['person'], r['ticks'], r['bag']) for r in observed}) == 1
    files = stage_files(lab)
    if i < 2:
        assert published(event) and event['pair'] == lab.verify_pair()
        image.clear()
        image.update(files)
    else:
        assert files == image
    meta['tailor']['images'].append(len(files))
    print('Verified sterile Tailor cut', i, 'files', len(files), 'shelf', observed[-1]['stock'],
          'cash', observed[-1]['cash'], flush=True)
