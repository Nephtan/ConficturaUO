"""Direct world saving from the game loop, with disposable-only worker and stream clocks."""
from hashlib import sha256
import re
import sys

import check_backup_package as package
import loop_town
import save_town
import umbra
import visit_rotation

TREE = save_town.TREE
ARGS = ["lw412","--world","frozen","--slots","--cold","--arch","x86","--cpu","six",
        "--seconds","510","--probe","SavePhase"]
REGISTRY = "de98276f37dc501772848458405d7c448fab88c55d74a6e00b2ca4160081a796"
ITERATIONS = 31
records = save_town.records


def lock(lab, args):
    lab.require(__debug__ and sys.argv[1:]==ARGS and lab.git("rev-parse","HEAD:Data")==TREE and
                not lab.git("status","--porcelain") and args.slots and args.cold
                and not (lab.root/"docs/living-world/evidence"/(args.label+".json.gz")).exists(),
                "Unexpected direct series")


def overlay(lab, root, inventory):
    def edit(name, pairs):
        path = lab.safe(lab.stage/root/name)
        before = lab.sha(path)
        body = path.read_text("utf-8-sig")
        for prior, replacement in pairs:
            body = umbra.one(body,prior,replacement)
        lab.atomic(path,body.encode("utf-8-sig"))
        inventory[name] = [before,lab.sha(path)]
    return edit


def core(lab, meta):
    save_town.core(lab,meta)
    edit = overlay(lab,"Data/System/Source",meta.setdefault("phaseCore",{}))
    point = "        public static long LWNative;"
    edit("World.cs",[(point,point+"\n        public static readonly long[] LWTrace = new long[74];")])
    add_core_clocks(edit)


def add_core_clocks(edit):
    path = "Persistence/ParallelSaveStrategy.cs"
    def start(at, n):
        return (at, "World.LWTrace["+str(n)+"] = System.Diagnostics.Stopwatch.GetTimestamp();\n                    "+at)

    edit(path, [
        ("                OpenFiles();", """                World.LWTrace[71] = consumers.Length;
                World.LWTrace[72] = FileOperations.Concurrency;
                World.LWTrace[73] = FileOperations.BufferSize;
                World.LWTrace[0] = Stopwatch.GetTimestamp();
                OpenFiles();"""),
        start("for (int i = 0; i < consumers.Length; ++i)\n                        consumers[i] = new Consumer",1),
        start("Produce(World.Items.Values, itemData, itemIndex);",2),
        start("Produce(World.Mobiles.Values, mobileData, mobileIndex);",3),
        start("Produce(BaseGuild.List.Values, guildData, guildIndex);",4),
        start("SaveTypeDatabases();",5),
        start("foreach (Consumer consumer in consumers)\n                        if (consumer != null)",6),
        start("CheckWorkers();\n                Commit();",7),
        start("complete = true;",8), start("CloseFiles();",9),
        start("closed = true;",10),
        ("            Exception error = null;\n            foreach (SequentialFileWriter", "            int stream = 0;\n            Exception error = null;\n            foreach (SequentialFileWriter"),
        ("                    file.Close();","                    file.Close();\n                    file.LWCopy(stream++);")
        ])
    edit("Persistence/FileQueue.cs",[
        ("        public void Flush()", """        internal long LWWait;
        internal int LWOutstanding, LWPending;

        public void Flush()"""),
        ("            idle.WaitOne();","""            lock (syncRoot)
            {
                LWOutstanding = activeCount;
                LWPending = pending.Count;
                LWWait = System.Diagnostics.Stopwatch.GetTimestamp();
            }
            idle.WaitOne();""")
    ])
    edit("Persistence/SequentialFileWriter.cs", [
        ("        public override void Flush()", """        private readonly long[] LWClose = new long[10];

        internal void LWCopy(int n)
        {
            LWClose[7] = System.Diagnostics.Stopwatch.GetTimestamp();
            Array.Copy(LWClose, 0, World.LWTrace, 11 + 10 * n, 10);
        }

        public override void Flush()"""),
        ("            fileQueue.Flush();", """            LWClose[0] = System.Diagnostics.Stopwatch.GetTimestamp();
            fileQueue.Flush();
            LWClose[2] = System.Diagnostics.Stopwatch.GetTimestamp();
            LWClose[1] = fileQueue.LWWait;
            LWClose[8] = fileQueue.LWOutstanding;
            LWClose[9] = fileQueue.LWPending;"""),
        ("            fileStream.Flush();", """            fileStream.Flush();
            LWClose[3] = System.Diagnostics.Stopwatch.GetTimestamp();"""),
        ("                        fileStream.Flush(true);", """                    {
                        fileStream.Flush(true);
                        LWClose[4] = System.Diagnostics.Stopwatch.GetTimestamp();
                    }"""),
        ("                    fileStream.Close();", """                    LWClose[5] = System.Diagnostics.Stopwatch.GetTimestamp();
                    fileStream.Close();
                    LWClose[6] = System.Diagnostics.Stopwatch.GetTimestamp();""")
    ])

def install(lab, meta):
    lab.install(meta,"SaveTown")
    save_town.install(lab,meta)
    for name in ("save_phase.py","check_save_phase.py"):
        meta["timeDrivers"][name] = lab.sha(lab.here/name)
    edit = overlay(lab,lab.SCRIPT,meta.setdefault("phaseScripts",{}))
    # Keep the series and CPU witnesses from SaveTown. Only call the direct
    # background-permitted path. No AutoSave hook may consume a request.
    edit("LWSaveTown.cs",[
        ("        private static Trigger Pulse;\n",""),
        ("                    Pulse = new Trigger();\n",""),
        ("6L * 1024","4L * 1024"),
        ("(Target == 0 || Target == 25)","Target == 0"),
        ("17 * Math.Max(Largest, 144L","4 * Math.Max(Largest, 138L"),
        ("            Mark(0);\n            Pulse.Fire();","""            SavePhase.Reset();
            Mark(0);
            Mark(2);
            World.Save(true, true);
            Mark(5);"""),
        ("(Backup != null) == (Number > 1)","Backup == null && Prior == null"),
        ("            Busy = false;","            SavePhase.Record(Number, Head, Stamp);\n            Busy = false;")])
    meta["probes"]["SaveTown"] = meta["phaseScripts"]["LWSaveTown.cs"][1]
    point = "        internal static void Copy(string input, string output)\n        {"
    start = "                    Copy(source, output);"
    digest = '                    entries[i] = Digest(output) + "  " + source;'
    edit("Custom/Shardfolk/ResidentStore.cs", [
        (point,point+"""
            Copy(input, output, -1);
        }

        private static void Copy(string input, string output, int lwIndex)
        {"""),
        ("                source.CopyTo(target, 131072);\n                target.Flush(true);",
         """                LW.SavePhase.Stamp(lwIndex, 2);
                source.CopyTo(target, 131072);
                LW.SavePhase.Stamp(lwIndex, 3);
                target.Flush(true);
                LW.SavePhase.Stamp(lwIndex, 4);"""),
        (start, """                    LW.SavePhase.Size(i, lengths[i]);
                    LW.SavePhase.Stamp(i, 1);
                    Copy(source, output, i);
                    LW.SavePhase.Stamp(i, 5);"""),
        (digest, digest+"\n                    LW.SavePhase.Stamp(i, 6);"),
        ("delegate { history.Inspect(state); }", """delegate
            {
                LW.SavePhase.Inspect(0);
                history.Inspect(state);
                LW.SavePhase.Inspect(1);
            }""")])


def collect(lab, event, folder):
    save_town.collect(lab,event,folder)
    path = lab.safe(folder/"phases.tsv")
    if path.exists():
        lab.require(0 < path.stat().st_size < 256*1024, "Direct series size")
        rows = path.read_text("utf-8-sig").splitlines()
        lab.require(len(rows)<=ITERATIONS and all(re.fullmatch(r"[0-9]{1,2}(?:\t[0-9]{1,19}){216}",r)
                                                   for r in rows),"Unexpected phase output")
        event["phases"] = rows


def archive(lab, meta, event):
    save_town.archive(lab,meta,event)
    lab.require(len(event["phases"]) == ITERATIONS, "Missing direct save clock")


def series(lab, args, meta, used):
    from matched import stage_files
    import check_save_phase as check
    def image():
        return {p.as_posix():h for p,h in stage_files(lab).items()}

    def occupancy(extra=0):
        lab.space()
        size = lab.usage([lab.stage])
        lab.require(lab.stage.parent==lab.scratch and lab.stage.resolve()==lab.stage and
                    used+size+extra+600*lab.MiB < 4*lab.GiB, "Normal direct-save reserve")
        return size

    env = lab.prepare(meta,args)
    lab.require(meta["registryProof"]["inputs"]==REGISTRY and meta["dataTree"]==TREE and
                meta["testPolicy"]=="M4-95", "Unexpected save instrumentation")
    site = lab.safe(lab.stage/loop_town.SITES)
    old = site.read_bytes()
    lab.atomic(site,loop_town.plan(old,0))
    meta.update(target=0,settingsBefore=lab.sha(lab.stage/"Info/settings.xml"),
                planBefore=sha256(old).hexdigest(),planAfter=lab.sha(site),
                worldBefore=loop_town.world(lab),otherBytes=used)
    # Legacy preservation, refreshed flat files and three overlapping archives.
    # One flat image is already included in stageBytes.
    meta["stageBytes"] = occupancy((4*138+48)*lab.MiB)
    meta["budget"] = 4*lab.GiB-used-meta["stageBytes"]-(600+48)*lab.MiB
    env.update(LW_TARGET="0",LW_BUDGET=str(meta["budget"]))
    print("Direct writes, 0 residents, allowance per image",meta["budget"]//4//lab.MiB,"MiB",flush=True)
    lab.launch(meta,args,env,0,True)
    lab.available(lab.port)
    meta["writtenBytes"] = occupancy()
    meta["infoAfter"] = visit_rotation.info(lab)
    marks = records(meta["boots"][0],"save")
    current = meta["image"] = image()
    pair = package.verify(current,marks[-1][6],marks[-2][6])
    package.profiles(lab.stage,current,pair)
    root = lab.safe(lab.stage/"Backups")
    lab.require(not (root/"Paired").exists() and not (root/"PairedPins").exists(),"Unexpected automatic rotation")
    legacy, = [lab.safe(p/"Saves") for p in root.glob("Unpaired-*")]
    meta["legacy"] = {p.relative_to(legacy.parent).as_posix():lab.sha(lab.safe(p))
                      for p in legacy.rglob("*") if p.is_file()}
    lab.require(meta["legacy"]==meta["worldBefore"] and lab.sha(site)==meta["planAfter"],"Legacy or plan changed")
    print("Direct series complete, reopening the final generation",flush=True)
    lab.launch(meta,args,env,1,False)
    lab.available(lab.port)
    meta["readBytes"] = occupancy()
    meta["readImage"] = image()
    lab.require(meta["readImage"]==current and lab.sha(site)==meta["planAfter"],"Cold write")
    check.verify(meta)
    meta["saveSeriesClosed"] = True
