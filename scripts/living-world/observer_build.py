"""Compile the unsaved observer in the disposable lab. No launcher, no trial mode."""
import hashlib
from pathlib import Path
import re
from types import SimpleNamespace
import zipfile

import lab
import machine
import register
import owner_world
import settings
from lab import require

TREE = "d57a984620bc41bd109fc85e6642931a39965a84"
BASE = "1621943dc5dbe40244903b55e58a98a670060b8d"
COMPILER = Path(r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe")
COMPILER_PIN = "9e1257ca87282caebce4a04894a51c594a0453b287cd199c0c8e8bb3b0d6a19f"
SYSTEM = "Data/System/Source/"
NETWORK = SYSTEM + "Network/"
CUSTOM = lab.SCRIPT + "Custom/Shardfolk/"
MISC = lab.SCRIPT + "System/Misc/"

# ActorRoutine is shared by the resident roster and ordinary AI_Citizen NPCs.
# A sector may deactivate before RunRound removes its citizen. Count that slot
# until native removal. No saved citizen identifier leaves the main thread.
WAITING_CENSUS = """internal static string ObserverCensus(out int residents, out int total)
        {
            string ids = "";
            int active = 0, inactive = 0;
            total = Waiting.Count;
            ObserverIO.Check(total == Entries.Count && total <= World.Mobiles.Count, "waiting-size");
            for (LinkedListNode<Entry> node = Waiting.First; node != null; node = node.Next)
            {
                Entry entry = node.Value;
                Entry registered;
                ObserverIO.Check(entry != null && entry.Slot == node && entry.Actor != null &&
                    Entries.TryGetValue(entry.Actor, out registered) && registered == entry &&
                    Object.ReferenceEquals(World.FindMobile(entry.Actor.Serial), entry.Actor), "waiting-binding");
                Mobile m = entry.Actor;
                if (m is ResidentMobile)
                {
                    string key = LW.Session.Key(m, "waiting-resident");
                    ObserverIO.Check(ids.Length < 4 && !ids.Contains(key), "waiting-duplicate");
                    ids += key;
                }
                else
                {
                    ObserverIO.Check(OwnsRoutine(m), "waiting-citizen");
                    if (m.Map.GetSector(m).Active)
                        ++active;
                    else
                        ++inactive;
                }
            }
            residents = ids.Length;
            ObserverIO.Check(residents + active + inactive == total, "waiting-count");
            return String.Join(":", ids, active, inactive, total);
        }

        """

# Additional fields live only in the disposable source archive. Count FIFO entries
# under their native locks. A partial gram is one object, not 512 bytes delivered.
GRAMS = """
        private long issued, consumed, discarded;
        private void ReleaseObserved(Gram next, bool drop)
        {
            ObserverIO.Check(next.ObserverId == consumed + discarded + 1, "gram-order");
            ObserverIO.Check(ObserverIO.Now - next.ObserverAt < 20000, "gram-release");
            if (drop) ++discarded;
            else ++consumed;
            next.Release();
        }

        internal void Observe(long now, long[] totals)
        {
            long count = _pending.Count + (_buffered == null ? 0 : 1);
            ObserverIO.Check(issued == count + consumed + discarded, "gram-count");
            Gram first = _pending.Count > 0 ? _pending.Peek() : _buffered;
            if (first != null)
                ObserverIO.Check(first.ObserverId == consumed + discarded + 1 &&
                    now - first.ObserverAt < 20000, "gram-deadline");
            if (totals != null)
            {
                totals[0] += count;
                totals[4] += issued;
                totals[5] += consumed;
                totals[8] += discarded;
            }
        }
"""

QUEUES = """
        private long enteredView, drainedView, droppedView;
        internal static int ObservedDisposals { get { return m_Disposed.Count; } }

        internal void ObserveQueues(long[] totals)
        {
            long now = ObserverIO.Now;
            lock (m_WorldSendLock)
            {
                int count = m_WorldSendQueue == null ? 0 : m_WorldSendQueue.Count;
                ObserverIO.Check(enteredView == count + drainedView + droppedView, "view-count");
                if (count > 0)
                {
                    WorldSendEntry first = m_WorldSendQueue.Peek();
                    ObserverIO.Check(first.ObserverId == drainedView + droppedView + 1 &&
                        now - first.ObserverAt < 20000, "view-deadline");
                }
                if (totals != null)
                {
                    totals[1] += count;
                    totals[2] += m_WorldSendTimer == null ? 0 : 1;
                    totals[3] += m_DrainingWorldSend ? 1 : 0;
                    totals[6] += enteredView;
                    totals[7] += drainedView;
                    totals[9] += droppedView;
                }
            }
            lock (m_SendQueue)
                m_SendQueue.Observe(now, totals);
        }
"""


def rewrite(meta, path, changes, *, tail=""):
    target = lab.safe(lab.stage / path)
    data = target.read_text("utf-8-sig")
    original = lab.sha(target)
    for old, new in changes:
        require(data.count(old) == 1, "Observer site changed " + path + " / " + old[:60])
        data = data.replace(old, new)
    lab.atomic(target, (data + tail).encode("utf-8-sig"))
    meta["hooks"][path] = [original, lab.sha(target)]


# Keep the installed provider's formatting, options and warning semantics.
# This separate page identifies the interval of the call, never a helper's parent.
PROVIDER_CALL = "CompilerResults results = provider.CompileAssemblyFromFile(parms, files);"
PROVIDER_MARKS = r'''CompilerResults results;
                using (System.IO.MemoryMappedFiles.MemoryMappedFile page = System.IO.MemoryMappedFiles.MemoryMappedFile.OpenExisting(
                    @"Local\LivingWorld-provider-" + Environment.GetEnvironmentVariable("LW_VISIT"),
                    System.IO.MemoryMappedFiles.MemoryMappedFileRights.ReadWrite))
                using (System.IO.MemoryMappedFiles.MemoryMappedViewAccessor mark = page.CreateViewAccessor(
                    0, 17, System.IO.MemoryMappedFiles.MemoryMappedFileAccess.ReadWrite))
                {
                    using (Process self = Process.GetCurrentProcess())
                    {
                        ObserverIO.Check(mark.ReadInt64(0) == self.Id &&
                            mark.ReadInt64(8) == self.StartTime.ToUniversalTime().ToFileTimeUtc() &&
                            mark.ReadByte(16) == 0, "provider-binding");
                    }
                    mark.Write(16, (byte)1);
                    results = compiler.Compile(provider, parms, files);
                    mark.Write(16, (byte)2);
                }'''


def core(meta, private=None):
    io = (lab.here / "ObserverCore.cs.txt").read_text("utf-8-sig")
    if private:
        io = io[:io.index("        private static readonly Dictionary<long, Operation>")] + (
            lab.here / "AdminSockets.cs.txt").read_text("utf-8-sig")
    else:
        io = io.replace("public static Action<Mobile, int> Interaction;",
                        "public static Action<Mobile, int> Interaction;\n        public static Func<Mobile, Item, bool> TravelItem;")
    rewrite(meta, SYSTEM+"Main.cs", [
        ('new FileLogger("Data/Logs/Console.log")', 'TextWriter.Null'),
        ('Process.Start(ExePath, Arguments);', 'ObserverIO.Stop("restart");')
    ], tail=io)
    rewrite(meta, SYSTEM+"Commands.cs", [
        ('CommandEntry entry = null;\n                m_Entries.TryGetValue(command, out entry);',
         '''if (ObserverIO.MayUse == null || !ObserverIO.MayUse(from, command, args))
                    return true;
                CommandEntry entry = null;
                m_Entries.TryGetValue(command, out entry);''')])
    entry = 'public static void Save(bool message, bool permitBackgroundWrite)\n        {'
    rewrite(meta, SYSTEM+"World.cs", [(entry, entry + '\n            ObserverIO.Stop("save-attempt");')])
    hooks = []
    for i, handler in enumerate(("AttackReq", "LiftReq", "DropReq", "DropReq6017", "TargetResponse",
                                 "DisplayGumpResponse", "UseReq", "ContextMenuResponse")):
        head = f"public static void {handler}(NetState state, PacketReader pvSrc)\n        {{"
        hooks.append((head, head + f"\n            ObserverIO.Interaction(state.Mobile, {i});"))
    if private:
        private.packets(meta, hooks)
    else:
        read_only(meta, hooks)
    services(meta, private)


def read_only(meta, hooks):
    # Owner can explore. Do not open an imported mobile, mailbox, readable book,
    # raffle management context or staff editor, even via a non-command packet.
    for handler in ("ContextMenuRequest", "ContextMenuResponse", "AttackReq", "Edit",
                    "RenameRequest", "ProfileReq"):
        head = f"public static void {handler}(NetState state, PacketReader pvSrc)\n        {{"
        if handler in ("ContextMenuResponse", "AttackReq"):
            head += f"\n            ObserverIO.Interaction(state.Mobile, {7 if handler == 'ContextMenuResponse' else 0});"
        hooks.append((head, head+'\n            if (state != null) return;'))
    hooks.extend([
        ("from.Use(item);", "if (ObserverIO.TravelItem != null && ObserverIO.TravelItem(from, item)) from.Use(item);"),
        ("from.Use(m);", "if (m == from) from.OnPaperdollRequest();")])
    rewrite(meta, NETWORK+"PacketHandlers.cs", hooks)
    rewrite(meta, NETWORK+"Packets.cs", [
        ("m_Stream.Write(beheld.CanBeRenamedBy(beholder));", "m_Stream.Write(false);"),
        ("m_Stream.Write(m.CanBeRenamedBy(m));", "m_Stream.Write(false);")])
    rewrite(meta, SYSTEM+"Mobile.cs", [
        ("public bool SendGump(Gump g, bool throwOnOffline)\n        {",
         '''public bool SendGump(Gump g, bool throwOnOffline)
        {
            if (m_NetState != null && g != null && g.GetType().FullName != "Server.Gumps.GoGump" &&
                g.GetType().FullName != "Server.Items.MoongateGump" &&
                g.GetType().FullName != "Server.Items.MoongateConfirmGump")
                return false;'''),
        ("rejected = true;\n            reject = LRReason.Inspecific;",
         '''rejected = true;
            reject = LRReason.Inspecific;
            if (m_NetState != null)
            {
                SendLiftRejection(m_NetState, null, reject);
                return;
            }''')])


def services(meta, private=None):
    trace = (lab.stage / NETWORK / "PacketReader.cs").read_text("utf-8-sig")
    body = trace[trace.index("public void Trace(NetState state)"):trace.index("public int Seek(")]
    require("Utility.FormatBuffer(" in body, "packet trace site")
    rewrite(meta, NETWORK+"PacketReader.cs", [(body, "public void Trace(NetState state) { }\n\n        ")])
    rewrite(meta, NETWORK+"Listener.cs", [
        ('m_Listener = Bind(ipep);', 'm_Listener = Bind(ipep);\n            ObserverIO.Bound(m_Listener, ipep);'),
        ('m_Listener.BeginAccept(', 'ObserverIO.Accept(m_Listener, '),
        ('listener.BeginAccept(m_OnAccept, listener);',
         'if (!ObserverIO.Freeze) ObserverIO.Accept(listener, m_OnAccept, listener);'),
        ('listener.EndAccept(asyncResult)', 'ObserverIO.Accepted(listener, asyncResult)'),
        ('if (VerifySocket(accepted))', 'if (!ObserverIO.Freeze && VerifySocket(accepted))'),
        ('public Socket[] Slice()', '''internal int ObservedPending
        {
            get { lock (m_AcceptedSyncRoot) return m_Accepted.Count; }
        }

        public Socket[] Slice()'''),
        ('socket.Close();\n            }\n            catch (SocketException ex)',
         'ObserverIO.Close(socket);\n                ObserverIO.Stop("rejected-socket");\n            }\n            catch (SocketException ex)'),
        ('socket.Close();', 'ObserverIO.Close(socket);')])
    rewrite(meta, NETWORK+"MessagePump.cs", [
        ('private void CheckListener()', '''internal int ObservedPending
        {
            get { lock (this) return m_Queue.Count + m_WorkingQueue.Count + m_Throttled.Count; }
        }

        private void CheckListener()'''),
        ('NetState ns = new NetState(accepted[i], this);',
         '''ObserverIO.Check(!ObserverIO.Freeze && !ObserverIO.Entered, "entry-closed");
                    NetState ns = new NetState(accepted[i], this);
                    ObserverIO.Admit(accepted[i], ns);''')])
    if private:
        private.netstate(meta)
        return
    rewrite(meta, NETWORK+"NetState.cs", [
        ('queued = ThreadPool.QueueUserWorkItem(WriteWorldSendDiagnostic, message);',
         '// No background file writer in the disposable observer. The finally branch clears the latch.'),
        ('m_Socket.BeginReceive(', 'ObserverIO.Receive(m_Socket, '),
        ('int byteCount = s.EndReceive(', 'int byteCount = ObserverIO.Received(s, '),
        ('int bytes = s.EndSend(', 'int bytes = ObserverIO.Sent(s, '),
        ('m_Socket.BeginSend(\n                            gram.Buffer', 'ObserverIO.Send(m_Socket,\n                            gram.Buffer'),
        ('s.BeginSend(gram.Buffer', 'ObserverIO.Send(s, gram.Buffer'),
        ('m_Socket.BeginSend(', 'ObserverIO.Send(m_Socket, '),
        ('m_Socket.Close();', 'ObserverIO.Close(m_Socket);'),
        ('m_Instances.Remove(ns);', 'm_Instances.Remove(ns);\n                ObserverIO.Retired(ns);'),
        ('private sealed class WorldSendEntry\n        {',
         QUEUES + '\n        private sealed class WorldSendEntry\n        {\n            public long ObserverId, ObserverAt;'),
        ('m_WorldSendQueue.Enqueue(entry);',
         '''entry.ObserverId = checked(++enteredView);
            entry.ObserverAt = ObserverIO.Now;
            m_WorldSendQueue.Enqueue(entry);'''),
        ('entry = m_WorldSendQueue.Dequeue();',
         '''entry = m_WorldSendQueue.Dequeue();
                        ObserverIO.Check(entry.ObserverId == ++drainedView + droppedView, "view-order");
                        ObserverIO.Check(ObserverIO.Now - entry.ObserverAt < 20000, "view-release");'''),
        ('m_WorldSendQueue = null;', '''if (m_WorldSendQueue != null)
                {
                    foreach (WorldSendEntry removed in m_WorldSendQueue)
                        ObserverIO.Check(removed.ObserverId == drainedView + ++droppedView &&
                            ObserverIO.Now - removed.ObserverAt < 20000, "view-discard");
                }
                m_WorldSendQueue = null;''')])
    rewrite(meta, NETWORK+"SendQueue.cs", [
        ('private byte[] _buffer;', 'internal long ObserverId, ObserverAt;\n            private byte[] _buffer;'),
        ('private Queue<Gram> _pending;', GRAMS + '\n        private Queue<Gram> _pending;'),
        ('_buffered = Gram.Acquire();', '''_buffered = Gram.Acquire();
                    _buffered.ObserverId = checked(++issued);
                    _buffered.ObserverAt = ObserverIO.Now;'''),
        ('_pending.Dequeue().Release();\n\n', 'ReleaseObserved(_pending.Dequeue(), false);\n\n'),
        ('''if (_buffered != null)
            {
                _buffered.Release();
                _buffered = null;
            }

            while (_pending.Count > 0)
            {
                _pending.Dequeue().Release();
            }''', '''while (_pending.Count > 0)
                ReleaseObserved(_pending.Dequeue(), true);
            if (_buffered != null)
            {
                ReleaseObserved(_buffered, true);
                _buffered = null;
            }''')])


def scripts(meta):
    # No registration through global launchers. Remove the timers, crash report,
    # conversion, command logging and interactive shutdown path before initialization.
    for path in (MISC+"AutoRestart.cs", MISC+"CrashGuard.cs", MISC+"Console.cs",
                 lab.SCRIPT+"System/Commands/ConvertPlayers.cs", lab.SCRIPT+"System/Commands/Logging.cs"):
        changes = [('public static void Initialize()', 'private static void NotRegistered()')]
        if path.endswith("Logging.cs"):
            changes.append(('private static bool m_Enabled = true;', 'private static bool m_Enabled = false;'))
        rewrite(meta, path, changes)
    entry = 'public static void Save(bool permitBackgroundWrite)\n        {'
    rewrite(meta, MISC+"AutoSave.cs", [
        ('new AutoSave().Start();', 'm_SavesEnabled = false;'),
        ('bool m_SavesEnabled = true;', 'bool m_SavesEnabled = false;'),
        (entry, entry + '\n            ObserverIO.Stop("autosave");')])
    rewrite(meta, MISC+"Settings.cs", [('return S_SaveOnCharacterLogout;', 'return false;')])
    rewrite(meta, CUSTOM+"ResidentStats.cs", [
        ('Rows[slot][index] += value;', '''Rows[slot][index] += value;
                if (Object.ReferenceEquals(this, Counts))
                    LW.Session.Total(minute, index, value, Size);''')])
    rewrite(meta, CUSTOM+"DirectReceipts.cs", [
        ('credit.State = "Settled";', '''credit.State = "Settled";
                LW.Session.Direct(buyer, seller, debit, credit, total, tax);''')])
    rewrite(meta, CUSTOM+"CraftWork.cs", [
        ("private sealed class Attempt\n        {", "private sealed class Attempt\n        {\n            internal int BeforeUses;"),
        ("new Attempt { Person = person, Order = order, Site = site,",
         "new Attempt { BeforeUses = order.Tool.UsesRemaining, Person = person, Order = order, Site = site,"),
        ("person.WorkStarts.Add(now.Ticks);", "person.WorkStarts.Add(now.Ticks);\n                LW.Session.Craft(body, -1);"),
        ("Item stock = attempt.Order.Stock;\n            if (attempt.Order.Stocking && attempt.Report == null)",
         """LW.Session.Craft(body, Math.Max(0, attempt.BeforeUses - attempt.Order.Tool.UsesRemaining));
            Item stock = attempt.Order.Stock;
            if (attempt.Order.Stocking && attempt.Report == null)""")])
    # Read the actual holders at each sample, preserving the three native queue lengths.
    entry = "private sealed class Entry"
    rewrite(meta, CUSTOM+"ActorRoutine.cs", [(entry, WAITING_CENSUS+entry)])
    for service, marker, owner, collection, label in (
            ("ResidentTravel", "private sealed class Trip", "entry.Traveler", "Pending", "route"),
            ("StandingSpots", "private sealed class Lease", "entry", "Claims.Keys", "lease")):
        hook = f'''internal static string ObserverCensus()
        {{
            string list = "";
            foreach ({'ResidentMobile' if owner == 'entry' else marker.split()[-1]} entry in {collection})
                list += LW.Session.Key({owner}, "{label}-holder");
            ObserverIO.Check(list.Length == {collection}.Count && list.Length <= 4, "{label}-count");
            return list;
        }}

        '''
        rewrite(meta, CUSTOM+service+".cs", [(marker, hook+marker)])
    lab.install(meta, "WatchBritain")
    lab.install(meta, "ObserverStation")
    lab.install(meta, "ObserverEnvelope")
    path = lab.SCRIPT + "LWWatchBritain.cs"
    text = (lab.stage / path).read_text("utf-8-sig")
    messages = re.findall(r'File.AppendAllText\("_lw/watching.tsv",.*?;', text, re.S)
    require(len(messages) == 4, "Unexpected setup diagnostics")
    rewrite(meta, path, [(m, "") for m in messages] + [
        ("private static readonly ResidentMobile[] Bodies", "internal static readonly ResidentMobile[] Bodies"),
        ("private static PlayerMobile Guest;", "internal static PlayerMobile Guest;"),
        ("private static readonly string[] Trades", "internal static readonly string[] Trades"),
        ("World.CheckSaveAllowed += delegate { return false; };",
         'World.CheckSaveAllowed += delegate { ObserverIO.Stop("pre-write"); return false; };'),
        ('Need(e.Mobile == Guest, "exit");', 'Need(e.Mobile == Guest, "exit");\n                Session.Disconnect();'),
        ('Need(!ResidentRegistry.Paused, "resume");',
         '''Need(!ResidentRegistry.Paused, "resume");
            Session.Login();
            Guest.SendMessage(1153, "When finished type [ObserveClose then immediately close ClassicUO.");''')])
    for name in ("WatchBritain", "ObserverStation", "ObserverEnvelope"):
        meta["probes"][name] = lab.sha(lab.stage/lab.SCRIPT/("LW"+name+".cs"))


def references():
    cfg = lab.safe(lab.stage / "Data/System/CFG/Assemblies.cfg")
    names = cfg.read_text("utf-8-sig").splitlines()
    require(names == (lab.root / cfg.relative_to(lab.stage)).read_text("utf-8-sig").splitlines()
            and "System.Core.dll" not in names and len(names) == 9
            and all(re.fullmatch(r"[A-Za-z0-9.]+\.dll", name) for name in names), "Unexpected script references")
    return names


def compiler_source(paths, names, *, admin=False):
    # This digest covers membership only. ScriptCompiler still supplies the actual ordered file list.
    # The manual profile has one native admission overlay in place of two
    # synthetic visitor / placeholder slot scripts.
    expected = 6772 if admin else 6773
    require(lab.sha(COMPILER) == COMPILER_PIN and len(paths) == len(set(paths)) == expected, "Compiler inputs")
    digest = hashlib.sha256("\n".join(sorted(paths)).encode("utf-8")).hexdigest()
    source = (lab.here/"ObserverCompiler.cs.txt").read_text("utf-8-sig")
    for key, value in (("CSC", COMPILER_PIN), ("NAMES", digest),
                       ("REFERENCES", ", ".join('"'+name+'"' for name in names))):
        marker = "@@"+key+"@@"
        require(source.count(marker) == 1, "Compiler template")
        source = source.replace(marker, value)
    return source


def runtime_compiler(meta, private=None):
    folder = lab.stage/lab.SCRIPT
    paths = [lab.safe(p).relative_to(folder).as_posix() for p in folder.rglob("*.cs")]
    provider = "using (CSharpCodeProvider provider = new CSharpCodeProvider())"
    load = "assembly = results.CompiledAssembly;"
    rewrite(meta, SYSTEM+"ScriptCompiler.cs", [
        (provider, provider+"\n            using (ObserverCompiler compiler = new ObserverCompiler())"),
        (PROVIDER_CALL, private.provider(PROVIDER_MARKS) if private else PROVIDER_MARKS),
        (load, load+"\n                compiler.Verify(assembly);")
    ], tail="\n"+compiler_source(paths, references(), admin=private is not None))


def script_check(meta, env):
    names = references()
    files = sorted((lab.stage/lab.SCRIPT).rglob("*.cs"))
    require(len(files) == meta["registryProof"]["files"], "Script set")
    rsp = lab.safe(lab.stage / "observer.rsp")
    arguments = ["/nologo", "/target:library", "/define:Framework_2_0", "/out:observer-check.bin"]
    arguments += ["/reference:"+name for name in names+["System.Core.dll", "ConficturaServer.exe"]]
    arguments += ['"'+str(lab.safe(path).relative_to(lab.stage))+'"' for path in files]
    lab.atomic(rsp, ("\n".join(arguments)+"\n").encode("utf-8-sig"))
    lab.command([str(COMPILER), "/noconfig", "@observer.rsp"], "observer-check.log", env)
    meta["scriptCheck"] = dict(compiler=lab.sha(COMPILER), input=lab.sha(rsp), scripts=len(files),
                               output=lab.sha(lab.stage/"observer-check.bin"))


def fixed():
    require(lab.git("rev-parse", "HEAD:Data") == TREE and
            lab.git("merge-base", "HEAD", BASE) == BASE and not lab.git("status", "--porcelain", "--", "Data"),
            "Observer requires the reviewed game snapshot")


def prepare(private=None):
    fixed()
    root = lab.stage
    require(root.parent == lab.scratch and root.resolve() == root and not list(root.iterdir()), "Nonempty stage")
    args = SimpleNamespace(source="HEAD", cpu="six", arch="x86", other_reader=False,
                           color_audit=None, reuse_register=None, keep_register=False)
    meta = dict(source=lab.git("rev-parse", "HEAD"), dataTree=TREE, args=vars(args), hooks={}, probes={})
    archive = lab.safe(root / "observer.zip")
    lab.git("archive", "--format=zip", "-0", "-o", str(archive), meta["source"], "Data", lab.register,
            lab.inventory, "*.dll", "Spawns", settings.document, settings.marker)
    with zipfile.ZipFile(archive) as stream:
        for name in stream.namelist():
            require(not Path(name).anchor and ".." not in Path(name).parts and not
                    {"saves", "logs", "backups", "accounts.xml"}.intersection(name.lower().split("/")),
                    "Unexpected archive entry")
        stream.extractall(root)
    archive.unlink()
    meta["truth"] = lab.truth(root)
    settings.install(lab, meta)
    logs = lab.safe(root / MISC / "Logs.cs")
    lab.atomic(logs, logs.read_bytes().replace(b"\r\n", b"\n"))
    meta["changes"] = lab.isolate(root, lab.port)
    lab.safe(root / "_lw").mkdir()
    env = lab.environment(root)
    machine.profile(lab, args, meta)
    core(meta, private)
    scripts(meta)
    if private:
        owner_world.isolate(meta, rewrite, staff_toolbar=True)
        private.install(meta)
    else:
        owner_world.install(meta, rewrite)
    runtime_compiler(meta, private)
    if private:
        private.compiler(meta)
    machine.build(lab, args, meta, env)
    meta["registryProof"] = register.proof(lab)
    script_check(meta, env)
    register.install(lab, args, meta, env)
    require(register.proof(lab)["inputs"] == meta["registryProof"]["inputs"], "Changed script surface")
    return meta
