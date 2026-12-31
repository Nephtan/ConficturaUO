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


def install(lab, meta, native=False):
    from save_phase import overlay
    raw = lab.root/"Data/System/Source"
    meta["pageMethods"] = {p:sha256(text.encode()).hexdigest() for p,text in compiled_candidate(raw,native).items()}
    if not native:
        candidate(overlay(lab,"Data/System/Source",meta.setdefault("pagePatch",{})))
    edit = overlay(lab,"Data/System/Source",meta.setdefault("pageWitness",{}))
    site = "        public static int LWPart;"
    edit("World.cs", [(site,site+"\n        public static int[] LWPages;")])
    site = "                World.LWStages = new long[18];"
    edit("Persistence/ParallelSaveStrategy.cs", [(site,site+"\n                World.LWPages = new int[9];")])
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


def audit(times, rows):
    assert len(times) == len(rows) == 31
    for r,values in zip(times,rows):
        n,queued,inline,begun,game,ended,forced,live,peak,tails = map(int,values)
        assert n == r["n"] and queued > 0 and 0 <= inline and 0 <= game <= inline and 0 <= tails <= 6
        assert queued+inline == begun == ended == r["pages"]+tails
        assert forced == 6 and live == 0 and 0 < peak <= begun
        r.update(posted=queued,inline=inline,game=game,peakPages=peak,tails=tails)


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


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--controls"]
    controls()
    exercise()
