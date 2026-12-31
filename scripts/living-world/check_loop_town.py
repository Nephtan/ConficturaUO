"""Read the two completed arms of lw408. Keep the failed output-equality check reproducible."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import math
import loop_town as lt

DIGEST = "bb1a559dd9266ab13e496a45405bcd9df87a55297e9094d6540e54ca2c1c79f7"


def audit(meta):
    assert not meta['success'] and meta['failure']=='AssertionError' and not meta.get('loopClosed')
    assert meta['source']=='3466641251410e068ad6b52a9d47448125f078ab'
    baseline=meta['emptyRoster']
    try:
        lt.compare(meta)
    except AssertionError as reason:
        assert reason.args==('infoAfter',)
    else:
        raise AssertionError('Original comparison did not reject the six output files')
    required={'Info/colors.set','Info/settings.xml','Info/News.txt'}
    ancillary={'Info/'+n+'.txt' for n in ('adventures','battles','deaths','journies','murderers','quests')}
    before,after=baseline['infoAfter'],meta['infoAfter']
    assert set(before)==required and after=={**before,**dict.fromkeys(ancillary,sha256(b'').hexdigest())}
    assert meta['registryProof']['inputs']=='5e79a1201010c03c43d92d8d0ecc800fbdce622097883d634235394369ca45be'
    assert meta['planBefore']=='35cc214664ba891c7004934e5fac76f94fce1b372801461c2dc1b64779de1960'
    assert meta['planAfter']=='bf0a642cfa02ac5f9cb049b4f8e983d0d2ee13a78c069f9eb3aef198e0add0c6'
    assert baseline['target']==0 and meta['target']==25
    for key in ('input','source','dataTree','clock','worldBefore','settingsBefore','probes','hostProfile',
                'planBefore','coreInputs','dependencies','logical','testPolicy','buildTool'):
        assert baseline[key]==meta[key],key
    assert meta['dataTree']==lt.TREE and baseline['planBefore']==baseline['planAfter']!=meta['planAfter']
    assert baseline['registryProof']['inputs']==meta['registryProof']['inputs']
    pair=[lt.timeline(x) for x in (baseline,meta)]
    for key in ('configuration','runtime','environment'):
        assert pair[0]['boot'][key]==pair[1]['boot'][key],key
    full=pair[1]
    mature=next(full['at'](row[1]) for row in full['samples'] if row[4:6]==['25','0'])
    end=min(lt.DURATION,math.floor(min(t['duration'] for t in pair)))
    cut=math.ceil(mature+25)
    assert cut<end==lt.DURATION
    return dict(fullObserved=mature,fromSecond=cut,commonEnd=end,skipped=full['skipped'],roster=full['roster'],
                deals=full['deals'], whole=[lt.window(t,0,end) for t in pair],
                opening=[lt.window(t,0,cut) for t in pair],settled=[lt.window(t,cut,end) for t in pair])


def examine(t, report):
    hz, at, loops = t["hz"], t["at"], t["loops"]
    boot = t["boot"]
    assert not boot.get("forced") and boot["exit"] == 0xffffffff and boot["configuration"]["matched"] == 91
    print("Completed", len(loops), "exposure", t["duration"], "audits", boot["audited"])
    for name in ("whole", "opening", "settled"):
        w = report[name][int(bool(t["roster"]))]
        start, end = w["start"], w["end"]
        long = Counter()
        split = []
        for prev, row in zip(loops,loops[1:]):
            left, right = at(prev[-1]), at(row[-1])
            elapsed = row[-1]-prev[-1]
            idle, active = row[1]-row[0], row[-1]-row[1]
            if left < end < right:
                split.append(tuple(round(1000*k/hz,4) for k in (elapsed,idle,active)))
            if start <= left and right <= end and 10*elapsed > hz:
                long[(10*idle > hz,10*active > hz)] += 1
        assert sum(long.values()) == w["elapsed"]["over100"]
        # Exclude shutdown even if the server happened to export on a shared boundary.
        rows = [r for s,r in zip(t["samples"],boot["rows"]) if s[2]!="end" and start<=at(s[1])<=end]
        a,b = rows[0],rows[-1]
        span = b["ms"]-a["ms"]
        pct = [round((b[k]-a[k])/(100*span),3) for k in ("processorTicks","gameTicks")]
        print(name,start,end,w["loops"],"CPU span in ms",span,"single processor %",pct)
        print("wait %",round(100*w["wait"]["total"]/w["elapsed"]["total"],4),
              "over 100 (wait,active)",dict(long),"straddling end",split)
        for k in ("elapsed","wait","active","timer","slice"):
            print(".",k,w[k]["ms"])
    assert report["whole"][int(bool(t["roster"]))]["loops"] == 1 + sum(
        report[name][int(bool(t["roster"]))]["loops"] for name in ("opening","settled"))


def main():
    if not __debug__:
        raise RuntimeError("Checks require assertions")
    raw = gzip.decompress((lt.ROOT/"docs/living-world/evidence/lw408.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == DIGEST
    meta = json.loads(raw)
    result = audit(meta)
    print("Original result remains failed on infoAfter. Six extra empty event files.")
    for arm in (meta["emptyRoster"],meta):
        examine(lt.timeline(arm),result)
    people = result["roster"]
    print("districts",len(set(r["district"] for r in people)),"facets",Counter(r["facet"] for r in people))
    print(Counter((r["role"],r["trade"]) for r in people))
    assert len(people)==25 and all(r["first"] is not None and r["first"] >= r["admitted"] for r in people)
    for key in lt.NOTICES[1:]:
        print(key,sum(r[key] for r in people),"actors",sum(r[key]>0 for r in people))
    bills = result["deals"]
    assert all(row[2]=="Settled" and len(row)==6 for row in bills)
    assert Counter(int(row[0]) for row in bills if row[1]=="Grant") == Counter(r["serial"] for r in people)
    for deal in sorted(set(row[1] for row in bills)):
        records = [row for row in bills if row[1]==deal]
        print(deal,len(records),"actors",len(set(x[0] for x in records)),"gold",sum(int(x[4]) for x in records))
    print("Without arrivals", [r for r in people if not r["arrivals"]])


if __name__ == "__main__":
    main()
