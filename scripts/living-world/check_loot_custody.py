"""Trace every original stack in the four retained single-Ratman encounters.

VisitExpedition.Death records parent, movable and visible only. Entitlement checks
CanLoot(who, null), not a particular stack. Neither absence from sampled packs
nor a round-level denial establishes a protected-item refusal.
"""
import gzip
from hashlib import sha256
import json
import sys

from check_first_expedition import ROOT, reconcile, rows
from check_partner_recovery import observed
from check_passage import load


def stacks(event, cuts):
    """For the observed whole stacks only. A round has no serial, so require a unique match."""
    death, = rows(event, 'death')
    foe, body = death[2], death[5]
    assert death[3] == 'Ratman' and death[7] == foe
    originals = rows(event, 'corpse')
    assert len(originals) == int(death[9]) == len({r[3] for r in originals})
    assert all(r[2] == body and int(r[3]) > 0 and int(r[1]) >= int(death[1]) for r in originals)
    saved = cuts['saved']
    actor, = [p for p in saved['actor'] if p[1] != 'player']
    who, pack = actor[0], actor[4]
    rights = [r for r in rows(event, 'rights') if r[2:5] == [foe, body, who]]
    rounds = rows(event, 'round')
    earned = [r for r in rounds if r[2] == 'earned']
    if earned:
        award, = earned
        camp, = rows(event, 'camp')
        spawn, = [r for r in rows(event, 'spawn') if r[3] == foe]
        damage, = rows(event, 'damage')
        source, bank = camp[18], camp[14]
        # HuntRound.Died observes the original spawner before the foe is deleted.
        assert camp[2] == who and spawn[2] == spawn[10] == award[8] == source != '0'
        assert death[4:9] == [who, body, who, foe, '0'] and death[10] == '1'
        assert death[11:14] == death[14:17] and death[17:] == ['0', '0']
        assert damage[2:4] == [foe, who] and damage[5:] == ['False', '0'] and int(damage[4]) >= int(spawn[8])
        assert all(r[3] == foe and r[-3:] == ['0', '0', 'False'] for r in rounds)
    lifts = [r for r in rounds if r[2] in ('gold', 'coins', 'gem')]
    bills = [b for b in saved['bill'] if b[2] in ('Spoils', 'Sale')]
    exchanges = rows(event, 'exchange')
    result = []
    for item in originals:
        serial, kind, amount = item[3:6]
        gear = [r for r in rows(event, 'gear') if r[5] == serial]
        lots = [r for r in rows(event, 'lot') if r[3] == serial]
        tickets = [b for b in saved['bill'] if b[4] == serial]
        trades = [r for r in exchanges if serial in (r[3], r[5])]
        entry = dict(corpse=body, serial=serial, kind=kind, units=int(amount), refusal='unobserved')
        if rights:
            right, = rights
            entry.update(criminal=right[6] == 'True', generalLootRight=right[7] == 'True')
        result.append(entry)
        if not (gear or lots or tickets or trades):
            entry['custody'] = 'no transfer observed'
            continue

        assert earned and kind in ('Gold', 'DDCopper') and item[6:] == ['True']*3
        assert 0 < int(amount) <= 60000 and sum(r[4] == kind for r in originals) == 1
        step = 'gold' if kind == 'Gold' else 'coins'
        lift, = [r for r in lifts if r[2] == step]
        lifts.remove(lift)
        elapsed = int(lift[1]) - int(death[1])
        assert 0 <= elapsed < 150_000_000 and int(item[1]) <= int(award[1]) <= int(lift[1])
        assert gear and all(r[3:8] == [who, pack, serial, kind, amount] and
                            int(r[1]) >= int(lift[1]) for r in gear)
        ticket, = tickets
        bills.remove(ticket)
        assert ticket[5] == amount and ticket[7] == '0' and ticket[9] == source
        entry.update(actor=who, source=source, liftMs=elapsed/10000, ticket=ticket[0], gold=int(ticket[6]))
        if kind == 'Gold':
            assert not lots and not trades and ticket[2:4] == ['Spoils', body] and ticket[6] == amount
            assert int(award[1]) <= int(ticket[8]) <= int(lift[1])
            assert gear[-1][2] == 'saved'
            entry['custody'] = 'retained in pack'
        else:
            sale, = trades
            exchanges.remove(sale)
            assert lots and [r[2] for r in lots] == [r[2] for r in gear]
            assert all(r[4:8] == ['Spoils', 'Server.Items.DDCopper', amount, '0'] and
                       r[9] == source and int(award[1]) <= int(r[8]) <= int(lift[1]) for r in lots)
            assert int(gear[-1][1]) <= int(ticket[8]) <= int(sale[1])
            assert ticket[2:4] == ['Sale', bank] and int(amount) == 10 * int(ticket[6])
            assert sale[2:10] == [ticket[0], serial, kind, serial, 'True', amount, amount, '0']
            assert sale[12:] == [source, bank] and int(sale[11])-int(sale[10]) == int(ticket[6])
            assert not any(g[2] == serial for g in saved['gear'])
            entry['custody'] = 'whole stack exchanged'
    assert not (lifts or bills or exchanges), 'orphan lift, payout or exchange'
    return result


def controls(event):
    # Mutate test copies below the archive digest, including an unauthorized extra
    # non-currency item that would leave the cash balance unchanged.
    for tag, match, field, value in (
            ('corpse', 'DDCopper', 7, 'False'), ('corpse', 'DDCopper', 4, 'UnidentifiedItem'),
            ('damage', '94', 5, 'True'), ('lot', 'Spoils', 4, 'Sample'),
            ('lot', 'Spoils', 9, '1'), ('exchange', 'DDCopper', 5, '1'),
            ('round', 'coins', 1, 'late'), ('corpse', 'UnidentifiedItem', None, None)):
        stream = list(event['journey'])
        pos, r = next((i, s.split('\t')) for i, s in enumerate(stream)
                      if s.startswith(tag+'\t') and match in s.split('\t'))
        if field is None:
            gear, = [g for g in rows(event, 'gear') if g[6] == 'DDCopper']
            where = stream.index('\t'.join(gear))
            gear[5:8] = r[3:6]
            stream.insert(where, '\t'.join(gear))
        else:
            r[field] = str(int(rows(event, 'death')[0][1])+150_000_000) if value == 'late' else value
            stream[pos] = '\t'.join(r)
        changed = dict(event, journey=stream)
        try:
            stacks(changed, reconcile(changed))
        except (AssertionError, ValueError):
            continue
        raise AssertionError((tag, match, field))


def main():
    for n, digest in (
            (350, '6f1286b4bf6492fae4fdf26858f34116b1236b6082e5cd28837515078b4b3307'),
            (352, 'a7540fde06c9c92b890c0f8313b259ed03f868d912e2540d492e49281c2ab4fe'),
            (353, '5af89e783b64edc64ecfe3e804532db6dfc7bdff0e82fe7f6aaa5a15dee8dacf'),
            (354, '13c7f90e9fb2b8929aed9ed327b3bc08a8d1ac8948f189a23bcd06cf2df36418')):
        if n == 354:
            raw = gzip.decompress((ROOT/'docs/living-world/evidence/lw354.json.gz').read_bytes())
            assert sha256(raw).hexdigest() == digest
            data = json.loads(raw)
            _, history = observed(data)
            event, cuts = data['boots'][1], history[1]
        else:
            data = load(n, digest)
            event, cold = data['boots'][:2]
            cuts = reconcile(event)
            assert cuts['end'] == cuts['saved'] == reconcile(cold)['loaded']
        result = stacks(event, cuts)
        assert sum(x.get('gold', 0) for x in result) == {350: 13, 352: 12, 353: 18, 354: 0}[n]
        if n == 352:
            assert result[1]['kind'] == 'UnidentifiedItem' and result[1]['custody'] == 'no transfer observed'
            controls(event)
        if n == 354:
            assert all(x['generalLootRight'] and not x['criminal'] and x['custody'] == 'no transfer observed'
                       for x in result)
        print('lw'+str(n), data.get('stop') or 'complete', json.dumps(result))


if __name__ == '__main__':
    if not __debug__ or sys.argv[1:] != ['--offline']:
        raise SystemExit('Use --offline with assertions enabled')
    main()
