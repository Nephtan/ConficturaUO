"""Controlled three-Player benchmark. No user accounts, chat import, provider or GUI."""
import base64
import hashlib
import re
import sys
import stall_watch
import zlib

import crowd
import loop_town
import owner_world
import peer_visit
import save_town
import visit_fair
from matched import stage_files

MAIN = "4a549cf5dc08db817eb39f424c0ec8e9baabe149"
BASE_TREE = "ad45509ce2c0a4fcf73b0d8ad6730ceefece6f65"
TREE = "073e097aab7b9c021479f039379b47cd805c79e9"
ARMS = {"lw439": ("control", 0), "lw434": ("distributed", 400), "lw435": ("disabled", 0)}
HISTORY = tuple(ARMS)
RECHECK = {"lw440": ("8c7a626f47695eb2424ef885ce6e4137368988dd",
                     "6276344fca152f2831d0f6e30113e4daed6bef399fbcf782bd575ffea0168925")}
ARMS.update(dict.fromkeys(RECHECK, ("distributed", 400)))
REGISTRY = {"control": "73a80e2d8386d988a2b31d01e13dcc38bd40c7d039c6c736dba50d96fa2d9077",
            "integrated": "8d8bd005d4d06c50c6b80826592e74d5f1e24facdced23ad006800d2be0c77c8"}
SIGNAL = """        public static System.Action<Mobile, int, int> LWInbound;
        public static long LWSignal;
        public static int LWSignalCount;

        internal static void LWNotified()
        {
            System.Threading.Interlocked.Exchange(ref LWSignal, Stopwatch.GetTimestamp());
            System.Threading.Interlocked.Increment(ref LWSignalCount);
        }
"""


def tree(label):
    return RECHECK[label][0] if label in RECHECK else TREE


def registration(label, base):
    return RECHECK[label][1] if label in RECHECK else REGISTRY["control" if base else "integrated"]


def command(label):
    arm, _ = ARMS[label]
    return [label, "--probe", "Wave", "--world", "frozen", "--slots", "--cold", "--seconds", "1800",
            "--cpu", "six", "--arch", "x64"] + (["--source", MAIN] if arm == "control" else [])


def lock(lab, args):
    lab.require(__debug__ and args.label in ARMS and sys.argv[1:] == command(args.label) and
                not (lab.root/"docs/living-world/evidence"/(args.label + ".json.gz")).exists() and
                not lab.git("status", "--porcelain") and lab.git("rev-parse", "HEAD:Data") == tree(args.label) and
                lab.git("rev-parse", MAIN + ":Data") == BASE_TREE and
                re.fullmatch("[a-f0-9]{64}", registration(args.label, args.source == MAIN)), "Unregistered visit")


def one(data, old, replacement):
    if data.count(old) != 1:
        raise ValueError("Wave source anchor " + old[:48])
    return data.replace(old, replacement)


def core(lab, meta):
    # Sample handler entry, end of each containing update and the native signal on both cores.
    assert meta["dataTree"] == (BASE_TREE if lab.native_control else tree(meta["args"]["label"])) and not meta["edits"]
    clocks = meta["waveClocks"] = {}
    for name in ("Main.cs", "Network/PacketHandlers.cs", "World.cs"):
        file = lab.safe(lab.stage / "Data/System/Source" / name)
        before = lab.sha(file)
        if name == "Main.cs":
            src = loop_town.instrument(file.read_bytes()).decode("utf-8")
            site = "        public static string Arguments\n"
            src = one(src, site, SIGNAL + "\n" + site)
        elif name == "Network/PacketHandlers.cs":
            src = file.read_text("utf-8")
            for fun, kind in (("PingReq", 0), ("MovementReq", 1), ("AsciiSpeech", 2)):
                site = "        public static void %s(NetState state, PacketReader pvSrc)\n        {" % fun
                before_input = "\n            if (state.Mobile != null && Core.LWInbound != null)\n"
                src = one(src, site, site + before_input +
                          "                Core.LWInbound(state.Mobile, %d, state.Sequence);" % kind)
        else:
            src = file.read_text("utf-8")
            site = "        public static void NotifyDiskWriteComplete()\n        {"
            src = one(src, site, site + "\n            Core.LWNotified();")
        lab.atomic(file, src.encode("utf-8"))
        clocks[name] = [before, lab.sha(file)]
    meta["waveDrivers"] = {k: lab.sha(lab.here/k) for k in (
        "lab.py", "machine.py", "client_load.py", "loop_town.py", "LoopClock.cs.txt", "owner_world.py",
        "crowd.py", "visit_fair.py", "VisitFair.cs.txt", "Wave.cs.txt", "Slots.cs.txt", "Session.cs.txt",
        "world_fixture.py", "world_store.py", "check_backup_package.py", "check_backup_slot.py",
        "stall_watch.py", "peer_visit.py", "check_peer_visit.py", "check_client_load.py", "wide_world.py", "save_town.py")}
    if meta["args"]["label"] in RECHECK:
        meta["waveDrivers"]["road_service.py"] = lab.sha(lab.here/"road_service.py")
    meta["waveDrivers"]["dictionary"] = lab.sha(peer_visit.SOURCE)
    assert lab.sha(lab.stage/"Data/System/Source/Network/Compression.cs") == meta["waveDrivers"]["dictionary"]


def install(lab, meta):
    edits = meta["waveScripts"] = {}
    timing = meta["args"]["label"] in RECHECK
    if timing:
        import road_service

    def change(name, alter):
        file = lab.safe(lab.stage / lab.SCRIPT / name)
        before = lab.sha(file)
        src = alter(file.read_text("utf-8-sig"))
        if timing and name == "LWWave.cs":
            src = road_service.wave(src, one)
        lab.atomic(file, src.encode("utf-8-sig"))
        edits[name] = [before, lab.sha(file)]
        if name.startswith("LW"):
            assert meta["probes"][name[2:-3]] == before
            meta["probes"][name[2:-3]] = edits[name][1]

    def bind(raw):
        raw = one(raw, "if (!(actor is PlayerMobile)",
                  "if ((!create && Wave.Seat(actor)) || !(actor is PlayerMobile)")
        raw = one(raw, "bound == 0 || Accounts.Count != bound",
                  "bound != 1490 || Accounts.Count != bound + (create ? 0 : 3)")
        return one(raw, "Session.Locked = bound;", "Wave.Bind(bound);")

    change("LWSlots.cs", bind)
    # Only this disposable comparison compresses the timer. It never starts a second automatic schedule.
    change("System/Misc/AutoSave.cs",
           lambda code: one(code, "new AutoSave().Start();", "// The staged timer calls OnTick directly."))
    site = "\n            m_Mobile.OnThink();"
    change("Mobiles/Base/Behavior.cs", lambda code: one(code, site,
           "\n            LW.Wave.ThoughtOnce(m_Mobile);" + site))
    if lab.native_control:
        change("LWWave.cs", lambda raw: "#define NATIVE_CONTROL\n" + raw)
    else:
        # Both integrated arms use identical sources and settings. Only the requested roster differs.
        template = (lab.here/"VisitFair.cs.txt").read_text("utf-8-sig")
        admission = template[template.index("\nnamespace Server.Custom.Confictura.Shardfolk"):]
        admission = one(admission, 'File.AppendAllText("_lw/fair.tsv", placed.ToString());',
                        'File.WriteAllText("_lw/homes.tsv", placed.ToString());')
        stall_watch.install(change, one, admission)
        if timing:
            road_service.install(change, one)
        files = meta["districts"] = {}
        for stem in ("Population", "Places", "HomeQuotas"):
            path = lab.safe(lab.stage/"Data/Shardfolk"/(stem+".cfg"))
            before = lab.sha(path)
            lab.atomic(path, crowd.placement(stem, path.read_bytes()))
            files[stem] = [before, lab.sha(path)]
        sites = lab.safe(lab.stage/"Data/Shardfolk/VisitRoster.tsv")
        assert not sites.exists()
        lab.atomic(sites, "".join("\t".join(map(str, p))+"\n" for p in visit_fair.roster()).encode())
        files["homes"] = [visit_fair.PLAN, lab.sha(sites)]


def retain(lab, event, folder):
    for name, key in (("wave.tsv", "trace"), ("loops.bin", "clock"), ("homes.tsv", "homes")):
        path = lab.safe(folder / name)
        if not path.is_file() or not 0 < path.stat().st_size <= 16 * lab.MiB:
            continue
        raw = path.read_bytes()
        if key != "clock":
            pattern = (r"home\t(?:[0-9-]+\t){6}[A-Za-z]+" if key == "homes" else
                       r"(?:login|leave|purse|actor|sample|armed|answer|input|roster|save|stall|phase|terms|roads)"
                       r"(?:\t(?:opened|end|pulse|started|start|opening|logged|[A-Za-z0-9-]{1,64})){1,16}")
            assert all(re.fullmatch(pattern, v) for v in raw.decode("utf-8-sig").splitlines())
        event[key] = dict(bytes=len(raw), digest=hashlib.sha256(raw).hexdigest(),
                          payload=base64.b64encode(zlib.compress(raw, 9)).decode("ascii"))
    problem = lab.safe(folder/"wave-fault")
    if problem.exists():
        failures = problem.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch("[a-z-]{1,30}", row) for row in failures):
            event["waveFailures"] = failures[:10]


def files(lab):
    if lab.native_control:
        base = lab.safe(lab.stage/"Saves")
        return {p.relative_to(lab.stage).as_posix():lab.sha(lab.safe(p)) for p in base.rglob("*") if p.is_file()}
    return {p.as_posix(): v for p,v in stage_files(lab).items()}


def series(lab, args, meta, used):
    import check_client_load
    arm, count = ARMS[args.label]
    assert (arm == "control") == (args.source == MAIN)
    env = lab.prepare(meta, args)
    assert meta["registryProof"]["inputs"] == registration(args.label, lab.native_control)
    assert meta["input"]["pin"] == owner_world.PIN and meta["testPolicy"] == "M4-95"
    before = owner_world.inventory(owner_world.SOURCE, True)
    owner_world.check_copy(lab.stage/"Saves", before)
    meta.update(worldBefore={"Saves/"+k: v[2] for k,v in before.items()}, campaign=arm,
                target=count, waveImages=[])
    env.update(LW_TARGET=str(count), LW_PROJECTED="1")
    size = save_town.room(lab, used, 17*144*lab.MiB)
    env["LW_BUDGET"] = str(6*lab.GiB - used - size - 600*lab.MiB)
    meta["stageMiB"] = round(size/lab.MiB, 2)
    peer_visit.provision(env)
    try:
        try:
            lab.launch(meta, args, env, 0, True)
        finally:
            for k in peer_visit.ROLES:
                env.pop("LW_SEAT_" + k, None)
        lab.available(lab.port)
        save_town.room(lab, used)
        active = files(lab)
        assert len(active) == (20 if lab.native_control else 66)
        meta["waveImages"].append(active)
        assert lab.verify_pair() == meta["boots"][0]["pair"]
        lab.launch(meta, args, env, 1, False)
        lab.available(lab.port)
        meta["waveImages"].append(files(lab))
        assert meta["waveImages"][-1] == active and lab.verify_pair() == meta["boots"][0]["pair"]
    finally:
        peer_visit.clear(env)
        meta["sourceUnchanged"] = owner_world.inventory(owner_world.SOURCE, True) == before
        assert meta["sourceUnchanged"]
    meta["waveResult"] = check_client_load.verify(meta)
    meta["waveClosed"] = True
