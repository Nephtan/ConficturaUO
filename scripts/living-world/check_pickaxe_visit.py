"""Offline reconstruction of the one closed, directed ClassicUO pickaxe purchase."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path

from check_machine import check, published
from visit_display import custody, cuts, edges, pressure
from visit_tailor import session


def merchandise(row, serial):
    item, = [r for r in row['bag'] if r[1] == serial]
    assert item[2:6] == ['Pickaxe', '1', 'True', '50'] and item[11:] == ['33', '33']
    return item


def same(left, right, ignore=()):
    assert {k: v for k, v in left.items() if k not in ('tag', 'clock', *ignore)} == {
        k: v for k, v in right.items() if k not in ('tag', 'clock', *ignore)}


def sale(b):
    timeline = cuts(b, True)
    assert [x['tag'] for x in timeline] == [
        'loaded', 'login', 'posted', 'accept', 'human-bought', 'disconnect', 'end', 'saved']
    opened, login, listed, accept, bought, logout, end, saved = timeline
    assert all(a['clock'] <= z['clock'] for a, z in zip(timeline, timeline[1:]))
    same(opened, login)
    same(listed, accept)
    same(bought, logout)
    same(logout, end, ('paused',))
    same(end, saved)
    assert opened['purse'] == [100, 0] and not opened['bill'] and opened['starts'] == 0
    assert opened['slot'] == [['IronIngot', '24', '5'], ['TinkersTools', '3', '7'], ['Pickaxe', '8', '25']]
    assert listed['slot'] == bought['slot'] == [['IronIngot', '20', '5'], ['TinkersTools', '2', '7'],
                                                ['Pickaxe', '8', '25']]
    assert listed['starts'] == bought['starts'] == 1
    player, maker = opened['identity'][:2]
    shop, _ = opened['shop']
    assert len({player, maker, shop}) == 3
    post, paid = [r.split('\t') for r in b['display'] if r.startswith('public\t')]
    serial = post[5]
    assert serial == str(0x40000031)
    assert post[1] == 'posted' and paid[1] == 'human-bought' and post[3:] == paid[3:]
    assert post[3:] == [maker, post[4], serial, 'Pickaxe', '50', '21']
    birth, paid_at = int(post[4]), int(paid[2])
    entry, quote, reply = [r.split('\t') for r in b['display'] if r.split('\t')[0] in ('entry', 'quote', 'reply')]
    assert [x[0] for x in (entry, quote, reply)] == ['entry', 'quote', 'reply']
    for x, button in ((entry, '0'), (quote, '0'), (reply, '1')):
        assert x[2:] == [player, *post[3:], button, '3003', '972', '3001', '970', '33', '33']
    assert login['clock'] < birth <= int(post[2]) <= listed['clock'] < int(entry[1]) < int(quote[1])
    assert int(quote[1]) < int(reply[1]) <= accept['clock'] <= paid_at <= bought['clock'] < birth + 600000000
    grant, working, materials, receipt = bought['bill']
    assert listed['bill'] == [grant, working, materials]
    assert grant[:-1] == ['Grant', 'Settled', '0', '0', '1', '1000', '0']
    assert working[:-1] == ['Practice', 'Settled', shop, working[3], '1', '7', '0']
    assert materials[:-1] == ['Practice', 'Settled', shop, materials[3], '4', '20', '0']
    assert receipt[:-1] == ['Sale', 'Settled', player, serial, '1', '21', '0']
    assert login['clock'] <= int(grant[-1]) < int(working[-1]) <= int(materials[-1]) < birth
    assert accept['clock'] <= int(receipt[-1]) <= paid_at
    assert listed['purse'] == [100, 1000-7-20] and bought['purse'] == [100-21, 1000-7-20+21]
    assert listed['goal'] == [['Pickaxe', '5', '0', str(birth+3000000000)]]
    assert bought['goal'] == [['Pickaxe', '5', '1', str(birth+3000000000)]]
    for snapshot in (listed, accept, bought, logout, end, saved):
        item = merchandise(snapshot, serial)
        if snapshot['count'] == 3:
            assert item[0] == maker and item[6:11] == ['Craft', '20', materials[3], materials[-1], '20']
        else:
            assert item[0] == player and item[6:11] == ['-', '-1', '0', '0', '0']
        tool, = [r for r in snapshot['bag'] if r[1] == working[3]]
        assert tool[:6] == [maker, working[3], 'TinkersTools', '1', 'True', '35']
        iron, = [r for r in snapshot['bag'] if r[2] == 'IronIngot']
        assert iron[0] == player and iron[3] == '5' and iron in opened['bag']
        assert all(r[1] != materials[3] for r in snapshot['bag'])
    print('Delivered', serial, 'for 21g, second ledger snapshot', bought['purse'],
          'seconds after posting', (paid_at - birth)/10000000)


def verify(data):
    assert __debug__ and data['success'] and data['args']['label'] == 'lw338'
    assert data['head'] == data['source'] == '8f9d107c26e18704b58319b28147ef3123587159'
    assert not data['edits'] and data['args']['visit_display'] and check(data)
    images = data['display']['images']
    assert [n for n, _ in images] == [43, 66, 66] and images[1] == images[2]
    a, b, c = data['boots']
    assert not b['client']['exit'] and b['client']['established'] > 0
    total = 0
    for i, boot in enumerate(data['boots']):
        session(boot, i, guard=pressure)
        custody(boot, None if not i else data['boots'][i-1], True)
        if i < 2:
            assert published(boot) and boot['pair']['sequence'] == i+1
        for key, fields, channels in (('rows', ('queue', 'handles'), 2),
                                      ('queues', (1, 2, 3), 3)):
            for stride in (1, 3):
                stream = boot[key]
                for j in range(4*stride, len(stream)):
                    for field in fields:
                        seq = [stream[j - k*stride][field] for k in range(5)]
                        assert not all(new > old for new, old in zip(seq, seq[1:]))
                    total += channels
        calls, timers, ping, others, cost, frequency = edges(boot)
        print('Boot', i, 'reads/timers/ping/other', calls, timers, ping, others, 'marker ms', cost*1000/frequency)
    assert total == 68
    sale(b)
    changes = Counter()
    for row in b['edges']:
        fields = row.split('\t')
        if fields[0] == 'edge' and fields[5] not in ('open', 'post'):
            changes[fields[5]] += int(fields[4])-int(fields[3])
    print('68 clear windows. Observed net changes by surrounding phase', dict(changes))


if __name__ == '__main__':
    path = Path(__file__).resolve().parents[2] / 'docs/living-world/evidence/lw338.json.gz'
    raw = gzip.decompress(path.read_bytes())
    assert sha256(raw).hexdigest() == '73a7f29ded4ae864a30de0d32d5963bb5a2eab20997e35d5f5b6e2567c974e46'
    verify(json.loads(raw))
