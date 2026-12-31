"""Measure posted page starts on disposable copies. The source tree remains unchanged."""
from hashlib import sha256
from pathlib import Path
import sys

import umbra


def candidate(edit):
    edit("Persistence/ParallelSaveStrategy.cs", [
        ("                OpenFiles();", "                OpenFiles(permitBackgroundWrite);"),
        ("        private void OpenFiles()", "        private void OpenFiles(bool backgroundPages)"),
        *(("World."+key+"Path, metrics, true);","World."+key+"Path, metrics, true, backgroundPages);")
          for key in ("ItemData","ItemIndex","MobileData","MobileIndex","GuildData","GuildIndex"))
    ])
    edit("Persistence/SequentialFileWriter.cs", [
        ("        private AsyncCallback writeCallback;", """        private AsyncCallback writeCallback;
        private readonly WaitCallback startPage;"""),
        ("SaveMetrics metrics, bool keepCached)", "SaveMetrics metrics, bool keepCached, bool backgroundPages = false)"),
        ("            fileQueue = new FileQueue", """            if (forceFlush && backgroundPages)
                startPage = new WaitCallback(StartPage);

            fileQueue = new FileQueue"""),
        ("        private void FileCallback(FileQueue.Chunk chunk)\n        {", """        private void FileCallback(FileQueue.Chunk chunk)
        {
            // A file extension can block even before BeginWrite returns. The queue
            // owns one active page until its callback commits, including queued starts.
            if (startPage != null)
            {
                try
                {
                    if (ThreadPool.QueueUserWorkItem(startPage, chunk))
                        return;
                }
                catch (NotSupportedException)
                {
                    // No work item was accepted. Start the same page here.
                }
            }

            StartPage(chunk);
        }

        private void StartPage(object state)
        {
            FileQueue.Chunk chunk = (FileQueue.Chunk)state;""")
    ])


def compiled_candidate(source, native=False):
    # Pin the exact uninstrumented source for later comparisons.
    text = {name:(source/"Persistence"/name).read_text(encoding="utf-8-sig")
            for name in ("ParallelSaveStrategy.cs","SequentialFileWriter.cs")}

    def edit(path, pairs):
        name = Path(path).name
        for old,new in pairs:
            text[name] = umbra.one(text[name],old,new)
    if not native:
        candidate(edit)
    return text


def install(lab, meta, native=False, alternate=False):
    from save_phase import overlay
    raw = lab.root/"Data/System/Source"
    meta["pageMethods"] = {p:sha256(text.encode()).hexdigest() for p,text in compiled_candidate(raw,native).items()}
    if not native:
        candidate(overlay(lab,"Data/System/Source",meta.setdefault("pagePatch",{})))
    edit = overlay(lab,"Data/System/Source",meta.setdefault("pageWitness",{}))
    site = "        public static int LWPart;"
    edit("World.cs", [(site,site+"\n        public static int[] LWPages;")])
    site = "                World.LWStages = new long[18];"
    pairs = [(site,site+"\n                World.LWPages = new int[9];")]
    if alternate:
        # Number = one plus successful signals at entry. G1 is separate.
        pairs.append(("                OpenFiles(permitBackgroundWrite);", """                int position = (World.LWSignals + 1) % 4;
                OpenFiles(permitBackgroundWrite && (position == 1 || position == 2));"""))
    edit("Persistence/ParallelSaveStrategy.cs", pairs)
    edit("Persistence/SequentialFileWriter.cs", [
        ("                    if (ThreadPool.QueueUserWorkItem(startPage, chunk))\n                        return;",
         """                    if (ThreadPool.QueueUserWorkItem(startPage, chunk))
                    {
                        Interlocked.Increment(ref World.LWPages[0]);
                        return;
                    }"""),
        ("            StartPage(chunk);", """            Interlocked.Increment(ref World.LWPages[1]);
            StartPage(chunk);"""),
        ("            FileQueue.Chunk chunk = (FileQueue.Chunk)state;", """            FileQueue.Chunk chunk = (FileQueue.Chunk)state;
            Interlocked.Increment(ref World.LWPages[2]);
            if (Thread.CurrentThread == Core.Thread)
                Interlocked.Increment(ref World.LWPages[3]);"""),
        ("                fileStream.EndWrite(asyncResult);","""                fileStream.EndWrite(asyncResult);
                Interlocked.Increment(ref World.LWPages[4]);"""),
        ("                        fileStream.Flush(true);","""                    {
                        fileStream.Flush(true);
                        Interlocked.Increment(ref World.LWPages[5]);
                    }""")
    ])
    # Only the game thread, then its exclusive closer, appends. Completions can run concurrently.
    edit("Persistence/FileQueue.cs", [
        ("\n                ++activeCount;", """
                ++activeCount;
                int pendingPages = System.Threading.Interlocked.Increment(ref World.LWPages[6]);
                World.LWPages[7] = Math.Max(World.LWPages[7], pendingPages);"""),
        ("                --activeCount;", """                --activeCount;
                System.Threading.Interlocked.Decrement(ref World.LWPages[6]);"""),
        ("                Append(buffered);\n\n                buffered.buffer = null;", """                ++World.LWPages[8];
                Append(buffered);

                buffered.buffer = null;""")
    ])


def audit(times, rows, alternate=False):
    assert len(times) == len(rows) == 31
    for r,values in zip(times,rows):
        n,queued,inline,begun,game,ended,forced,live,peak,tails = map(int,values)
        selected = not alternate or n % 4 in (1, 2)
        assert (queued > 0 if selected else queued == 0)
        assert n == r["n"] and 0 <= inline and 0 <= game <= inline and 0 <= tails <= 6
        assert queued+inline == begun == ended == r["pages"]+tails
        assert forced == 6 and live == 0 and 0 < peak <= begun
        r.update(selected=selected,posted=queued,inline=inline,game=game,peakPages=peak,tails=tails)


def controls():
    values = [[n,135,0,135,0,135,6,0,12,6] for n in range(1,32)]
    values[0][1:3] = [134,1]
    values[0][4] = 1
    series = [dict(n=n,pages=129) for n in range(1,32)]
    audit(series,values)
    for index,value in enumerate((6,134,-1,134,1,134,5,1,136,7)):
        altered = [row[:] for row in values]
        altered[28][index] = value
        try:
            audit(series,altered)
        except AssertionError:
            continue
        raise AssertionError(index)
    print("Posted starts, inline fallback and ten incomplete or conflicting counts checked.")


def exercise(native=False):
    """Run the actual queues with owned test bytes only. No scripts, world, client or listener."""
    import xml.etree.ElementTree as ET
    from urllib.parse import unquote
    import lab
    lab.preflight()
    with lab.exclusive():
        source = lab.root/"Data/System/Source"
        project = ET.parse(source/"Server.csproj")
        files = [source/unquote(x.attrib["Include"]) for x in project.findall(".//{*}Compile")]
        assert len(set(files)) == len(files) == 120
        text = compiled_candidate(source,native)
        for name,content in text.items():
            print(name,sha256(content.encode()).hexdigest())
        name = "SequentialFileWriter.cs"
        for old,new in [
            ("ThreadPool.QueueUserWorkItem(startPage, chunk)", "CheckPages.Post(startPage, chunk)"),
            ("                    fileStream.BeginWrite(", "                    CheckPages.Enter();\n                    fileStream.BeginWrite("),
            ("                fileStream.EndWrite(asyncResult);", "                fileStream.EndWrite(asyncResult);\n                CheckPages.Completed();"),
            ("                        fileStream.Flush(true);", "                    {\n                        CheckPages.Force();\n                        fileStream.Flush(true);\n                    }"),
            ("                    fileStream.Close();","                    fileStream.Close();\n                    CheckPages.Closed();")
        ]:
            text[name] = umbra.one(text[name],old,new)
        text["FileQueue.cs"] = umbra.one((source/"Persistence/FileQueue.cs").read_text("utf-8-sig"),
                                        "            idle.WaitOne();","            CheckPages.Wait();\n            idle.WaitOne();")
        for name,content in text.items():
            path = lab.safe(lab.stage/name)
            path.write_bytes(content.encode())
            files[files.index(source/"Persistence"/name)] = path
        files.append(lab.here/"CheckPages.cs.txt")
        compiler = lab.MSBUILD.parent/"Roslyn/csc.exe"
        env = lab.environment(lab.stage)
        opt = ["/nologo","/unsafe","/optimize+","/warn:2","/platform:x86","/define:TRACE",
               "/target:exe","/main:Server.CheckPages","/out:Pages.exe"]
        opt += ['/reference:"'+r.attrib["Include"]+'.dll"' for r in project.findall(".//{*}Reference")]
        opt += ['"'+str(f)+'"' for f in files]
        (lab.stage/"pages.rsp").write_bytes(("\n".join(opt)+"\n").encode("utf-8-sig"))
        lab.command([str(compiler),"/noconfig","@pages.rsp"],"compile.log",env)
        lab.command([str(lab.stage/"Pages.exe")],"pages.log",env)
        rows = (lab.stage/"pages.log").read_text().strip().splitlines()
        expected = ["zero","tail","exact","hold","inline","reject","unsupported","begin","end","force"]
        assert [r.split()[:2] for r in rows] == [["PASS",k] for k in expected]
        print("\n".join(rows))


def clock():
    declare = "        private static readonly long[] Steps = new long[16];"
    clear = "            Array.Clear(Steps, 0, Steps.Length);"
    return [(declare, declare + "\n        internal static readonly long[] Old = new long[11];"),
            (clear, clear + "\n            Array.Clear(Old, 0, Old.Length);")]


def export():
    return """            Row("oldslot", Number, String.Join("\\t", Old));
"""


def disposal():
    # Only the retiring directory. The first-save legacy copy and incoming
    # inventory pass through the same method but outside this interval.
    start = """        private static void Retire(BackupReport report, string path)
        {"""
    inventory = "            string contents = Inventory(path, folders, files, null);"
    digest = "                    string hash = ResidentStore.Digest(file);"
    remove = """            foreach (string file in files)
                File.Delete(file);
            for (int i = folders.Count - 1; i >= 0; --i)
                Directory.Delete(folders[i], false);
            File.Delete(pin);"""
    return [
        (start, start + """
            long[] marks = LW.SaveTown.Old;
            marks[0] = Stopwatch.GetTimestamp();"""),
        (inventory, """            marks[1] = Stopwatch.GetTimestamp();
""" + inventory + """
            marks[2] = Stopwatch.GetTimestamp();
            marks[6] = files.Count;
            marks[7] = folders.Count;"""),
        (digest, """                    long[] lwOld = LW.SaveTown.Old;
                    bool lwMeasure = lwOld[1] != 0 && lwOld[2] == 0;
                    long lwStart = lwMeasure ? Stopwatch.GetTimestamp() : 0;
""" + digest + """
                    if (lwMeasure)
                    {
                        long lwElapsed = Stopwatch.GetTimestamp() - lwStart;
                        ++lwOld[8];
                        lwOld[9] += lwElapsed;
                        lwOld[10] = Math.Max(lwOld[10], lwElapsed);
                    }"""),
        (remove, """            marks[3] = Stopwatch.GetTimestamp();
            foreach (string file in files)
                File.Delete(file);
            marks[4] = Stopwatch.GetTimestamp();
            for (int i = folders.Count - 1; i >= 0; --i)
                Directory.Delete(folders[i], false);
            File.Delete(pin);
            marks[5] = Stopwatch.GetTimestamp();""")
    ]


def retirement(times, rows, saves, hz):
    assert hz > 0 and len(times) == len(rows) == len(saves) == 31
    for i, (r, row, save) in enumerate(zip(times,rows,saves), 1):
        assert r["n"] == row[0] == int(save[0]) == i and len(row) == 12
        marks = row[1:7]
        files, directories, digests, cost, slowest = row[7:]
        visible, idle = map(int, save[-2:])
        if i <= 7:
            assert not any(row[1:])
            continue
        assert 0 < visible <= marks[0] and sorted(marks) == marks and marks[-1] <= idle
        # Paired files plus the cut's Info. Optional Info files may be absent.
        count = 23 if i == 8 else 46
        assert count <= files == digests and directories > 0
        assert 0 <= slowest <= cost <= marks[2]-marks[1] and cost <= files*slowest
        scale = 1000/hz
        r.update(oldFiles=files, oldDirs=directories, digestMs=cost*scale, slowFile=slowest*scale)
        span = [visible] + marks + [idle]
        for key, a, b in zip(("toRetire","ownership","inventory","receipt","remove","folders","afterRetire"),
                             span,span[1:]):
            r[key] = (b-a)*scale


def crossover_controls():
    times = [dict(n=i,pages=129) for i in range(1,32)]
    saves = [[i,500,600] for i in range(1,32)]
    rows = []
    starts = []
    for i in range(1,32):
        posted = (i-1) % 4 < 2
        starts.append([i,135,0,135,0,135,6,0,45,6] if posted else [i,0,135,135,102,135,6,0,2,6])
        n = 32 if i == 8 else 55
        rows.append([i]+([0]*11 if i<=7 else [501,505,550,552,580,590,n,9,n,35,14]))
    audit(times,starts,True)
    retirement(times,rows,saves,10000)
    assert sum(r["selected"] for r in times[1:]) == 15
    assert sum(r["selected"] for r in times[7:]) == 12
    for i in range(1,31,2):
        assert times[i]["selected"] != times[i+1]["selected"]
    assert times[7]["digestMs"] == 3.5 and abs(times[8]["remove"]-2.8) < 1e-9
    cases = [(0,1,5),(7,0,9),(7,1,499),(7,2,556),(7,6,601),(7,7,0),(7,8,0),
             (7,9,10),(7,10,55),(7,11,0),(7,11,36),(8,7,32)]
    for index, field, value in cases:
        changed = [x[:] for x in rows]
        changed[index][field] = value
        try:
            retirement(times,changed,saves,10000)
        except AssertionError:
            continue
        raise AssertionError((index,field))
    for i in (1,2):
        wrong = [x[:] for x in starts]
        wrong[i][1:] = starts[3-i][1:]
        try:
            audit(times,wrong,True)
        except AssertionError:
            continue
        raise AssertionError(i)
    print("15 pairs, 12 retired per mode and 14 contrary assignments or inventories checked.")


def crossover(data):
    import save_work
    import save_town
    from loop_town import percentiles
    assert data["args"]["label"] == save_town.MIX_LABEL and data["success"]
    t, rows = save_work.check(data)
    warm = rows[1:]
    for mode in (False,True):
        batch = [r for r in warm if r["selected"] == mode]
        closed = [r for r in batch if "inventory" in r]
        assert len(batch)==15 and len(closed)==12
        print("posted",mode,"starts",sum(r["posted"] for r in batch),"game starts",sum(r["game"] for r in batch))
        for key in ("callback","interval","append","publication","total","retireTail","inventory","digestMs",
                    "slowFile","remove","folders","afterRetire"):
            subset = closed if key == "retireTail" or key not in batch[0] else batch
            v = [r[key] for r in subset]
            print(key,len(v),[round(q,3) for q in percentiles(v)[:3]],round(sum(v),3))
    for key in ("callback","interval","append","publication","total","inventory","remove"):
        delta = []
        for i in range(0,len(warm),2):
            a,b = warm[i:i+2]
            assert a["selected"] != b["selected"]
            if key in a and key in b:
                delta.append((a[key]-b[key])*(1 if a["selected"] else -1))
        print(key,"smaller",sum(z<0 for z in delta),"/",len(delta),"median delta",round(sorted(delta)[(len(delta)-1)//2],3))


if __name__ == "__main__":
    import gzip
    import json
    import save_town
    assert __debug__
    if sys.argv[1:] == ["--controls"]:
        controls()
        crossover_controls()
        from page_image import INPUTS
        base = Path(__file__).resolve().parents[2]
        exercise(native=all(sha256((base/name).read_text("utf-8-sig").encode()).hexdigest() == pin
                            for name, pin in INPUTS.items()))
    elif sys.argv[1:] == ["--mixed-controls"]:
        crossover_controls()
    elif sys.argv[1:] == ["--preflight"]:
        import check_save_town
        check_save_town.preflight(save_town.MIX_ARGS)
    elif sys.argv[1:] == ["--closed"]:
        path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(save_town.MIX_LABEL+".json.gz")
        raw = gzip.decompress(path.read_bytes())
        print("Raw",sha256(raw).hexdigest())
        crossover(json.loads(raw))
    else:
        raise SystemExit("Use --controls, --mixed-controls, --preflight or --closed")
