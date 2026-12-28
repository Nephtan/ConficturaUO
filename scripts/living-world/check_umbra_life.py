"""New lw305 registration checks. No world, timer simulation, preparation or replay of a prior trial."""
from copy import deepcopy
from pathlib import Path
import sys

import lab
from check_scale import read
import umbra
import umbra_life as life


def refuse(method, *args):
    try:
        method(*args)
    except (AssertionError, RuntimeError):
        return
    raise AssertionError('Admitted invalid evidence')


def sample():
    lines = []
    for phase in ('opening', 'end'):
        lines.append('0\tstamp\t' + phase + '\t1')
        for i, (job, trade) in enumerate(umbra.CREW):
            body = str(10+i)
            lines.append('\t'.join(['0', 'state', body, phase, 'lw-'+str(i), job, trade]+['0']*25))
            pair = [500,500,0,0,0] if i in (0,1) else [0,0,500,0,0] if i == 2 else [500,0,0,0,500]
            lines.append('\t'.join(['0','opening-skills',body,phase,'1',str(1000-sum(pair)),'1000']))
            lines.append('\t'.join(['0','skills',body,phase,*map(str, pair),'0','False']))
    b = dict(openingSkills=True)
    lab.town_observations(b, Path('.'), lines, [])
    life.check_skills(b, None)
    return b


def controls():
    b = sample()
    life.check_skills(b, b)
    bad = deepcopy(b)
    bad['town'][2] = bad['town'][2].replace('\topening\t1\t','\topening\t0\t')
    refuse(lab.town_observations, dict(openingSkills=True), Path('.'), bad['town'], [])
    refuse(lab.town_observations, {}, Path('.'), b['town'], [])
    for i in (2,5,8,11):
        changed = deepcopy(b)
        changed['town'][i] = changed['town'][i][:-4]+'999'
        refuse(life.check_skills, changed, None)
        refuse(life.check_skills, changed, b)
    changed = deepcopy(b)
    changed['town'][8] = changed['town'][8].replace('\t500\t', '\t499\t')
    refuse(life.check_skills, changed, None)
    for n in range(3):
        assert life.limit({'boots':[{}]*n}) == 3
    parent = dict(sequence=3, manifest='same')
    m = dict(boots=[{}, {}, dict(pair=parent)])
    refuse(life.limit, m)
    m['miningCut'] = {'continue':True, 'parent':dict(parent), 'charges':1, 'tools':1, 'ore':1,
                      'reason':'follow production', 'possibleLink':False, 'problems':0}
    assert life.limit(m) == 5
    for k, v in (('charges',0), ('tools',0), ('ore',0), ('possibleLink',True), ('problems',1),
                 ('parent',dict(sequence=3,manifest='other')), ('reason','check renewal')):
        bad = deepcopy(m)
        bad['miningCut'][k] = v
        refuse(life.limit, bad)
    m['miningCut'].update({'continue':False, 'reason':'check mixed renewal'})
    assert life.limit(m) == 3
    print('Two opening boundaries and reload, 11 altered skill inputs rejected')
    print('G3 cold or continue, missing cut and seven ineligible continuations rejected')


if __name__ == '__main__':
    assert __debug__
    if sys.argv[1:] == ['--controls']:
        controls()
    else:
        raise SystemExit('Use --controls for the offline admission checks')
