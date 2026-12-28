"""Offline receiver controls for the P13-B timer witness. Does not launch a world."""
import base64
import hashlib
import zlib

from timer_delay import HEADER, RECORD, OFFSET, verify


def challenge(edit=None):
    # One completed pulse, an interrupted terminal callback, one behind,
    # and an additional timer already selected outside the locked FIFO.
    heads = [[1,0,0,0,-1,0,1,2,3,500,1000,0,0,0,4,1],
             [2,1,1,1,0,1,15,16,17,532,1000,0,10,0,18,2],
             [3,2,4,2,1,2,41,42,43,557,1000,0,34,1,44,3]]
    rows = [[500,501,7,8,1,0,530,14,19,0,501,5,6,1,11,1,9,20],
            [518,535,26,27,2,1,541,37,0,4,521,23,25,2,35,2,28,0],
            [524,535,30,31,0,0,0,0,0,4,521,23,29,3,0,0,32,0],
            [525,536,40,0,0,0,0,0,0,4,535,38,39,4,0,0,0,0]]
    if edit:
        kind, i, col, value = edit
        (heads if kind == 'h' else rows)[i][col] = value
    raw = b''.join(HEADER.pack(*h) for h in heads).ljust(OFFSET, b'\0')
    raw += b''.join(RECORD.pack(*r) for r in rows)
    sample = dict(timerAudit=['started\t0\t0\t-1\t0', 'pulse\t1\t1\t0\t10', 'done\t1\t1\t1\t0\t10\t22',
                              'end\t2\t2\t1\t34'], ticks=[24], timerHz=1000, save=False, pullCounts=[0],
                  rows=[dict(kind=k,loops=s,incoming=s,queue=i,peak=s,breakCount=20000,carry=0)
                        for i,(k,s) in enumerate([('started',0),('pulse',0),('end',1)])],
                  delay=dict(rows=len(rows),sha=hashlib.sha256(raw).hexdigest(),
                             packed=base64.b64encode(zlib.compress(raw)).decode('ascii')))
    return verify(sample, True)


if __name__ == '__main__':
    assert __debug__
    actual = challenge()
    assert actual == dict(selected=4, enqueued=3, started=2, returned=1, queued=1, waiting=1,
                          finished=1, unreturned=['end'], boundaries=3)
    cases = [('r',0,0,501),('r',0,10,502),('r',0,3,0),('r',0,7,20),('r',0,8,0),
             ('r',1,5,0),('r',1,8,43),('r',1,13,3),('r',1,15,1),('r',2,7,41),
             ('r',3,13,0),('h',1,15,3),('h',2,3,1),('h',2,2,2),('h',2,10,50)]
    for case in cases:
        try:
            challenge(case)
        except (RuntimeError, AssertionError):
            continue
        raise AssertionError(('accepted changed evidence',case))
    print(actual, len(cases), 'independent corruptions rejected')
