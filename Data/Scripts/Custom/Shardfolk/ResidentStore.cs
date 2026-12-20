using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Xml;
using System.Xml.Serialization;

namespace Server.Custom.Confictura.Shardfolk
{
    public sealed class ResidentRecord
    {
        public string Id, Incarnation, Request, Job, Trade, Territory, Intent;
        public int Serial, MapIndex, X, Y, Z, Experience, Controller, House, HeldItem;
        public long ResumeUtc, IntentEpoch, WindowUtc, Spent;
        public bool Retired;
        public List<ExperienceRecord> Memories = new List<ExperienceRecord>();
        public List<SettlementRecord> Transactions = new List<SettlementRecord>();
        public List<int> Gear = new List<int>();

        internal ResidentRecord Snapshot()
        {
            ResidentRecord result = (ResidentRecord)MemberwiseClone();
            result.Memories = Memories.ConvertAll<ExperienceRecord>(m => m.Snapshot());
            result.Transactions = Transactions.ConvertAll<SettlementRecord>(t => t.Snapshot());
            result.Gear = new List<int>(Gear);
            return result;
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

    public sealed class SettlementRecord
    {
        public string Id, Kind, State;
        public int Counterparty, Item, Quantity;
        public long Gold, Tax, CreatedUtc;

        internal SettlementRecord Snapshot()
        {
            return (SettlementRecord)MemberwiseClone();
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

    public sealed class ResidentState
    {
        public int Version;
        public string WorldKey, Generation;
        public long Sequence, SavedUtc;
        public bool Paused;
        public List<ResidentRecord> People = new List<ResidentRecord>();
        public List<ServiceRecord> Services = new List<ServiceRecord>();
        public List<SettlementRecord> Ledger = new List<SettlementRecord>();

        public List<VoyageRecord> Voyages = new List<VoyageRecord>();

        internal ResidentState Snapshot()
        {
            ResidentState result = (ResidentState)MemberwiseClone();
            result.Voyages = ShipCompany.Capture();
            result.People = People.ConvertAll<ResidentRecord>(p => p.Snapshot());
            result.Services = Services.ConvertAll<ServiceRecord>(s => s.Snapshot());
            result.Ledger = Ledger.ConvertAll<SettlementRecord>(t => t.Snapshot());
            return result;
        }
    }

    internal static class ResidentStore
    {
        private const string Folder = "ShardfolkState";
        private const string Head = Folder + "/HEAD";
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
        private static volatile string m_Failure;
        private static volatile string m_Published;

        internal static string Failure { get { return m_Failure; } }
        internal static string Published { get { return m_Published; } }

        internal static void Drain()
        {
            Idle.WaitOne();
        }

        private static void Check(bool success)
        {
            if (!success)
                throw new InvalidDataException("World/profile pair is incomplete or does not match.");
        }

        private static string Digest(string file)
        {
            using (SHA256 hash = SHA256.Create())
            using (FileStream input = File.OpenRead(file))
                return BitConverter.ToString(hash.ComputeHash(input)).Replace("-", "");
        }

        private static void Text(string path, string value)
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
            Guid key;
            long number;
            Check(pointer.Length == 2 && pointer[0].Length == 49 && pointer[0][16] == '-' &&
                Int64.TryParse(pointer[0].Substring(0, 16), out number) &&
                Guid.TryParseExact(pointer[0].Substring(17), "N", out key));
            string root = Path.Combine(Folder, pointer[0]);
            string manifest = Path.Combine(root, "manifest.sha256");
            Check(Digest(manifest) == pointer[1]);
            string[] rows = File.ReadAllLines(manifest);
            Check(rows.Length == Files.Length + 1);
            for (int i = 0; i < Files.Length; ++i)
            {
                string relative = "Saves/" + Files[i];
                string saved = Digest(Path.Combine(root, relative));
                Check(rows[i] == saved + "  " + relative && Digest(relative) == saved);
            }
            string profile = Path.Combine(root, "profiles.xml");
            Check(rows[Files.Length] == Digest(profile) + "  profiles.xml");
            XmlReaderSettings settings = new XmlReaderSettings();
            settings.DtdProcessing = DtdProcessing.Prohibit;
            settings.XmlResolver = null;
            settings.MaxCharactersInDocument = 67108864;
            using (XmlReader input = XmlReader.Create(profile, settings))
            {
                ResidentState state = (ResidentState)Codec.Deserialize(input);
                Check(state.Version == 0 && state.Sequence > 0 && Key(state) == pointer[0] &&
                    Guid.TryParseExact(state.WorldKey, "N", out key) && key != Guid.Empty);
                m_Published = pointer[0];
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
            m_Frozen = state.Snapshot();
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
            Idle.Set();
        }

        private static void Copy(string input, string output)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            using (FileStream source = new FileStream(input, FileMode.Open, FileAccess.Read, FileShare.Read))
            using (FileStream target = new FileStream(output, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                source.CopyTo(target, 131072);
                target.Flush(true);
            }
        }

        private static void Publish(object argument)
        {
            try
            {
                World.WaitForNativeWrites();
                ResidentState state = (ResidentState)argument;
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

                StringBuilder manifest = new StringBuilder();
                foreach (string relative in Files)
                {
                    string source = "Saves/" + relative;
                    string output = Path.Combine(temp, source);
                    Copy(source, output);
                    manifest.AppendLine(Digest(output) + "  " + source);
                }
                manifest.AppendLine(Digest(profiles) + "  profiles.xml");
                string file = Path.Combine(temp, "manifest.sha256");
                Text(file, manifest.ToString());
                string digest = Digest(file);
                Directory.Move(temp, root);
                string pointer = Path.Combine(Folder, state.Generation + ".next");
                Text(pointer, name + " " + digest);
                if (File.Exists(Head))
                    File.Replace(pointer, Head, null);
                else
                    File.Move(pointer, Head);
                File.Delete(Pending);
                m_Published = name;
                Console.WriteLine("Shardfolk pair complete {0}", name);
            }
            catch (Exception e)
            {
                m_Failure = "Unpublished pair, " + e.GetType().Name;
                Console.WriteLine("Shardfolk recovery required. {0}", m_Failure);
            }
            finally
            {
                Idle.Set();
            }
        }
    }
}
