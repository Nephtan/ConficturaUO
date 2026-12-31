"""Measure native OnTick in independent 0/25 disposable full worlds. Never start a client."""
from hashlib import sha256
import re
import sys

import check_backup_package as package
import check_backup_slot as strict
import loop_town
import umbra
import visit_rotation

TREE = loop_town.TREE
ARGS = ["lw410", "--world", "frozen", "--slots", "--cold", "--arch", "x86", "--cpu", "six",
        "--seconds", "510", "--probe", "SaveTown"]
REGISTRY = "d3bd4f9ce95561df1dcd9451603a3cb3d8f2ee1638051040e7c9e4349bd192df"


CLOSE_LABEL = "lw416"
CLOSE_TREE = "b2c567478a4cd66bf644f9c5efe11bc57ea6a6ad"
CLOSE_REGISTRY = "600cd39be53e4f3d31dc87f7d7672b208c6af43c2162fbb421ff1b8df8aff3bf"
CLOSE_ARGS = [CLOSE_LABEL, *ARGS[1:]]
FEED_LABEL = "lw422"
FEED_REGISTRY = "bf55798e68a4e76bd2e5a25ef3a5261a6fff1139ba69df3626ec41c66c055741"
FEED_ARGS = [FEED_LABEL, *ARGS[1:]]
PAGES_LABEL = "lw423"
PAGES_REGISTRY = "0804f67ca34ff1f87d904ab6de7786131dff052ac0401e16d1708c66d5b48d37"
PAGES_ARGS = [PAGES_LABEL, *ARGS[1:]]
MIX_LABEL = "lw424"
MIX_REGISTRY = "02a03596e59b631a4df99570f40e8bd33101e20aead1d50328ff5064379ce6c0"
MIX_ARGS = [MIX_LABEL, *ARGS[1:]]
NATIVE_LABEL = "lw426"
NATIVE_TREE = "0cc65caff5bba2e0ba073ed6910f3db3209f5e40"
NATIVE_REGISTRY = "d2f10cb02fbd0da7f8f7f871b7676fa5cf4c4449b0dae3953fc70034494ec3cc"
NATIVE_ARGS = [NATIVE_LABEL, *ARGS[1:]]
CROWD_LABEL = "lw427"
CROWD_ARGS = [CROWD_LABEL, *ARGS[1:]]
CROWD_ARGS[CROWD_ARGS.index("510")] = "1800"
CROWD_REGISTRY = "96c82675b193ef64e6bc5beb29a1886a25722f1d85f22d9debfbfc5eee72fcde"
GROWTH_LABEL = "lw428"
GROWTH_ARGS = [GROWTH_LABEL, *CROWD_ARGS[1:]]
GROWTH_TREE = "40fbd254817d7fb5995b321db7fb27cfc9452566"
GROWTH_REGISTRY = "f0c185f5eb9a2abde14f17355d6c02b36fa3208f886285b69a469631b572941d"
WIDE_LABEL = "lw430"
WIDE_ARGS = [WIDE_LABEL, *GROWTH_ARGS[1:]]
WIDE_ARGS[WIDE_ARGS.index("x86")] = "x64"
WIDE_REGISTRY = "a9754e1d6d54de70b25db21303234ee33c1a0072c948beef1c3e3e027110c565"
LONG_LABEL = "lw431"
LONG_ARGS = [LONG_LABEL, *WIDE_ARGS[1:]]
LONG_ARGS[LONG_ARGS.index("1800")] = "43200"
LONG_REGISTRY = "7b022838fdbb6a0367c4d7298509e3841952a8458e0b4b9ca1dbfa9e7b9f5136"
WIDE_RUNS = (WIDE_LABEL, LONG_LABEL)
EXPANDED = (GROWTH_LABEL, *WIDE_RUNS)
CROWDS = (CROWD_LABEL, *EXPANDED)
DIAGNOSTICS = (FEED_LABEL, PAGES_LABEL, MIX_LABEL)


def registration(label):
    if label == LONG_LABEL:
        return GROWTH_TREE, LONG_REGISTRY
    if label == WIDE_LABEL:
        return GROWTH_TREE, WIDE_REGISTRY
    if label == GROWTH_LABEL:
        return GROWTH_TREE, GROWTH_REGISTRY
    if label == CROWD_LABEL:
        return NATIVE_TREE, CROWD_REGISTRY
    if label == NATIVE_LABEL:
        return NATIVE_TREE, NATIVE_REGISTRY
    if label == MIX_LABEL:
        return CLOSE_TREE, MIX_REGISTRY
    if label == PAGES_LABEL:
        return CLOSE_TREE, PAGES_REGISTRY
    if label == FEED_LABEL:
        return CLOSE_TREE, FEED_REGISTRY
    if label == CLOSE_LABEL:
        return CLOSE_TREE, CLOSE_REGISTRY
    assert label == ARGS[0]
    return TREE, REGISTRY


def lock(lab, args):
    tree, registry = registration(args.label)
    expected = {LONG_LABEL:LONG_ARGS, WIDE_LABEL:WIDE_ARGS, GROWTH_LABEL:GROWTH_ARGS, CROWD_LABEL:CROWD_ARGS, NATIVE_LABEL:NATIVE_ARGS, CLOSE_LABEL:CLOSE_ARGS, FEED_LABEL:FEED_ARGS, PAGES_LABEL:PAGES_ARGS, MIX_LABEL:MIX_ARGS}.get(args.label, ARGS)
    lab.require(__debug__ and registry and sys.argv[1:] == expected and args.cold and args.slots and
                lab.git("rev-parse","HEAD:Data") == tree and not lab.git("status","--porcelain") and
                not (lab.root/"docs/living-world/evidence"/(args.label+".json.gz")).exists(),
                "Full-world comparison inputs")


def core(lab, meta):
    # Preserve World.Save semantics. Stamp the native signal at entry, before Set.
    world = lab.safe(lab.stage/"Data/System/Source/World.cs")
    before = lab.sha(world)
    needle = "        public static void NotifyDiskWriteComplete()\n        {"
    body = umbra.one(world.read_text("utf-8-sig"), needle,
        "        public static long LWNative;\n        public static int LWSignals;\n" + needle + """
            System.Threading.Interlocked.Exchange(ref LWNative, System.Diagnostics.Stopwatch.GetTimestamp());
            System.Threading.Interlocked.Increment(ref LWSignals);""")
    if meta["args"]["label"] in (CLOSE_LABEL, NATIVE_LABEL, *CROWDS, *DIAGNOSTICS):
        signal = "        public static long LWNative;"
        body = umbra.one(body, signal, signal + """
        public static int LWOther;
        public static long LWProduceStart, LWProduceEnd, LWHooksStart, LWHooksEnd;""")
        note = "            System.Threading.Interlocked.Increment(ref LWSignals);"
        body = umbra.one(body, note, note + """
            LWOther = System.Threading.Thread.CurrentThread == Core.Thread ? 0 : 1;""")
        for name, line in (("Produce","strategy.Save(null, permitBackgroundWrite);"),
                           ("Hooks","EventSink.InvokeWorldSave(new WorldSaveEventArgs(message));")):
            tick = " = System.Diagnostics.Stopwatch.GetTimestamp();"
            body = umbra.one(body,line,"LW"+name+"Start"+tick+"\n                "+line+
                             "\n                LW"+name+"End"+tick)
    lab.atomic(world, body.encode("utf-8-sig"))
    meta["signal"] = [before,lab.sha(world)]
    if meta["args"]["label"] in DIAGNOSTICS:
        import save_work
        save_work.install(lab,meta)
        if meta["args"]["label"] in (PAGES_LABEL, MIX_LABEL):
            import save_pages
            save_pages.install(lab, meta, alternate=meta['args']['label'] == MIX_LABEL)


def install(lab, meta):
    lab.install(meta,"LoopTown")
    overlays = meta["saveClocks"] = {}
    meta["timeDrivers"] = {p:lab.sha(lab.here/p) for p in ("lab.py","save_town.py","loop_town.py",
        "visit_rotation.py","check_save_town.py","settings.py","machine.py","check_backup_slot.py","check_backup_package.py","umbra.py")}

    def edit(name, pairs):
        path = lab.safe(lab.stage/lab.SCRIPT/name)
        before = lab.sha(path)
        text = path.read_text("utf-8-sig")
        for left, right in pairs:
            text = umbra.one(text,left,right)
        lab.atomic(path,text.encode("utf-8-sig"))
        overlays[name] = [before,lab.sha(path)]

    def mark(site, number, after=False):
        indent = site[:len(site)-len(site.lstrip())]
        point = indent + "LW.SaveTown.Mark(%d);" % number
        return site, site+"\n"+point if after else point+"\n"+site

    revised = meta["args"]["label"] in (CLOSE_LABEL, NATIVE_LABEL, *CROWDS, *DIAGNOSTICS)
    ledger = []
    if revised:
        batch = ""
        if meta["args"]["label"] in DIAGNOSTICS:
            import save_work
            batch = save_work.export()
            if meta["args"]["label"] in (PAGES_LABEL, MIX_LABEL):
                slot = "            PendingRoster = new StringBuilder();"
                batch = umbra.one(batch,slot,slot+'\n            Row("posts", Number, String.Join("\\t", World.LWPages));')
                meta["timeDrivers"]["save_pages.py"] = lab.sha(lab.here/"save_pages.py")
                if meta["args"]["label"] == MIX_LABEL:
                    import save_pages
                    batch += save_pages.export()
            for name in ("save_work.py","save_phase.py"):
                meta["timeDrivers"][name] = lab.sha(lab.here/name)
        before = "            Busy = false;"
        clock = []
        if meta["args"]["label"] == MIX_LABEL:
            clock = save_pages.clock()
        if meta["args"]["label"] in (NATIVE_LABEL, *CROWDS):
            lab.install(meta, "SaveBills")
            meta["timeDrivers"]["save_bills.py"] = lab.sha(lab.here/"save_bills.py")
            # The hot callback retains a reference only. Cold read must be captured before activity.
            freeze = "            m_Frozen = state.Snapshot();"
            opening = "            ResidentState state = ReadPair(pointer, true);"
            ledger = [(freeze, freeze+"\n            if (state.Sequence == 31) LW.SaveBills.Frozen = m_Frozen;"),
                      (opening, opening+"\n            LW.SaveBills.ReadBills = LW.SaveBills.Bills(state);")]
            end = '                Identities("end");'
            clock.append((end, end+"""
                string bills = Boot == 0 ? SaveBills.Bills(SaveBills.Frozen) : SaveBills.ReadBills;
                Require(!String.IsNullOrEmpty(bills));
                File.AppendAllText(Log, bills);"""))
        if meta["args"]["label"] in CROWDS:
            import crowd
            crowd.install(lab, meta, edit, clock)
        edit("LWSaveTown.cs",clock+[(before,"""            Row("dispatch", Number, World.LWOther, World.LWProduceStart, World.LWProduceEnd,
                World.LWHooksStart, World.LWHooksEnd);
""" + batch + before)])
        assert meta["probes"]["SaveTown"] == overlays["LWSaveTown.cs"][0]
        meta["probes"]["SaveTown"] = overlays["LWSaveTown.cs"][1]
    pin = "            ResidentStore.Text(pin, header + contents);"
    disposal = []
    if meta["args"]["label"] == MIX_LABEL:
        disposal = save_pages.disposal()
    if meta["args"]["label"] in CROWDS and meta["args"]["label"] != LONG_LABEL:
        # Only the controlled OnTick source runs. Admission can exceed the ordinary ten minutes.
        disposal.append(("            new AutoSave().Start();", "            // Timer supplied by LWSaveTown."))
    edit("System/Misc/AutoSave.cs",disposal+[
        mark("            Stopwatch totalWatch = Stopwatch.StartNew();",1),
        mark("                World.Save(true, permitBackgroundWrite);",2),
        mark("                snapshotStarted = !m_Request;" if revised else "                worldSaveCompleted = true;",5),
        (pin,"            LW.SaveTown.Sealing(report, header + contents);\n"+pin),
        mark("                report.Visible = true;",14,True)])
    filing = "                m_Published = name;"
    sizes = "            Array.Sort(order, delegate(int x, int y) { return lengths[y].CompareTo(lengths[x]); });"
    edit("Custom/Shardfolk/ResidentStore.cs",ledger+[
        mark("            Check(m_Frozen == null && Idle.WaitOne(0) && m_Failure == null);",3),
        mark("        }\n\n        internal static void Written()",4),
        mark("                World.WaitForNativeWrites();",7),
        mark("                string name = Key(state);",8),
        mark("                    string[] entries = Archive(state, history, temp);",9),
        (sizes,"""            LW.SaveTown.NativeBytes = 0;
            foreach (long size in lengths)
                LW.SaveTown.NativeBytes += size;
""" + sizes),
        mark("                    StringBuilder manifest = new StringBuilder();",10),
        ("                bool rotated;","                bool rotated;\n                string digest;"),
        ("                    string digest = Digest(file);","                    digest = Digest(file);"),
        (filing,filing+"\n                LW.SaveTown.Publishing(name, digest);"),
        mark("            Check(backup.SavesMoved && rotated && File.ReadAllText(Previous) == backup.Head);",12),
        mark("                    Idle.Set();",15)])
    if meta["args"]["label"] == LONG_LABEL:
        import sustained
        sustained.install(lab, meta, edit)


def collect(lab, event, folder, *, maximum=256*1024):
    loop_town.collect(lab,event,folder)
    path = lab.safe(folder/"saves.tsv")
    if path.is_file() and 0 < path.stat().st_size < maximum:
        lines = path.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch(r"(?:save|end|active|person|roster|prepared|population|dispatch|stages|feed|served|posts|oldslot|balance|bill|ledger)(?:\t[-a-zA-Z0-9_]{1,80}){2,29}",x) for x in lines):
            event["automatic"] = lines


def records(boot, key):
    return [v.split("\t")[1:] for v in boot["automatic"] if v.startswith(key+"\t")]


def archive(lab, meta, event):
    lab.require(event["index"] == 0 and event["rows"][-1]["saves"] == 31 and
                len(records(event,"save")) == 31 and len(event["strategies"]) == 31, "Incomplete callback series")
    event["pair"] = lab.verify_pair()
    event["previous"] = lab.verify_pair(True)


def room(lab, other, projected=0):
    lab.space()
    used = lab.usage([lab.stage])
    lab.require(lab.stage.parent == lab.scratch and lab.stage.resolve() == lab.stage and
                other + used + projected + 600*lab.MiB < 6*lab.GiB, "Measured series storage")
    return used


def keep(lab, arm):
    from matched import stage_files
    boot = arm["boots"][0]
    marks = records(boot,"save")
    assert [int(r[0]) for r in marks] == list(range(1,32))
    assert all(re.fullmatch(r"[A-F0-9]{64}", r[6]) for r in marks)
    assert all(re.fullmatch(r"[A-F0-9]{64}", r[7]) for r in marks[1:])
    current = arm["image"] = {p.as_posix():h for p,h in stage_files(lab).items()}
    keys = package.verify(current,marks[-1][6],marks[-2][6])
    assert list(keys) == [marks[-1][5],marks[-2][5]]
    package.profiles(lab.stage,current,keys)
    if arm["args"]["label"] in (NATIVE_LABEL, *CROWDS):
        import save_bills
        arm["cutBills"] = save_bills.ledger(lab.stage, current, keys[0])
    root = lab.safe(lab.stage/"Backups")
    labels = [lab.safe(f) for f in (root/"Paired").iterdir()]
    assert len(labels) == 6
    slots = arm["slotsAfter"] = []
    for offset, label in enumerate(visit_rotation.LABELS):
        n = 30 - offset
        path, = [p for p in labels if p.name.startswith(label+" (")]
        pin = marks[n][7].lower()
        # The receipt is computed by the incoming save, the prior manifests at publication.
        files = package.inventory(path, flat=True)
        world = strict.pinned_world(path,files,pin)
        pair, _ = strict.paired(files, marks[n-1][6], marks[n-2][6], world=world, receipt_sha256=pin)
        package.profiles(path,files,pair)
        assert list(pair) == [marks[n-1][5],marks[n-2][5]]
        slots.append(dict(label=path.name, world=world, keys=pair, pin=pin, files=files))
    assert {lab.safe(f).name:lab.sha(f) for f in (root/"PairedPins").iterdir()} == {
        s["world"]+"-"+s["keys"][0]+".txt":s["pin"] for s in slots}
    legacy, = [lab.safe(p/"Saves") for p in root.glob("Unpaired-*")]
    arm["legacy"] = {p.relative_to(legacy.parent).as_posix():lab.sha(lab.safe(p))
                     for p in legacy.rglob("*") if p.is_file()}
    assert arm["legacy"] == arm["worldBefore"]


def series(lab, args, meta, used):
    import estate_bridge
    from matched import stage_files

    tree, registry = registration(args.label)

    def observe(arm, count):
        env = lab.prepare(arm,args)
        lab.require(arm["registryProof"]["inputs"] == registry and arm["dataTree"] == tree and
                    arm["testPolicy"] == "M4-95", "Wrong save series build")
        file = lab.safe(lab.stage/loop_town.SITES)
        original = file.read_bytes()
        lab.atomic(file,loop_town.plan(original,count))
        arm.update(target=count, settingsBefore=lab.sha(lab.stage/"Info/settings.xml"),
                   planBefore=sha256(original).hexdigest(),planAfter=lab.sha(file),
                   worldBefore=loop_town.world(lab), otherBytes=used)
        # At peak, legacy plus an active triple and seven overlapping two-image slots.
        # Reserve separately for metadata and the usual continuation headroom.
        arm["stageBytes"] = room(lab,used,(17*144+48)*lab.MiB)
        arm["budget"] = 6*lab.GiB - used - arm["stageBytes"] - (600+48)*lab.MiB
        env.update(LW_TARGET=str(count), LW_BUDGET=str(arm["budget"]))
        print("Local automatic series",count,"residents. Native image allowance",arm["budget"]//17//lab.MiB,"MiB",flush=True)
        lab.launch(arm,args,env,0,True)
        lab.available(lab.port)
        arm["writtenBytes"] = room(lab,used)
        arm["infoAfter"] = visit_rotation.info(lab)
        keep(lab,arm)
        lab.require(lab.sha(file) == arm["planAfter"], "Changed settlement target")
        print("Six checked slots. Reopening current pair",count,flush=True)
        lab.launch(arm,args,env,1,False)
        lab.available(lab.port)
        arm["readBytes"] = room(lab,used)
        arm["readImage"] = {p.as_posix():h for p,h in stage_files(lab).items()}
        lab.require(arm["readImage"] == arm["image"] and lab.sha(file) == arm["planAfter"], "Cold write")

    if args.label in CROWDS:
        import crowd
        return crowd.series(lab, args, meta, used)

    diagnostic = args.label in DIAGNOSTICS
    if not diagnostic:
        empty = meta["emptyRoster"] = dict(args=vars(args), boots=[])
        with estate_bridge.workspace(lab,lab.stage,used):
            observe(empty,0)
    observe(meta,25)
    meta["saveSeriesClosed"] = True
    import check_save_town
    if diagnostic:
        import save_work
        save_work.check(meta)
    else:
        check_save_town.compare(meta)
