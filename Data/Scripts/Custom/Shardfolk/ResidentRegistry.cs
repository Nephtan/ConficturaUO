using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;
using Server.Engines.PartySystem;
using Server.Items;
using Server.Mobiles;
using Server.Multis;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    public static partial class ResidentRegistry
    {
        private static readonly Dictionary<int, ResidentRecord> Bodies = new Dictionary<int, ResidentRecord>();
        private static readonly Dictionary<string, ResidentRecord> Requests = new Dictionary<string, ResidentRecord>(StringComparer.OrdinalIgnoreCase);
        private static readonly List<ResidentMobile> Loaded = new List<ResidentMobile>();
        private static readonly Dictionary<Mobile, NetState> Present = new Dictionary<Mobile, NetState>();
        private static ResidentState State;
        private static string m_Reason;
        private static bool m_Configured;
        private static bool m_Bound;
        private static int m_Cap;
        private static SettlementPlan m_Plan;
        private static SettlementBatch m_Batch;
        private static string m_Settlement = "No settlement batch.";
        internal static string SettlementStatus { get { return m_Batch == null ? m_Settlement : m_Batch.Status; } }
        // Legacy jobs still have schedules and identities. Only JobOrder is eligible for admission.
        private static readonly string[] SavedJobs = { "Miner", "Crafter", "Merchant", "Adventurer", "Mage", "Builder", "Socialite" };

        internal static string Reason { get { return m_Reason ?? ResidentStore.Failure; } }
        internal static bool Paused { get { return !m_Bound || Reason != null || State.Paused; } }
        internal static int Count { get { return Bodies.Count; } }
        internal static int Capacity { get { return m_Cap; } }
        internal static long Revision { get; private set; }
        internal static bool Healthy { get { return m_Bound && Reason == null; } }
        internal static int ActiveCount { get { return State == null || State.People == null ? 0 : State.People.FindAll(r => r != null && !r.Retired).Count; } }

        [CallPriority(Int32.MinValue)]
        public static void Configure()
        {
            if (m_Configured)
                return;

            m_Configured = true;
            World.CheckSaveAllowed += ReadyForSave;
            EventSink.ServerStarted += LogProfileIssues;
            World.SnapshotDrain += ResidentStore.Drain;
            World.SnapshotStatus += ResidentStore.Status;
            World.SnapshotStarting += Snapshot;
            World.SnapshotWritten += ResidentStore.Written;
            EventSink.WorldLoad += Bind;
            Mobile.WorldPresenceChanged += PresenceChanged;
            EventSink.Login += OnLogin;
            EventSink.Disconnected += OnDisconnected;

            try
            {
                string[] lines = File.ReadAllLines("Data/Shardfolk/Population.cfg");
                if (lines.Length != 1 || !Int32.TryParse(lines[0], out m_Cap) || m_Cap < 0 || m_Cap > 4096)
                    throw new InvalidDataException();

                HomeQuotas.Load();
                m_Plan = new SettlementPlan(File.ReadAllLines("Data/Shardfolk/Settlements.cfg"), SavedJobs);
                EventSink.ServerStarted += Startup;
                Locality.Load(JobOrder);
                DailyLife.Load(SavedJobs);
                CompanionParty.LoadGrowth();
                CraftChoice.Load();
                ResidentEconomy.Load(JobOrder);
                BuilderWork.Load(File.ReadAllLines("Data/Shardfolk/BuilderPlots.cfg"));
                State = ResidentStore.Open();
            }
            catch (Exception e)
            {
                Quarantine("Check Population.cfg, HomeQuotas.cfg, Settlements.cfg, Places.cfg, Routines.cfg, Crafters.cfg, Commerce.cfg, BuilderPlots.cfg and restore a complete world/profile pair. " + e.GetType().Name);
            }
        }

        private static void OnLogin(LoginEventArgs e)
        {
            UnseenHunt.Arrival(e.Mobile);
            NetState login = Attached(e.Mobile);
            if (login != null)
                Present[e.Mobile] = login;

            if (Reason != null && e.Mobile != null && e.Mobile.AccessLevel >= AccessLevel.Administrator)
                e.Mobile.SendMessage("Shardfolk read-only. " + Reason);
        }

        public static bool IsBody(Mobile m)
        {
            return m is ResidentMobile;
        }

        public static PlayerMobile AsOriginal(Mobile m)
        {
            return IsBody(m) ? null : m as PlayerMobile;
        }

        private static void OnDisconnected(DisconnectedEventArgs e)
        {
            if (e.Mobile != null)
                Present.Remove(e.Mobile);
        }

        private static NetState Attached(Mobile m)
        {
            if (m == null || !m.Player || m.Deleted || IsBody(m) || m.Account == null)
                return null;
            NetState login = m.NetState;
            return login != null && login.Running && login.Socket != null && login.Mobile == m &&
                login.Account == m.Account ? login : null;
        }

        internal static int ConnectedHumans()
        {
            int count = 0;
            // Reading Mobile.NetState can raise Disconnected and remove this
            // entry before the game loop drains the closed connections.
            foreach (Mobile human in new List<Mobile>(Present.Keys))
                if (IsHumanOnline(human))
                    ++count;
            return count;
        }

        public static bool IsHumanOnline(Mobile m)
        {
            NetState session;
            NetState login = Attached(m);
            return login != null && Present.TryGetValue(m, out session) && session == login;
        }

        internal static void Observe(ResidentMobile body)
        {
            Loaded.Add(body);
        }

        internal static void Quarantine(string reason)
        {
            if (m_Reason == null)
            {
                m_Reason = reason;
                Console.WriteLine("Shardfolk read-only. {0}", reason);
            }
        }

        private static bool Unique(string value, Dictionary<Guid, bool> keys)
        {
            Guid key;
            if (!Guid.TryParseExact(value, "N", out key) || key == Guid.Empty || keys.ContainsKey(key))
                return false;
            keys.Add(key, true);
            return true;
        }

        private static bool Match(ResidentRecord r, ResidentMobile m)
        {
            return m != null && !m.Deleted && m.GetType() == typeof(ResidentMobile) &&
                !m.Player && m.Account == null && m.NetState == null && m.AccessLevel == AccessLevel.Player &&
                r.Serial == (int)m.Serial && World.FindMobile(m.Serial) == m &&
                State.WorldKey == m.WorldKey && r.Id == m.ProfileKey && r.Incarnation == m.Incarnation;
        }

        private static void Bind()
        {
            if (m_Bound || Reason != null)
                return;
            try
            {
                // Configure runs before MapDefinitions. Validate route hints only once the facets exist.
                const string bends = "Data/Shardfolk/Bends.cfg";
                if (File.Exists(bends))
                {
                    try
                    {
                        RoadGraph.LoadBends(File.ReadAllLines(bends));
                    }
                    catch (Exception e)
                    {
                        Quarantine("Check Bends.cfg before restoring service. " + e.GetType().Name);
                        return;
                    }
                }

                Dictionary<Guid, bool> keys = new Dictionary<Guid, bool>();
                foreach (ResidentRecord profile in State.People)
                {
                    if (!Unique(profile.Id, keys) || !Unique(profile.Incarnation, keys) ||
                        !ValidRequest(profile.Request) || Array.IndexOf(SavedJobs, profile.Job) < 0 ||
                        profile.MapIndex < 0 || profile.MapIndex >= 7 ||
                        !Match(profile, World.FindMobile(profile.Serial) as ResidentMobile))
                        throw new InvalidDataException();

                    if (profile.Job == "Builder")
                        Console.WriteLine("Shardfolk legacy Builder {0} retained. Review trade mapping for {1}.",
                            (Serial)profile.Serial, profile.Request);
                    // Membership belongs to this server session alone, including older sidecars.
                    profile.Controller = 0;
                    if (profile.Intent == "Party")
                        profile.Intent = "Rest";
                    ResidentMobile resident = (ResidentMobile)World.FindMobile(profile.Serial);
                    CityHomes.ReadBills(resident, profile);
                    ResidentLoss.Validate(resident, profile);
                    Acquaintance.Prune(profile, DateTime.UtcNow.Ticks);
                    Requests.Add(profile.Request, profile);
                    Bodies.Add(profile.Serial, profile);
                }
                if (Bodies.Count != Loaded.Count)
                    throw new InvalidDataException();
                foreach (ResidentMobile body in Loaded)
                {
                    if (!Bodies.ContainsKey(body.Serial))
                        throw new InvalidDataException();
                }
                m_Plan.Sites = ResidentSpawn.Read(State.Spawns);
                IndexMarks(State.Marks);
                StallOrder.Bind(State);
                ResidentEconomy.Bind(State);
                BuilderWork.Verify(State);
                ShipCompany.Restore(State.Voyages);
                State.Voyages = null;
                QuestTome.RestoreVillains(State.Villains);
                State.Villains = null;
                CloneOfflinePlayerCharacters.CharacterClone.ReadServices(State);
                CompanionMemory.Restore(State);
                // After the entire matched pair is validated, before normal activity or
                // any independent legacy cap correction. Include retired bodies in custody.
                foreach (ResidentMobile body in Loaded)
                    ReviewSkills(body, Bodies[body.Serial]);
                m_Bound = true;
                foreach (ResidentMobile body in Loaded)
                {
                    ResidentRecord active = ActiveProfile(body);
                    if (active != null && body.SkillStart == 0)
                    {
                        // Before shared creation, residents inherited the unconfigured Mobile defaults.
                        // Keep custom limits and unknown origins intact for staff review.
                        if (body.SkillBoost == 0 && body.SkillEther == 0 && body.Skills.Cap == 7000 && body.StatCap == 225)
                            Server.Misc.CharacterCreation.ApplyStartingCaps(body);
                        else
                            Console.WriteLine("Shardfolk {0} retained unrecognized progression limits. Review before changing.", body.Serial);
                    }
                    ResidentLoss.Load(body, active);
                    ReconcileActivity(body, true);
                    ActorRoutine.RegisterResident(body);
                }
                Console.WriteLine("Shardfolk restored {0} active, {1} held.", ActiveCount, Count - ActiveCount);
            }
            catch (Exception)
            {
                Quarantine("Missing, duplicated or ambiguous identities. Restore a matched generation.");
            }
            finally
            {
                Loaded.Clear();
            }
        }

        private static void ReviewSkills(ResidentMobile body, ResidentRecord person)
        {
            if (!Match(person, body) || !OwnsContainers(body) || (person.Retired && body.Map != Map.Internal) ||
                (body.Kit != null && !body.Kit.Valid(body, person)))
                throw new InvalidDataException("Unverified resident skill owner.");
            DailyLife.UpgradeSkills(body, person);
            if (body.Opening >= SkillOpening.CheckTrade)
                Console.WriteLine("Shardfolk {0} skill adjustment held: {1}.", body.Serial, body.Opening);
        }

        public static bool IsResident(Mobile m)
        {
            ResidentRecord record;
            return m_Bound && Reason == null && IsBody(m) && Bodies.TryGetValue(m.Serial, out record) &&
                Match(record, (ResidentMobile)m);
        }

        internal static ResidentRecord ActiveProfile(ResidentMobile body)
        {
            if (!IsResident(body) || Bodies[body.Serial].Retired)
                return null;
            return Bodies[body.Serial];
        }

        private static void PresenceChanged(Mobile mobile)
        {
            ResidentMobile body = mobile as ResidentMobile;
            if (body != null)
                ReconcileActivity(body, false);
        }

        private static void ReconcileActivity(ResidentMobile body, bool loading)
        {
            ResidentRecord record = ActiveProfile(body);
            if (record == null)
                return;

            // Trips and tile leases are transient. Never resume a pre-death request.
            if (!body.Alive)
            {
                if (record.Intent != "Ghost")
                    ++record.IntentEpoch;
                record.Intent = "Ghost";
                ResidentTravel.Cancel(body);
            }
            else if (record.Intent == "Ghost" || (loading && record.Intent == "Travel"))
            {
                ++record.IntentEpoch;
                record.Intent = HuntingTrip.LoadedIntent(record);
            }
        }

        internal static bool MayDie(ResidentMobile body)
        {
            return !Paused && IsResident(body) && !Bodies[body.Serial].Retired;
        }

        private static bool Ready()
        {
            if (Removing || Reason != null || !m_Bound || ResidentEconomy.Busy || StallOrder.Busy || BuilderWork.Busy)
                return false;
            foreach (ResidentRecord record in State.People)
            {
                ResidentMobile body = record == null ? null : World.FindMobile(record.Serial) as ResidentMobile;
                if (record == null || !Match(record, body) || body.Opening == SkillOpening.Pending ||
                    !OwnsContainers(body) || (record.House != 0 && !BuilderWork.Title(body, record)))
                {
                    Quarantine("Identity or inventory ownership changed. Restore a complete pair.");
                    return false;
                }
            }
            return true;
        }

        private static void Snapshot()
        {
            ResidentStore.Begin(State);
        }

        private static bool ValidRequest(string request)
        {
            if (String.IsNullOrEmpty(request) || request.Length > 32)
                return false;

            foreach (char c in request)
            {
                if (!Char.IsLetterOrDigit(c) && c != '-')
                    return false;
            }
            return true;
        }

        private static bool CanChange()
        {
            return Thread.CurrentThread == Core.Thread && !World.Saving && !World.Loading && Ready();
        }

        private static bool FindPlace(Mobile operatorMobile, out Point3D point)
        {
            Map map = operatorMobile.Map;
            point = Point3D.Zero;
            if (map == null || map == Map.Internal || map.MapIndex < 0 || map.MapIndex > 6)
                return false;

            for (int d = 1; d <= 3; ++d)
            {
                for (int dx = -d; dx <= d; ++dx)
                {
                    for (int dy = -d; dy <= d; ++dy)
                    {
                        if (Math.Abs(dx) != d && Math.Abs(dy) != d)
                            continue;

                        Point3D p = new Point3D(operatorMobile.X + dx, operatorMobile.Y + dy, operatorMobile.Z);
                        if (SiteScan.Home(map, p) && operatorMobile.InLOS(p) && HomeQuotas.Available(State.People, map, p) &&
                            StandingSpots.Available(map, p, null, DateTime.UtcNow) &&
                            Region.Find(p, map) == operatorMobile.Region && RoadGraph.WalkAway(operatorMobile, map, p))
                        {
                            point = p;
                            return true;
                        }
                    }
                }
            }
            return false;
        }

        private static void Dress(ResidentMobile body, ResidentRecord record, Item item)
        {
            item.Movable = false;
            body.AddItem(item);
            record.Gear.Add(item.Serial);
        }

        internal static string Create(Mobile from, string job, string request)
        {
            if (from == null || from.AccessLevel < AccessLevel.Administrator || from.Deleted || !CanChange())
                return "Creation unavailable.";

            return Create(from, job, request, null);
        }

        private static string Create(Mobile from, string job, string request, string name)
        {
            ResidentRecord existing;
            if (!ValidRequest(request))
                return "Use a 1 to 32 character request key with letters, numbers or dashes.";
            if (Requests.TryGetValue(request, out existing))
                return "Existing request. " + Inspect(request);
            string gathering = FieldWork.Requested(job);
            if (gathering != null)
                job = "Miner";
            int craft = CraftChoice.Requested(job);
            if (craft >= 0)
                job = "Crafter";
            int index = Array.FindIndex(JobOrder, j => String.Equals(job, j, StringComparison.OrdinalIgnoreCase));
            Point3D place;
            bool local = String.Equals(job, "local", StringComparison.OrdinalIgnoreCase);
            if (!local && index < 0)
                return "Choose local, Gatherer, Miner, Woodcutter, Crafter, Merchant, Adventurer, Mage, Socialite, blacksmith, tailor, carpenter, tinker or bowyer.";
            if (Paused || ActiveCount >= m_Cap || !FindPlace(from, out place))
                return "Check pause state, global and local home limits and a clear nearby tile.";

            string occupation = local ? Locality.At(from.Map, place).Profession(State.People, from.Map, place, m_Plan.Excluded) : JobOrder[index];
            if (local)
            {
                occupation = m_Plan.Opening(State.People, from.Map, place, occupation, null);
                if (occupation == null)
                    return "No opening. Check district density and enabled professions.";
                return AdmitCareer(from.Map, place, occupation, request, name);
            }
            if (m_Plan.Excluded.ContainsKey(occupation))
                return "No opening. Check district density and enabled professions.";
            return Admit(from.Map, place, gathering ?? occupation, request, craft, name);
        }

        private static void Startup()
        {
            ResidentCommands.LogBuild();
            if (m_Plan != null && m_Plan.Target > 0 && Reason == null && m_Bound && !Paused)
                m_Batch = new SettlementBatch(m_Plan, 0);
        }

        internal static string Populate(Mobile from, int target)
        {
            if (from == null || from.AccessLevel < AccessLevel.Administrator || !IsHumanOnline(from) ||
                !CanChange() || Paused)
                return "Population changes unavailable.";
            if (target < 1 || target > m_Cap)
                return "Choose a total population from 1 to " + m_Cap + ".";
            if (m_Batch != null)
                return SettlementStatus;
            if (target <= ActiveCount)
                return "Already at or above that total.";
            m_Batch = new SettlementBatch(m_Plan, target);
            ++Revision;
            return SettlementStatus;
        }

        internal static void Settle()
        {
            if (m_Batch == null || World.Loading || World.Saving || Thread.CurrentThread != Core.Thread)
                return;
            try
            {
                if (Paused)
                    m_Settlement = "Population batch stopped while paused.";
                else if (!m_Batch.Step(State.People, m_Cap, Admit))
                    return;
                else
                    m_Settlement = m_Batch.Status;
            }
            catch (Exception e)
            {
                m_Settlement = "Settlement survey stopped. " + e.GetType().Name;
            }
            m_Batch = null;
            ++Revision;
            Console.WriteLine("Shardfolk {0}", m_Settlement);
        }

        // These fragments in the native name pool can call guards or open
        // stable, time and sell interactions when a visitor says the name.
        internal static bool CallsService(string given)
        {
            return given.IndexOf("garde", StringComparison.OrdinalIgnoreCase) >= 0 ||
                given.IndexOf("stable", StringComparison.OrdinalIgnoreCase) >= 0 ||
                given.IndexOf("time", StringComparison.OrdinalIgnoreCase) >= 0 ||
                given.IndexOf("sell", StringComparison.OrdinalIgnoreCase) >= 0;
        }

        private static string NewName(Map map, Point3D place, bool female)
        {
            Dictionary<string, bool> used = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);
            // Include offline characters, even when their displayed name is temporarily different.
            foreach (Mobile m in World.Mobiles.Values)
            {
                if (!(m is PlayerMobile) || m.Deleted)
                    continue;
                if (!String.IsNullOrEmpty(m.RawName))
                    used[m.RawName] = true;
                if (!String.IsNullOrEmpty(m.Name))
                    used[m.Name] = true;
            }
            IPooledEnumerable nearby = map.GetMobilesInRange(place, 12);
            try
            {
                foreach (Mobile m in nearby)
                    if (!String.IsNullOrEmpty(m.Name))
                        used[m.Name] = true;
            }
            finally
            {
                nearby.Free();
            }
            NameList pool = NameList.GetNameList(female ? "female" : "male");
            if (pool == null || pool.List.Length == 0)
                return null;

            int first = Utility.Random(pool.List.Length);
            string[] families = { "", " Vale", " Rowan", " Hill", " Reed", " Marsh", " Dale" };
            foreach (string surname in families)
            {
                for (int i = 0; i < pool.List.Length; ++i)
                {
                    string given = pool.List[(first + i) % pool.List.Length];
                    if (!String.IsNullOrEmpty(given) && given.Length + surname.Length <= 30 && !CallsService(given) &&
                        given.IndexOfAny(new char[] { ',', '<', '>', '[', ']', '{', '}' }) < 0 && !used.ContainsKey(given + surname))
                        return given + surname;
                }
            }
            return null;
        }

        private static string Admit(Map map, Point3D place, string occupation, string request)
        {
            return AdmitCareer(map, place, occupation, request, null);
        }

        private static string AdmitCareer(Map map, Point3D place, string occupation, string request, string name)
        {
            int craft = CraftChoice.Requested(occupation);
            return Admit(map, place, craft < 0 ? occupation : "Crafter", request, craft, name);
        }

        private static string Admit(Map map, Point3D place, string occupation, string request, int craft, string name)
        {
            string gathering = FieldWork.Requested(occupation);
            if (gathering != null)
                occupation = "Miner";
            if (!CanChange() || Paused || ActiveCount >= m_Cap || !ValidRequest(request) ||
                Requests.ContainsKey(request) || Array.IndexOf(JobOrder, occupation) < 0 || m_Plan.Excluded.ContainsKey(occupation) ||
                !HomeQuotas.Available(State.People, map, place) || !SiteScan.Home(map, place) ||
                !StandingSpots.Available(map, place, null, DateTime.UtcNow))
                return "No longer available.";
            bool female = Utility.RandomBool();
            if (name == null)
                name = NewName(map, place, female);
            else if (!CanName(name))
                return "Use an available single name of 2 to 16 characters.";
            if (name == null)
                return "Check the shard's name lists.";

            ResidentRecord r = new ResidentRecord();
            r.Id = Guid.NewGuid().ToString("N");
            r.Incarnation = Guid.NewGuid().ToString("N");
            r.Request = request;
            r.Job = occupation;
            r.Territory = Locality.Label(map, place);
            r.X = place.X;
            r.Y = place.Y;
            r.Z = place.Z;
            r.MapIndex = map.MapIndex;
            r.Intent = "Home";
            if (!ResidentEconomy.CanFund(r))
                return "No starting allowance available for this district.";
            try
            {
                ResidentMobile body = new ResidentMobile(State.WorldKey, r.Id, r.Incarnation);
                Server.Misc.CharacterCreation.ApplyStartingCaps(body);
                r.Serial = body.Serial;
                if (!Match(r, body))
                    throw new InvalidDataException();
                Requests.Add(request, r);
                Bodies.Add(r.Serial, r);
                State.People.Add(r);
                body.Female = female;
                body.Body = body.Female ? 0x191 : 0x190;
                body.Hue = Utility.RandomSkinHue();
                body.Name = name;
                if (gathering == "Gatherer")
                    r.Trade = FieldWork.Choose(body, r, State.People);
                else if (gathering == "Woodcutter")
                    r.Trade = FieldWork.TimberTrade;
                body.Title = "the " + FieldWork.Occupation(r).ToLowerInvariant();
                int color = DailyLife.Prepare(body, r, craft);
                ResidentBuild build = ResidentBuild.Select(r);
                build.Start(body);
                // Same starting needs as CharacterCreation. Never refill on login or restart.
                body.Hunger = body.Thirst = 20;
                body.Hits = body.HitsMax;
                body.Stam = body.StamMax;
                body.Mana = body.ManaMax;
                Dress(body, r, new Backpack());
                Wardrobe.Start(body, r, color, build);
                if (body.Backpack == null || body.BankBox == null || body.BankBox.Parent != body)
                    throw new InvalidDataException();
                if (!ResidentEconomy.Open(body, r, build))
                    throw new InvalidDataException("Incomplete starting allowance.");
                body.MoveToWorld(place, map);
                ActorRoutine.RegisterResident(body);
                if (body.Map != map || body.Location != place || !IsResident(body))
                    throw new InvalidDataException();
                ++Revision;
                return "Created. " + Inspect(request);
            }
            catch (Exception e)
            {
                Quarantine("Interrupted creation. " + e.GetType().Name);
                return Reason;
            }
        }

        internal static string Walk(string request, int facet, Point3D goal)
        {
            ResidentRecord r;
            if (!CanChange() || !ValidRequest(request) || !Requests.TryGetValue(request, out r) ||
                r.Retired || facet < 0 || facet >= 7)
                return "Unknown active resident or facet.";

            ResidentMobile body = World.FindMobile(r.Serial) as ResidentMobile;
            return ResidentTravel.Start(body, Map.Maps[facet], goal, 1, true) ?
                "Journey requested." : "Journey unavailable. Check route, pause, activity and restrictions.";
        }

        internal static List<ResidentMobile> DirectoryBodies()
        {
            List<ResidentMobile> list = new List<ResidentMobile>();
            if (m_Bound && Reason == null)
            {
                foreach (ResidentRecord row in State.People)
                {
                    if (row.Retired)
                        continue;
                    ResidentMobile body = World.FindMobile(row.Serial) as ResidentMobile;
                    if (ActiveProfile(body) == row)
                        list.Add(body);
                }
            }
            return list;
        }

        internal static List<ResidentMobile> HeldBodies()
        {
            List<ResidentMobile> held = new List<ResidentMobile>();
            if (Healthy)
            {
                foreach (ResidentRecord record in State.People)
                {
                    if (!record.Retired)
                        continue;
                    ResidentMobile body = World.FindMobile(record.Serial) as ResidentMobile;
                    if (HeldProfile(body) == record)
                        held.Add(body);
                }
            }
            return held;
        }

        internal static ResidentRecord HeldProfile(ResidentMobile body)
        {
            if (!IsResident(body) || body.Map != Map.Internal || !Bodies[body.Serial].Retired)
                return null;
            return Bodies[body.Serial];
        }

        internal static string Inspect(string request)
        {
            ResidentRecord r;
            if (!m_Bound || Reason != null || !ValidRequest(request) || !Requests.TryGetValue(request, out r))
                return Reason ?? "Unknown request key.";
            Mobile m = World.FindMobile(r.Serial);
            if (!IsResident(m))
                return "Identity check failed.";
            string role = r.Job == "Crafter" && !String.IsNullOrEmpty(r.Trade) ? r.Job + "/" + r.Trade : FieldWork.Occupation(r);
            string result = String.Format("{0} {1} {2} {3} {4} {5}", r.Request, role, r.Id, m.Serial,
                r.Retired ? "held" : r.Intent, m.Map);
            if (r.Job == "Builder")
                result += " Legacy profession retained. Review trade mapping.";
            if (r.House != 0)
                result += String.Format(" House {0} on facet {1} at {2} {3} {4}.", (Serial)r.House, r.MapIndex,
                    r.PlotX, r.PlotY, r.PlotZ);
            else if (r.PaidDeed != 0)
                result += " Paid deed " + (Serial)r.PaidDeed + (r.DeedMissing ? " missing. Check custody." : ".");
            return result;
        }

        internal static string Pause(bool pause)
        {
            if (!CanChange())
                return Reason ?? "Busy.";
            if (State.Paused != pause)
            {
                State.Paused = pause;
                ++Revision;
                if (pause)
                    CompanionParty.Check();
                if (pause)
                    LocalTalk.InterruptAll();
                if (pause && m_Batch != null)
                {
                    m_Batch = null;
                    m_Settlement = "Population batch cancelled by pause.";
                }
                foreach (ResidentRecord record in State.People)
                {
                    ++record.IntentEpoch;
                    Mobile body = World.FindMobile(record.Serial);
                    if (pause && body != null)
                    {
                        ((ResidentMobile)body).Fitting = null;
                        ((ResidentMobile)body).RefitPending = false;
                        ResidentTravel.Cancel((ResidentMobile)body);
                        if (record.Intent == "Travel")
                            record.Intent = body.Alive ? "Rest" : "Ghost";
                        body.Combatant = null;
                        body.Warmode = false;
                    }
                }
            }
            return pause ? "Paused." : "Resumed.";
        }

        internal static void ReviewRetirement(Mobile staff, string request)
        {
            if (staff == null || staff.AccessLevel < AccessLevel.Administrator || !IsHumanOnline(staff))
                return;
            ResidentRecord r;
            if (!Healthy || !ValidRequest(request) || !Requests.TryGetValue(request, out r))
                staff.SendMessage("No verified resident.");
            else
                RemovalReview.One(staff, World.FindMobile(r.Serial) as ResidentMobile);
        }

        internal static string Retire(string request)
        {
            ResidentRecord r;
            if (!CanChange() || !ValidRequest(request) || !Requests.TryGetValue(request, out r))
                return Reason ?? "No verified resident.";
            if (r.Retired)
                return "Already held.";
            ResidentMobile body = World.FindMobile(r.Serial) as ResidentMobile;
            // Direct retirement has the same obligations as the administrator's custody choice.
            if (body == null)
                return "No verified resident.";
            Removal plan = new Removal(new List<ResidentMobile> { body }, null, false);
            string problem = plan.Survey();
            if (problem != null)
                return problem;
            string result = plan.Apply(false);
            if (!plan.Applied)
                return result;
            return r.House != 0 ? "Retired to custody with title, bank and inventory intact." :
                "Retired to custody with bank and inventory intact.";
        }
    }
}
