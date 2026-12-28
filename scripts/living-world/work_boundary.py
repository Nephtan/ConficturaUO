"""Hard boundary for a disposable ordinary work interval. No scheduling or gameplay policy."""
from pathlib import Path
import re

from umbra import one, require

BASE = '63f7837d56ba37971cd8cacef96797a330dafe774ecfd5e24f1b35f77b33cb05'
PINS = {'Timer':'b7deeb4b0bf57c63ea2b4964dcb55d6c0405ebd28c3d16ac5a253b733dc63b38',
        'Session':'b39513eed40099df0f4e74970fb550d2721f3ff09a2ea1313a0ba2d13633d81e'}
TIMED = {'Timer':'a994a4ca35745b47a4cec0bc217633ab1f5ca3912e53e4e71b6d71a24a261bec',
         'Session':'1e086a47500374badd9ae66e5148342a1e15aa1bf77508eb1f8b0477045e8a54'}


def core_text(source):
    # Observe only the edges of calls on the game thread. Before dequeue the full remainder
    # still belongs to the native queue. Do not read the timer list, invoke or skip any item.
    anchor = '        private static int m_QueueCountAtSlice;'
    code = one(source, anchor, anchor + '\n        public static Action<int, int, bool> LWBoundary;')
    before = '                    Timer t = m_Queue.Dequeue();'
    code = one(code, before, '''                    Action<int, int, bool> boundary = LWBoundary;
                    if (boundary != null)
                        boundary(index, m_Queue.Count, false);
''' + before)
    call = '                    t.OnTick();'
    return one(code, call, call + '''
                    if (boundary != null)
                        boundary(index + 1, m_Queue.Count, true);''')


def script_text(source, fragment):
    anchor = '    public static class Session'
    code = one(source, anchor, fragment.rstrip() + '\n\n' + anchor)
    start = '            Clock.Start();'
    code = one(code, start, '''            if (limit == 480)
            {
                if (Timer.LWBoundary != null || !Stopwatch.IsHighResolution)
                    throw new InvalidOperationException("Unverified game clock");
                window = new WorkBoundary(Stopwatch.Frequency);
                Timer.LWBoundary = WorkEdge;
            }
''' + start)
    site = '        internal static void End()\n        {'
    return one(code, site, r'''        private static WorkBoundary window;
        private static bool atBoundary;

        private static void WorkEdge(int index, int pending, bool after)
        {
            try
            {
                if (window.Observe(Clock.ElapsedTicks, after))
                    return;
                int depth = (int)QueueLength.GetValue(null);
                if (depth > Timer.BreakCount)
                    throw new InvalidOperationException("Unfinished timer batch");
                File.WriteAllText("_lw/work-boundary.tsv", window.Record(index, pending, depth));
            }
            catch
            {
                Core.Kill(false);
                throw;
            }
            atBoundary = true;
            End();
            throw new InvalidOperationException("Work past terminal cut");
        }

''' + site + '''
            if (limit == 480 && (!atBoundary || window == null || !window.Closed))
            {
                Core.Kill(false);
                throw new InvalidOperationException("Early or unbound work closure");
            }''')


def pins_for(meta):
    import workshop_trial
    if not workshop_trial.combined(meta):
        return PINS
    if 'deadlineObserver' in meta:
        import deadline_evidence
        return deadline_evidence.PINS
    return TIMED


def core(lab, meta):
    import timer_delay
    import workshop_trial
    timed = workshop_trial.combined(meta)
    original = timer_delay.PINS['Timer'] if timed else BASE
    path = lab.safe(lab.stage / 'Data/System/Source/Timer.cs')
    require(lab.sha(path) == original and not meta['args']['queue_audit'],
            'Unexpected timer composition')
    code = core_text(path.read_text('utf-8-sig'))
    if 'deadlineObserver' in meta:
        import deadline_evidence
        code = deadline_evidence.core(code)
    lab.atomic(path, code.encode())
    require(lab.sha(path) == pins_for(meta)['Timer'], 'Work boundary changed')
    meta['workBoundary'].update(source=lab.sha(Path(__file__)), original=original)


def install(lab, meta):
    import umbra
    import timer_delay
    import workshop_trial
    timed = workshop_trial.combined(meta)
    pins = pins_for(meta)
    session = timer_delay.PINS['Session'] if timed else umbra.STAGED['LWSession']
    path = lab.safe(lab.stage / lab.SCRIPT / 'LWSession.cs')
    fragment = lab.here / 'WorkBoundary.cs.txt'
    require(lab.sha(path) == meta['probes']['Session'] == session
            and meta['coreInputs']['Timer.cs'] == pins['Timer']
            and meta['probes']['UmbraGuard'] == umbra.GUARD, 'Missing original safeguards')
    code = script_text(path.read_text('utf-8-sig'),fragment.read_text('utf-8-sig'))
    if 'deadlineObserver' in meta:
        import deadline_evidence
        code = deadline_evidence.script(code)
    lab.atomic(path, code.encode())
    require(lab.sha(path) == pins['Session'], 'Unexpected work clock')
    meta['probes']['Session'] = lab.sha(path)
    meta['workBoundary'].update(pins=pins, fragment=lab.sha(fragment))


def receipt(event, path):
    if path.exists():
        word = path.read_text('utf-8-sig')
        require(re.fullmatch(r'\d{1,18}(?:\t\d{1,18}){8}',word), 'Unknown work boundary')
        event['boundary'] = list(map(int,word.split('\t')))


def verify(event):
    require(not event.get('damagedBoundary'), 'Unreadable terminal evidence')
    rows = event['rows']
    if event['workSeconds'] != 480:
        require('boundary' not in event, 'Unexpected work boundary')
        return
    require(event['save'] and rows[-2]['kind']=='end' and rows[-1]['kind']=='saved',
            'Missing saved boundary')
    hz = {int(v[3]) for v in (s.split('\t') for s in event['town']) if v[1]=='flush'}
    require(len(hz)==1 and event.get('boundary'), 'Missing boundary clock')
    frequency = hz.pop()
    limit, starts, returns, entered, last, cut, completed, pending, depth = event['boundary']
    require(0 < 480*frequency == limit and 0 < entered <= last < limit <= cut
            and 0 < starts == returns == sum(r['incoming'] for r in rows)+completed
            and 0 <= completed < completed+pending == depth == rows[-2]['queue'] == rows[-1]['queue']
            and depth <= rows[-2]['breakCount'] and 480000 <= rows[-2]['ms']
            and cut*1000 < (rows[-2]['ms']+1)*frequency and not rows[-1]['incoming'],
            'Incomplete or late work')
    return dict(hz=frequency, returned=returns, unstarted=pending, lastMs=round(last*1000/frequency,4),
                refusalMs=round(cut*1000/frequency,4), endReportMs=rows[-2]['ms'])
