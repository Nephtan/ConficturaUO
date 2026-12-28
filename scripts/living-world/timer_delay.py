"""One ordinary Umbra window with the earlier queue/dispatch clocks. No timer policy changes."""
import base64

import hashlib
from pathlib import Path
import struct
import zlib

from umbra import one, require
import queue_audit
import native_reservation

ORIGINAL = '63f7837d56ba37971cd8cacef96797a330dafe774ecfd5e24f1b35f77b33cb05'
PINS = {'Session':'6c6c4be170b1607826911cf3f308eeaef1d39182af85dd4a49d5512aa7744f51',
        'QueueAudit':'2e186d39c7096f1791209ca8fa073607cd0688276f70b4705e60b2ad1e99379a',
        'Timer':'56a5200f85d6725ddce4fb11d698b2a96dab233697e24adac90be539230b3cae',
        'pull':'84f3f7b4852c9f8026d1d0b5f132fdc28367c998dde28f03fde6ddabff6f8c0f'}
CAPACITY = 262144
HEADER = struct.Struct('<16q')
RECORD = struct.Struct('<18q')
OFFSET = HEADER.size*128


def timer(src, fragment):
    original = native_reservation.dispatch(src)
    # Keep the same nine timestamps and ordinal position fields as the sterile measurement.
    # Write producer fields before dispatch so an unfinished selection remains visible.
    code = one(original, """        public static readonly long[,] LWDispatch = new long[1024, 9];
        public static int LWCount;""", fragment)
    code = one(code, '            public TimerThread() { }', '''            public TimerThread()
            {
                LWDispatch = new LWRecords();
            }''')
    code = one(code, '                        m_NextPriorities[i] = now + m_PriorityDelays[i];',
               '''                        long previousScanBound = m_NextPriorities[i].Ticks;
                        long scanAt = Stopwatch.GetTimestamp();
                        m_NextPriorities[i] = now + m_PriorityDelays[i];''')
    code = one(code, '                                t.lwDue = t.m_Next.Ticks;', '''                                long selected = Stopwatch.GetTimestamp();
                                int id = lwIssued;
                                t.lwOrder = id + 1;
                                LWDispatch[id, 13] = t.lwOrder;
                                t.lwDue = t.m_Next.Ticks;''')
    code = one(code, '''                                t.lwTry = System.Diagnostics.Stopwatch.GetTimestamp();
                                lock (m_Queue)''', '''                                LWDispatch[id, 0] = t.lwDue;
                                LWDispatch[id, 1] = t.lwCheck;
                                LWDispatch[id, 9] = i;
                                LWDispatch[id, 10] = previousScanBound;
                                LWDispatch[id, 11] = scanAt;
                                LWDispatch[id, 12] = selected;
                                t.lwTry = System.Diagnostics.Stopwatch.GetTimestamp();
                                LWDispatch[id, 2] = t.lwTry;
                                Thread.VolatileWrite(ref lwIssued, id + 1);
                                lock (m_Queue)''')
    code = one(code, '                                    m_Queue.Enqueue(t);', '''                                    m_Queue.Enqueue(t);
                                    LWDispatch[id, 3] = t.lwIn;
                                    LWDispatch[id, 16] = Stopwatch.GetTimestamp();''')
    code = one(code, '''                    int slot = LWCount++;
                    if (slot < LWDispatch.GetLength(0))
                    {
                        LWDispatch[slot, 0] = t.lwDue;
                        LWDispatch[slot, 1] = t.lwCheck;
                        LWDispatch[slot, 2] = t.lwTry;
                        LWDispatch[slot, 3] = t.lwIn;''', '''                    int slot = LWCount++;
                    if (t.lwOrder != slot + 1)
                        throw new InvalidOperationException("Dispatch order");
                    {
                        LWDispatch[slot, 14] = Stopwatch.GetTimestamp();
                        LWDispatch[slot, 15] = LWSequence;''')
    return one(code, '''                    if (slot < LWDispatch.GetLength(0))
                        LWDispatch[slot, 8] = System.Diagnostics.Stopwatch.GetTimestamp();''',
               '''                    LWDispatch[slot, 8] = System.Diagnostics.Stopwatch.GetTimestamp();
                    LWDispatch[slot, 17] = Stopwatch.GetTimestamp();''')


def core(lab, meta):
    path = lab.safe(lab.stage/'Data/System/Source/Timer.cs')
    require(lab.sha(path) == ORIGINAL, 'Unexpected timer base')
    queue_audit.core(lab, meta)
    fragment = lab.here/'TimerDelay.cs.txt'
    code = timer(path.read_text('utf-8-sig'), fragment.read_text('utf-8-sig').rstrip())
    lab.atomic(path, code.encode())
    site = meta['timerSite']
    site['withQueue'] = site['instrumented']
    site['instrumented'] = lab.sha(path)
    meta['timerDelay'].update(clock=lab.sha(fragment), source=lab.sha(Path(__file__)),
                              previous=lab.sha(lab.here/'native_reservation.py'), capacity=CAPACITY)
    require(site['instrumented'] == PINS['Timer'], 'Timer measurement changed')


def install(lab, meta, env):
    import umbra
    path = lab.safe(lab.stage / lab.SCRIPT / 'LWSession.cs')
    require(lab.sha(path) == umbra.STAGED['LWSession'] and not meta['args']['queue_audit'],
            'Unexpected prior timer capture')
    queue_audit.script(lab, meta)
    queue_audit.pull_site(lab, meta, None)
    source = path.read_text('utf-8-sig')
    source = one(source, '        private static void CompletedLoop()', '''        private static long meterTicks;

        private static void CompletedLoop()''')
    source = one(source, '            QueueAudit.Returned(depth);', '''            long meterAt = Stopwatch.GetTimestamp();
            QueueAudit.Returned(depth);
            meterTicks += Stopwatch.GetTimestamp() - meterAt;''')
    source = one(source, '            QueueAudit.Begin(kind, (int)QueueLength.GetValue(null));',
                 '''            long boundary = Stopwatch.GetTimestamp();
            QueueAudit.Begin(kind, (int)QueueLength.GetValue(null));
            long measured = Stopwatch.GetTimestamp();''')
    # Snapshot before publication. A visible alarm is acted upon immediately.
    stamp = '                Timer.LWReport(boundary, measured, QueueAudit.Pulls, meterTicks);'
    anchor = '                File.AppendAllText("_lw/counts.tsv",'
    source = one(source, anchor, stamp+'\n'+anchor)
    lab.atomic(path, source.encode())
    meta['probes']['Session'] = lab.sha(path)
    observed = dict(Session=lab.sha(path),QueueAudit=meta['probes']['QueueAudit'],
                    Timer=meta['coreInputs']['Timer.cs'],pull=meta['pullSite']['observed'])
    expected = PINS
    if 'workBoundary' in meta:
        import work_boundary
        import workshop_trial
        require(workshop_trial.combined(meta), 'Unregistered timer and strict cutoff')
        expected = dict(PINS, Timer=work_boundary.pins_for(meta)['Timer'])
    require(observed == expected, 'Probe changed')
    meta['timerDelay']['pins'] = observed
    env['LW_DELAY'] = '1'


def collect(lab, event, folder):
    # This is a post-exit read. Keep the original stop even when the tail is incomplete.
    try:
        timed = {'revisit': True}
        queue_audit.collect(lab, timed, folder)
        event.update(timerAudit=timed['timerAudit'], pullCounts=timed['pullCounts'])
        clocks = {int(v[3]) for v in (s.split('\t') for s in event['town']) if v[1] == 'flush'}
        require(len(clocks) == 1, 'Missing timer frequency')
        event['timerHz'] = clocks.pop()
        raw = lab.safe(folder/'dispatch.bin').read_bytes()
        require(len(raw) == OFFSET + RECORD.size * CAPACITY, 'Incomplete timer file')
        n = max(0, (len(raw.rstrip(b'\0'))-OFFSET + RECORD.size-1)//RECORD.size)
        data = raw[:OFFSET + n*RECORD.size]
        event['delay'] = dict(rows=n, sha=hashlib.sha256(data).hexdigest(),
                              packed=base64.b64encode(zlib.compress(data, 2)).decode('ascii'))
    except Exception as ex:
        event['delayError'] = type(ex).__name__


def decode(boot):
    d = boot['delay']
    raw = zlib.decompress(base64.b64decode(d['packed'], validate=True))
    require(0 < d['rows'] <= CAPACITY and len(raw) == OFFSET + d['rows']*RECORD.size and
            hashlib.sha256(raw).hexdigest() == d['sha'], 'Invalid timer evidence')
    headers = list(HEADER.iter_unpack(raw[:OFFSET]))
    while headers and not any(headers[-1]):
        headers.pop()
    return headers, memoryview(raw)[OFFSET:]


def verify(b, complete, *, before_dequeue=False):
    from check_queue_audit import reconstruct
    require(__debug__ and 'delayError' not in b, 'Missing dispatch evidence')
    if before_dequeue:
        import work_boundary
        require(complete and b.get('workSeconds') == 480 and b.get('boundary') and
                work_boundary.verify(b)['hz'] == b['timerHz'], 'Missing strict work cutoff')
    else:
        require('boundary' not in b, 'Unregistered strict work cutoff')
    hz, done, readings, open_samples = reconstruct(b, complete, before_dequeue=before_dequeue)
    labels = [s.split('\t') for s in b['timerAudit'] if not s.startswith('done\t')]
    headers, data = decode(b)
    require(len(headers) == len(labels) == len(readings) and open_samples, 'Missing timer boundaries')
    through = [0]
    for _, depth, _, _ in done:
        through.append(through[-1] + depth)
    prev = [0]*16
    for i, (h, row) in enumerate(zip(headers, labels), 1):
        seq, depth, pending, start = map(int, row[1:])
        require(h[0] == i == h[15] and (h[1],h[5],h[4],h[12]) == (seq,depth,pending,start)
                and h[10] == hz and prev[14] <= h[6] <= h[7] <= h[8] <= h[14]
                and prev[2] <= h[2] and prev[3] <= h[3] <= h[2] and prev[13] <= h[13],
                'Timer boundary disagreement')
        if seq:
            require(h[3] == through[seq-1] + depth-pending and h[2]-h[3]-pending in (0,1)
                    and 0 <= h[11] <= depth-pending, 'Queue conservation failure')
        else:
            require(i == 1 and h[3] == 0 and pending == -1, 'Unexpected opening')
        prev = h
    last = headers[-1]
    n = b['delay']['rows']
    require(last[1] == len(done)+1 and last[2] <= n <= last[2]+1 and last[3] >= through[-1],
            'Unmatched terminal timer')
    if before_dequeue:
        # No callback is open at this cut. Both reports are inside the same locked
        # dispatch interval. Every remaining queue entry is still unstarted.
        end = headers[-2]
        require(done[-1][3] <= end[12] <= end[6] and
                last[3] == b['boundary'][1] == end[3] and last[1] == end[1] and
                end[4:6] == last[4:6] and end[11:13] == last[11:13] and
                last[3] == through[-1] + b['boundary'][6], 'Wrong final dispatch interval')
    else:
        require(last[3] > through[-1], 'Missing terminal callback')
    started, enqueued, returned = 0, 0, 0
    previous, ready = 0, 0
    for k, r in enumerate(RECORD.iter_unpack(data), 1):
        require(r[13] == k and 0 <= r[9] < 8 and r[1] > r[0] and r[1] >= r[10]
                and 0 < r[11] <= r[12] <= r[2] and ready <= r[12], 'Invalid timer selection')
        if r[3] == 0:
            require(k == n and not any(r[4:9]+r[14:]), 'Missing enqueue')
            continue
        require(r[2] <= r[3] <= r[16], 'Invalid enqueue clock')
        enqueued, ready = k, r[16]
        if not r[7]:
            require(k > last[3] and not any(r[4:9]+r[14:16]+r[17:]), 'Missing dispatch')
            continue
        seq = r[15]
        require(k == started+1 and 1 <= seq <= last[1] and r[6] > 0 and
                max(previous, r[16]) <= r[14] <= r[7], 'Invalid dispatch clock')
        started = k
        if seq <= len(done):
            _, depth, lo, hi = done[seq-1]
        else:
            depth, lo, hi = last[5], last[12], last[14]
        require(through[seq-1] < k <= through[seq-1]+depth and r[4] == depth and
                r[5] == through[seq-1]+depth-k and lo <= r[14] <= r[7] <= hi, 'Wrong queue depth')
        if k == last[3] and not before_dequeue:
            require(not r[8] and not r[17] and r[7] <= last[6], 'Unexpected terminal return')
        else:
            require(r[7] <= r[8] <= r[17] <= hi, 'Missing callback return')
            if before_dequeue and seq == last[1]:
                require(r[16] <= lo, 'Late enqueue in locked final slice')
            if before_dequeue and k == last[3]:
                # All three elapsed readings must fit one Stopwatch origin. The last
                # call can belong to an earlier slice when nothing was dequeued at End.
                entered, closed, cut = b['boundary'][3:6]
                lower = max(max(lo, previous)-entered, r[7]-closed, max(end[12], r[17])-cut)
                upper = min(r[14]-entered, r[8]-closed, end[6]-cut)
                require(lower <= upper, 'Inconsistent work and dispatch clocks')
            previous, returned = r[17], k
    require(started == last[3] == returned + int(not before_dequeue) and enqueued == started + last[4],
            'Unconfirmed terminal dispatch')
    in_callback = headers[1:-2] if before_dequeue else headers[1:]
    for h in in_callback:
        current = RECORD.unpack_from(data, (h[3]-1)*RECORD.size)
        require(current[15] == h[1] and current[7] <= h[6] and
                (not current[8] or h[14] <= current[8]), 'Report outside callback')
    result = dict(selected=n, enqueued=enqueued, started=started, returned=returned, waiting=n-enqueued,
                  queued=enqueued-started, finished=len(done), unreturned=open_samples, boundaries=len(headers))
    if before_dequeue:
        result['beforeDequeue'] = {label: pending_at(h, data) for label, h in
                                   zip(('end','saved'), headers[-2:], strict=True)}
    return result


def pending_at(h, data):
    """A pending selection may be published while Save holds the dispatch lock."""
    stop = h[3] + h[4]
    require(h[3] < stop <= h[2] <= stop + 1, 'Missing terminal queue')
    queued = [RECORD.unpack_from(data, i*RECORD.size) for i in range(h[3], stop)]
    require(all(0 < row[16] <= h[12] <= h[6] and not row[7] for row in queued),
            'Unstarted batch was not present at slice entry')
    # The issue counter is read between header timestamps 8 and 14. Use the
    # earlier stamp for a lower bound, never the later post-exit file length.
    age = lambda t: max(0, h[8]-t)
    lag = None
    if h[2] > stop:
        waiter = RECORD.unpack_from(data, stop*RECORD.size)
        require(0 < waiter[2] <= h[14] and not waiter[3], 'Unproven producer wait')
        lag = age(waiter[2])
    return dict(queued=len(queued), oldestEnqueueTicks=age(queued[0][16]), waiting=h[2]-stop,
                enqueueAttemptTicks=lag, oldestSelectedTicks=age(queued[0][12]))
