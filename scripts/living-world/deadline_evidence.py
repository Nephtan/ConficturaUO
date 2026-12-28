"""Only identify a veto. No successful boundary can use these failure fields."""
from hashlib import sha256

from timer_delay import RECORD, decode
from umbra import one, require
from work_boundary import TIMED

PINS = {"Timer":"567f606ec293d008b21f9996f3efe235e34ae8d0cf9383df643eda720f0d769a",
        "Session":"a23a96926347f4febbe798102a30ab32d835de4321ec60140372cdb21d287cfe"}

METHOD = """
        // Use the last unused report slot only on an already rejected path.
        // No queue inspection, allocation, file creation, wait or shutdown hook.
        public static void LWRefused(Timer deadline, int site, long elapsed)
        {
            const int slot = 127;
            if (lwReports >= slot || deadline == null)
                return;
            LWDispatch.Mark(slot, 0, -1);
            LWDispatch.Mark(slot, 1, site);
            LWDispatch.Mark(slot, 2, elapsed);
            LWDispatch.Mark(slot, 3, LWCount);
            LWDispatch.Mark(slot, 4, deadline.lwOrder);
            LWDispatch.Mark(slot, 5, LWSequence);
            LWDispatch.Mark(slot, 6, Stopwatch.GetTimestamp());
            LWDispatch.Mark(slot, 7, lwReports);
            LWDispatch.Mark(slot, 15, -1);
        }"""

REJECT = """
        private static Timer workDeadline;

        private static void RejectWork(int site)
        {
            try
            {
                Timer.LWRefused(workDeadline, site, Clock.ElapsedTicks);
            }
            catch (Exception)
            {
                // A lost diagnosis cannot replace the original refusal.
            }
            finally
            {
                Core.Kill(false);
            }
        }
"""


def core(source):
    require(sha256(source.encode()).hexdigest() == TIMED["Timer"], "Unverified dispatch")
    token = "        private static int lwReports;"
    return one(source, token, token + "\n" + METHOD)


def script(source):
    require(sha256(source.encode()).hexdigest() == TIMED["Session"], "Unverified work clock")
    token = "        private static bool atBoundary;"
    source = one(source,token,token+"\n"+REJECT)
    site = "Timer.DelayCall(TimeSpan.FromSeconds(limit), End);"
    source = one(source, site, "workDeadline = " + site)
    code = "Core.Kill(false);"
    a = source.index("        private static void WorkEdge(")
    b = source.index("            if (limit == 480 && (!atBoundary",a)
    c = source.index('throw new InvalidOperationException("Early or unbound work closure")',b)
    return (source[:a]+one(source[a:b],code,"RejectWork(after ? 3 : 2);")+
            one(source[b:c],code,"RejectWork(1);")+source[c:])


def refusal(b):
    """Read only after a failed work boot. Never return evidence of an accepted save."""
    require(b["workSeconds"]==480 and not b.get("writeReturned") and not b.get("pair")
            and not b.get("workProof"), "Cannot attribute a written generation")
    headers,data = decode(b)
    require(len(headers)==128,"No refusal marker")
    mark = headers[-1]
    site,ticks,active,deadline,seq,at,reports = mark[1:8]
    require(mark[0]==mark[15]==-1 and site in (1,2,3) and not any(mark[8:15]) and 0<reports<127
            and reports==len(b["rows"]) and all(h[0]==h[15]==i for i,h in enumerate(headers[:reports],1)) and
            all(not any(h) for h in headers[reports:-1]), "Incomplete refusal marker")
    require(0<active<=len(data)//RECORD.size and ticks>0 and 0<=deadline<=len(data)//RECORD.size,
            "Unmatched ordinal")
    record = RECORD.unpack_from(data,(active-1)*RECORD.size)
    require(0<record[14]<=record[7]<=at and record[13]==active and
            all(not r[7] and not r[14] for r in RECORD.iter_unpack(data[active*RECORD.size:])),
            "Wrong last dispatch")
    # The one-shot End cannot return into WorkEdge or precede another
    # callback. Validate its selection even if another timer was active.
    if deadline:
        scheduled = RECORD.unpack_from(data,(deadline-1)*RECORD.size)
        require(scheduled[13]==deadline and scheduled[9]==6 and 0<scheduled[0]<scheduled[1]
                and (deadline>active or (site==1 and deadline==active)), "Inconsistent End selection")
    if site in (1,3):
        require(seq==record[15] and not record[8] and not record[17], "No unreturned start")
    else:
        require(seq>=record[15] and record[7]<=record[8]<=record[17]<=at, "No prior return")
    if site==1 and active==deadline:
        return "scheduled End veto"
    if site==1 and not deadline:
        return "End veto without a witnessed selection"
    return {1:"other End veto", 2:"pre-dispatch veto", 3:"return veto"}[site]


def public_age(ask):
    """One standing material ask, no inference about the buyer before qualification."""
    before, paid = ask["deals"][-2:]
    require([before["phase"],paid["phase"]]==["before","paid"] and
            all(before[k]==paid[k] for k in ("buyer","seller","item","product","units","gold")) and
            paid["seller"]==ask["owner"] and paid["buyer"]!=ask["owner"] and
            all(paid[k]==ask[k] for k in ("item","product","units","gold")), "Unmatched sale")
    start = max(ask["posted"],ask["announcedMs"])
    qualified, = [r for r in ask["events"] if r["stage"]=="qualified" and
                  r["buyer"]==paid["buyer"] and r["ms"]<=before["ms"] and
                  (len(ask["deals"])==2 or r["ms"]>ask["deals"][-3]["ms"])]
    checks = [r for r in ask["events"] if r["stage"]=="mature" and
              r["clock"]==qualified["clock"] and r["ms"]<=qualified["ms"]]
    require(checks and qualified["ms"]<=before["ms"]<=paid["ms"] and
            ask["opened"]<=qualified["clock"]<ask["expires"], "Unproved protection")
    elapsed = min(r["ms"] for r in checks) - start
    utc = qualified["clock"]-ask["opened"]
    # Integer milliseconds truncate both endpoints. Equality is not proof.
    return dict(utcTicks=utc, matureMs=elapsed, paidMs=paid["ms"]-start,
                supported=elapsed>60000 and utc>=600000000)
