using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Xml;
using System.Xml.Serialization;
using AutoSave = Server.Misc.AutoSave;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed class ResidentRecord
    {
        public string Id, Incarnation, Request, Job, Trade, Territory, Intent;
        public int Serial, MapIndex, X, Y, Z, Experience, Controller, House, HeldItem;
        public long ResumeUtc, IntentEpoch, WindowUtc, Spent;
        public int PaidDeed, PlotX, PlotY, PlotZ, DressVersion;
        public long BuildAfterUtc, TendedUtc, FitAfterUtc;
        public bool Retired, DeedMissing;
        public List<ExperienceRecord> Memories = new List<ExperienceRecord>();
        // An index into the private ledger, rebuilt by TradeBook on every load.
        [XmlIgnore]
        internal SettlementRecord Supplement;
        public List<SettlementRecord> Transactions = new List<SettlementRecord>();
        public List<int> Gear = new List<int>();
        public List<IssuedPiece> Outfit = new List<IssuedPiece>();
        public int Shroud, LastCorpse;
        public long DiedUtc, ReturnUtc, Deaths, LostGold, ForfeitedGold, ReturnFees;
        public ToolStock Tools;
        public List<WorkLot> Lots = new List<WorkLot>();
        public List<long> WorkStarts = new List<long>();
        public OwnerBoxRecord OwnerBox;
        public List<CityBill> CityBills = new List<CityBill>();

        internal ResidentRecord Snapshot()
        {
            ResidentRecord result = (ResidentRecord)MemberwiseClone();
            result.Controller = 0;
            if (result.Intent == "Party")
                result.Intent = "Rest";
            result.Memories = Memories.ConvertAll<ExperienceRecord>(m => m.Snapshot());
            result.Transactions = Transactions.ConvertAll<SettlementRecord>(t => t.Snapshot());
            result.Gear = new List<int>(Gear);
            result.Outfit = Outfit.ConvertAll<IssuedPiece>(piece => piece.Snapshot());
            result.WorkStarts = new List<long>(WorkStarts);
            result.Tools = Tools == null ? null : Tools.Snapshot();
            result.Lots = Lots.ConvertAll<WorkLot>(lot => lot.Snapshot());
            result.CityBills = CityBills.ConvertAll<CityBill>(bill => bill.Snapshot());
            result.OwnerBox = OwnerBox == null ? null : OwnerBox.Snapshot();
            return result;
        }
    }

    // Only outstanding assessments are retained. An unresolved stone must
    // never rebind to a later city that happens to reuse the same serial.
    public sealed class CityBill
    {
        public int Version, Owner, Creditor, Due;
        public bool Review;
        [XmlIgnore]
        internal Server.Items.CityManagementStone Stone;

        internal CityBill Snapshot()
        {
            CityBill result = (CityBill)MemberwiseClone();
            if (Stone == null || Stone.Deleted || World.FindItem(Creditor) != Stone)
                result.Review = true;
            result.Stone = null;
            return result;
        }
    }

    // Optional in the paired XML. Never infer this binding from the contents
    // of a house on load. The purchase itself can later fold into a budget.
    public sealed class OwnerBoxRecord
    {
        public int Version, Owner, House, Box, Furnishing;

        internal OwnerBoxRecord Snapshot()
        {
            return (OwnerBoxRecord)MemberwiseClone();
        }
    }

    public sealed class ExperienceRecord
    {
        public string Key, Fact;
        public int Subject, Value;
        public long SeenUtc, ExpiresUtc;

        internal ExperienceRecord Snapshot()
        {
            return (ExperienceRecord)MemberwiseClone();
        }
    }

    // Optional extension to the private XML. Older saves omit it. Keep the
    // corpse or shop as counterparty even when the spawn site is known.
    public sealed class HuntOrigin
    {
        public int Version, Spawner;

        internal static HuntOrigin From(int spawner)
        {
            if (!((Serial)spawner).IsItem)
                throw new InvalidDataException("Missing hunt spawner.");
            return new HuntOrigin { Version = 1, Spawner = spawner };
        }

        internal bool Known
        {
            get { return Version == 1 && ((Serial)Spawner).IsItem; }
        }

        internal HuntOrigin Snapshot()
        {
            return (HuntOrigin)MemberwiseClone();
        }
    }

    public sealed class SettlementRecord
    {
        public string Id, Kind, State;
        // Optional in the paired XML. Only receipts carried across a district change need this key.
        public string BookedAt;
        public int Counterparty, Item, Quantity;
        public long Gold, Tax, CreatedUtc;
        public HuntOrigin Hunt;

        internal SettlementRecord Snapshot()
        {
            SettlementRecord copy = (SettlementRecord)MemberwiseClone();
            if (Hunt != null)
                copy.Hunt = Hunt.Snapshot();
            return copy;
        }
    }

    public sealed class ServiceRecord
    {
        public string Id, Kind, Status;
        public int Original, Body, Hirer, Contract, Earned;
        public long ExpiresUtc, ResumeUtc;
        public List<ExperienceRecord> Memories = new List<ExperienceRecord>();

        internal ServiceRecord Snapshot()
        {
            ServiceRecord result = (ServiceRecord)MemberwiseClone();
            result.Memories = Memories.ConvertAll<ExperienceRecord>(m => m.Snapshot());
            return result;
        }
    }

    // The original tome and creature streams stay unchanged. These are world serials.
    public sealed class VillainRecord
    {
        public int Version, Book, Boss, Owner;
    }

    public sealed class ResidentState
    {
        public int Version;
        public string WorldKey, Generation;
        public long Sequence, SavedUtc;
        public bool Paused;
        public List<ResidentRecord> People = new List<ResidentRecord>();
        public List<ServiceRecord> Services = new List<ServiceRecord>();
        public StallLedger Stalls = new StallLedger();
        public List<SettlementRecord> Ledger = new List<SettlementRecord>();

        public List<TrailMark> Marks = new List<TrailMark>();
        public List<ResidentSpawn> Spawns = new List<ResidentSpawn>();
        public List<VoyageRecord> Voyages = new List<VoyageRecord>();
        public List<VillainRecord> Villains = new List<VillainRecord>();

        internal ResidentState Snapshot()
        {
            ResidentState result = (ResidentState)MemberwiseClone();
            result.Marks = Marks.ConvertAll<TrailMark>(m => m.Snapshot());
            result.Spawns = Spawns.ConvertAll<ResidentSpawn>(s => s.Snapshot());
            result.Voyages = ShipCompany.Capture();
            result.Villains = Server.Items.QuestTome.CaptureVillains();
            result.People = People.ConvertAll<ResidentRecord>(p => p.Snapshot());
            foreach (ResidentRecord profile in result.People)
                Acquaintance.Prune(profile, result.SavedUtc);
            result.Services = Services.ConvertAll<ServiceRecord>(s => s.Snapshot());
            CloneOfflinePlayerCharacters.CharacterClone.Capture(result.Services);
            CompanionMemory.Capture(result.Services, SavedUtc);
            result.Stalls = Stalls.Snapshot();
            result.Ledger = Ledger.ConvertAll<SettlementRecord>(t => t.Snapshot());
            return result;
        }
    }

    internal static class ResidentStore
    {
        private const string Folder = "ShardfolkState";
        private const string Head = Folder + "/HEAD";
        private const string Previous = Folder + "/PREVIOUS";
        private const string Pending = Folder + "/pending";
        private static readonly string[] Files = new string[]
        {
            "Accounts/accounts.xml", "Attachments/Attachments.bin", "Attachments/Attachments.fpi",
            "Attachments/Attachments.ima", "Guilds/Guilds.bin", "Guilds/Guilds.idx",
            "Items/Items.bin", "Items/Items.idx", "Items/Items.tdb", "Mobiles/Mobiles.bin",
            "Mobiles/Mobiles.idx", "Mobiles/Mobiles.tdb", "ChatBeta8/Channels.bin",
            "ChatBeta8/Friends.bin", "ChatBeta8/GlobalListens.bin", "ChatBeta8/GlobalOptions.bin",
            "ChatBeta8/Gumps.bin", "ChatBeta8/Ignores.bin", "ChatBeta8/PlayerOptions.bin", "ChatBeta8/Pms.bin"
        };
        private static readonly ManualResetEvent Idle = new ManualResetEvent(true);
        private static readonly XmlSerializer Codec = new XmlSerializer(typeof(ResidentState));
        private static ResidentState m_Frozen;
        private static AutoSave.BackupReport m_Backup;
        private static volatile string m_Failure;
        private static volatile string m_Published;

        private static long m_CopyTicks;

        internal sealed class SaveTime
        {
            internal readonly DateTime At;
            internal readonly long Number;
            internal readonly int Residents;
            internal readonly double CaptureMs, WriterMs;
            internal readonly bool Written;

            internal SaveTime(ResidentState state, long copy, long elapsed, bool written)
            {
                At = new DateTime(state.SavedUtc, DateTimeKind.Utc);
                Number = state.Sequence;
                Residents = state.People.Count;
                CaptureMs = copy * 1000.0 / Stopwatch.Frequency;
                WriterMs = elapsed * 1000.0 / Stopwatch.Frequency;
                Written = written;
            }
        }

        // A single writer owns each generation until Idle is set. Publish only immutable measurements.
        private static volatile SaveTime[] m_Recent = new SaveTime[0];

        internal static SaveTime[] History()
        {
            return (SaveTime[])m_Recent.Clone();
        }

        private static void Remember(ResidentState state, long elapsed, bool written)
        {
            SaveTime[] previous = m_Recent;
            SaveTime[] next = new SaveTime[Math.Min(5, previous.Length + 1)];
            Array.Copy(previous, 0, next, 1, next.Length - 1);
            next[0] = new SaveTime(state, m_CopyTicks, elapsed, written);
            m_Recent = next;
        }

        internal static string Failure { get { return m_Failure; } }
        internal static string Published { get { return m_Published; } }
        internal static bool Writing { get { return m_Frozen != null || !Idle.WaitOne(0); } }

        internal static bool? Status()
        {
            if (Writing)
                return null;
            return m_Failure == null;
        }

        internal static void Drain()
        {
            Idle.WaitOne();
        }

        private static void Check(bool success)
        {
            if (!success)
                throw new InvalidDataException("World/profile pair is incomplete or does not match.");
        }

        internal static string Digest(string file)
        {
            using (SHA256 hash = SHA256.Create())
            using (FileStream input = new FileStream(file, FileMode.Open, FileAccess.Read,
                FileShare.Read, 65536, FileOptions.SequentialScan))
                return BitConverter.ToString(hash.ComputeHash(input)).Replace("-", "");
        }

        // Only immutable files are shared. Join both readers before changing either pointer.
        private static void ArchiveFiles(Action<int> operation)
        {
            ParallelOptions options = new ParallelOptions();
            options.MaxDegreeOfParallelism = 2;
            options.TaskScheduler = TaskScheduler.Default;
            Parallel.For(0, Files.Length, options, operation);
        }

        internal static void Text(string path, string value)
        {
            byte[] data = Encoding.UTF8.GetBytes(value);
            using (FileStream f = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                f.Write(data, 0, data.Length);
                f.Flush(true);
            }
        }

        private static string Key(ResidentState state)
        {
            return state.Sequence.ToString("D16", CultureInfo.InvariantCulture) + "-" + state.Generation;
        }

        internal static ResidentState Open()
        {
            if (!Directory.Exists(Folder))
            {
                ResidentState initial = new ResidentState();
                initial.WorldKey = Guid.NewGuid().ToString("N");
                return initial;
            }

            Check(!File.Exists(Pending) && File.Exists(Head));
            string[] pointer = File.ReadAllText(Head).Split(' ');
            ResidentState state = ReadPair(pointer, true);
            m_Published = pointer[0];
            return state;
        }

        private static ResidentState ReadPair(string[] pointer, bool live, string folder = Folder,
            string flat = null, Dictionary<string, string> verified = null)
        {
            Guid key;
            long number;
            Check(pointer.Length == 2 && pointer[0].Length == 49 && pointer[0][16] == '-' &&
                Int64.TryParse(pointer[0].Substring(0, 16), out number) &&
                Guid.TryParseExact(pointer[0].Substring(17), "N", out key));
            string root = Path.Combine(folder, pointer[0]);
            string manifest = Path.Combine(root, "manifest.sha256");
            Check(Digest(manifest) == pointer[1]);
            string[] rows = File.ReadAllLines(manifest);
            Check(rows.Length == Files.Length + 1);
            Action<int> verify = delegate(int i)
            {
                string relative = "Saves/" + Files[i];
                string saved = Digest(flat == null ? Path.Combine(root, relative) : Path.Combine(flat, Files[i]));
                Check(rows[i] == saved + "  " + relative && (!live || Digest(relative) == saved));
            };
            if (live)
            {
                for (int i = 0; i < Files.Length; ++i)
                    verify(i);
            }
            else
            {
                ArchiveFiles(verify);
            }
            string profile = Path.Combine(root, "profiles.xml");
            Check(rows[Files.Length] == Digest(profile) + "  profiles.xml");
            if (verified != null)
            {
                verified.Add(manifest, pointer[1]);
                verified.Add(profile, rows[Files.Length].Substring(0, 64));
                for (int i = 0; i < Files.Length; ++i)
                {
                    string path = Path.GetFullPath(Path.Combine(flat ?? Path.Combine(root, "Saves"), Files[i]));
                    verified.Add(path, rows[i].Substring(0, 64));
                }
            }
            XmlReaderSettings settings = new XmlReaderSettings();
            settings.DtdProcessing = DtdProcessing.Prohibit;
            settings.XmlResolver = null;
            settings.MaxCharactersInDocument = 67108864;
            using (XmlReader input = XmlReader.Create(profile, settings))
            {
                ResidentState state = (ResidentState)Codec.Deserialize(input);
                Check(state.Version == 0 && state.Sequence > 0 && Key(state) == pointer[0] &&
                    Guid.TryParseExact(state.WorldKey, "N", out key) && key != Guid.Empty);
                return state;
            }
        }

        internal static void Begin(ResidentState state)
        {
            Check(m_Frozen == null && Idle.WaitOne(0) && m_Failure == null);
            string generation = Guid.NewGuid().ToString("N");
            Directory.CreateDirectory(Folder);
            Text(Pending, generation);
            state.Sequence = checked(state.Sequence + 1);
            state.Generation = generation;
            state.SavedUtc = DateTime.UtcNow.Ticks;
            long start = Stopwatch.GetTimestamp();
            m_Frozen = state.Snapshot();
            m_CopyTicks = Stopwatch.GetTimestamp() - start;
            m_Backup = null;
            bool automatic = AutoSave.TakeRequest();
            if (state.Sequence == 1)
            {
                // Leave normal native saves in place. If the old world also had
                // unrelated files, separate the entire verified original after
                // both vetoes so none can become part of a paired slot.
                try
                {
                    if (Directory.Exists("Saves"))
                        CheckNative("Saves", false);
                }
                catch (InvalidDataException)
                {
                    AutoSave.SeparateLegacyExtras();
                }
            }
            if (automatic && state.Sequence > 1 && AutoSave.BackupFailure == null)
            {
                try
                {
                    StageBackup(state);
                }
                catch (Exception e)
                {
                    AutoSave.Failed("staging", e);
                }
            }
        }

        internal static void Written()
        {
            ResidentState snapshot = m_Frozen;
            if (snapshot == null)
                return;

            m_Frozen = null;
            Idle.Reset();
            try
            {
                if (ThreadPool.QueueUserWorkItem(Publish, snapshot))
                    return;
            }
            catch (Exception)
            {
            }
            m_Failure = "Snapshot writer unavailable";
            try
            {
                Remember(snapshot, 0, false);
            }
            finally
            {
                Idle.Set();
            }
        }

        internal static void Copy(string input, string output)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            using (FileStream source = new FileStream(input, FileMode.Open, FileAccess.Read, FileShare.Read))
            using (FileStream target = new FileStream(output, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                source.CopyTo(target, 131072);
                target.Flush(true);
            }
        }

        private static void Plain(string path)
        {
            Check((File.GetAttributes(path) & FileAttributes.ReparsePoint) == 0);
        }

        private static void InspectTree(string path, Dictionary<string, bool> known)
        {
            Plain(path);
            foreach (string file in Directory.GetFiles(path))
            {
                Plain(file);
                Check(known.ContainsKey(Path.GetFullPath(file)));
            }
            foreach (string child in Directory.GetDirectories(path))
            {
                Check(known.ContainsKey(Path.GetFullPath(child)));
                InspectTree(child, known);
            }
        }

        private static void CheckNative(string root, bool complete = true)
        {
            Dictionary<string, bool> known = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);
            foreach (string relative in Files)
            {
                string file = Path.GetFullPath(Path.Combine(root, relative));
                known[file] = true;
                known[Path.GetDirectoryName(file)] = true;
            }
            InspectTree(root, known);
            if (complete)
                foreach (string relative in Files)
                    Plain(Path.Combine(root, relative));
        }

        // Called on the game thread only after the final save veto. Bind the
        // prior pointers before moving native files. Hash off-thread during drain.
        private static void StageBackup(ResidentState state)
        {
            Plain(Folder);
            Plain(Head);
            AutoSave.BackupReport backup = new AutoSave.BackupReport();
            backup.World = state.WorldKey;
            backup.Head = File.ReadAllText(Head);
            Check(backup.Head.Split(' ')[0] == m_Published);
            if (state.Sequence > 2)
            {
                Plain(Previous);
                backup.Previous = File.ReadAllText(Previous);
            }
            else
                Check(!File.Exists(Previous));
            CheckNative("Saves");
            m_Backup = backup;
            AutoSave.StageBackup(backup);
        }

        private static void CompleteBackup(AutoSave.BackupReport backup, ResidentState state, bool rotated,
            string expired)
        {
            Check(backup.SavesMoved && rotated && File.ReadAllText(Previous) == backup.Head);
            string[] current = backup.Head.Split(' ');
            string folder = Path.Combine(backup.Stage, Folder);
            string prior = Path.Combine(Folder, current[0]);
            string copy = Path.Combine(folder, current[0]);
            Copy(Path.Combine(prior, "profiles.xml"), Path.Combine(copy, "profiles.xml"));
            Copy(Path.Combine(prior, "manifest.sha256"), Path.Combine(copy, "manifest.sha256"));
            Text(Path.Combine(folder, "HEAD"), backup.Head);
            backup.Entries.Add(Path.Combine(folder, "HEAD"), null);
            ResidentState archived = ReadPair(current, false, folder, backup.Stage, backup.Entries);
            Check(archived.WorldKey == state.WorldKey && archived.Sequence == state.Sequence - 1);
            if (state.Sequence > 2)
            {
                string key = backup.Previous.Split(' ')[0];
                Check(expired != null && expired == Path.GetFullPath(Path.Combine(Folder, key)));
                Plain(expired);
                Directory.Move(expired, Path.Combine(folder, key));
                Text(Path.Combine(folder, "PREVIOUS"), backup.Previous);
                backup.Entries.Add(Path.Combine(folder, "PREVIOUS"), null);
                ValidateArchive(backup.Previous, state.WorldKey, state.Sequence - 2, null, folder, backup.Entries);
            }
            else
                Check(backup.Previous == null && expired == null);
            AutoSave.CommitBackup(backup);
        }

        // Only generations named by our own previous pointer can age out. Verify the
        // complete file set and both hashes before deleting even the first old file.
        private static string ValidateArchive(string pointer, string world, long sequence, RotationReview history,
            string folder = Folder, Dictionary<string, string> verified = null)
        {
            string[] parts = pointer.Split(' ');
            Guid id;
            Check(parts.Length == 2 && parts[0].Length == 49 &&
                parts[0].StartsWith(sequence.ToString("D16", CultureInfo.InvariantCulture) + "-", StringComparison.Ordinal) &&
                Guid.TryParseExact(parts[0].Substring(17), "N", out id));
            string root = Path.GetFullPath(Path.Combine(folder, parts[0]));
            Check(Path.GetDirectoryName(root) == Path.GetFullPath(folder));
            Dictionary<string, bool> known = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);
            known.Add(Path.Combine(root, "manifest.sha256"), true);
            known.Add(Path.Combine(root, "profiles.xml"), true);
            known.Add(Path.Combine(root, "Saves"), true);
            foreach (string relative in Files)
            {
                string path = Path.GetFullPath(Path.Combine(root, "Saves", relative));
                known[path] = true;
                known[Path.GetDirectoryName(path)] = true;
            }
            InspectTree(root, known);
            if (history != null)
                history.Hold(root, known);
            ResidentState archived = ReadPair(parts, false, folder, null, verified);
            Check(archived.WorldKey == world && archived.Sequence == sequence);
            return root;
        }

        // Check history alongside the new copy. Hold the verified files read-only until
        // rotation, then check the pointers and directory contents again before replacing HEAD.
        private sealed class RotationReview : IDisposable
        {
            private readonly List<FileStream> m_Held = new List<FileStream>();
            private readonly Dictionary<string, Dictionary<string, bool>> m_Trees =
                new Dictionary<string, Dictionary<string, bool>>();
            private string m_Head, m_Previous, m_Expired;
            private Exception m_Error;

            public void Hold(string root, Dictionary<string, bool> known)
            {
                lock (m_Trees)
                {
                    m_Trees.Add(root, known);
                    m_Held.Add(File.OpenRead(Path.Combine(root, "manifest.sha256")));
                    m_Held.Add(File.OpenRead(Path.Combine(root, "profiles.xml")));
                    foreach (string relative in Files)
                        m_Held.Add(File.OpenRead(Path.Combine(root, "Saves", relative)));
                }
            }

            public void Inspect(ResidentState state)
            {
                try
                {
                    if (!File.Exists(Previous))
                    {
                        if (m_Backup != null && state.Sequence == 2)
                        {
                            Plain(Folder);
                            Plain(Head);
                            m_Head = File.ReadAllText(Head);
                            Check(m_Head == m_Backup.Head);
                            ValidateArchive(m_Head, state.WorldKey, 1, this);
                        }
                        return;
                    }
                    Plain(Folder);
                    Plain(Head);
                    Plain(Previous);
                    Check(state.Sequence > 2);
                    m_Head = File.ReadAllText(Head);
                    m_Previous = File.ReadAllText(Previous);
                    Check(m_Head.Split(' ')[0] == m_Published);
                    Parallel.Invoke(
                        delegate { ValidateArchive(m_Head, state.WorldKey, state.Sequence - 1, this); },
                        delegate { m_Expired = ValidateArchive(m_Previous, state.WorldKey, state.Sequence - 2, this); });
                }
                catch (Exception e)
                {
                    m_Error = e;
                }
            }

            public string Confirm(string survivor)
            {
                if (m_Error != null)
                    throw new InvalidDataException("Archive review failed.", m_Error);
                if (m_Previous == null)
                {
                    Check(!File.Exists(Previous));
                    if (m_Head == null)
                        return null;
                }
                else
                {
                    Plain(Previous);
                    Check(File.ReadAllText(Previous) == m_Previous);
                }
                int generations = m_Previous == null ? 1 : 2;
                Check(survivor == m_Head && m_Trees.Count == generations &&
                    m_Held.Count == (Files.Length + 2) * generations);
                foreach (KeyValuePair<string, Dictionary<string, bool>> tree in m_Trees)
                    InspectTree(tree.Key, tree.Value);
                return m_Expired;
            }

            public void Dispose()
            {
                foreach (FileStream file in m_Held)
                    file.Dispose();
                m_Held.Clear();
            }
        }

        private static string Advance(string pointer, ResidentState state, RotationReview history, out bool rotate)
        {
            rotate = false;
            if (!File.Exists(Head))
            {
                Check(state.Sequence == 1 && !File.Exists(Previous));
                File.Move(pointer, Head);
                File.Delete(Pending);
                return null;
            }

            string expired = null;
            try
            {
                Plain(Folder);
                Plain(Head);
                Check(state.Sequence > 1);
                string survivor = File.ReadAllText(Head);
                Check(survivor.Split(' ')[0] == m_Published);
                expired = history.Confirm(survivor);
                rotate = true;
            }
            catch (Exception e)
            {
                Console.WriteLine("Shardfolk history retained for inspection. {0}", e.GetType().Name);
            }
            File.Replace(pointer, Head, rotate ? Previous : null);
            File.Delete(Pending);
            return rotate ? expired : null;
        }

        private static void Expire(string expired)
        {
            if (expired == null)
                return;
            try
            {
                // No recursive deletion. Unexpected content always survives.
                Plain(Folder);
                Plain(expired);
                // A failed automatic handoff can still need the former HEAD on
                // the following save, even if the server was restarted.
                if (AutoSave.Reserved(Path.GetFileName(expired)))
                    return;
                Plain(Path.Combine(expired, "Saves"));
                Dictionary<string, bool> dirs = new Dictionary<string, bool>();
                foreach (string relative in Files)
                    dirs[Path.GetDirectoryName(Path.GetFullPath(Path.Combine(expired, "Saves", relative)))] = true;
                foreach (string child in dirs.Keys)
                    Plain(child);
                foreach (string relative in Files)
                    File.Delete(Path.Combine(expired, "Saves", relative));
                foreach (string child in dirs.Keys)
                    Directory.Delete(child, false);
                Directory.Delete(Path.Combine(expired, "Saves"), false);
                File.Delete(Path.Combine(expired, "profiles.xml"));
                File.Delete(Path.Combine(expired, "manifest.sha256"));
                Directory.Delete(expired, false);
            }
            catch (Exception e)
            {
                Console.WriteLine("Shardfolk history needs inspection. {0}", e.GetType().Name);
            }
        }

        private static string[] Archive(ResidentState state, RotationReview history, string temp)
        {
            int[] order = new int[Files.Length];
            long[] lengths = new long[Files.Length];
            for (int i = 0; i < Files.Length; ++i)
            {
                order[i] = i;
                lengths[i] = new FileInfo(Path.Combine("Saves", Files[i])).Length;
            }
            Array.Sort(order, delegate(int x, int y) { return lengths[y].CompareTo(lengths[x]); });

            // Schedule the largest files first. Each worker owns a distinct manifest slot.
            string[] entries = new string[Files.Length];
            int next = -1;
            Action transfer = delegate
            {
                int position;
                while ((position = Interlocked.Increment(ref next)) < order.Length)
                {
                    int i = order[position];
                    string source = "Saves/" + Files[i];
                    string output = Path.Combine(temp, source);
                    Copy(source, output);
                    entries[i] = Digest(output) + "  " + source;
                }
            };
            ParallelOptions options = new ParallelOptions();
            options.MaxDegreeOfParallelism = 4;
            options.TaskScheduler = TaskScheduler.Default;
            Parallel.Invoke(options, transfer, transfer, transfer, delegate { history.Inspect(state); });
            return entries;
        }

        private static void Publish(object argument)
        {
            ResidentState state = (ResidentState)argument;
            long start = Stopwatch.GetTimestamp();
            bool published = false;
            try
            {
                World.WaitForNativeWrites();
                if (World.WriteFailed)
                    throw new IOException("Native world write failed.");

                string name = Key(state);
                string root = Path.Combine(Folder, name);
                string temp = root + ".writing";
                Check(File.ReadAllText(Pending) == state.Generation && !Directory.Exists(temp));
                Directory.CreateDirectory(temp);
                string profiles = Path.Combine(temp, "profiles.xml");
                using (FileStream f = new FileStream(profiles, FileMode.CreateNew))
                {
                    Codec.Serialize(f, state);
                    f.Flush(true);
                }

                string expired;
                bool rotated;
                using (RotationReview history = new RotationReview())
                {
                    string[] entries = Archive(state, history, temp);
                    StringBuilder manifest = new StringBuilder();
                    foreach (string entry in entries)
                        manifest.AppendLine(entry);
                    manifest.AppendLine(Digest(profiles) + "  profiles.xml");
                    string file = Path.Combine(temp, "manifest.sha256");
                    Text(file, manifest.ToString());
                    string digest = Digest(file);
                    Directory.Move(temp, root);
                    string pointer = Path.Combine(Folder, state.Generation + ".next");
                    Text(pointer, name + " " + digest);
                    expired = Advance(pointer, state, history, out rotated);
                }
                m_Published = name;
                published = true;
                if (m_Backup == null || !m_Backup.SavesMoved)
                {
                    m_Backup = null;
                    Expire(expired);
                }
                else
                {
                    // The active generation is already published. Never expire evidence
                    // or poison a good active pair when retaining the older cut fails.
                    try
                    {
                        if (AutoSave.BackupFailure == null)
                            CompleteBackup(m_Backup, state, rotated, expired);
                    }
                    catch (Exception e)
                    {
                        AutoSave.Failed(m_Backup.Visible ? "published, retirement pending" : "unpublished", e);
                    }
                    finally
                    {
                        m_Backup = null;
                    }
                }
                Console.WriteLine("Shardfolk pair complete {0}", name);
            }
            catch (Exception e)
            {
                m_Failure = World.WriteFailed ? "Native write failed. Restore a complete world and profile pair." :
                    "Unpublished pair, " + e.GetType().Name;
                Console.WriteLine("Shardfolk recovery required. {0}", m_Failure);
            }
            finally
            {
                try
                {
                    Remember(state, Stopwatch.GetTimestamp() - start, published);
                }
                finally
                {
                    Idle.Set();
                }
            }
        }
    }
}
