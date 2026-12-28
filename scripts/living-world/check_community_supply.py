"""Existing ordinary Umbra work only. Track shared stock, paid inputs and actual use in each life."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import gzip
import json
import umbra
from check_chain import moves
from check_cycle import samples
from check_workshop_results import use_chain

ROOT = Path(__file__).resolve().parents[2] / 'docs/living-world/evidence'
# Every miner, smith, tailor, tinker ordinary Umbra start from the substitution through M1.
# The failed worlds are visible prefixes only. A later accepted life cannot clear any of them.
WORLDS = (300,305,306,307,311,312,314,317,318,319,320)
COLD = {300,306,314,319,320}


def read(n, digest):
    raw = gzip.decompress((ROOT / f'lw{n}.json.gz').read_bytes())
    digest.update(sha256(raw).digest())
    data = json.loads(raw)
    assert data['success'] == (n in COLD) and data['args']['label'] == f'lw{n}'
    people = next(iter(samples(umbra.rows(data['boots'][1]))))['people']
    assert {k: (p['job'], p['specialty']) for k,p in people.items()} == {
        521: ('Miner','-'), 530: ('Crafter','Blacksmith'),
        542: ('Crafter','Tailoring'), 547: ('Crafter','Tinkering')}
    return data


def use(stream, start, actor, serial, units, amount):
    # Bound each physical item by the next birth, including native serial reuse.
    j = next(j for j in range(start+1,len(stream)) if
             (stream[j][1]=='made' and stream[j][3]==serial) or
             (stream[j][1:4]==['recipe',actor,'try'] and stream[j][7]==serial))
    turn = stream[j]
    assert turn[1]=='recipe'
    assert turn[8:] == [units,units,amount]
    assert stream[j+1][1:] == ['input',actor,'try',serial,'IronIngot',units]
    done = next(stream[k] for k in range(j+2,len(stream)) if stream[k][1:3]==['recipe',actor])
    assert done[3]=='end' and done[4:6]==turn[4:6] and done[7:]==[serial,units,'0',amount]
    assert int(turn[6])-int(done[6])==1
    return done[4]


def account(d):
    counts = Counter()
    clock = stock = None
    for boot in d['boots'][1:]:
        # This flag describes the requested work, including any cut before the write.
        if not boot['save']:
            continue
        stream = umbra.rows(boot)
        faults = []
        # Reconcile every local physical transfer with the before/after purse and row.
        actions = list(moves(stream, faults, True))
        assert not faults
        trades = [a for a in actions if a[0]['product']=='IronIngot' and a[1]]
        assert all(a['counterparty']==65610 and rows==1 for a,ok,change,room,rows in trades)
        counts['observed'] += 1
        seen = 0
        for j,r in enumerate(stream):
            if r[1]=='ironorder' and r[3]=='65610':
                new, current, cap = map(int,(r[6],r[8],r[9]))
                assert cap==65
                if new!=clock:
                    if clock is not None:
                        assert r[2]=='refresh' and new>clock
                        counts['native'] += current-stock
                    else:
                        assert r[2]=='read'
                    assert current==65
                    stock, clock, older, possible = current, new, current, 0
                    has_fill = False
                if r[2]=='after':
                    assert stream[j+1][1:4] == ['cash', r[4], 'after']
                else:
                    assert stock==current
            if r[1]!='shelf' or r[4]!='65610' or r[7]!='IronIngot':
                continue
            assert r[8:10]==['7154','0'] and r[11:]==['65','5',str(clock)]
            if r[3]!='after':
                assert int(r[10])==stock
                continue
            k = j-1
            while k>=0 and stream[k][1]=='shelf':
                k -= 1
            assert k>=2
            cash = stream[k]
            assert cash[1]=='cash' and r[2:6]==[cash[2],cash[3],cash[5],cash[6]]
            assert stream[k-1][1:5]==['ironorder','after','65610',cash[2]]
            assert stream[k-1][8]==r[10]
            if cash[7]!='IronIngot' and not (r[2]=='521' and cash[4]=='Sale'):
                assert stock==int(r[10])
                continue
            assert r[2] in ('521','530','547')
            actor, serial, units, gold = cash[2],cash[6],cash[8],cash[9]
            line, _, delta, room, _ = trades[seen]
            seen += 1
            assert (line['id'],line['item'],line['units'],line['gold'])==tuple(map(int,(actor,serial,units,gold)))
            assert int(r[10])-stock==delta and room==65-stock
            stock += delta
            if actor=='521':
                assert cash[4]=='Sale' and units==gold and delta==min(room,int(units))
                counts['fill'] += delta
                counts['surplus'] += int(units)-delta
                possible += delta
                has_fill |= delta>0
            else:
                assert cash[4]=='Training' and delta==-int(units) and int(gold)==-5*delta
                assert cash[14]=='True'
                assert stream[k-2][1]=='made' and stream[k-2][2:10]==[
                    actor,serial,'IronIngot',units,'7154','Lesson',gold,'True']
                recipe = use(stream, k, actor, serial, units, gold)
                counts['uses'] += 1
                counts['draw'] -= delta
                counts['spent'] += int(gold)
                counts[recipe] -= delta
                if has_fill:
                    counts['after'] -= delta
                    counts['later'] += 1
                    counts[actor] -= delta
                # Two separate allocations within the same unchanged shop clock.
                # Spend starting stock first for a lower bound, miner stock first
                # for an upper bound. There are no unit identities on this shelf.
                counts['minimum'] += max(0,-delta-older)
                older = max(0,older+delta)
                counts['maximum'] += min(possible,-delta)
                possible -= min(possible,-delta)
            assert 0<=stock<=65
        assert seen==len(trades)
    assert stock==65 + counts['native'] + counts['fill'] - counts['draw']
    counts['last'] = stock
    assert counts["minimum"]<=counts["maximum"]<=counts["after"]<=counts["draw"]
    return counts


def funded(d):
    """Could already earned cash cover each next order? Include the whole earlier spend."""
    issued = umbra.replay(d['boots'][:-1])
    bills = sorted((k for k in issued if k[0]=='530'), key=lambda r:int(r[-1]))
    assert len({r[-1] for r in bills})==len(bills)
    terms = {}
    paid = {}
    for b in d['boots'][1:-1]:
        stream = umbra.rows(b)
        faults = []
        for a,ok,delta,room,rows in moves(stream,faults,True):
            if not ok or a['id']!=530 or a['kind']!='Sale':
                continue
            assert a['item'] not in paid and a['units']==1 and rows in (0,1)
            assert (delta==0 and room==0) or (delta==1 and room>=1)
            channel = 'fill' if delta else ('full' if rows else 'unmatched')
            paid[a['item']] = (channel,a['gold'],a['counterparty'],a['product'])
        assert not faults
        for r in stream:
            if r[1]=='direct' and r[8]=='paid':
                assert r[2:4]==['530','521'] and r[5]=='IronIngot' and int(r[4]) not in terms
                terms[int(r[4])] = (int(r[6]),int(r[7]))
    deals, products = use_chain(dict(boots=d['boots'][:-1]),terms)
    assert len(deals)==len(terms)==6
    assert all(x['at'] < x['uses'][0][:2] for x in deals)
    assert all(x['uses'][0][:2] < y['at'] for x,y in zip(deals,deals[1:]))
    c, orders, sold, covered = Counter(), [], set(), set()
    for actor,kind,state,other,i,u,x,tax,stamp in bills:
        assert state=='Settled' and tax=='0'
        item, units, price = int(i),int(u),int(x)
        if kind=='Sale':
            ch, amount, shop, _ = paid[item]
            assert (price,units,int(other))==(amount,1,shop) and item not in sold
            sold.add(item)
            c[ch] += amount
        elif kind=='Listing':
            assert other=='521' and terms[item]==(units,price)
            _, = [k for k in issued if k[:8]==('521','Sale','Settled',actor,i,u,x,tax)]
            deal = deals[len(orders)]
            assert item==deal['item'] and sum(v[3] for v in deal['uses'])==units
            before = c['Sale'] - c['costs']
            orders.append((before,price))
            if before>=price:
                # Subtract only prior full-shelf payments, with no behavioral inference.
                assert before-c['full']<price
                print('Prior net, price, net without full shelves',before,price,before-c['full'])
                c['orders'] += 1
                c['coveredPrice'] += price
                for boot,ms,name,count,product in deal['uses']:
                    assert product not in covered and products[product][0::2]==(boot,name)
                    covered.add(product)
                    if product in paid:
                        assert product not in sold
                        channel,gold,shop,kind_sold = paid[product]
                        assert kind_sold==name
                        c['paidUnits'] += count
                        c['outputGold'] += gold
                        print('Covered order', item, count, name, product, gold, channel)
                    else:
                        held = umbra.frames(d['boots'][-1])[0]['assets'][product]
                        assert held[:5]==('530','pack',str(product),name,'1')
                        c['heldUnits'] += count
                        print('Covered order', item, count, name, product, 'pack')
        else:
            assert kind in ('Training','Practice','Deposit','Grant','Recovery')
        if kind in ('Practice','Training','Listing'):
            c['costs'] += price
        c[kind] += price
    assert sold==set(paid) and len(orders)==6 and c['Grant']==1000
    cold = umbra.frames(d['boots'][-1])[0]['people'][530]
    c['net'] = c['Sale'] - c['costs']
    assert c['Deposit']==cold['bank'] and c['net']+c['Grant']+c['Recovery']==cold['cash']+cold['bank']
    return orders,c


def main():
    digest = sha256()
    held = {}
    order_history = {
        319: [(-75,10),(-59,8),(-46,2),(-37,10),(-8,10),(8,6)],
        320: [(-75,10),(-58,10),(-47,2),(-12,10),(15,10),(26,10)]}
    totals = {319: (64,54,26,-27,1,6,6,0,21), 320: (32,93,33,31,2,20,19,1,36)}
    for n in WORLDS:
        d = read(n,digest)
        held[n] = account(d)
        print(n, 'cold' if n in COLD else 'cut', dict(held[n]))
        if n in order_history:
            orders,c = funded(d)
            assert orders==order_history[n]
            assert tuple(c[k] for k in ('fill','full','unmatched','net','orders',
                                         'coveredPrice','paidUnits','heldUnits','outputGold'))==totals[n]
            print('Prior net and actual price', orders, dict(c))
    assert digest.hexdigest()=='65a5c1db9b3e792d0e21cd73d4111d309a1e1debb07731cb6176098993268312'
    for group,expected in [(WORLDS,(23,264,168,204,27,13,100,82)),
                           (COLD,(14,146,98,118,17,7,61,49)),
                           ((319,320),(8,78,54,60,17,7,44,32))]:
        c = sum((held[n] for n in group), Counter())
        assert tuple(c[k] for k in ('observed','draw','uses','fill','surplus',
                                     'native','after','maximum'))==expected
        assert c['minimum']==0 and c['spent']==5*c['draw']
        assert c['530']+c['547']==c['after']
        print('Summary', sorted(group), dict(c))


if __name__=='__main__':
    main()
