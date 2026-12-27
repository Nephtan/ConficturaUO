"""Separate gate calibration from customer availability and actual livelihood evidence."""
from pathlib import Path
import json
import re
import sys

from check_scale import read
from check_work_pair import rows
from work_window import TICKS, WINDOW, archive, check_gap, replay
from work_pair import paths

LENGTH = 7201*TICKS
LOCAL = 21600*TICKS


def reference(data):
    assert data['success'] and not data['args'].get('prepared_window') and check_gap(data)
    arms = dict(paths(data))
    assert set(arms) == {'control', 'elapsed'}
    for arm in arms.values():
        replay(arm['boots'][:5])
    cut = data['boots'][2]['book']
    fast, live = (arms[k]['boots'][3] for k in ('control', 'elapsed'))
    f, w = rows(fast), rows(live)
    stamp = lambda a: int(next(t[3] for t in a if t[1:3] == ['stamp','opening']))
    first, real = stamp(f), stamp(w)
    assert cut['saved'] < first < cut['saved'] + 180*TICKS < real
    virtual = first + LENGTH
    assert min(real, virtual) > cut['saved'] + WINDOW

    # Use only old anchors. A later recipe, payment or newly drawn book is not a clock.
    miner, smith = str(data['window']['basis']['miner']), str(data['window']['basis']['smith'])
    before = cut['people'][smith]
    starts = before['starts']
    assert len(starts) == 12 and starts[0] + WINDOW > first
    assert starts == fast['book']['people'][smith]['starts']
    assert not any(t[1:4] == ['recipe', smith, 'try'] for t in f)
    after = live['book']['people'][smith]['starts']
    assert after and min(after) >= real
    count = old_starts = 0
    for actor, p in cut['people'].items():
        old_starts += len(p['starts'])
        assert not p['total'] and not fast['book']['people'][actor]['total']
        old = p['live'][1:]
        count += len(old)
        assert archive(old) == live['book']['people'][actor]['total']
        for when in p['starts'] + [e[-1] for e in old]:
            assert when <= cut['saved'] and first-when < WINDOW
            assert when <= min(real, virtual)-WINDOW

    shop = lambda a: next(t for t in a if t[1:4] == ['opened','65610','Blacksmith'])
    early, late = shop(f), shop(w)
    assert early[4:7] == late[4:7] and late[6] == 'Local'
    old = int(late[5])
    assert 0 <= first - LOCAL - old < WINDOW < min(real, virtual) - LOCAL - old
    visits = [t for t in w if t[1] == 'refresh' and t[3] == '65610']
    assert visits[0][2] == smith and int(visits[0][5]) == old and int(visits[0][6]) > old
    assert all(t[5] == t[6] == visits[0][6] for t in visits[1:])
    direct = [int(t[0]) for t in w if t[1:4] == ['direct',smith,miner] and t[5] == 'IronIngot' and t[8] == 'paid']
    ore = lambda a: list(map(int, next(t[3] for t in a if t[1:3] == ['vein','opening']).split(':')))
    banks = ore(f)
    assert banks == ore(w) and banks[:2] == [1, 0] and len(banks) == 3+8*banks[2]
    deadlines = [banks[k+5] for k in range(3, len(banks), 8) if banks[k+4] < banks[k+3]]
    assert all(0 < t <= min(real, virtual) - LOCAL for t in deadlines)
    return dict(msToRead=round((real-cut["saved"])/10000, 3), oldTickets=count, oldStarts=old_starts,
                bankClocks=len(deadlines), alreadyDue=sum(t <= first-LOCAL for t in deadlines),
                firstCraft=int(next(t[0] for t in w if t[1:4] == ['recipe',smith,'try'])),
                newSmithStarts=len(after), refreshMs=int(visits[0][0]), peerMs=direct)


def controls(first, second):
    assert not first['success'] and second['success'] and first['coldGap'] == second['coldGap']
    assert first['data'] == second['data'] and not first['dirty'] and not second['dirty']
    assert first['cases'] == second['cases'] == ['ColdImmediate', 'ColdPrepared', 'ColdBoundary']
    assert [k for k,v in first['attempts'].items() if not v['accepted']] == ['ColdImmediate','ColdPrepared']
    assert all(v['accepted'] for v in second['attempts'].values())

    def parse(who, key):
        line, = [t for t in second['attempts'][who]['output'] if t.startswith(key + ' ')]
        return dict(re.findall(r'(\w+)=([^ ]+)', line))

    for enabled, case in enumerate(second['cases'][:2]):
        prep, sold, end = [parse(case, k) for k in ('prepared','checkout','contact')]
        assert prep == dict(live='6', starts='12', payment='Practice', cash='927')
        assert sold['paid'] == end['due'] == str(bool(enabled))
        assert int(end['starts']) == 12 and int(end['refresh']) == enabled
        assert int(end['stock']) == (65 if enabled else 53) - 3*enabled
        assert int(sold['units']) == 12+3*enabled and int(sold['floor']) == 1000
        assert int(sold['cash']) == int(end['cash']) == 1000 - 13 - int(sold['units'])*5
        assert int(sold['net']) == int(end['net']) == int(end['cash'])-1000
        assert int(sold['live']) == int(end['live']) == (2 if enabled else 6)
    work = parse('ColdPrepared','work')
    assert int(work['starts']) == 1 and int(work['uses']) == int(end['uses'])-1
    assert 0 <= int(work['held']) < 15 and work['cost'] == end['net'] and work['cash'] == end['cash']
    assert parse('ColdBoundary','edges') == dict(checked='210', twiceRejected='True')
    return dict(inputs=15-int(work['held']), wear=1, earned=False, prepared=True)


def guards(data):
    """Read-only unit inputs. The retained real-time receipt is never converted or written."""
    import cold_gap
    import work_window
    from check_work_pair import verify
    from ore_banks import bank_cuts
    from work_pair import policy
    verify(data)
    for _, life in paths(data):
        bank_cuts(life)
    assert cold_gap.LENGTH == LENGTH and cold_gap.LOCAL == LOCAL
    assert policy(data['args']) == 'elapsed'
    prefix = data['boots'][:3]
    when = prefix[2]['book']['saved']
    anchor = data['window']['anchor']
    clock = data['window']['samples'][0]
    wait = dict(cut=when, ticks=LENGTH, ready=clock)
    base = dict(basis=data['window']['basis'], anchor=anchor, samples=[], prepared=wait)
    cmd = dict(data['args'], prepared_window=True, defer_sale=False)
    assert policy(cmd)=='prepared'
    no = 0

    def reject(fn, *args):
        nonlocal no
        try:
            fn(*args)
        except AssertionError:
            no += 1
        else:
            raise AssertionError('Accepted invalid controlled interval')

    def opening(stamp, cut):
        times = ['0\tstamp\topening\t%d' % stamp]
        times.extend('1\tgap-mode\t%s\t%d\t%d' % (k, cut, LENGTH if cut else 0) for k in ('opening','end'))
        return dict(town=times, prepared=bool(cut), gapCut=cut, book=True, defer=True, oreWitness=True)

    fast = opening(when + 10*TICKS, 0)
    late = opening(clock[0] + 10*TICKS, when)
    arms = [dict(name='control',indices=[3],end=True), dict(name='prepared',indices=[4])]
    model = dict(boots=prefix+[fast,late], args=cmd, success=False, window=base, workPair=dict(arms=arms))
    assert cold_gap.validate(model)
    reject(work_window.check_gap,model)
    reject(cold_gap.validate,data)
    for interval in (dict(base,samples=[clock]), dict(base,prepared=None),
                     dict(base,prepared=dict(wait,cut=when-1)), dict(base,prepared=dict(wait,ticks=2*LENGTH)),
                     dict(base,prepared=dict(wait,ready=anchor)), dict(base,prepared=dict(wait,ready=[clock[0],*anchor[1:]]))):
        reject(cold_gap.validate,dict(model,window=interval))
    for before, after in ((late,late),(fast,fast),(fast,opening(clock[0]-1,when)),(fast,opening(clock[0],when-1)),
                          (fast,dict(late,elapsed=False)), (fast,dict(late,town=late['town'][:-1])),
                          (fast,dict(late,town=late['town']+late['town'][-1:])),(fast,dict(late,defer=False))):
        reject(cold_gap.validate,dict(model,boots=prefix+[before,after]))
    note = '1\tdefer-note\t521\tend\twork/expired-offer\t100\t4\t5\t3000000005\t55'
    match = '1\tdefer-match\t521\tend\t100\tTrue'
    assert cold_gap.observed(dict(late,town=late["town"]+[note,match]),True)
    for lines in ([note], [match], [note,match.replace('521','530')], [note,match.replace('100','101')]):
        reject(cold_gap.cut_for,dict(late,town=late['town']+lines))

    # Ensure no old ticket/start can push a new one out of the active list.
    old = [2,'Training',65610,9,3,15,0,when]
    fresh = [3,'Sale',65610,10,2,2,0,when+1]
    grant = [1,'Grant',0,0,1000,1000,0,when-1]
    ledger = dict(live=[grant,fresh], total=archive([old]))
    work_window.extend([grant,old],ledger,when+2,when)
    reject(work_window.extend,[grant,old],ledger,when+2)
    reject(work_window.extend,[grant,old,fresh],dict(live=[grant],total=archive([old,fresh])),when+2,when)
    work_window.retained_starts([],521,[when],[when+1],when+1,when+2,False,when)
    reject(work_window.retained_starts,[],521,[when],[when+1],when+1,when+2,False)
    reject(work_window.retained_starts,[],521,[when+1],[when+2],when+2,when+3,False,when)
    return dict(rejected=no, dryInputs=True)


def hourly(previous, fresh):
    assert fresh["success"] and not fresh["dirty"] and fresh["data"] == previous["data"]
    proof = fresh["coldGap"]
    assert set(proof) == set(previous["coldGap"]) | {"MerchantWork"}
    assert all(v == previous["coldGap"][key] for key,v in proof.items() if key not in ("MerchantWork","driver"))
    assert fresh["cases"] == previous["cases"] and all(a["accepted"] for a in fresh["attempts"].values())
    for i, name in enumerate(fresh["cases"][:2]):
        rows = fresh["attempts"][name]["output"]
        def row(tag):
            line, = [s for s in rows if s.startswith(tag+" ")]
            return dict(re.findall(r'(\w+)=([^ ]+)', line))
        before, after = row("prepared"), row("checkout")
        assert int(before["cash"])==927 and int(after["floor"])==1000
        spendable = int(before["cash"])-int(after["floor"])//4
        assert row("hourly")==dict(before="3",opening=str(spendable if i else 3),recent="3")
        assert int(after["net"]) == int(after["cash"])-1000 == -73 - 15*i
        assert after["paid"]==str(bool(i)) and int(row("contact")["refresh"])==i
    return dict(detached=True, old=[3,spendable], fresh=[3,3])


if __name__ == '__main__':
    assert __debug__
    base = Path(sys.argv[1] if len(sys.argv) > 1 else 'docs/living-world/evidence')
    raw = lambda n: read(base / ('lw%d.json.gz' % n))
    print(json.dumps({i: reference(raw(i)) for i in (190, 206, 221)}))
    print(json.dumps(controls(raw(230), raw(231))))
    print(json.dumps(guards(raw(221))))
    print(json.dumps(hourly(raw(231), raw(234))))
