"""One synthetic player visit and the residents' own supply decisions after disconnect."""
from collections import defaultdict
from hashlib import sha256

from matched import stage_files
import umbra

args = ['lw343', '--world', 'empty', '--probe', 'Visit', '--cold', '--seconds', '480', '--cpu', 'six',
        '--arch', 'x86', '--visit-display', '--visit-care']
files = ('Network/NetState.cs', 'Network/Listener.cs', 'Persistence/ParallelSaveStrategy.cs')


def owners(lab, meta):
    # Test copy only. Record accepted sockets through actual native Close and member removal.
    root = lab.stage / "Data/System/Source"
    observer = lab.here / 'VisitOwnership.cs.txt'
    sites = meta["visitEdges"]["sites"]
    meta["visitEdges"]["owners"] = lab.sha(observer)
    path = lab.safe(root / "Main.cs")
    lab.atomic(path, path.read_bytes() + b"\n" + observer.read_text("utf-8-sig").encode("utf8"))
    sites["Main.cs"][1] = lab.sha(path)
    for name in files:
        path = lab.safe(root / name)
        original = lab.sha(path)
        data = path.read_text("utf-8-sig")

        def mark(line, phase, key, link="null", before=False):
            nonlocal data
            indent = line[:len(line) - len(line.lstrip())]
            statement = indent + 'Server.VisitOwnership.Record("' + phase + '", ' + key + ', ' + link + ');'
            data = umbra.one(data, line + "\n", ((statement + "\n" + line) if before else
                                               (line + "\n" + statement)) + "\n")

        if name == 'Network/Listener.cs':
            mark('                if (VerifySocket(accepted))', 'accepted', 'accepted', before=True)
            mark('                    Enqueue(accepted);', 'verified', 'accepted', before=True)
            mark('                    Release(accepted);', 'rejected', 'accepted', before=True)
            close = '                socket.Close();\n            }\n            catch (SocketException ex)'
            data = umbra.one(data, close, close.replace('socket.Close();', 'socket.Close();\n'
                             '                Server.VisitOwnership.Record("dropped", socket, null);'))
        elif name == 'Network/NetState.cs':
            mark('            m_Instances.Add(this);', 'member', 'this', 'socket')
            mark('            m_Disposing = true;', 'dispose', 'this')
            mark('                m_Socket.Close();', 'closed', 'this')
            mark('            m_Disposed.Enqueue(this);', 'queueing', 'this', before=True)
            mark('                m_Instances.Remove(ns);', 'retired', 'ns')
        else:
            for prefix in ("item", "mobile", "guild"):
                for suffix in ("Data", "Index"):
                    var = prefix + suffix
                    path_name = var[:1].upper() + var[1:] + "Path"
                    mark(f'            {var} = new SequentialFileWriter(World.{path_name}, metrics, true);',
                         'opened', var)
            mark('                thread.Start();', 'start', 'thread')
            mark('                thread.Join();', 'joined', 'thread')
            mark('                    file.Close();', 'shut', 'file')
            mark('                    closed = true;', 'allclosed', 'null')
        lab.atomic(path, data.encode("utf-8-sig"))
        sites[name] = [original, lab.sha(path)]


def ledger(event):
    intervals, ids = defaultdict(list), []
    rowno = last = tick = cost = 0
    cuts = []
    writers, accepted = set(), set()
    write_done = False
    for raw in event["owners"]:
        parts = raw.split('\t')
        if parts[0] == 'life':
            _, n, phase, key, stamp = parts
            rowno += 1
            assert int(n) == rowno < 256 and int(stamp) >= tick
            tick = int(stamp)
            if phase in ("opened", "start", "accepted"):
                last += 1
                assert int(key) == last
            assert 0 <= int(key) <= last and (key == "0") == (phase in ("allclosed", "drained"))
            if phase in ("opened", "start"):
                assert event['save'] and not write_done
                writers.add(key)
            elif phase in ("shut", "joined"):
                writers.remove(key)
            elif phase == 'allclosed':
                assert not writers and not write_done
                write_done = True
            elif phase == 'drained':
                assert write_done
            elif phase == 'accepted':
                accepted.add(key)
            elif phase in ("retired", "dropped"):
                accepted.remove(key)
            intervals[int(key)].append(phase)
        else:
            marker, at, phase, pid, born, seq, total, stamp, spent = parts
            assert marker == 'owner' and int(at) == len(cuts) and int(seq) == rowno and int(total) == last
            if phase in ("end", "saved"):
                assert not accepted and not writers and write_done == (phase == "saved")
            assert int(pid) > 0 and int(born) > 0 and int(stamp) >= tick and int(spent) >= cost
            ids.append((int(pid), int(born)))
            tick, cost = int(stamp), int(spent)
            cuts.append(phase)
    assert len(set(ids)) == 1 and cuts == [r['kind'] for r in event['rows']]
    histories = [' '.join(p) for k, p in intervals.items() if k]
    complete = ['accepted verified member dispose closed queueing retired', 'accepted rejected dropped',
                'opened shut', 'start joined']
    unknown = [path for path in histories if path not in complete]
    # Neither a successful service boundary nor a count drop establishes CLR or OS-wide release.
    if event['save']:
        assert intervals[0] == ['allclosed', 'drained'] and histories.count('opened shut') == 6
        assert histories.count('start joined') > 0
    else:
        assert not intervals.get(0) and not any(x.startswith(('opened', 'start')) for x in histories)
    assert bool(histories.count(complete[0])) == (event['index'] == 1)
    assert not unknown, unknown
    return dict(process=ids[0], events=rowno, callbacksTicks=cost, closed=histories)


def history(event):
    result = []
    for line in event["care"]:
        name, tag, *parts = line.split('\t')
        if name == "cut":
            assert len(parts) == 10
            result.append(dict(tag=tag, clock=int(parts[0]), ids=parts[1:6], paused=parts[6],
                               clients=int(parts[7]), online=parts[8], internal=parts[9],
                               role=[], bag=[], bill=[], shift=[], lot=[], slot=[]))
        elif name in ("role", "bag", "bill", "shift", "lot", "slot"):
            assert tag == result[-1]['tag']
            result[-1][name].append(parts)
        else:
            assert name in ("entry", "quote", "reply", "stand", "task", "public")
    for cut in result:
        player, maker, customer = cut["ids"][:3]
        assert len(set(cut["ids"][:4])) == 4 and cut["ids"] == result[0]["ids"]
        assert [v[0] for v in cut["role"]] == [player, maker, customer]
        assert all(row[0] in (maker, customer) and row[2] == "Settled" for row in cut["bill"])
        assert all(r[6] == 'True' and r[0] in (player, maker, customer) for r in cut["bag"])
        assert len({r[2] for r in cut["bag"]}) == len(cut["bag"])
        for role in cut["role"]:
            actor = role[0]
            assert len(role) == 14
            items = [v for v in cut["bag"] if v[0] == actor]
            for side, k in (("pack", 2), ("bank", 3)):
                assert int(role[k]) == sum(int(v[4]) for v in items if v[1] == side and v[3] == "Gold")
            for name, k in (("Bandage", 12), ("Cloth", 13)):
                assert int(role[k]) == sum(int(v[4]) for v in items if v[1] == "pack" and v[3] == name)
            bills = [v for v in cut["bill"] if v[0] == actor]
            assert int(role[4]) == len(bills)
            assert int(role[5]) == sum(row[0] == actor for row in cut["shift"])
            cash = 0
            if actor == player:
                cash = 100 - sum(int(v[6]) for v in cut["bill"] if v[1] == "Sale" and v[3] == actor)
            else:
                for v in bills:
                    assert not int(v[7])
                    if v[1] not in ("Deposit", "Withdrawal"):
                        cash += int(v[6]) * (1 if v[1] in ("Sale", "Grant", "Recovery") else -1)
            assert int(role[2]) + int(role[3]) == cash
        for row in cut["bill"]:
            if row[3] in (maker, customer):
                opposite = "Listing" if row[1] == "Sale" else "Sale"
                assert cut["bill"].count([row[3], opposite, "Settled", row[0], *row[4:]]) == 1
        cut["bag"].sort()
        cut["slot"].sort()
        cut["lot"].sort()
        assert [(k, int(p)) for k, q, p in cut["slot"]] == [
            ("Bandage", 2), ("Cloth", 2), ("Scissors", 11), ("SewingKit", 9)]
    return result


def inventory(cut):
    # Login location, transient offers, health and waits are not stored inventory.
    ids = cut["ids"]
    return (ids, [role[:6] + role[12:] for role in cut["role"]], cut["bag"], cut["bill"], cut["shift"],
            cut["lot"], cut["slot"])


def admission(event, cuts):
    # A post can wake during setup. It earns no visitor exposure and has no surviving reservation.
    assert event['index'] == 0 and [c['tag'] for c in cuts] == ["bolt", "opened", "prepared", "end", "saved"]
    opened, prepared = cuts[1:3]
    assert opened['bill'] == prepared['bill'] and prepared['paused'] == 'True'
    assert all(c['clients'] == 0 and c['online'] == 'False' for c in cuts)
    assert all(c['ids'] == prepared['ids'] for c in cuts)
    _, maker, customer, *_ = prepared['ids']
    found = set()
    for raw in event['care']:
        if raw.startswith(('entry\t', 'quote\t', 'reply\t', 'task\t', 'invalid\t')):
            raise AssertionError("Unexpected opening event")
        if not raw.startswith('public\t'):
            continue
        _, action, stamp, actor, trader, began, item, units, price, count, player, buying = raw.split('\t')
        assert action == 'posted' and actor == trader and actor not in found
        assert opened['clock'] <= int(began) <= int(stamp) <= prepared['clock']
        assert (count, player) == ('0', 'False') and 0 < int(units) <= 10 and 0 < int(price) <= 2*int(units)
        if actor == maker:
            assert buying == 'False' and any(
                r[:5] == [maker, 'pack', item, 'Bandage', units] for r in prepared['bag'])
            assert any(r[:4] == [maker, item, 'Gather', units] and r[-1] == 'True' for r in prepared['lot'])
        else:
            assert actor == customer and item == '0' and buying == 'True'
        found.add(actor)
    return found


def continuity(event, prior):
    cuts = history(event)
    assert cuts[-1]["tag"] == ("saved" if event["save"] else "end")
    if event["index"] == 0:
        assert prior is None
        admission(event, cuts)
        assert inventory(cuts[2]) == inventory(cuts[3])
        assert list(map(int, (r[2] for r in cuts[-1]["role"]))) == [100, 980, 1000]
        assert [(r[1], r[5], r[6]) for r in cuts[-1]["bill"]] == [
            ("Grant", "1", "1000"), ("Practice", "1", "9"), ("Practice", "1", "11"), ("Grant", "1", "1000")]
        assert cuts[-1]["slot"] == [["Bandage", "0", "2"], ["Cloth", "12", "2"],
                                    ["Scissors", "2", "11"], ["SewingKit", "2", "9"]]
    else:
        assert cuts[0]['tag'] == "loaded" and cuts[0]["paused"] == "True"
        assert prior and prior['index'] + 1 == event['index']
        assert inventory(history(prior)[-1]) == inventory(cuts[0])
    if event["save"]:
        assert cuts[-2]["tag"] == "end" and inventory(cuts[-1]) == inventory(cuts[-2])
    else:
        assert [c['tag'] for c in cuts] == ["loaded", "end"]
        assert not any(r.startswith(('public\t', 'entry\t', 'quote\t', 'reply\t', 'task\t')) for r in event['care'])
        assert inventory(cuts[0]) == inventory(cuts[-1])
    if event["index"] == 1:
        assert [c["tag"] for c in cuts if c["tag"] in ("login", "disconnect", "final")] == [
            "login", "disconnect", "final"]
        assert inventory(cuts[-3]) == inventory(cuts[-2])
    assert cuts[-1]['paused'] == 'True' and not cuts[-1]['clients'] and cuts[-1]['online'] == 'False'
    return cuts[-1]


def capture(lab, meta, i, image):
    from check_machine import published
    import visit_display
    event = meta['boots'][i]
    visit_display.edges(event)
    last = continuity(event, meta['boots'][i-1] if i else None)
    files_now = stage_files(lab)
    if i < 2:
        assert published(event) and event['pair'] == lab.verify_pair()
        image.clear()
        image.update(files_now)
    else:
        assert files_now == image
    fingerprint = '\n'.join(path.as_posix() + ' ' + digest for path, digest in sorted(files_now.items()))
    meta['display']['images'].append([len(files_now), sha256(fingerprint.encode()).hexdigest()])
    # A shadow observation cannot authorize or suppress a generation.
    try:
        info = ledger(event)
        assert all(v.get('ownership', {}).get('process') != info['process'] for v in meta['boots'][:i])
        event['ownership'] = info
    except (AssertionError, KeyError, ValueError, IndexError):
        event['ownership'] = dict(incomplete=True)
    print('Verified care cut', i, len(files_now), [r[2:4] for r in last['role']], 'bills', len(last['bill']),
          'owner events', event['ownership'].get('events', 'unresolved'), flush=True)
