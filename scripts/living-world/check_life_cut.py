"""Challenge the admission-to-G3 registration without a launch, a save, or a continuation."""
from copy import deepcopy
from pathlib import Path

from check_scale import read
from check_cycle import work_blocks
import umbra
import umbra_life as life


def rejects(fn, *args):
    try:
        fn(*args)
    except (AssertionError, RuntimeError):
        return
    raise AssertionError('Invalid work history accepted')


def check(d):
    assert not d['success'] and d['failure']=='AssertionError' and d['umbra']['suspect']
    assert len(d['boots'])==3 and 'miningCut' not in d
    ref = umbra.reference()
    # Reproduce the exact rejected comparison without swapping the archived label.
    prior = life.options(ref,bounded=True)
    assert prior['label']=='lw307' and d['args']==dict(prior,label='lw311')
    assert life.registered_options(d,ref)['recorded']==d['saleWatch']['recorded']
    result = life.decision(d)
    assert result==dict(reason='follow production', problems=0, miner=521, request='lw-0',
                        tools=1, charges=30, sales=3, parent=d['boots'][2]['pair'], ore=30,
                        possibleLink=False, **{'continue':True})
    rejects(work_blocks,d)
    rejects(life.limit,dict(d,miningCut=result))
    # Each refusal must hold on its own. No changed copy is written.
    for field in ({'failure':'AssertionError'}, {'stop':'Growth of queue'}, {'umbra':{'suspect':True}}):
        rejects(life.limit,dict(boots=d['boots'],miningCut=result,**field))
    changes = [('args','label','lw307'),('args','periods',1),('args','roster',None),
               ('args','people',5),('args','seconds',481),('args','work_first',False),
               ('args','fixed_paid_unit',False),('workBoundary','attempt',2),('workBoundary','seconds',479),
               ('workBoundary','study','Iron-50'),('saleWatch','input','missing'),
               ('livelihood','authorized','team-Iron-50')]
    for group,key,value in changes:
        assert d[group][key]!=value
        modified = dict(d,**{group:dict(d[group],**{key:value})})
        rejects(life.decision,modified)
    for other in (dict(dataTree=life.TREE),dict(timerDelay={})):
        rejects(life.decision,dict(d,**other))
    unmarked = {k:v for k,v in d.items() if k!='saleWatch'}
    rejects(life.decision,unmarked)
    rejects(life.decision,dict(unmarked,args=prior))
    # A correctly named prefix still cannot excuse the wrong generation or clock.
    for field in ('pair','boundary'):
        altered = deepcopy(d)
        b = altered['boots'][2]
        if field=='pair':
            b['pair']['sequence']=4
        else:
            b['boundary'][4]=b['boundary'][0]
        rejects(life.decision,altered)
    assert 'miningCut' not in d and not d['success'] and not d['umbra']['custodyCredit']
    print('G3 accounting only: 1 tool, 30 charges, 30 ore, 3 sales. Stopped history remains ineligible.',
          len(changes)+6,'registration/generation refusals, 5 closed-history refusals.')


if __name__=='__main__':
    assert __debug__
    check(read(Path(__file__).resolve().parents[2]/'docs/living-world/evidence/lw311.json.gz'))
