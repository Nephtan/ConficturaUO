"""Offline only. Separate a callback alarm from a strict stop before dequeue."""
import base64
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import zlib

from check_life_cut import rejects
from timer_delay import HEADER, RECORD, OFFSET, verify


def assembly(enrolled=None):
    """Combine the exact two disposable sources in memory without changing registration."""
    import lab
    import timer_delay
    import umbra
    import work_boundary
    import shutil
    lab.scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=lab.scratch, prefix='edge-') as directory, \
            patch.object(lab, 'stage', Path(directory), create=True):
        for name in ('Data/System/Source/Timer.cs',lab.SCRIPT + 'Mobiles/Reptilian/Frogs/GiantToad.cs'):
            target = lab.stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(lab.root / name, target)
        path = lab.stage / 'Data/System/Source/Timer.cs'
        session = lab.stage / lab.SCRIPT / 'LWSession.cs'
        if enrolled is None:
            meta = dict(probes={},timerDelay={},args={'queue_audit':False})
        else:
            meta = enrolled
            meta['probes'] = {}
        lab.install(meta,'Session')
        lab.install(meta,'UmbraGuard')
        lab.atomic(session,umbra.session(session.read_text('utf-8-sig')).encode())
        meta['probes']['Session'] = lab.sha(session)
        timer_delay.core(lab,meta)
        if enrolled is not None:
            work_boundary.core(lab,meta)
        meta['coreInputs'] = {'Timer.cs':lab.sha(path)}
        timer_delay.install(lab,meta,{})
        assert meta['probes']['UmbraGuard']==umbra.GUARD
        if enrolled is None:
            assert meta['timerDelay']['pins']==timer_delay.PINS
            body = work_boundary.core_text(path.read_text('utf-8-sig'))
            script = work_boundary.script_text(session.read_text('utf-8-sig'),
                                              (lab.here/'WorkBoundary.cs.txt').read_text('utf-8-sig'))
        else:
            work_boundary.install(lab,meta)
            body = path.read_text('utf-8-sig')
            script = session.read_text('utf-8-sig')
        for src, terms in ((body, ('boundary(index,', 'm_Queue.Dequeue()', 'int slot = LWCount++',
                                  't.OnTick();', 'boundary(index + 1,', 'LWDispatch[slot, 8]')),
                           (script, ('QueueAudit.Begin(', 'Timer.LWReport(', 'UmbraGuard.Record(',
                                     'UmbraGuard.BeforeWrite(', 'World.Save('))):
            assert all(src.count(t)==1 for t in terms)
            events = [src.index(t) for t in terms]
            assert events == sorted(events)
        print('Source order only', *(hashlib.sha256(v.encode()).hexdigest() for v in (body, script)))
        return body, script


def encode(sample, heads, rows):
    raw = b''.join(HEADER.pack(*h) for h in heads).ljust(OFFSET,b'\0')
    raw += b''.join(RECORD.pack(*r) for r in rows)
    sample['delay'] = dict(rows=len(rows),sha=hashlib.sha256(raw).hexdigest(),
                           packed=base64.b64encode(zlib.compress(raw)).decode('ascii'))
    return sample


def trial(mode, mutation=None):
    """One returned pulse, then a whole or partial slice. Last selection can wait outside the lock."""
    assert mode in ('first','partial','pulse','clear')
    alarm, partial = mode == 'pulse', mode in ('pulse','partial')
    starts, depth = 1 + int(partial), 1 + int(partial)
    base, hz = 480000, 1000
    heads = [[1,0,0,0,-1,0,1,2,3,500,hz,0,0,0,4,1],
             [2,1,1,1,0,1,15,16,17,532,hz,0,10,0,18,2]]
    rows = [[500,501,7,8,1,0,530,14,19,0,501,5,6,1,11,1,9,20]]
    if partial:
        rows.append([518,535,base-15,base-14,2,1,541,base-6,0 if alarm else base-4,4,
                     521,base-18,base-16,2,base-7,2,base-13,0 if alarm else base-3])
    rows.append([524,535,base-11,base-10,0,0,0,0,0,4,521,base-18,base-12,
                 starts+1,0,0,base-9,0])
    # One producer selected a new callback. It can begin waiting before the first
    # terminal sample, enter the wait during the save, or have no such selection.
    if mode != 'clear':
        t = base + (8 if mode == 'partial' else 1)
        rows.append([525,536,t,0,0,0,0,0,0,4,535,t-2,t-1,starts+2,0,0,0,0])
    sample = dict(timerAudit=['started\t0\t0\t-1\t0','pulse\t1\t1\t0\t10','done\t1\t1\t1\t0\t10\t22'],
                  ticks=[24],timerHz=hz,save=True,pullCounts=[0],workSeconds=480,
                  town=['0\tflush\t0\t1000\t1\tFalse'])
    if not alarm:
        sample['boundary'] = [base,starts,starts,base-7 if partial else 12,base-3 if partial else 21,
                              base+1,int(partial),1,depth]
    for j,kind in enumerate(['pulse'] if alarm else ['end','saved']):
        stamp = base+2 + j*15
        issued = len(rows) - int(mode=='partial' and not j)
        heads.append([3+j,2,issued,starts,1,depth,stamp,stamp+1,stamp+2,557+j,hz,0,base-8,1,stamp+3,3+j])
        sample['timerAudit'].append(f'{kind}\t2\t{depth}\t1\t{base-8}')
    sample['rows'] = [dict(kind=v.split('\t')[0],loops=int(i==2),incoming=int(i==2),
                           ms=(0,15,base+2,base+17)[i],queue=int(v.split('\t')[2]),peak=int(i==2),
                           breakCount=20000,carry=0) for i,v in enumerate(s for s in sample['timerAudit']
                                                                        if not s.startswith('done'))]
    if mutation:
        group, index, key, value = mutation
        target = {'heads':heads,'records':rows}.get(group, sample.get(group))
        if group=='boundary':
            target[key] = value
        else:
            target[index][key] = value
    return encode(sample,heads,rows)


def check():
    expected = {'clear':(2,2,1,1,0),'first':(3,2,1,1,1),'partial':(4,3,2,2,1),'pulse':(4,3,2,1,1)}
    for mode, values in expected.items():
        strict = mode != 'pulse'
        sample = trial(mode)
        proof = verify(sample,strict,before_dequeue=strict)
        assert tuple(proof[k] for k in ('selected','enqueued','started','returned','waiting')) == values
        assert proof['queued']==1 and proof['finished']==1
        assert proof['unreturned']==(['end','saved'] if strict else ['pulse'])
        if strict:
            end, save = proof['beforeDequeue']['end'], proof['beforeDequeue']['saved']
            assert end['waiting'] == int(mode=='first') and save['waiting'] == int(mode!='clear')
            assert end['oldestEnqueueTicks']==13 and save['oldestEnqueueTicks']==28
            assert end['enqueueAttemptTicks']==(3 if mode=='first' else None)
            assert save['enqueueAttemptTicks']=={'clear':None, 'first':18, 'partial':11}[mode]
            rejects(verify,sample,True)
        else:
            rejects(lambda: verify(sample,True,before_dequeue=True))
        print(mode,proof)
    # Every altered low-level case gets its own valid container hash.
    cases = [('records',1,8,0), ('records',1,17,0), ('records',1,17,480003),
             ('records',2,7,480001), ('records',2,8,480002), ('records',3,3,480016),
             ('records',3,13,3), ('records',0,8,0), ('records',0,7,20),
             ('heads',2,3,1), ('heads',3,4,2), ('heads',3,5,1), ('heads',3,11,1),
             ('heads',3,12,480001), ('heads',3,15,1), ('heads',2,10,1001),
             ('boundary',0,1,1), ('boundary',0,2,1), ('boundary',0,4,480000),
             ('boundary',0,5,479999), ('boundary',0,6,0), ('boundary',0,7,0),
             ('rows',3,'queue',1), ('rows',3,'kind','end'),
             ('records',2,16,480002), ('records',3,2,480021), ('heads',2,2,4),
             ('records',1,16,479993), ('boundary',0,3,1), ('boundary',0,4,479999)]
    for case in cases:
        rejects(lambda: verify(trial('partial',case),True,before_dequeue=True))
    rejects(lambda: verify(trial('first',('records',0,17,0)),True,before_dequeue=True))
    rejects(lambda: verify(trial('first',('boundary',0,4,479999)),True,before_dequeue=True))
    rejects(lambda: verify(trial('first',('heads',2,6,479998)),True,before_dequeue=True))
    rejects(lambda: verify(trial('partial'),False,before_dequeue=True))
    print(len(cases)+8, 'bad modes, incomplete or corruptions refused')


if __name__ == '__main__':
    assert __debug__
    assembly()
    check()
