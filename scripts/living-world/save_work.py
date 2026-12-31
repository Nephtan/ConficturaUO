"""Disposable parallel save measurements. No new clocks on the live shard."""
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys


def install(lab, meta):
    from save_phase import overlay
    edit = overlay(lab, "Data/System/Source", meta.setdefault("feederCore", {}))
    point = "        public static long LWNative;"
    edit("World.cs", [(point, point + """
        public static long[] LWStages;
        public static long[][] LWFeed, LWServed;
        public static int LWPart;""")])

    def mark(site, n, next_part=None):
        indent = site[:len(site)-len(site.lstrip())]
        record = ""
        if next_part is not None:
            record = indent+"World.LWPart = %d;\n" % next_part
        return site, record+indent+"World.LWStages[%d] = Stopwatch.GetTimestamp();\n" % n+site

    edit("Persistence/ParallelSaveStrategy.cs", [
        ("                OpenFiles();", """                World.LWStages = new long[18];
                World.LWStages[9] = consumers.Length;
                World.LWStages[10] = BatchSize;
                World.LWStages[11] = World.Items.Count;
                World.LWStages[12] = World.Mobiles.Count;
                World.LWStages[13] = BaseGuild.List.Count;
                World.LWStages[14] = FileOperations.BufferSize;
                World.LWFeed = new long[4][];
                for (int lw = 0; lw < 4; ++lw)
                    World.LWFeed[lw] = new long[12];
                World.LWServed = new long[consumers.Length][];
                for (int lw = 0; lw < 3; ++lw)
                    World.LWStages[15 + lw] = GC.CollectionCount(lw);
                World.LWStages[0] = Stopwatch.GetTimestamp();
                OpenFiles();"""),
        mark("                    for (int i = 0; i < consumers.Length; ++i)\n                        consumers[i] = new Consumer", 1),
        mark("                    Produce(World.Items.Values, itemData, itemIndex);", 2, 0),
        mark("                    Produce(World.Mobiles.Values, mobileData, mobileIndex);", 3, 1),
        mark("                    Produce(BaseGuild.List.Values, guildData, guildIndex);", 4, 2),
        mark("                    SaveTypeDatabases();", 5),
        mark("                    foreach (Consumer consumer in consumers)\n                        if (consumer != null)", 6),
        mark("                CheckWorkers();\n                Commit();", 7, 3),
        ("                complete = true;", """                World.LWStages[8] = Stopwatch.GetTimestamp();
                for (int lw = 0; lw < 3; ++lw)
                    World.LWStages[15 + lw] = GC.CollectionCount(lw) - World.LWStages[15 + lw];
                for (int lw = 0; lw < consumers.Length; ++lw)
                    World.LWServed[lw] = consumers[lw].LWWritten;
                complete = true;"""),
        ("                    consumer.tail = tail + 1;", """                    consumer.tail = tail + 1;
                    World.LWFeed[World.LWPart][0] += count;
                    ++World.LWFeed[World.LWPart][1];"""),
        ("""                if (!Commit())
                    Thread.Sleep(0);""", """                long[] lw = World.LWFeed[World.LWPart];
                long began = Stopwatch.GetTimestamp();
                bool progress = Commit();
                long ended = Stopwatch.GetTimestamp();
                ++lw[2];
                lw[3] += ended - began;
                lw[6] = Math.Max(lw[6], ended - began);
                if (!progress)
                {
                    Thread.Sleep(0);
                    ++lw[4];
                    lw[5] += Stopwatch.GetTimestamp() - ended;
                }"""),
        ("            block.Data.Write(payload.GetBuffer(), 0, checked((int)payload.Length));",
         """            long began = Stopwatch.GetTimestamp();
            block.Data.Write(payload.GetBuffer(), 0, checked((int)payload.Length));"""),
        ("            block.Index.Write(block.IndexBytes, 0, 20 * block.Count);",
         """            block.Index.Write(block.IndexBytes, 0, 20 * block.Count);
            long[] lw = World.LWFeed[World.LWPart];
            ++lw[7];
            lw[8] += Stopwatch.GetTimestamp() - began;"""),
        ("            private Thread thread;", """            private Thread thread;
            internal readonly long[] LWWritten = new long[12];"""),
        ("                    entry.Serialize();", """                    int offset = entry.Data == owner.itemData ? 0 : entry.Data == owner.mobileData ? 4 : 8;
                    long began = Stopwatch.GetTimestamp();
                    entry.Serialize();
                    long elapsed = Stopwatch.GetTimestamp() - began;
                    LWWritten[offset] += entry.Count;
                    ++LWWritten[offset + 1];
                    LWWritten[offset + 2] += elapsed;
                    LWWritten[offset + 3] = Math.Max(LWWritten[offset + 3], elapsed);""")
    ])
    # Measure only producer-side full pages. Close appends each remaining tail on its own thread.
    edit("Persistence/FileQueue.cs", [
        ("                { // page full\n                    Append(buffered);", """                { // page full
                    long began = System.Diagnostics.Stopwatch.GetTimestamp();
                    Append(buffered);
                    long elapsed = System.Diagnostics.Stopwatch.GetTimestamp() - began;
                    long[] lw = World.LWFeed[World.LWPart];
                    ++lw[9];
                    lw[10] += elapsed;
                    lw[11] = Math.Max(lw[11], elapsed);""")
    ])


def export():
    # The writer has drained. Emit a single bounded batch outside the measured callback.
    return """            PendingRoster = new StringBuilder();
            Row("stages", Number, String.Join("\\t", World.LWStages));
            for (int lw = 0; lw < World.LWFeed.Length; ++lw)
                Row("feed", Number, lw, String.Join("\\t", World.LWFeed[lw]));
            for (int lw = 0; lw < World.LWServed.Length; ++lw)
                Row("served", Number, lw, String.Join("\\t", World.LWServed[lw]));
            File.AppendAllText(Log, PendingRoster.ToString());
            PendingRoster = null;
"""


def unpack(n, hz, dispatch, signal, phases, feed, served):
    assert len(phases) == 19 and phases[0] == n and dispatch[0] == str(n)
    s = phases[1:]
    begin, hand = map(int, dispatch[2:4])
    assert 0 < begin <= s[0] and s[:9] == sorted(s[:9]) and s[8] <= min(hand,signal)
    assert s[9] == len(served) == 6 and s[10] == 32 and s[14] == 1048576
    assert min(s[11:]) >= 0 and len(feed) == 4
    for src in (feed,served):
        assert all(len(r)==14 and r[:2]==[n,i] and min(r[2:])>=0 for i,r in enumerate(src))
    ms = lambda x: x*1000/hz
    out = {}
    for i, k in enumerate(("open","startConsumers","items","mobiles","guilds","types","join","lastCommit")):
        out[k] = ms(s[i+1]-s[i])
    out.update(setup=ms(s[0]-begin), handoff=ms(hand-s[8]), gc=s[15:18])
    sent = done = 0
    for j, row in enumerate(feed):
        count, blocks, attempts, elapsed, sleeps, rest, slowest, emitted, writes, pages, append, biggest = row[2:]
        sent += blocks
        done += emitted
        assert done <= sent and biggest <= append <= writes and sleeps <= attempts
        assert (pages > 0 or not append) and (emitted > 0 or not writes)
        assert slowest <= elapsed and (attempts > 0 or not elapsed) and (sleeps > 0 or not rest)
        if j == 3:
            assert not any(row[2:9]) and done == sent and writes <= s[8]-s[7]
        else:
            assert count == s[11+j] and blocks == (count+31)//32
            assert writes <= elapsed and elapsed+rest <= s[3+j]-s[2+j]
            assert attempts-sleeps <= emitted
            group = [r[2+4*j:6+4*j] for r in served]
            assert sum(g[0] for g in group) == count and sum(g[1] for g in group) == blocks
            for entries, jobs, ticks, peak in group:
                assert jobs <= entries <= 32*jobs and peak <= ticks <= jobs*peak
            prefix = ("item","mobile","guild")[j]
            out.update({prefix+"Drains":ms(elapsed), prefix+"Yield":ms(rest), prefix+"Other":ms(s[3+j]-s[2+j]-elapsed-rest),
                        prefix+"SlowBatch":ms(max(g[3] for g in group)), prefix+"WorkerSum":ms(sum(g[2] for g in group))})
    # Serialization, producer draining and file appends overlap or nest. Keep them separate.
    workers = [sum(r[4:13:4]) for r in served]
    assert max(workers) <= s[7]-s[2]
    out.update(commits=ms(sum(f[5] for f in feed)+s[8]-s[7]), yields=ms(sum(f[7] for f in feed)),
               emit=ms(sum(f[10] for f in feed)), pages=sum(f[11] for f in feed),
               append=ms(sum(f[12] for f in feed)), maxPage=ms(max(f[13] for f in feed)),
               maxDrain=ms(max(f[8] for f in feed)), maxWorker=ms(max(workers)), minWorker=ms(min(workers)),
               yieldCount=sum(f[6] for f in feed), input=s[11:14])
    return out


def check(meta):
    import check_save_town
    from save_town import DIAGNOSTICS, PAGES_LABEL, MIX_LABEL, records
    assert meta["args"]["label"] in DIAGNOSTICS and meta["target"] == 25 and "emptyRoster" not in meta
    assert meta["saveSeriesClosed"] and len(meta["worldBefore"]) == 11
    timeline, times = check_save_town.check_arm(meta)
    boot, cold = meta["boots"]

    def read(key, count):
        rows = records(boot,key)
        assert len(rows) == count*31 and not records(cold,key)
        return [list(map(int,r)) for r in rows]

    stages, feed, served = read("stages",1), read("feed",4), read("served",6)
    dispatch, saves = records(boot,"dispatch"), records(boot,"save")
    for i,r in enumerate(times):
        timing = unpack(i+1, timeline["hz"], dispatch[i], int(saves[i][2]), stages[i],
                        feed[4*i:4*(i+1)], served[6*i:6*(i+1)])
        assert not r.keys() & timing.keys()
        r.update(timing)
    assert not records(cold,"posts")
    mix = meta["args"]["label"] == MIX_LABEL
    if mix:
        import save_pages
        save_pages.retirement(times, read("oldslot",1), saves, timeline["hz"])
    else:
        assert not records(boot,"oldslot") and not records(cold,"oldslot")
    if mix or meta["args"]["label"] == PAGES_LABEL:
        import save_pages
        save_pages.audit(times, records(boot,"posts"), alternate=mix)
    else:
        assert not records(boot,"posts")
    return timeline,times


def controls():
    from copy import deepcopy
    sample = [["1","1","100","240"],225,
              [1,101,104,109,171,201,202,204,216,220,6,32,48,16,0,1048576,1,0,0],
              [[1,0,48,2,2,19,1,10,13,1,11,1,7,7],
               [1,1,16,1,1,20,0,0,20,1,12,0,0,0],
               [1,2]+[0]*12,[1,3]+[0]*7+[1,2,0,0,0]],
              [[1,0,32,1,20,20]+[0]*8,[1,1,16,1,15,15,16,1,21,21]+[0]*4] +
              [[1,i]+[0]*12 for i in range(2,6)]]
    def test(values):
        return unpack(1,1000,*values)
    good = test(sample)
    assert (good["items"],good["itemOther"],good["mobileDrains"],good["commits"],
            good["emit"],good["maxWorker"],good["append"]) == (62,33,20,43,25,36,7)
    mutations = [(0,2,"102"), (0,3,"219"), (2,1,0), (2,2,199), (2,10,5),
                 (2,12,49), (2,15,512), (2,18,-1),
                 (3,(1,1),0), (3,(0,6),3), (3,(0,7),46), (3,(0,10),20),
                 (3,(0,12),19), (3,(3,9),0), (3,(3,10),5), (3,(0,9),3),
                 (4,(0,2),31), (4,(1,7),3), (4,(0,5),21), (4,(3,1),1),
                 (4,(0,0),2), (4,(1,9),20)]
    for table, pos, value in mutations:
        row = deepcopy(sample)
        if isinstance(pos,tuple):
            row[table][pos[0]][pos[1]] = value
        else:
            row[table][pos] = value
        try:
            test(row)
        except AssertionError:
            continue
        raise AssertionError((table,pos,value))
    print("Producer, six workers, empty guilds, final mixed drain and",len(mutations),"contrary records checked.")


if __name__ == "__main__":
    import check_save_town
    import save_town
    import loop_town
    assert __debug__
    pages = sys.argv[1:2] == ["--pages"]
    if pages:
        del sys.argv[1]
    if sys.argv[1:] == ["--preflight"]:
        check_save_town.preflight(save_town.PAGES_ARGS if pages else save_town.FEED_ARGS)
    elif sys.argv[1:] == ["--controls"]:
        controls()
    elif sys.argv[1:] == ["--closed"]:
        label = save_town.PAGES_LABEL if pages else save_town.FEED_LABEL
        path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(label+".json.gz")
        raw = gzip.decompress(path.read_bytes())
        data = json.loads(raw)
        assert data["success"] and data["args"]["label"] == label
        t, rows = check(data)
        print("Raw",sha256(raw).hexdigest())
        check_save_town.show(t,rows)
        if pages:
            print("All starts, inline, game thread, peak pages",sum(r["posted"]+r["inline"] for r in rows),
                  sum(r["inline"] for r in rows),sum(r["game"] for r in rows),max(r["peakPages"] for r in rows))
        for key in ("items","itemDrains","itemYield","itemOther","mobiles","mobileDrains","mobileYield",
                    "types","join","lastCommit","handoff","commits","emit","append","maxPage","itemSlowBatch",
                    "mobileSlowBatch","maxWorker","minWorker","hooks"):
            print(key,loop_town.percentiles([row[key] for row in rows[1:]]))
    else:
        raise SystemExit("Choose --preflight, --controls or --closed")
