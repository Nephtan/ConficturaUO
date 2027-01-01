"""One forward checkpoint copy for the exact x64 program and the three existing synthetic clients.

The continuing world is locked, observed and never launched or changed here. No imported accounts.
"""
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import candidate_image as image
import check_lab_listener
import client_load
import compile_candidate
import onward
import peer_visit
import register
import road_service
import world_ready
import world_session as live
import world_store as store
import world_working as work
from client_load import one
from world_store import need, sha, encode

LABEL = "lw454"
PARENT = "da9a5ee34baeeb72cb822dc9483c906c6c4aa036df4a5c1e741f39f2b32c086f"
VISIT = "2bd0d14aeec9697beab2d7cd4a1c39c86c29e29c5b1e6a2ebb0c91769b4b681e"
REGISTER = "a65ca53cb2352deb2f25c074c11b7a524d659d592f3119c42c2817fbaf251df4"
N = 35
SAVES = 31
DRIVERS = ("lab.py", "qualify.py", "onward.py", "world_ready.py", "world_working.py",
           "world_store.py", "world_session.py", "road_service.py", "candidate_image.py",
           "check_lab_listener.py", "peer_visit.py", "machine.py", "settings.py", "register.py",
           "wide_world.py", "client_load.py", "check_qualified.py", "check_client_load.py",
           "Wave.cs.txt", "ReleasePulse.cs.txt", "Onward.cs.txt", "SaveTown.cs.txt", "Crowd.cs.txt",
           "Session.cs.txt", "Slots.cs.txt", "Growth.cs.txt", "SaveBills.cs.txt")


def command(visit):
    return [LABEL, "--probe", "Wave", "--world", "checkpoint", "--slots", "--seconds", "1800",
            "--cpu", "six", "--arch", "x64"] + (["--cold"] if visit else [])


def area(src, a, b, replacement):
    start = src.index(a)
    return src[:start] + replacement + src[src.index(b, start + len(a)):]


def seats(src):
    # Onward restored every locked ordinary slot before Wave adds the three new seats.
    src = one(src, "Accounts.Count != 2123", 'Accounts.Count != (Environment.GetEnvironmentVariable("LW_INDEX") == "0" ? 2123 : 2126)')
    src = one(src, "if (!(actor is PlayerMobile)", "if (Wave.Seat(actor) || !(actor is PlayerMobile)")
    src = one(src, "bound == 0 || Accounts.Count != bound", 'bound != 2123 || Accounts.Count != bound + (Environment.GetEnvironmentVariable("LW_INDEX") == "0" ? 0 : 3)')
    return one(src, "Session.Locked = bound;", "Wave.Bind(bound);")


def membership(src):
    src = one(src, "LW_INDEX", "LW_BASE")
    src = area(src, "        // Game-thread timing", "        public static void Initialize", "")
    src = one(src, "            ItemsAtInitialize = World.Items.Count;\n", "")
    src = one(src, "if (c != null && !c.Deleted)", "if (c != null && !c.Deleted && !Wave.Seat(c.Original))")
    src = one(src, "            Head = key;", """            PublishedAt = System.Diagnostics.Stopwatch.GetTimestamp();
            Head = key;""")
    # Identity and custody checks come from the same onward observer. Never activate its survey sectors.
    src = src[:src.index("        private static void Read(string cut)")]
    return src + r'''        private static long PublishedAt;
        private static int Written;

        internal static long Issued(int count)
        {
            Require(count == Written + 1 && Rotation != null && Rotation.Visible &&
                Rotation.RotatedBackups == 5 && Rotation.DeletedBackups == 1 &&
                ResidentStore.Published == Head && Head != null && Manifest != null && Receipt != null);
            Row("published", Head, Manifest, Receipt, Rotation.RotatedBackups, Rotation.DeletedBackups);
            ++Written;
            Head = Manifest = Receipt = null;
            Rotation = null;
            return PublishedAt;
        }

        private static void Read(string cut)
        {
            if (cut == "pulse")
                return;
            Require((cut == "started" || cut == "end") && Session.Locked == 2126 &&
                ResidentRegistry.Healthy && !DialogueProvider.Available && NetState.Instances.Count == 0 &&
                AutoSave.SavesEnabled && AutoSave.BackupFailure == null && !ResidentStore.Writing &&
                ResidentStore.Failure == null && !AutoRestart.Restarting && ResidentStore.Published != null);
            if (cut == "started")
                Require(ResidentStore.Published == Environment.GetEnvironmentVariable("LW_PARENT"));
            else
                Require(Written == (Environment.GetEnvironmentVariable("LW_INDEX") == "0" ? 31 : 0));
            Identities(cut);
            Fingerprint(cut);
            Growth.Fingerprint(cut);
            Appearance(cut);
            if (cut == "started")
                Locations();
            else
                Summary();
            File.AppendAllText("_lw/onward.tsv", Rows.ToString());
            Rows.Length = 0;
        }
    }
}
'''


def wave(src):
    src = road_service.wave(src, one)
    src = one(src, "locked == 1490", "locked == 2123")
    src = one(src, "NeedRoom > 17L * 144", "NeedRoom > 2L * 144")
    src = one(src, '            Core.LWInbound = Received;', '')
    src = area(src, "        private static void Received", "        private static void Census", "")
    src = one(src, "            ++Act;", "            ReleasePulse.Login(i, Visits[i], m);\n            ++Act;")
    src = one(src, "            --Act;", "            ReleasePulse.Leave(i);\n            --Act;")
    src = one(src, '            Row("roster",', '            ReleasePulse.Scan(label);\n            Row("roster",')
    src = one(src, "                ++Thinks;", "                ++Thinks;\n                ReleasePulse.Thought(c);")
    src = one(src, 'ResidentRegistry.Count == (Index == 0 ? 0 : Target)', 'ResidentRegistry.Count == 400')
    src = area(src, "                if (Target > 0", "                Need(ResidentRegistry.ActiveCount", "")
    src = one(src, "                ReadIdentities();\n", "")
    src = area(src, "        private static void ReadIdentities", "        private static void Service", "")
    src = one(src, "            Row(\"sample\",", '            if (cut == "started") ReleasePulse.Start();\n            Row("sample",')
    src = one(src, 'Issue);\n                }', 'Issue);\n                }\n                Core.Slice += ReleasePulse.CompletedUpdate;')
    src = one(src, "                Core.LWExport();", "                ReleasePulse.Export();")
    src = one(src, "Core.LWSignalCount == Count && Saved == Count", "!World.WriteFailed && Saved == Count")
    src = one(src, " || Core.LWSignalCount != Count", "")
    src = one(src, "recent[0].Number == Count", "recent[0].Number == Count + %d" % N)
    src = one(src, '            Need(Core.LWSignal > LastSignal && Act == 3 && Saved == Count, "signal");\n            LastSignal = Core.LWSignal;',
              '''            long published = Onward.Issued(Count);
            Need(published > LastSignal && Act == 3 && Saved == Count, "publication");
            LastSignal = published;''')
    src = src.replace("Core.LWCompleted", "ReleasePulse.Completed")
    need("Core.LW" not in src and "FairDistricts" not in src and "Pause(" not in src, "observer-only")
    return src


def install(lab, meta, env):
    lab.install(meta, "Onward")
    onward.install(lab, meta, env)
    lab.install(meta, "ReleasePulse")
    changes = meta["connectedScripts"] = {}

    def change(name, transform):
        file = lab.safe(lab.stage/lab.SCRIPT/name)
        before = lab.sha(file)
        text = transform(file.read_text("utf-8-sig"))
        lab.atomic(file, text.encode("utf-8-sig"))
        after = lab.sha(file)
        if name.startswith("LW"):
            need(meta["probes"][name[2:-3]] == before, "source")
            meta["probes"][name[2:-3]] = after
        if name in changes:
            need(changes[name][1] == before, "change-order")
            before = changes[name][0]
        changes[name] = [before, after]

    def remove_clocks(src):
        # The already-proven road_service observer carries these timestamps plus pending counts.
        result, count = re.subn(r"(?m)^ +LW\.Onward\.Phase\([0-7]\);\n", "", src)
        need(count == 8, "phase-count")
        return result

    change("LWOnward.cs", membership)
    change("LWSlots.cs", seats)
    change("LWWave.cs", wave)
    change("Custom/Shardfolk/ActorRoutine.cs", remove_clocks)
    road_service.install(change, one)
    change("System/Misc/AutoSave.cs", lambda s: one(s, "new AutoSave().Start();",
           "// The one directed timer invokes the unchanged OnTick body."))
    line = "\n            m_Mobile.OnThink();"
    change("Mobiles/Base/Behavior.cs", lambda s: one(s, line, "\n            LW.Wave.ThoughtOnce(m_Mobile);" + line))
    # All saves come from the timing sequence. The Session helper must never request a final extra save.
    meta.pop("manualWriter")
    env["LW_WRITER"] = "0"
    meta["releaseDrivers"] = {name:lab.sha(lab.here/name) for name in DRIVERS}
    need(lab.sha(lab.stage/"Data/System/Source/Network/Compression.cs") == lab.sha(peer_visit.SOURCE), "wire-table")


def preview(host, args):
    with host.exclusive(full=True):
        meta = dict(args=vars(args))
        env = host.prepare(meta, args)
        print("Registration", meta["registryProof"], flush=True)
        before = register.proof(host)
        result = subprocess.run([host.stage/image.PROGRAM, *compile_candidate.ARGS], cwd=host.stage, env=env,
                                stdin=subprocess.DEVNULL, capture_output=True,
                                creationflags=subprocess.CREATE_NO_WINDOW, timeout=180)
        lines = (host.stage/"Data/Logs/Console.log").read_text("utf-8-sig",errors="replace").splitlines()
        if result.returncode != 0:
            for line in lines:
                if re.search(r"\bCS\d{4}\b",line):
                    print(line[:220])
        proof = compile_candidate.check(lines, result.returncode)
        need(before == register.proof(host) and all(not (host.stage/p).exists() for p in (
             "Saves","Backups","ShardfolkState")), "compiler-scope")
        print("Release image",meta["exe"],proof)


def run(host, args):
    need(__debug__ and sys.argv[1:] == command(args.cold) and host.git("rev-parse", "HEAD:Data") == image.RECOVERY.tree,
         "qualification-arguments")
    host.preflight()
    if not args.cold:
        return preview(host, args)
    need(not host.git("status", "--porcelain") and re.fullmatch("[0-9a-f]{64}", REGISTER), "unregistered")
    return operate(host, args)

def stage(host, cut, meta):
    import check_world_session
    trial = host.stage
    need(trial.parent == store.ROOT and trial.name.startswith("Check-" + LABEL + "-") and
         trial != work.SHARD and not store.present(trial/work.COHORT_NAME), "private-comparison")
    origin = check_world_session.base()
    defaults = {"Data/Shardfolk/" + s + ".cfg" for s in work.CONFIG}
    need({k for k, v in origin.items() if cut["files"][k] != v} == defaults, "default-config")
    for area_name in store.AREAS:
        path = trial/area_name
        if area_name in ("Data/Shardfolk","Info"):
            need({x.relative_to(trial).as_posix():sha(store.observe(x)) for x in path.iterdir()} ==
                 {k:v for k,v in origin.items() if k.startswith(area_name+"/")}, "base-only")
        else:
            need(not store.present(path),"nonempty-stage")
    store.fresh(trial/work.COHORT_NAME,work.origin_index())
    for key in cut["dirs"]:
        store.valid_name(key)
        folder = host.safe(trial/key)
        folder.mkdir(exist_ok=True)
        store.checked(folder,True)
    for key,digest in cut["files"].items():
        if key in origin and key not in defaults:
            continue
        store.valid_name(key)
        path = host.safe(trial/key)
        if key in defaults:
            path.rename(host.safe(trial/("stock-" + path.name)))
        store.fresh(path, store.unpack(digest))
    need(work.identify(trial) == (cut["dirs"],cut["files"]) and
         store.observe(trial/work.COHORT_NAME) == work.origin_index() and
         host.verify_pair()["sequence"] == N and host.verify_pair(True)["sequence"] == N-1, "unmatched-stage")
    meta["restored"] = store.describe(cut)
    meta["pairBefore"] = store.validate(cut)
    meta["settingsDelta"] = {k:[origin[k],cut["files"][k]] for k in sorted(defaults)}


def capture(host, boot):
    folder = host.safe(host.stage/("_lw" + str(boot["index"])))
    output = boot["closed"] = {}
    for name in ("growth","visitors","onward","locality","forms"):
        output[name] = live.rows(folder,name)
    need(len(output["locality"])<=512 and len(output["forms"])==4 and len(output["growth"])==2 and
         all(row.split("\t")[0] in ("position","thought") for row in output["visitors"]) and
         all(row.split("\t")[0] in ("person","roster","links","published") for row in output["onward"]),
         "unexpected-evidence")
    if boot["index"] == 0:
        marks = [r.split("\t")[1:] for r in output["onward"] if r.startswith("published\t")]
        need(len(marks)==SAVES and all(v[3:]==["5","1"] for v in marks), "retirement")
        return [[row[0],row[1].lower(),row[2].lower()] for row in marks]
    need(not any(row.startswith("published\t") for row in output["onward"]), "cold-write")


def retained(host, cut, marks):
    import xml.etree.ElementTree as ET
    dirs, files = work.identify(host.stage)
    branch = dict(number=N+SAVES, marks=cut["marks"]+marks, dirs=dirs, files=files,
                  legacy=cut["legacy"],world=cut["world"], parent=store.name(cut))
    active = store.validate(branch)
    store.successor(cut,branch)
    need(store.subset(files,"Data/Shardfolk") == store.subset(cut["files"],"Data/Shardfolk") and
         all(files[k]==cut["files"][k] for k in ("Info/settings.xml","Info/colors.set")), "settings")
    seen = {}
    for path,digest in files.items():
        if not path.endswith("/profiles.xml"):
            continue
        key = path.split("/")[-2]
        need(seen.setdefault(key,digest) == digest, "ambiguous-profile")
        raw = store.observe(host.safe(host.stage/path))
        need(sha(raw)==digest and len(raw)<=64*host.MiB and b"<!DOCTYPE" not in raw and b"\0" not in raw,
             "profile")
        root = ET.fromstring(raw.decode("utf-8-sig"))
        fields = dict(Version="0",Sequence=str(int(key[:16])),WorldKey=cut["world"],Generation=key[17:])
        need(root.tag=="ResidentState" and all(len(root.findall(k))==1 and root.findtext(k)==v
                                               for k,v in fields.items()),"profile-world")
    need(sorted(seen)==[r[0] for r in marks[-8:]],"profile-chain")
    return dict(files=files, dirs=dirs, active=sha(encode(active)), world=cut["world"])


def serve(host, args, meta, parent, used):
    import check_qualified
    env = host.prepare(meta,args)
    need(meta["registryProof"]["inputs"] == REGISTER and meta["candidate"] == image.RECOVERY.archive and
         host.sha(host.stage/image.PROGRAM)==image.SHA and meta["testPolicy"]=="M4-95", "wrong-release")
    stage(host, parent, meta)
    size = host.usage([host.stage])
    room = 6*host.GiB - used - size - 600*host.MiB
    need(room > 2*meta["installed"]["capacity"][-1], "comparison-space")
    meta["stageBytes"] = size
    env.update(LW_BUDGET=str(room), LW_PROJECTED="1", LW_TARGET="400", LW_BASE=str(N),
               LW_PARENT=parent["marks"][-1][0])
    host.space()
    peer_visit.provision(env)
    try:
        try:
            host.launch(meta,args,env,0,True)
        finally:
            for seat in peer_visit.ROLES:
                env.pop("LW_SEAT_" + seat, None)
        host.available(host.port)
        host.space()
        marks = capture(host,meta["boots"][0])
        meta["after"] = retained(host,parent,marks)
        need(used+host.usage([host.stage])+600*host.MiB < 6*host.GiB,"cold-space")
        env.update(LW_BASE=str(N+SAVES),LW_PARENT=marks[-1][0])
        host.launch(meta,args,env,1,False)
        host.available(host.port)
        capture(host,meta["boots"][1])
        meta["cold"] = client_load.files(host)
        need(store.validate(dict(files=meta["after"]["files"],dirs=meta["after"]["dirs"],
              marks=parent["marks"]+marks,legacy=parent["legacy"],number=N+SAVES,world=parent["world"])) ==
             meta["cold"], "cold-files")
    finally:
        peer_visit.clear(env)
    meta["observedBytes"] = host.usage([host.stage])
    meta["outcome"] = check_qualified.verify(meta)
    print("Measured", meta["outcome"]["warm"], flush=True)


def operate(host, args):
    with store.exclusive(), host.exclusive(full=True) as other:
        target = host.scratch/(LABEL + ".json")
        need(not any(store.present(k) for k in (target, target.with_suffix(".json.gz"),
             host.root/"docs/living-world/evidence"/(LABEL + ".json.gz"))) and
             not list(store.ROOT.glob("Check-*")), "unreconciled-visit")
        first = store.current(full=True)
        need(first and first["number"] == N and first["origin"] == "lw453" and
             sha(encode(first)) == PARENT, "checkpoint-advanced")
        parent = gzip.decompress(store.observe(host.root/"docs/living-world/evidence/lw453.json.gz"))
        need(sha(parent)==VISIT and json.loads(parent)["checkpoint"]==store.describe(first),"source-visit")
        ready = world_ready.installed(host,first,other)
        need(ready["installation"] == json.loads(parent)["installation"] and
             ready["ledger"] == json.loads(parent)["closingBills"]["pin"], "installation")
        meta = dict(args=vars(args),helperPins=host.pins, runner=host.sha(Path(host.__file__)),
                    start=host.utc(), installed=ready, boots=[], success=False)
        old = host.stage
        try:
            meta["listenerPreflight"] = check_lab_listener.check(host)
            with tempfile.TemporaryDirectory(prefix="Check-"+LABEL+"-",dir=store.ROOT) as temp:
                branch = Path(temp)
                store.checked(branch, True)
                need(branch.parent==store.ROOT and branch!=work.SHARD,"destination")
                try:
                    host.stage = branch
                    print("Private growth comparison from the newest checkpoint",N,flush=True)
                    serve(host,args,meta,first,other)
                except Exception:
                    # Only phase, exception type and method name. Local logs can contain account data.
                    log = host.safe(branch/"Data/Logs/Console.log")
                    if log.is_file():
                        output = store.observe(log).decode("utf-8-sig",errors="replace")
                        meta["failureSites"] = dict(
                            classes=sorted(set(re.findall(r"\b(?:[A-Za-z]+\.)*[A-Za-z]+Exception\b",output)))[:10],
                            calls=re.findall(r"^\s+at ((?:LW|Server)\.[A-Za-z0-9.<>_]{1,120})\(",output,re.M)[:12],
                            markers={key:output.count(key) for key in ("Scripts:","Listening:","Exiting","ERROR","Failed")})
                    raise
                finally:
                    host.stage = old
            need(not store.present(branch), "stage-remains")
            meta["retired"] = True
            meta["success"] = True
        except Exception as exc:
            meta["failure"] = type(exc).__name__
            if isinstance(exc, RuntimeError) and re.fullmatch("[a-zA-Z0-9 -]{1,80}",str(exc)):
                meta["stop"] = str(exc)
            raise
        finally:
            meta["parentUnchanged"] = False
            try:
                host.available(host.port)
                work.same(work.SHARD,first)
                need(first==store.current(full=True) and ready["installation"]==sha(store.observe(work.ENTRY)),
                     "parent-changed")
                meta["parentUnchanged"] = True
            finally:
                meta["success"] &= meta["parentUnchanged"]
                meta["end"] = host.utc()
                store.fresh(target,encode(meta))
    print("Released temporary stage and port. Original checkpoint preserved.", flush=True)
