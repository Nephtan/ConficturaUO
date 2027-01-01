using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Exactly one child can own the private pipes. The worker never receives a
    // Mobile, a name, chat text, a save path, or a reference to the world thread.
    internal static class DialogueProvider
    {
        internal sealed class Request
        {
            internal string Frame;
            internal long Start;
            internal volatile string Result;
            internal volatile bool Cancelled;
            internal int Epoch;
        }

        private const string Root = @"D:\ConficturaUOTestTools\Research\Shardfolk";
        private const string Installed = "installed";
        private const string WorkerHash = "1146453638c02899df81b66f78eea99e3f2fc08506ea0ca095dca877d6dca835";
        private static readonly string[] Modes = { "good", "empty", "length", "malformed", "oversized",
            "rate", "error", "redirect", "drop", "stall", "unsafe", "denied", "workers-free" };
        private static readonly string[] Outcomes = { "ok", "input", "busy", "timeout", "limit", "backoff",
            "credentials", "capacity", "response", "content", "unavailable" };
        private static readonly Dictionary<Mobile, long> Players = new Dictionary<Mobile, long>();
        private static readonly Dictionary<Mobile, long> Actors = new Dictionary<Mobile, long>();
        private static Request Active;
        private static string Mode;
        private static string Scope;
        private static string Python;
        private static long Retry;
        private static int Failures;
        private static int Epoch;
        private static bool Enabled;
        private static bool Words;
        private static int Attempts, Accepted, Fallback, Discarded;
        private static string Last = "local";
        internal static event Action<string, int> Observed;

        private static string WorkerPath(string mode)
        {
            if (mode == Installed)
                return Path.Combine(Core.BaseDirectory, "ops", "living-world", "WorkersAI.py");
            return mode == "workers-free" ? Root + @"\LivingWorldFree\worker.py" : Root + @"\Dialogue\worker.py";
        }

        private static string Digest(byte[] data)
        {
            using (SHA256 sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "").ToLowerInvariant();
        }

        private static bool OwnWorker()
        {
            FileInfo file = new FileInfo(WorkerPath(Installed));
            return file.Exists && (file.Attributes & FileAttributes.ReparsePoint) == 0 &&
                file.Length <= 65536 && Digest(File.ReadAllBytes(file.FullName)) == WorkerHash;
        }

        // The service account opts this installation in separately. No process,
        // network or credential lookup at shard startup or on a staff status query.
        private static bool SelectInstalled()
        {
            try
            {
                string user = Environment.GetEnvironmentVariable("LOCALAPPDATA");
                if (String.IsNullOrEmpty(user) || !Path.IsPathRooted(user) ||
                    Environment.GetEnvironmentVariable("SF_DIALOGUE_MODE") != null ||
                    Environment.GetEnvironmentVariable("SF_LAB_FIXTURE") != null)
                    return false;

                string site = Path.GetFullPath(Core.BaseDirectory).TrimEnd(Path.DirectorySeparatorChar);
                string key = Digest(Encoding.UTF8.GetBytes(site.ToLowerInvariant())).Substring(0, 24);
                FileInfo file = new FileInfo(Path.Combine(user, "Confictura", "LivingWorld", key + ".v1"));
                if (!file.Exists || file.Length > 1024 || (file.Attributes & FileAttributes.ReparsePoint) != 0)
                    return false;

                string[] lines = File.ReadAllLines(file.FullName);
                if (lines.Length != 3 || lines[0] != "Confictura-Workers-Free-v1" || lines[2].Length != 64)
                    return false;
                foreach (char c in lines[2])
                    if (!Uri.IsHexDigit(c))
                        return false;
                string python = lines[1];
                string meter = Path.Combine(file.DirectoryName, lines[2], "usage.sqlite3");
                if (python.Length < 4 || python[1] != ':' || python[2] != '\\' ||
                    !String.Equals(Path.GetFileName(python), "python.exe", StringComparison.OrdinalIgnoreCase) ||
                    Path.GetFullPath(python) != python || !File.Exists(python) || !File.Exists(meter) || !OwnWorker())
                    return false;

                Python = python;
                Mode = Installed;
                Scope = "v1";
                Words = false;
                return true;
            }
            catch (Exception) { return false; }
        }

        internal static void Open()
        {
            string mode = Environment.GetEnvironmentVariable("SF_DIALOGUE_MODE");
            if (Array.IndexOf(Modes, mode) < 0)
                return;

            string run = Environment.GetEnvironmentVariable("SF_LAB_ROOT");
            string python = Environment.GetEnvironmentVariable("SF_DIALOGUE_PYTHON");
            if (run == null || Directory.GetCurrentDirectory() != run || Path.GetDirectoryName(run) != Root + @"\Runs" ||
                !File.Exists(Path.Combine(run, @"_lab\synthetic.dpapi")) || File.Exists(Path.Combine(run, @"_lab\origin")) ||
                Environment.GetEnvironmentVariable("SF_LAB_FIXTURE") != "synthetic" ||
                python != @"C:\Python313\python.exe" || !File.Exists(python) ||
                !File.Exists(WorkerPath(mode)))
                return;

            Python = python;
            Mode = mode;
            Scope = Mode == "workers-free" ? "synthetic" : "trial-" + Path.GetFileName(run);
            Words = Environment.GetEnvironmentVariable("SF_DIALOGUE_DETAIL") == "approved-noun";
            Enabled = true;
        }

        internal static int Revision { get { return Epoch; } }
        internal static bool Details { get { return Enabled && Words; } }
        internal static bool Available { get { return Enabled && Mode != null; } }

        internal static string Report()
        {
            return String.Format("Dialogue {0}. Started {1}, valid {2}, fallback {3}, dropped {4}, last {5}, active {6}.",
                !Available ? "local" : Mode == "workers-free" || Mode == Installed ? "Free" : "test", Attempts, Accepted,
                Fallback, Discarded, Last, Active != null);
        }

        internal static int BackoffSeconds
        {
            get
            {
                long remaining = Retry - Stopwatch.GetTimestamp();
                return remaining <= 0 ? 0 : (int)((remaining + Stopwatch.Frequency - 1) / Stopwatch.Frequency);
            }
        }

        internal static string OperatorReport()
        {
            int remaining = BackoffSeconds;
            string report = Report();
            if (remaining == 0)
                return report;
            return report + String.Format(" Local replies for at least {0}s. Usage limits still apply.", remaining);
        }

        internal static string Toggle(bool on)
        {
            if (on && !Enabled && (Mode == null || Mode == Installed) && !SelectInstalled())
                return "Dialogue stays local. Prepare the optional Workers Free component for this server login first.";

            if (Enabled != on)
            {
                Enabled = on;
                ++Epoch;
                if (Active != null)
                    Cancel(Active);
                LocalTalk.InterruptAll();
            }
            return OperatorReport();
        }

        private static void ClearExpired(Dictionary<Mobile, long> users, long now)
        {
            List<Mobile> done = null;
            foreach (KeyValuePair<Mobile, long> item in users)
                if (item.Value <= now || item.Key.Deleted)
                {
                    if (done == null)
                        done = new List<Mobile>();
                    done.Add(item.Key);
                }
            if (done != null)
                foreach (Mobile actor in done)
                    users.Remove(actor);
        }

        private static int Elapsed(Request work)
        {
            return (int)Math.Min(60000L, (Stopwatch.GetTimestamp() - work.Start) * 1000L / Stopwatch.Frequency);
        }

        internal static void Sweep()
        {
            long now = Stopwatch.GetTimestamp();
            if (Players.Count != 0)
                ClearExpired(Players, now);
            if (Actors.Count != 0)
                ClearExpired(Actors, now);
            if (Active != null && Active.Cancelled && Active.Result != null)
                Active = null;
        }

        private static void Note(string reason, int ms)
        {
            Last = reason;
            Action<string, int> observer = Observed;
            if (observer != null)
                observer(reason, ms);
        }

        internal static Request Start(Mobile visitor, Mobile actor, string facts)
        {
            if (!Available || visitor.AccessLevel != AccessLevel.Player || String.IsNullOrEmpty(facts))
                return null;
            if (Mode == Installed && (facts.Length > 90 || !facts.EndsWith("|-", StringComparison.Ordinal)))
                return null;
            Sweep();
            long now = Stopwatch.GetTimestamp();
            if (Active != null || now < Retry || Players.ContainsKey(visitor) || Actors.ContainsKey(actor) ||
                Players.Count >= 128 || Actors.Count >= 128)
            {
                ++Fallback;
                Note(Active != null ? "busy" : now < Retry ? "backoff" : "cooldown", 0);
                return null;
            }

            Request work = new Request { Frame = Mode + "|" + Scope + "|" + facts, Start = now, Epoch = Epoch };
            Players[visitor] = now + 10 * Stopwatch.Frequency;
            Actors[actor] = now + 6 * Stopwatch.Frequency;
            Active = work;
            ++Attempts;
            Note(facts.EndsWith("|-", StringComparison.Ordinal) ? "topic" : "detail", 0);
            try
            {
                if (ThreadPool.QueueUserWorkItem(Invoke, work))
                    return work;
            }
            catch (Exception) { }
            work.Result = "unavailable|";
            return work;
        }

        internal static void Cancel(Request work)
        {
            if (work == null || work.Cancelled || Active != work)
                return;
            work.Cancelled = true;
            ++Discarded;
            Note("discarded", Elapsed(work));
            if (work.Result != null)
                Active = null;
        }

        // Called only on the game thread. A late answer cannot replace the local line.
        internal static bool Poll(Request work, LocalTalk.Topic topic, string noun, out string line)
        {
            line = null;
            int elapsed = Elapsed(work);
            string data = work.Result;
            if (data == null && elapsed < 4000 && !work.Cancelled)
                return false;

            if (work.Epoch != Epoch || work.Cancelled || Active != work)
                return true;
            if (data != null)
                Active = null;
            else
                work.Cancelled = true;

            string[] parts = (elapsed >= 4000 || data == null ? "timeout|" : data).Split('|');
            string code = parts.Length == 2 && Array.IndexOf(Outcomes, parts[0]) >= 0 ? parts[0] : "response";
            if (code == "ok")
            {
                if (Fits(topic, noun, parts[1]))
                    line = parts[1];
                else
                    code = "content";
            }
            if (line == null)
            {
                ++Fallback;
                Failures = Math.Min(6, Failures + 1);
                int wait = code == "capacity" ? 300 : Math.Min(300, 30 << Failures);
                Retry = Stopwatch.GetTimestamp() + wait * Stopwatch.Frequency;
            }
            else
            {
                ++Accepted;
                Failures = 0;
            }
            Note(code, elapsed);
            return true;
        }

        // Conservative anchors for narrow questions. A fluent but unrelated answer falls back locally.
        internal static bool Fits(LocalTalk.Topic topic, string noun, string value)
        {
            if (!Safe(value))
                return false;
            string[] words = value.Split(new char[] { ' ', ',', '.', '!' }, StringSplitOptions.RemoveEmptyEntries);
            if (noun != "-")
                return topic == LocalTalk.Topic.Joy && Array.IndexOf(words, noun) >= 0;
            string anchors;
            switch (topic)
            {
                case LocalTalk.Topic.Joy:
                case LocalTalk.Topic.Wish:
                case LocalTalk.Topic.Rest: return true;
                case LocalTalk.Topic.Sound:
                    anchors = "sound sounds song songs singing hum humming hearing listening ring ringing rings crackling crackles echo echoes voices laughter whispers bells rhythm";
                    break;
                case LocalTalk.Topic.Taste:
                    anchors = "bread loaf crust butter honey cheese apple apples fruit berries milk food pie stew soup eating meat fish meal roasted tea coffee taste tastes";
                    break;
                case LocalTalk.Topic.Journey:
                    anchors = "road roads trails trail traveling travel journeys journey camp campfire sky hills fields walking path boots wandering";
                    break;
                case LocalTalk.Topic.Craft:
                    anchors = "craft crafting hands shaping tools gear work working hammer stone iron building making carving cutting forge ore pick wood timber needle thread";
                    break;
                case LocalTalk.Topic.Song:
                    anchors = "music melody songs song singing tune tunes humming rhythm voices";
                    break;
                case LocalTalk.Topic.Company:
                    anchors = "friends friend friendship laughter company sharing stories talking listening voices";
                    break;
                case LocalTalk.Topic.Season:
                    anchors = "summer spring autumn winter";
                    break;
                case LocalTalk.Topic.Scent:
                    anchors = "scent smell smells smelling aroma";
                    break;
                case LocalTalk.Topic.Tale:
                    anchors = "tale tales story stories legends books";
                    break;
                default: return false;
            }
            foreach (string word in words)
                if ((" " + anchors + " ").IndexOf(" " + word + " ", StringComparison.Ordinal) >= 0)
                    return true;
            return false;
        }

        private static bool Safe(string value)
        {
            if (value.Length < 8 || value.Length > 120 || !value.StartsWith("I ", StringComparison.Ordinal) ||
                (value[value.Length - 1] != '.' && value[value.Length - 1] != '!'))
                return false;
            for (int i = 1; i < value.Length - 1; ++i)
            {
                char c = value[i];
                if ((c < 'a' || c > 'z') && c != ',' && c != ' ')
                    return false;
            }
            return true;
        }

        private static void Invoke(object state)
        {
            Request work = (Request)state;
            string result = "unavailable|";
            try
            {
                if (work.Cancelled || Elapsed(work) >= 4000)
                    return;
                bool installed = Mode == Installed;
                if (installed && !OwnWorker())
                    return;
                string worker = WorkerPath(Mode);
                ProcessStartInfo info = new ProcessStartInfo(Python,
                    "-I -S -B \"" + worker + "\"" + (installed ? " --reply" : ""));
                info.WorkingDirectory = installed ? Path.GetDirectoryName(worker) : Root;
                info.UseShellExecute = false;
                info.CreateNoWindow = true;
                info.RedirectStandardInput = info.RedirectStandardOutput = info.RedirectStandardError = true;
                info.EnvironmentVariables.Clear();
                foreach (string key in new string[] { "SystemRoot", "WINDIR", "TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA" })
                {
                    string value = Environment.GetEnvironmentVariable(key);
                    if (!String.IsNullOrEmpty(value))
                        info.EnvironmentVariables[key] = value;
                }
                using (Process child = new Process())
                {
                    child.StartInfo = info;
                    if (!child.Start())
                        return;
                    try
                    {
                        if (work.Cancelled || Elapsed(work) >= 4000)
                            return;
                        byte[] bytes = Encoding.ASCII.GetBytes(work.Frame + "\n");
                        child.StandardInput.BaseStream.Write(bytes, 0, bytes.Length);
                        child.StandardInput.BaseStream.Close();
                        // No transcript or error text is read into a game log.
                        while (!work.Cancelled && Elapsed(work) < 4000 && !child.WaitForExit(25)) { }
                        if (!child.HasExited || child.ExitCode == 24)
                            result = "timeout|";
                        else if (child.ExitCode == 0 && !work.Cancelled)
                        {
                            char[] buffer = new char[145];
                            int n = child.StandardOutput.ReadBlock(buffer, 0, buffer.Length);
                            if (n > 1 && n < buffer.Length && buffer[n - 1] == '\n')
                                result = new string(buffer, 0, n - 1);
                        }
                    }
                    finally
                    {
                        if (!child.HasExited)
                        {
                            child.Kill();
                            child.WaitForExit(500);
                        }
                    }
                }
            }
            catch (Exception) { result = "unavailable|"; }
            finally { work.Result = result; }
        }
    }
}
