"""Staged-only Admin entry on the pinned full world. Never stages the identity file."""
import lab
from observer_build import CUSTOM, MISC, NETWORK, SYSTEM, rewrite
from owner_world import ENVELOPE

# Recorded public approaches in Britain, Sosaria. Only the registrar uses these
# anchors. The native Create operation still finds and verifies the actual home.
BRITAIN = (
    ("Adventurer", 2972, 1010, 0),  # weaponsmith
    ("Mage",       2971,  949, 0),  # magic shop
    ("Miner",      2942, 1020, 0),  # west district
    ("blacksmith", 2975, 1024, 0),
    ("tinker",     2989, 1096, 5),
    ("tailor",     3035, 1099, 0),
    ("carpenter",  3040, 1048, 5),
    ("Woodcutter", 3022, 1015, 5),  # shipwright
    ("Merchant",   3006, 1107, 0),  # provisioner
    ("Socialite",  2967,  927, 0),  # inn
    ("bowyer",     2971, 1039, 5),
)
ROLES = tuple(row[0] for row in BRITAIN)
FRAMES = 128
ACTIVITY = 20 + 5*len(ROLES) + 2


def span(path, begin, end):
    text = lab.safe(lab.stage / path).read_text("utf-8-sig")
    start = text.index(begin)
    return text[start:text.index(end, start)]


def provider(text):
    # Named kernel objects occupy a different namespace in an AppContainer.
    lab.require(text.count("0, 17, System.IO.MemoryMappedFiles.") == 1 and
                text.count("mark.Write(16, (byte)2);") == 1, "Provider publication")
    text = text.replace("0, 17, System.IO.MemoryMappedFiles.", "0, 384, System.IO.MemoryMappedFiles.")
    text = text.replace("mark.Write(16, (byte)2);", '''if (compiler.Product != null)
                        mark.WriteArray(256, Encoding.ASCII.GetBytes(compiler.Product), 0, 128);
                    mark.Write(16, (byte)2);''')
    start = text.index("using (System.IO.MemoryMappedFiles.MemoryMappedFile page")
    end = text.index("using (System.IO.MemoryMappedFiles.MemoryMappedViewAccessor")
    return text[:start] + '''using (System.IO.FileStream input = new System.IO.FileStream(
                    "_lw/provider", System.IO.FileMode.Open, System.IO.FileAccess.ReadWrite, System.IO.FileShare.ReadWrite))
                using (System.IO.MemoryMappedFiles.MemoryMappedFile page =
                    System.IO.MemoryMappedFiles.MemoryMappedFile.CreateFromFile(input, null, 4096,
                    System.IO.MemoryMappedFiles.MemoryMappedFileAccess.ReadWrite, HandleInheritability.None, true))
                ''' + text[end:]


def packets(meta, hooks):
    start = "public static void Main(string[] args)\n        {"
    phases = (('ScriptCompiler.Invoke("Configure");', "Configure"), ("Region.Load();", "Regions"),
              ("World.Load();", "Deserialize"), ('ScriptCompiler.Invoke("Initialize");', "Initialize"),
              ("MessagePump messagePump = new MessagePump();", "Pump"), ("timerThread.Start();", "Maps"),
              ("NetState.Initialize();", "Network"), ("EventSink.InvokeServerStarted();", "Started"))
    crash = 'Console.WriteLine(e.IsTerminating ? "Error:" : "Warning:");\n            Console.WriteLine(e.ExceptionObject);'
    rewrite(meta, SYSTEM+"Main.cs", [
        (site, "AdminStartup.Phase = AdminStartup.Step." + phase + ";\n            " +
         ("AdminLink.CheckKey();\n            " if phase == "Configure" else "") + site +
         ("\n            AdminStartup.Phase = AdminStartup.Step.Open;" if phase == "Started" else ""))
        for site, phase in phases] + [
        (start, start + "\n            AdminLink.Begin();"),
        (crash, 'if (e.IsTerminating) AdminStartup.Fail(e.ExceptionObject as Exception);'),],
        tail="".join("\n"+(lab.here/(name+".cs.txt")).read_text("utf-8-sig") for name in ("AdminStartup","AdminLink")))
    rewrite(meta, SYSTEM+"World.cs", [
        ("EventSink.InvokeWorldLoad();", """AdminStartup.Phase = AdminStartup.Step.WorldEvent;
            EventSink.InvokeWorldLoad();
            AdminStartup.Phase = AdminStartup.Step.Totals;""")])
    for name in ("CreateCharacter", "CreateCharacter70160", "DeleteCharacter"):
        signature = "public static void " + name + "(NetState state, PacketReader pvSrc)\n        {"
        hooks.append((signature, signature + "\n            if (state != null) { state.Dispose(); return; }"))
    select = "if (m.NetState != null)\n                        m.NetState.Dispose();\n\n                    NetState.ProcessDisposedQueue();"
    login = "public static void DoLogin(NetState state, Mobile m)\n        {"
    for site, phase in (("EventSink.InvokeAccountLogin(e);", "account"),
                        ("state.Send(new AccountLoginAck(info));", "list"),
                        ("state.Send(new PlayServerAck(si));", "relay"),
                        ("EventSink.InvokeGameLogin(e);", "game"),
                        ("state.CityInfo = e.CityInfo;", "characters")):
        hooks.append((site, 'ObserverIO.Phase("' + phase + '");\n                ' + site))
    hooks.extend([
        ("AccountLogin_ReplyRej(state, e.RejectReason);", """{
                ObserverIO.Phase("refused");
                AccountLogin_ReplyRej(state, e.RejectReason);
            }"""),
        ("state.Account = null;\n                state.Send(new AccountLoginRej(ALRReason.BadComm));",
         """ObserverIO.Phase("list-refused");
                state.Account = null;
                state.Send(new AccountLoginRej(ALRReason.BadComm));"""),
        ("EventSink.InvokeGameLogin(e);", """EventSink.InvokeGameLogin(e);
            if (!e.Accepted)
                ObserverIO.Phase("game-refused");"""),
        (select, """if (ObserverIO.AdmitSlot == null || !ObserverIO.AdmitSlot(state, m, charSlot))
                    {
                        ObserverIO.Phase("slot-refused");
                        state.Dispose();
                        return;
                    }
                    ObserverIO.Phase("selected");
                    """ + select),
        (login, login + """
            if (ObserverIO.EnterSlot == null || !ObserverIO.EnterSlot(state, m))
            {
                state.Dispose();
                return;
            }"""),
        ("else if (m_ClientVerification)", "else if (m_ClientVerification || state != null)")])
    rewrite(meta, NETWORK+"PacketHandlers.cs", hooks)


def netstate(meta):
    # Leave the native APM calls, queues and disposal paths in charge. The
    # flags identify the branch reached, never the contents of a packet.
    rewrite(meta, NETWORK+"NetState.cs", [
        ('queued = ThreadPool.QueueUserWorkItem(WriteWorldSendDiagnostic, message);',
         '// No diagnostic file writer for a private login.'),
        ('m_Socket.Close();', 'ObserverIO.Close(m_Socket);'),
        ('m_Instances.Remove(ns);', 'm_Instances.Remove(ns);\n                ObserverIO.Retired(ns);'),
        ('private static Queue m_Disposed = Queue.Synchronized(new Queue());',
         '''private static Queue m_Disposed = Queue.Synchronized(new Queue());
        internal static int ObservedDisposals { get { return m_Disposed.Count; } }'''),
        ('int byteCount = s.EndReceive(asyncResult);', '''int byteCount = s.EndReceive(asyncResult);
                if (byteCount == 0)
                    ObserverIO.Indicate(s, 1);'''),
        ('''            catch
            {
                Dispose(false);
            }
        }

        private void OnSend(IAsyncResult asyncResult)''', '''            catch
            {
                ObserverIO.Indicate(s, 2);
                Dispose(false);
            }
        }

        private void OnSend(IAsyncResult asyncResult)'''),
        ('''            catch (Exception)
            {
                Dispose(false);
            }
        }

        public static void Pause()''', '''            catch (Exception)
            {
                ObserverIO.Indicate(s, 4);
                Dispose(false);
            }
        }

        public static void Pause()''')])


def accounts(meta):
    path = MISC+"Accounts.cs"
    changes = [
        ("private static bool PasswordCommandEnabled = true;", "private static bool PasswordCommandEnabled = false;"),
        ('string newCryptPassword = Utility.GetText(node["newCryptPassword"], null);',
         '''string newCryptPassword = Utility.GetText(node["newCryptPassword"], null);
            if (String.Equals(m_Username, "Admin", StringComparison.OrdinalIgnoreCase))
                ObserverIO.Check(!String.IsNullOrEmpty(newCryptPassword ?? plainPassword ?? cryptPassword),
                    "admin-authentication-unavailable");'''),
        ('string filePath = Path.Combine("Saves/Accounts", "accounts.xml");\n\n            if (!File.Exists(filePath))',
         '''AdminStartup.Phase = AdminStartup.Step.Input;
            string filePath = "identity/input";
            long start = ObserverIO.Now;
            while (!File.Exists("_lw/provisioned"))
            {
                ObserverIO.Check(ObserverIO.Now - start < 10000, "private-timeout");
                System.Threading.Thread.Sleep(25);
            }
            if (!File.Exists(filePath))'''),
        ("doc.Load(filePath);", """doc.XmlResolver = null;
            using (FileStream input = new FileStream(filePath, FileMode.Open, FileAccess.Read,
                FileShare.Read | FileShare.Delete))
            {
                AdminStartup.Phase = AdminStartup.Step.Read;
                using (XmlReader reader = XmlReader.Create(input, new XmlReaderSettings
                    { DtdProcessing = DtdProcessing.Prohibit, XmlResolver = null }))
                    doc.Load(reader);
                AdminStartup.Phase = AdminStartup.Step.Parsed;
            }"""),
        ("Account acct = new Account(account);", """Account acct = new Account(account);
                    LW.AdminAdmission.Loaded(acct);"""),
        ('Console.WriteLine("Warning: Account instance load failed");\n                }\n            }',
         '''ObserverIO.Stop("private-binding");
                }
            }
            AdminStartup.Phase = AdminStartup.Step.Bound;'''),
        ("public void SetPassword(string plainPassword)", """internal void ForgetPrivateLogin()
        {
            m_PlainPassword = m_CryptPassword = m_NewCryptPassword = null;
        }

        public void SetPassword(string plainPassword)"""),
        ("if (AutoAccountCreation() && un.Trim().Length > 0)", "if (acct != null && AutoAccountCreation())"),
        ("acct.LogAccess(e.State);\n            }",
         "acct.LogAccess(e.State);\n                LW.AdminAdmission.Accepted(e.State, false);\n            }"),
        ("e.CityInfo = StartingCities;", "e.CityInfo = StartingCities;\n                LW.AdminAdmission.Accepted(e.State, true);")]
    for name in ("PlainPassword", "CryptPassword", "NewCryptPassword"):
        changes.append(("get { return m_" + name + "; }", "get { return null; }"))
    restricted = '''
            if (e == null) return;
            e.Accepted = false;
            if (String.IsNullOrEmpty(e.Username) ||
                (e.Username != Environment.GetEnvironmentVariable("SF_NAME_player") &&
                 e.Username != Environment.GetEnvironmentVariable("SF_NAME_player2") &&
                 e.Username != Environment.GetEnvironmentVariable("SF_NAME_owner"))) return;'''
    for step, game in (("Account", "false"), ("Game", "true")):
        sig = "public static void EventSink_" + step + "Login(" + step + "LoginEventArgs e)\n        {"
        changes.append((sig + restricted, sig + """
            if (e == null)
                return;
            e.Accepted = false;
            if (!String.Equals(e.Username, Environment.GetEnvironmentVariable("SF_NAME_owner"),
                    StringComparison.OrdinalIgnoreCase) || !LW.AdminAdmission.Request(e.State, e.Username, """ + game + """))
            {
                ObserverIO.Phase("admission-refused");
                return;
            }
            ObserverIO.Phase("native-check");"""))
    rewrite(meta, path, changes)
    rewrite(meta, lab.SCRIPT+"Custom/Character Swap/CharacterSwap.cs", [
        ('public static void Initialize()', 'private static void NotRegistered()')])
    rewrite(meta, lab.SCRIPT+"Custom/Access Level Stone [2.0]/AccessLevelStone.cs", [
        ('m.SendMessage("AccessLevel changed!");',
         'LW.AdminAdmission.Swapped(m, this);\n                m.SendMessage("AccessLevel changed!");')])
    # The in-world Admin, stats, building and client tools remain. Account and host
    # administration are separate from exercising the game.
    rewrite(meta, lab.SCRIPT+"System/Commands/Gumps/AdminGump.cs", [
        ("from.CloseGump(typeof(AdminGump));", """from.CloseGump(typeof(AdminGump));
            if (pageType.ToString().StartsWith("Account", StringComparison.Ordinal) ||
                pageType.ToString().StartsWith("Firewall", StringComparison.Ordinal) ||
                pageType == AdminGumpPage.Administer_Server || pageType == AdminGumpPage.Administer_Access ||
                pageType == AdminGumpPage.Administer_Access_Lockdown)
            {
                pageType = AdminGumpPage.Information_General;
                listPage = 0;
                list = null;
                state = null;
                notice = "Account and host administration are unavailable on the private copy.";
            }""")])


def completed_timers(meta):
    # The report itself runs *inside* the timer dispatch. Publish the last
    # completed slice, and check each result under the lock before returning.
    rewrite(meta, SYSTEM+"Timer.cs", [
        ("private static int m_QueueCountAtSlice;", """private static int m_QueueCountAtSlice;
        public static int PrivateCarry { get; private set; }
        public static int PrivateCompleted { get; private set; }"""),
        ("""                        prof.Finish();
                    }
                }
            }
        }

        public Timer(TimeSpan delay)""",
         """                        prof.Finish();
                    }
                }
                PrivateCompleted = index;
                PrivateCarry = m_Queue.Count;
                ObserverIO.Check(m_BreakCount == 20000 && PrivateCarry == 0, "timer-carry");
            }
        }

        public Timer(TimeSpan delay)""")])


def station(meta):
    path = lab.SCRIPT+"LWObserverStation.cs"
    configure = span(path, 'string id = Environment.GetEnvironmentVariable("SF_NAME_player");',
                     "ObserverIO.MayUse = Command;")
    commands = span(path, 'case "botlist":', "        private static void Interaction(")
    count = len(ROLES)
    rewrite(meta, path, [
        ("private const int Slots = 32", f"private const int Slots = {FRAMES}"),
        ("Activity = new long[48]", f"Activity = new long[{ACTIVITY}]"),
        ("X = new int[4], Y = new int[4]", "X = new int[WatchBritain.Size], Y = new int[WatchBritain.Size]"),
        ("Seen = new bool[4]", "Seen = new bool[WatchBritain.Size]"),
        ("string[] ids = new string[4];\n            for (int i = 0; i < 4; ++i)",
         "string[] ids = new string[WatchBritain.Size];\n            for (int i = 0; i < ids.Length; ++i)"),
        ("for (int i = 0; i < 4; ++i)\n            {\n                ResidentMobile body =",
         "for (int i = 0; i < WatchBritain.Size; ++i)\n            {\n                ResidentMobile body ="),
        ("ResidentRegistry.Count == 4 && ResidentRegistry.ActiveCount == 4",
         "ResidentRegistry.Count == WatchBritain.Size && ResidentRegistry.ActiveCount == WatchBritain.Size"),
        ('WatchBritain.Start(Account);', 'AdminStartup.Phase = AdminStartup.Step.Residents;\n            WatchBritain.Start(Account);'),
        ('!File.Exists("Saves/Accounts/accounts.xml")', 'Directory.Exists("identity") && !File.Exists("Saves/Accounts/accounts.xml")'),
        (configure, '''Check(Environment.GetEnvironmentVariable("LW_STERILE") == "0" &&
                Environment.GetEnvironmentVariable("LW_LOCKED") == "1" && NetState.Instances.Count == 0,
                "admin-startup");
            Account = AdminAdmission.Bind();
            ObserverIO.Phase = delegate(string stage) { Emit("access", stage); };
            '''),
        ("NetState.Instances.Count <= 1", "NetState.Instances.Count <= (LoginAt == 0 ? 2 : 1)"),
        ('Emit("setup", String.Join(",", ids));', 'Emit("setup", AdminAdmission.Census() + String.Join(",", ids));'),
        ("m.AccessLevel != AccessLevel.GameMaster", "!AdminAdmission.Body(m)"),
        ('case "observeclose":', 'case "testclose":\n                case "observeclose":'),
        (commands, '''case "botdelete": case "botdeletefacet": case "botretirefacet": case "botresetfacet":
                case "backgroundsave": case "bgsave": case "savebg":
                case "save": case "restart": case "shutdown": case "password":
                    m.SendMessage("The private test has a fixed roster, no account edits and no save or restart.");
                    return false;
                case "go": case "tele": case "teleport":
                    ++Activity[11];
                    return true;
                default:
                    ++Activity[10];
                    return true;
            }
        }

        internal static void Stone(bool player)
        {
            ++Activity[player ? 40 : 41];
        }

        private static bool OperatorPause;

        internal static void PauseChanged(bool pause)
        {
            if (LoginAt != 0 && Closing == 0 && OperatorPause != pause)
            {
                OperatorPause = pause;
                Emit("operator", pause ? "1" : "0");
            }
        }

'''),
        ("return id.ToString();", 'return "0123456789A"[id].ToString();'),
        ('Int32.Parse(Key(actor, "craft-holder"))',
         '"0123456789A".IndexOf(Key(actor, "craft-holder"), StringComparison.Ordinal)'),
        ('Int32.Parse(Key(actor, "decision-holder"))',
         '"0123456789A".IndexOf(Key(actor, "decision-holder"), StringComparison.Ordinal)'),
        ("Activity[24 + id]", f"Activity[{20+count} + id]"),
        ("Activity[28 + i]", f"Activity[{20+2*count} + i]"),
        ("Activity[32 + i]", f"Activity[{20+3*count} + i]"),
        ("Activity[36 + i]", f"Activity[{20+4*count} + i]"),
        ("Activity[player ? 40 : 41]", f"Activity[player ? {ACTIVITY-2} : {ACTIVITY-1}]"),
        ("checked((int)Loops), 0, residents", "checked((int)Loops), Timer.PrivateCarry, residents"),
        ("gc, depth, Loops, 0, Work", "gc, depth, Loops, Timer.PrivateCarry, Work"),
        ("int n = (int)Depth.GetValue(null);", "int n = Timer.PrivateCompleted;"),
        ('if (LoginAt != 0 && Closing == 0 && now - LoginAt >= 1800000)\n                Freeze("validation-limit");',
         '// The private shard stays open until client closure or a real safety stop.'),
        ("ResidentRegistry.Paused == (LoginAt == 0 || Closing != 0)",
         "ResidentRegistry.Paused == (LoginAt == 0 || OperatorPause || Closing != 0)"),
        ("Accounts.Count == 1 && Account.Count == 1 &&\n                Account.AccessLevel == AccessLevel.GameMaster && Account[0] == WatchBritain.Guest &&",
         "AdminAdmission.Intact(Account) &&")])


def residents(meta):
    # The registry and both pressure readers track the same roster. Staff
    # control of pause and travel must not reset either rolling pressure history.
    lab.require(len(ROLES) == len(set(ROLES)) == 11, "Britain roster")
    rewrite(meta, CUSTOM+"ActorRoutine.cs", [("ids.Length < 4", "ids.Length < LW.WatchBritain.Size")])
    for service in ("ResidentTravel", "StandingSpots"):
        rewrite(meta, CUSTOM+service+".cs", [("list.Length <= 4", "list.Length <= LW.WatchBritain.Size")])
    rewrite(meta, CUSTOM+"ResidentRegistry.cs", [
        ("HomeQuotas.Load();", "m_Cap = Math.Min(m_Cap, LW.WatchBritain.Size);\n                HomeQuotas.Load();"),
        ("State.Paused = pause;", "State.Paused = pause;\n                LW.Session.PauseChanged(pause);")])
    rewrite(meta, CUSTOM+"ResidentRemoval.cs", [
        ("if (Entries.Count != 0 || !CanChange()", "if (ObserverIO.Entered || Entries.Count != 0 || !CanChange()")])
    rewrite(meta, CUSTOM+"ResidentCommands.cs", [
        ('internal static string SetDialogue(Mobile from, bool on)\n        {',
         '''internal static string SetDialogue(Mobile from, bool on)
        {
            if (ObserverIO.Entered)
                return "External services are off for this visit.";'''),
        ('internal static string Control(Mobile from, string action)\n        {',
         '''internal static string Control(Mobile from, string action)
        {
            if (action != "pause" && action != "resume")
                return "This copy supports pause and resume only.";''')])
    path = lab.SCRIPT+"LWWatchBritain.cs"
    opening = span(path, "        // Ordinary shop constructors", "            PlayerMobile staff =")
    enter = span(path, "            Need(e.Mobile == Guest && ++Logins", "            ResidentRegistry.Pause(false);")
    points = ",\n            ".join("new Point3D(%d, %d, %d)" % row[1:] for row in BRITAIN)
    rewrite(meta, path, [
        ("private static readonly Point3D Square = new Point3D(3010, 1010, 5);",
         "internal const int Size = " + str(len(ROLES)) + ";\n"
         "        private static readonly Point3D[] Districts = {\n            " + points + " };"),
        ("new ResidentMobile[4]", "new ResidentMobile[Size]"),
        ("new ResidentRecord[4]", "new ResidentRecord[Size]"),
        ("new string[4]", "new string[Size]"),
        ("ResidentRegistry.Count == 4", "ResidentRegistry.Count == Size"),
        ('throw new InvalidOperationException("Observation " + reason);',
         '''switch (reason)
                {
                    case "admission-0": ObserverIO.Stop("admit-adventurer"); break;
                    case "admission-1": ObserverIO.Stop("admit-mage"); break;
                    case "admission-2": ObserverIO.Stop("admit-miner"); break;
                    case "admission-3": ObserverIO.Stop("admit-smith"); break;
                    case "admission-4": ObserverIO.Stop("admit-tinker"); break;
                    case "admission-5": ObserverIO.Stop("admit-tailor"); break;
                    case "admission-6": ObserverIO.Stop("admit-carpenter"); break;
                    case "admission-7": ObserverIO.Stop("admit-woodcutter"); break;
                    case "admission-8": ObserverIO.Stop("admit-merchant"); break;
                    case "admission-9": ObserverIO.Stop("admit-socialite"); break;
                    case "admission-10": ObserverIO.Stop("admit-bowyer"); break;
                    case "opening": case "identity": case "ready": case "exit": case "login": case "resume":
                        ObserverIO.Stop("roster-" + reason); break;
                    default: ObserverIO.Stop("roster-unknown"); break;
                }'''),
        ('"carpenter", "blacksmith", "tailor", "tinker"', ', '.join('"' + job + '"' for job in ROLES)),
        ("int Shops, Logins;", "int Logins;"),
        (opening, '''        internal static void Start(Account account)
        {
            Need(Environment.GetEnvironmentVariable("LW_SAVE") == "0" && AdminAdmission.Intact(account) &&
                Environment.GetEnvironmentVariable("LW_INDEX") == "0" && Server.Engines.XmlSpawner2.XmlAttach.OwnerLoaded &&
                ResidentRegistry.Count == 0 && !DialogueProvider.Available && Land == Map.Sosaria, "opening");
            World.CheckSaveAllowed += delegate { ObserverIO.Stop("pre-write"); return false; };
'''),
        ("""staff.MoveToWorld(Square, Land);
                ResidentRegistry.Pause(false);
                for (int i = 0; i < Trades.Length; ++i)
                    Need(ResidentRegistry.Create(staff, Trades[i], "watch-" + i).StartsWith("Created."), "admission-" + i);""",
         """ResidentRegistry.Pause(false);
                for (int i = 0; i < Trades.Length; ++i)
                {
                    staff.MoveToWorld(Districts[i], Land);
                    Need(ResidentRegistry.Create(staff, Trades[i], "watch-" + i).StartsWith("Created."), "admission-" + i);
                }"""),
        ("When finished type [ObserveClose then immediately close ClassicUO.",
         "When finished type [TestClose then exit ClassicUO. This copy does not save."),
        (enter, '''            Need(e.Mobile == Guest && ++Logins == 1 && AdminAdmission.Login(Guest) &&
                Guest.NetState != null && NetState.Instances.Count == 1, "login");
'''),
        ("Guest != null && Guest.AccessLevel == AccessLevel.GameMaster &&\n                (Guest.NetState == null || Guest.NetState.Mobile == Guest)",
         "AdminAdmission.Body(Guest)"),
        ("Local Britain only. [BotList   [Where   [Go 3010 1010 5 to return.",
         "Private Dec 23 world. Britain on Sosaria. [BotList   [Go 3010 1010 5   [TestClose")])
    rewrite(meta, lab.SCRIPT+"LWObserverEnvelope.cs", ENVELOPE + [
        ("Pattern(1, depth);", "Pattern(1, carry);"),
        *[(s+" <= 4", s+" <= WatchBritain.Size") for s in ("waiting", "routes", "leases")]])


def install(meta):
    # MOTD and publisher catalog readers create their missing input on first use.
    # Supply the tracked public notice and empty catalog without writable game data.
    news = lab.root/"Info/News.txt"
    target = lab.safe(lab.stage/"Info/News.txt")
    lab.require(lab.git("rev-parse", "HEAD:Info/News.txt") == "53ae66068a6dd4b905c619fcbd0a0f58e5069606"
                and lab.git("hash-object", "Info/News.txt") == "53ae66068a6dd4b905c619fcbd0a0f58e5069606",
                "Public notice changed")
    with target.open("xb") as stream:
        stream.write(news.read_bytes())
    lab.require(lab.sha(target) == "5a95ab926593c2082a87d0cc39d7613cf29c224d26bbf74e1d75151873dec6dd",
                "Public notice bytes")
    lab.safe(lab.stage/"Data/Books").mkdir()
    lab.install(meta, "AdminAdmission")
    accounts(meta)
    completed_timers(meta)
    station(meta)
    residents(meta)
    for name in ("WatchBritain", "ObserverStation", "ObserverEnvelope", "AdminAdmission"):
        meta["probes"][name] = lab.sha(lab.stage/lab.SCRIPT/("LW"+name+".cs"))


def compiler(meta):
    # Keep the original logical output absent on the second load. The native
    # discovery and provider must reproduce the exact ordered response bytes.
    path = SYSTEM+"ScriptCompiler.cs"
    previous = (lab.stage/path).read_text("utf-8-sig")
    need = lab.require
    need(previous.count(r'Data\Data.bin') == 2 and previous.count('"Data/{0}.bin"') == 1,
         "Compiler output paths")
    rewritten = previous.replace(r'Data\Data.bin', r'_lw\Data.bin').replace('"Data/{0}.bin"', '"_lw/{0}.bin"')
    response = 'byte[] response = format.Response(options, files);'
    native = 'Compiler, command, IntPtr.Zero, IntPtr.Zero, true, 0x8040C,'
    rewrite(meta, path, [
        (previous, rewritten),
        ('private string identity;', '''private string identity;
        internal string Product { get; private set; }'''),
        ('BindOutput(results, options.OutputAssembly, began, ended);',
         '''BindOutput(results, options.OutputAssembly, began, ended);
                        Product = identity + Hash(response);'''),
        (response, response + r'''
                string mode = Environment.GetEnvironmentVariable("LW_BUILD_MODE");
                string expected = Environment.GetEnvironmentVariable("LW_SCRIPT_HASH");
                string ordered = Environment.GetEnvironmentVariable("LW_RESPONSE_HASH");
                if (mode == "verified")
                {
                    fault = "script-response";
                    if (Hash(response) != ordered || expected == null || expected.Length != 64)
                        throw new InvalidDataException();
                    fault = "script-seal";
                    string path = Path.Combine(root, @"verified\Data.bin");
                    // Reject a writable replica before taking our own read lock.
                    try
                    {
                        using (File.Open(path, FileMode.Open, FileAccess.Write, FileShare.ReadWrite))
                            throw new InvalidDataException();
                    }
                    catch (UnauthorizedAccessException) { }
                    output = Hold(path, expected);
                    FileInfoNative info;
                    if (!GetFileInformationByHandle(output.SafeFileHandle.DangerousGetHandle(), out info) ||
                        info.Links != 1 || (info.Attributes & FileAttributes.ReparsePoint) != 0 ||
                        output.Length <= 0 || output.Length > 64 * 1024 * 1024)
                        throw new InvalidDataException();
                    identity = expected;
                    CompilerResults bound = new CompilerResults(options.TempFiles);
                    bound.PathToAssembly = path;
                    return bound;
                }
                if (mode != "source" || !Core.CompileOnly || expected != null || ordered != null ||
                    Directory.Exists(Path.Combine(root, "verified")))
                    throw new InvalidDataException();'''),
        ('m_AdditionalReferences.Add(path);', 'm_AdditionalReferences.Add(results.PathToAssembly);'),
        ('// EXTENDED_STARTUPINFO_PRESENT | UNICODE_ENVIRONMENT | DETACHED_PROCESS | SUSPENDED',
         '// Inherit only the dedicated hidden build console and the two listed compiler streams.'),
        (native, native.replace("0x8040C", "0x80404"))])
