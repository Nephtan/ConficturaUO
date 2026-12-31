using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using Server.Custom.Confictura.Shardfolk;
using Server;
using Server.Commands;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Misc
{
    public class AutoSave : Timer
    {
        private static TimeSpan m_Delay = TimeSpan.FromMinutes(
            MyServerSettings.ServerSaveMinutes()
        );
        private static TimeSpan m_Warning = TimeSpan.Zero;

        public static void Initialize()
        {
            new AutoSave().Start();
            CommandSystem.Register(
                "SetSaves",
                AccessLevel.Administrator,
                new CommandEventHandler(SetSaves_OnCommand)
            );
        }

        private static bool m_SavesEnabled = true;

        public static bool SavesEnabled
        {
            get { return m_SavesEnabled; }
            set { m_SavesEnabled = value; }
        }

        [Usage("SetSaves <true | false>")]
        [Description("Enables or disables automatic shard saving.")]
        public static void SetSaves_OnCommand(CommandEventArgs e)
        {
            if (e.Length == 1)
            {
                m_SavesEnabled = e.GetBoolean(0);
                e.Mobile.SendMessage(
                    "Saves have been {0}.",
                    m_SavesEnabled ? "enabled" : "disabled"
                );
            }
            else
            {
                e.Mobile.SendMessage("Format: SetSaves <true | false>");
            }
        }

        public AutoSave()
            : base(m_Delay - m_Warning, m_Delay)
        {
            Priority = TimerPriority.OneMinute;
        }

        protected override void OnTick()
        {
            if (!m_SavesEnabled || AutoRestart.Restarting)
                return;

            if (m_Warning == TimeSpan.Zero)
            {
                // CLEAN UP ANY GRAVE DISTURBED MONSTERS OR TREASURE MAP MONSTERS
                ArrayList monsters = new ArrayList();
                foreach (Mobile m in World.Mobiles.Values)
                {
                    if (m is BaseCreature)
                    {
                        BaseCreature bc = (BaseCreature)m;
                        if ((bc.ControlSlots == 666) && (m.Combatant == null))
                            monsters.Add(bc);
                    }
                }
                for (int i = 0; i < monsters.Count; ++i)
                {
                    Mobile ridof = (Mobile)monsters[i];
                    Effects.SendLocationParticles(
                        EffectItem.Create(ridof.Location, ridof.Map, EffectItem.DefaultDuration),
                        0x3728,
                        8,
                        20,
                        5042
                    );
                    Effects.PlaySound(ridof, ridof.Map, 0x201);
                    ridof.Delete();
                }

                Save(true);
            }
            else
            {
                int s = (int)m_Warning.TotalSeconds;
                int m = s / 60;
                s %= 60;

                if (m > 0 && s > 0)
                    World.Broadcast(
                        0x35,
                        true,
                        "The world will save in {0} minute{1} and {2} second{3}.",
                        m,
                        m != 1 ? "s" : "",
                        s,
                        s != 1 ? "s" : ""
                    );
                else if (m > 0)
                    World.Broadcast(
                        0x35,
                        true,
                        "The world will save in {0} minute{1}.",
                        m,
                        m != 1 ? "s" : ""
                    );
                else
                    World.Broadcast(
                        0x35,
                        true,
                        "The world will save in {0} second{1}.",
                        s,
                        s != 1 ? "s" : ""
                    );

                Timer.DelayCall(m_Warning, new TimerCallback(Save));
            }
        }

        public static void Save()
        {
            AutoSave.Save(false);
        }

        // The command and timer APIs return void, including on a save veto.
        // Only a new, fully drained generation can justify a save-required exit.
        internal static bool ConfirmSave(Action issue, bool rotating, out string notice)
        {
            World.WaitForWriteCompletion();
            string prior = ResidentStore.Published;
            issue();
            World.WaitForWriteCompletion();
            if (ResidentStore.Published == null || ResidentStore.Published == prior ||
                ResidentStore.Writing || ResidentStore.Failure != null)
            {
                notice = "No new world save was published. Check the save diagnostics.";
                return false;
            }
            if (rotating && BackupFailure != null)
            {
                notice = "World saved, backup rotation paused. Inspect retained files.";
                return false;
            }
            notice = "The world has been saved.";
            return true;
        }

        public static void Save(bool permitBackgroundWrite)
        {
            if (AutoRestart.Restarting || m_Request)
                return;

            Stopwatch totalWatch = Stopwatch.StartNew();

            Core.WriteDiagnostic(
                "AutoSave start (backgroundWrite={0}, {1})",
                permitBackgroundWrite,
                NetState.ConnectionSummary
            );

            Stopwatch waitWatch = Stopwatch.StartNew();
            World.WaitForWriteCompletion();
            if (!World.VerifySaveAllowed())
                return;
            waitWatch.Stop();

            Core.WriteDiagnostic(
                "AutoSave phase: wait for previous disk write took {0:F2}s",
                waitWatch.Elapsed.TotalSeconds
            );

            Stopwatch saveWatch = Stopwatch.StartNew();
            bool worldSaveCompleted = false;

            try
            {
                m_Request = true;
                World.Save(true, permitBackgroundWrite);
                worldSaveCompleted = true;
            }
            finally
            {
                m_Request = false;
                saveWatch.Stop();
                totalWatch.Stop();

                Core.WriteDiagnostic(
                    "AutoSave end in {0:F2}s (worldSaveCompleted={1}, worldSaveElapsed={2:F2}s, {3})",
                    totalWatch.Elapsed.TotalSeconds,
                    worldSaveCompleted,
                    saveWatch.Elapsed.TotalSeconds,
                    NetState.ConnectionSummary
                );
            }
        }

        private static string[] m_Backups = new string[]
        {
            "Sixth Backup",
            "Fifth Backup",
            "Fourth Backup",
            "Third Backup",
            "Second Backup",
            "Most Recent"
        };

        // Only the snapshot on this call stack may take a rotation request.
        // World.Save can refuse a second time, before SnapshotStarting runs.
        [ThreadStatic]
        private static bool m_Request;
        private static volatile string m_BackupFailure;

        internal static string BackupFailure { get { return m_BackupFailure; } }

        internal static bool TakeRequest()
        {
            bool request = m_Request;
            m_Request = false;
            return request;
        }

        internal static void Failed(string phase, Exception error)
        {
            m_BackupFailure = phase + " " + error.GetType().Name;
            Console.WriteLine("WARNING: Automatic rotation paused. Inspect retained files. {0}", m_BackupFailure);
        }

        internal sealed class BackupReport
        {
            internal string Root, Pins, Stage, Stamp;
            internal string World, Head, Previous;
            internal bool Visible;
            internal readonly Dictionary<string, string> Entries = new Dictionary<string, string>(StringComparer.Ordinal);
            public bool SavesMoved;
            public int RotatedBackups;
            public int DeletedBackups;
            public int InfoFiles;
            public int ArticleFiles;
            public int CustomFiles;

            public override string ToString()
            {
                return String.Format(
                    "savesMoved={0}, rotatedBackups={1}, deletedBackups={2}, infoFiles={3}, articleFiles={4}, customFiles={5}",
                    SavesMoved,
                    RotatedBackups,
                    DeletedBackups,
                    InfoFiles,
                    ArticleFiles,
                    CustomFiles
                );
            }
        }

        private static void Plain(string path)
        {
            if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                throw new InvalidDataException("Linked backup path.");
        }

        private static string BackupRoot()
        {
            string path = Path.Combine(Core.BaseDirectory, "Backups");
            Plain(Directory.CreateDirectory(path).FullName);
            return path;
        }

        private static string m_Legacy;

        // World can veto a save after another callback succeeds. Before G1 copy the
        // unpaired bytes without moving or overwriting the original directory.
        internal static bool PreserveLegacy()
        {
            if (m_BackupFailure != null)
                return false;
            try
            {
                string saves = Path.Combine(Core.BaseDirectory, "Saves");
                try
                {
                    Plain(saves);
                }
                catch (DirectoryNotFoundException) { return m_Legacy == null; }
                catch (FileNotFoundException) { return m_Legacy == null; }
                if (Directory.GetFileSystemEntries(saves).Length == 0)
                    return m_Legacy == null;

                List<string> dirs = new List<string>();
                List<string> files = new List<string>();
                string contents = Inventory(saves, dirs, files, null);
                if (m_Legacy == null)
                {
                    string root = Path.Combine(BackupRoot(), "Unpaired-" + Guid.NewGuid().ToString("N"));
                    string target = Path.Combine(root, "Saves");
                    foreach (string dir in dirs)
                        Directory.CreateDirectory(target + dir.Substring(saves.Length));
                    foreach (string file in files)
                        ResidentStore.Copy(file, target + file.Substring(saves.Length));
                    InfoBackup(root);
                    ArticleBackup(root);
                    CustomBackup(root);
                    m_Legacy = target;
                }
                Require(Inventory(m_Legacy, new List<string>(), new List<string>(), null) == contents);
                return true;
            }
            catch (Exception e)
            {
                m_BackupFailure = "unpaired world not preserved " + e.GetType().Name;
                Console.WriteLine("WARNING: First world save refused. Inspect retained files before restarting. {0}", m_BackupFailure);
                return false;
            }
        }

        internal static void SeparateLegacyExtras()
        {
            if (m_Legacy != null)
            {
                string origin = Path.Combine(Path.GetDirectoryName(m_Legacy), "Original");
                try
                {
                    Directory.Move(Path.Combine(Core.BaseDirectory, "Saves"), origin);
                }
                catch (Exception e)
                {
                    // The independent copy was verified before the first write.
                    Failed("legacy separation", e);
                }
            }
        }

        private static string StageName(string key)
        {
            // Keep the entire generation GUID without repeating the 16-digit
            // sequence in an already deep .NET Framework save path.
            return ".w-" + key.Substring(17);
        }

        internal static bool Reserved(string key)
        {
            try
            {
                File.GetAttributes(Path.Combine("Backups/Paired", StageName(key)));
                return true;
            }
            catch (FileNotFoundException) { return false; }
            catch (DirectoryNotFoundException) { return false; }
        }

        internal static void StageBackup(BackupReport report)
        {
            Stopwatch watch = Stopwatch.StartNew();
            string parent = BackupRoot();
            // The legacy Automatic tree has no ownership records. Never adopt it.
            report.Root = Directory.CreateDirectory(Path.Combine(parent, "Paired")).FullName;
            report.Pins = Directory.CreateDirectory(Path.Combine(parent, "PairedPins")).FullName;
            report.Stamp = Stamp(DateTime.Now);
            Receipt(report, report.Head);
            Slots(report);
            report.Stage = Path.Combine(report.Root, StageName(report.Head.Split(' ')[0]));
            Directory.Move(Path.Combine(Core.BaseDirectory, "Saves"), report.Stage);
            report.SavesMoved = true;
            report.InfoFiles = CaptureInfo("Info", report);
            report.ArticleFiles = CaptureInfo("Info/Articles", report);
            report.CustomFiles = CaptureInfo("Info/Custom", report);
            Plain(Path.Combine(report.Stage, "Info/settings.xml"));
            Plain(Path.Combine(report.Stage, "Info/colors.set"));
            Plain(Path.Combine(report.Stage, "Info/News.txt"));
            Core.WriteDiagnostic("AutoSave backup staging took {0:F2}s ({1})", watch.Elapsed.TotalSeconds, report);
        }

        private static int CaptureInfo(string source, BackupReport report)
        {
            string target = Path.GetFullPath(Path.Combine(report.Stage, source));
            Directory.CreateDirectory(target);
            if (!Directory.Exists(source))
                return 0;
            Plain(source);
            string[] paths = Directory.GetFiles(source);
            foreach (string path in paths)
            {
                Plain(path);
                string file = Path.Combine(target, Path.GetFileName(path));
                File.Copy(path, file, false);
                report.Entries.Add(file, ResidentStore.Digest(file));
            }
            return paths.Length;
        }

        private static void Require(bool valid)
        {
            if (!valid)
                throw new InvalidDataException("Unverified automatic backup.");
        }

        // Each receipt lives outside the six moving directories. A name alone never
        // gives the writer permission to move or discard a previous generation.
        private static string Receipt(BackupReport report, string head)
        {
            Guid id;
            Require(head.Length == 114 && head[16] == '-' && head[49] == ' ' &&
                Guid.TryParseExact(head.Substring(17, 32), "N", out id));
            long number = Sequence(head);
            Require(number > 0 && head.StartsWith(number.ToString("D16", CultureInfo.InvariantCulture) + "-",
                StringComparison.Ordinal));
            return Path.Combine(report.Pins, report.World + "-" + head.Substring(0, 49) + ".txt");
        }

        private static long Sequence(string head)
        {
            return Int64.Parse(head.Substring(0, 16), NumberStyles.None, CultureInfo.InvariantCulture);
        }

        private static string Pointer(string folder, string name)
        {
            string path = Path.Combine(folder, name);
            Plain(path);
            Require(new FileInfo(path).Length == 114);
            return File.ReadAllText(path);
        }

        private static long Owned(BackupReport report, string path, out string pin)
        {
            Plain(path);
            string folder = Path.Combine(path, "ShardfolkState");
            Plain(folder);
            string head = Pointer(folder, "HEAD");
            pin = Receipt(report, head);
            Plain(pin);
            long n = Sequence(head);
            string previous = n > 1 ? Pointer(folder, "PREVIOUS") : "-";
            using (StreamReader reader = File.OpenText(pin))
                Require(reader.ReadLine() == report.World && reader.ReadLine() == head && reader.ReadLine() == previous);
            return n;
        }

        private static string[] Slots(BackupReport report)
        {
            Plain(report.Root);
            Plain(report.Pins);
            string[] sources = new string[m_Backups.Length];
            foreach (string path in Directory.GetFileSystemEntries(report.Root))
            {
                if (path == report.Stage)
                    continue;
                string name = Path.GetFileName(path);
                int i = Array.FindIndex(m_Backups, delegate(string prefix)
                    { return name.StartsWith(prefix + " (", StringComparison.Ordinal); });
                Require(i >= 0 && sources[i] == null && Directory.Exists(path));
                int start = m_Backups[i].Length + 2;
                DateTime date = DateTime.ParseExact(name.Substring(start, name.Length - start - 1),
                    "d-M-yyyy H-mm-ss", CultureInfo.InvariantCulture);
                Require(path == FormatDirectory(report.Root, m_Backups[i], Stamp(date)));
                sources[i] = path;
            }
            bool gap = false;
            long next = Sequence(report.Head);
            for (int i = sources.Length - 1; i >= 0; --i)
            {
                if (sources[i] == null)
                    gap = true;
                else
                {
                    string pin;
                    long number = Owned(report, sources[i], out pin);
                    Require(!gap && number < next);
                    next = number;
                }
            }
            return sources;
        }

        // Validate fresh bytes immediately before the move. The manifest hashes
        // and captured settings are expectations, never substitutes for this read.
        private static string Inventory(string path, List<string> folders, List<string> files,
            Dictionary<string, string> verified)
        {
            List<string> rows = new List<string>();
            Dictionary<string, bool> known = new Dictionary<string, bool>(StringComparer.Ordinal);
            if (verified != null)
            {
                known.Add(path, true);
                known.Add(Path.Combine(path, "Info", "Articles"), true);
                known.Add(Path.Combine(path, "Info", "Custom"), true);
                foreach (string file in verified.Keys)
                    for (string parent = Path.GetDirectoryName(file); !known.ContainsKey(parent); parent = Path.GetDirectoryName(parent))
                    {
                        Require(parent != null && parent.StartsWith(path + Path.DirectorySeparatorChar, StringComparison.Ordinal));
                        known.Add(parent, true);
                    }
            }
            folders.Add(path);
            for (int i = 0; i < folders.Count; ++i)
            {
                string dir = folders[i];
                Plain(dir);
                Require(dir.Length - path.Length < 256 && (verified == null || known.ContainsKey(dir)));
                rows.Add("D " + dir.Substring(path.Length));
                folders.AddRange(Directory.GetDirectories(dir));
                foreach (string file in Directory.GetFiles(dir))
                {
                    Plain(file);
                    string expected;
                    string hash = ResidentStore.Digest(file);
                    if (verified != null)
                        Require(verified.TryGetValue(file, out expected) && (expected == null || expected == hash));
                    files.Add(file);
                    rows.Add(hash + " " + file.Substring(path.Length));
                }
            }
            Require(verified == null || (files.Count == verified.Count && folders.Count == known.Count));
            rows.Sort(StringComparer.Ordinal);
            return String.Join("\n", rows.ToArray()) + "\n";
        }

        internal static void CommitBackup(BackupReport report)
        {
            string root = report.Root;
            string[] sources = Slots(report);
            string pin = Receipt(report, report.Head);
            string header = report.World + "\n" + report.Head + "\n" + (report.Previous ?? "-") + "\n";
            string contents = Inventory(report.Stage, new List<string>(), new List<string>(), report.Entries);
            ResidentStore.Text(pin, header + contents);
            Require(File.ReadAllText(pin) == header + contents);
            string check;
            Require(Owned(report, report.Stage, out check) == Sequence(report.Head) && check == pin);

            // Reserve the oldest slot. If any move fails undo only completed moves.
            // Unfinished transactions block another rotation even after a restart.
            string[] targets = new string[m_Backups.Length];
            int moved = 0;
            try
            {
                for (; moved < sources.Length; ++moved)
                {
                    if (sources[moved] == null)
                        continue;
                    targets[moved] = moved == 0 ? Path.Combine(root, ".r-" + Guid.NewGuid().ToString("N")) :
                        Path.Combine(root, m_Backups[moved - 1] + Path.GetFileName(sources[moved]).Substring(m_Backups[moved].Length));
                    Directory.Move(sources[moved], targets[moved]);
                    if (moved > 0)
                        ++report.RotatedBackups;
                }
                Directory.Move(report.Stage, FormatDirectory(root, m_Backups[m_Backups.Length - 1], report.Stamp));
                report.Visible = true;
            }
            catch
            {
                while (--moved >= 0)
                    if (sources[moved] != null)
                        Directory.Move(targets[moved], sources[moved]);
                throw;
            }

            if (sources[0] != null)
            {
                Retire(report, targets[0]);
                ++report.DeletedBackups;
            }
            Core.WriteDiagnostic("AutoSave backup complete ({0})", report);
        }

        private static void Retire(BackupReport report, string path)
        {
            string pin;
            Owned(report, path, out pin);
            List<string> folders = new List<string>();
            List<string> files = new List<string>();
            string contents = Inventory(path, folders, files, null);
            using (StreamReader reader = File.OpenText(pin))
            {
                reader.ReadLine();
                reader.ReadLine();
                reader.ReadLine();
                Require(reader.ReadToEnd() == contents);
            }
            foreach (string file in files)
                File.Delete(file);
            for (int i = folders.Count - 1; i >= 0; --i)
                Directory.Delete(folders[i], false);
            File.Delete(pin);
        }

        public static int InfoBackup(string targetPath)
        {
            return CopyBackupFiles("Info", Path.Combine(targetPath, "Info"));
        }

        public static int ArticleBackup(string targetPath)
        {
            return CopyBackupFiles("Info/Articles", Path.Combine(targetPath, "Info/Articles"));
        }

        public static int CustomBackup(string targetPath)
        {
            return CopyBackupFiles("Info/Custom", Path.Combine(targetPath, "Info/Custom"));
        }

        private static int CopyBackupFiles(string sourcePath, string targetPath)
        {
            string fileName = "";
            string destFile = "";
            int copied = 0;

            System.IO.Directory.CreateDirectory(targetPath);

            if (System.IO.Directory.Exists(sourcePath))
            {
                string[] files = System.IO.Directory.GetFiles(sourcePath);
                foreach (string s in files)
                {
                    fileName = System.IO.Path.GetFileName(s);
                    destFile = System.IO.Path.Combine(targetPath, fileName);
                    System.IO.File.Copy(s, destFile, true);
                    ++copied;
                }
            }

            return copied;
        }

        private static string FormatDirectory(string root, string name, string timeStamp)
        {
            return Path.Combine(root, String.Format("{0} ({1})", name, timeStamp));
        }

        private static string Stamp(DateTime date)
        {
            return date.ToString("d-M-yyyy H-mm-ss", CultureInfo.InvariantCulture);
        }
    }
}
