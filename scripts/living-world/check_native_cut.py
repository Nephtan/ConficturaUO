"""Offline replay of the censored native skill admission. No resume or follow-up path."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys

import lab
import seller_trial
import umbra
import umbra_life as life
import work_boundary
from check_cycle import samples
from check_life_cut import rejects
from check_offers import book, outcome
from check_umbra import windows
from check_umbra_return import balance
from check_walks import period

HEAD = 'fb8db34b83a32957755679399ec2befd756c55fd'
RAW = '5dde0d067fbf8ed60fa030302bb17096a985ddc5a79dcdeb499f023218c2527b'


def evidence(path):
    data = Path(path).read_bytes()
    if data.startswith(b'\x1f\x8b'):
        data = gzip.decompress(data)
    assert hashlib.sha256(data).hexdigest() == RAW
    d = json.loads(data)
    a, b = d['boots']
    ref, study = umbra.reference(), d['umbra']
    assert d['head'] == d['source'] == HEAD and d['input'] == ref['input'] and not d['input']['originalAccounts']
    assert study['starts'] == 1 and study['roster'] == umbra.JOBS and study['origin'] == umbra.REFERENCE
    assert d['nativeTown'] == seller_trial.SKILL_INPUT and d['registryProof']['files'] == 6773
    probes = dict(d['probes'])
    assert probes.pop('UmbraGuard') == umbra.GUARD and probes['Town'] == life.WITNESS
    assert d['workBoundary']['pins'] == work_boundary.PINS and probes['Session'] == work_boundary.PINS['Session']
    for key in ('Session', 'Town'):
        probes[key] = study['LW'+key][0]
    life.verify_inputs(dict(d, probes=probes), ref)
    seller = seller_trial.registration(d)
    assert d['livelihood']['reference'] == life.SKILLS and d['livelihood']['before'] == seller['native']['composed']
    assert d['livelihood']['after'] == {**d['livelihood']['before'], 'DailyLife.cs': seller['recorded']}
    assert study['admission']['manifest'] == a['pair']['manifest'] and study['admission']['files'] == 43
    assert not d['success'] and d['stop'] == 'Growth of queue' and study['blockedAt'] == 1
    assert all(study[k] for k in ('originalIntact', 'unchangedOnDisk', 'unchangedLastImage', 'suspect'))
    assert study['beforeLoad'] == [study['finalHashes']] and len(study['finalHashes']) == 43
    assert not study['custodyCredit'] and not b['writeReturned'] and 'miningCut' not in d
    assert not {'pair', 'boundary', 'workProof'}.intersection(b) and not any(v['saves'] for v in b['rows'])
    rejects(life.limit, d)
    count = Counter()
    for i, x in enumerate((a, b)):
        assert x['index'] == i and x['save'] and x['workSeconds'] == (6, 480)[i]
        assert x['batchSurplus'] == 10 and x['openingSkills'] and x['forceCompile']
        assert x['locked'] == d['locked'] and not x['prepared'] and not x['gapCut']
        assert x['termsHeld'] == 2 and all(x[k.lower()] for k in umbra.MODES)
        observed = umbra.evidence(lab, x, not i)
        assert period(umbra.rows(x), True)['complete']
        for name, k in (('queues', 3), ('rows', 2)):
            for stride in (1, 3):
                count[stride] += k*max(0, len(x[name])-4*stride)
        if i:
            assert windows(x) == [(3, 29, 'queue', [832, 835, 836, 843, 1112])]
            assert list(umbra.alarms(x)) == study['alarms'] and x['guard'][-1].endswith('\tqueue')
        else:
            assert observed == a['verified'] and not windows(a) and a['writeReturned']
            umbra.mining_generation(d, a)
            assert not umbra.replay([a])
            copy = dict(a)
            life.check_skills(copy, None)
            assert copy['skillCuts'] == a['skillCuts']
        print(i, observed, windows(x))
    assert count == {1:127, 3:87}
    clock = b['rows']
    assert len(clock) == 30 and clock[-1]['ms'] == 149201 and clock[-1]['kind'] == 'pulse'
    assert sum(v['incoming'] for v in clock) == 92319 and not any(v['carry'] for v in clock)
    totals = [sum(v['incoming'] for v in clock[j-2:j+1]) for j in range(17, 30, 3)]
    assert totals == [5055, 4331, 4371, 4288, 3858]
    print('Windows', dict(count), 'three prior intervals', totals, 'no terminal return')
    stream = umbra.rows(b)
    frames = list(samples(stream))
    previous, first, last = umbra.frames(a)[1], frames[0], frames[-1]
    assert umbra.identity(previous) == umbra.identity(first)
    assert umbra.difference(previous, first) == {'assets':0, 'lots':0}
    assert [v[2:] for v in umbra.rows(a) if v[1]=='opening-skills' and v[3]=='end'] == [
        [v[2],'end',*v[4:]] for v in stream if v[1]=='opening-skills']
    assert last['mark'] == 'pulse' and stream[-1][:3] == ['149188','flush','0']
    assert len(last['assets']) == 29 and len(last['lots']) == 4
    return b, stream, last


def activity(b, r, last):
    totals, deals, flows = balance(b, set(), 15)
    assert totals == {521:(998,0), 530:(937,12), 542:(1000,0), 547:(988,0)} and not deals
    assert [(v['id'],v['kind'],v['gold']) for v, ok, *_ in flows if not ok] == [(530,'Training',25)]
    assert [(v['kind'], v['item'], v['gold']) for v, ok, *_ in flows if ok and v['id']==521] == [
        ('Grant',0,1000),('Purchase',1073757372,12),('Sale',1073760352,10)]
    swings = [v for v in r if v[1:4] == ['swing','521','1073757372']]
    assert len(swings)==27 and all(a[5]==b[4] for a,b in zip(swings,swings[1:]))
    assert swings[0][4]=='50' and swings[-1][5]==last['assets'][1073757372][-1]=='36'
    assert sum(int(v[4])-int(v[5]) for v in swings)==14
    made = Counter()
    for v in r:
        if v[1:3]==['made','521']:
            made[v[4]] += int(v[5])
    assert made['IronOre']==14 and made['IronIngot']==23
    shelves = [v for v in r if v[1]=='shelf' and v[4]=='65610' and v[7]=='IronIngot']
    # The tongs checkout also sampled this shelf. It moved no iron.
    assert [int(v[5]) for v in shelves] == [v['item'] for v, *_ in flows if v['counterparty']==65610 for _ in range(2)]
    assert [(v[2], v[3], int(v[10])) for v in shelves] == [
        ('530','before',65),('530','after',65),
        ('530','before',65),('530','after',60),('530','before',60),('530','after',55),
        ('547','before',55),('547','after',54),('530','before',54),('530','refused',54),
        ('521','before',54),('521','after',64)]
    assert [v[4] for v in r if v[1]=='recipe' and v[3]=='end'] == ['Leafblade','Leafblade','Hammer']
    tries = [v for v in r if v[1:3]==['primary','542']]
    assert len(tries)==50 and len(set(v[4] for v in tries[:25]))==25
    assert [v[4] for v in tries[:25]]==[v[4] for v in tries[25:]]
    assert all(v[7:]==['tool','2','-','0'] for v in tries)
    (offer,), end, clock = book(b)
    expiry = outcome(offer, end, clock, interrupted=True)
    assert (offer['item'],offer['owner'],offer['units'],offer['gold']) == (1073760691,521,9,9)
    assert last['assets'][offer['item']][:5] == ('521','pack','1073760691','IronIngot','9')
    assert last['assets'][1073761132][:5] == ('521','pack','1073761132','IronIngot','4')
    assert expiry['observedMs']==13317 and expiry['end']=='interrupted' and not expiry['eligibleCeilingMs']
    assert not expiry['knownExpiry'] and not expiry['contacts'] and not expiry['settlementObserved']
    print('One NPC refill, 9+4 still held. Zero eligible peer time. No work save or renewal.')


if __name__ == '__main__':
    assert __debug__ and len(sys.argv)==2
    activity(*evidence(sys.argv[1]))
