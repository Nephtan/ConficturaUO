using System;
using System.Collections.Generic;
using System.IO;
using Server.Items;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class DailyLife
    {
        internal enum Shift { Early, Lunch, Late, Evening, Night }

        private sealed class Role
        {
            internal int Hour, Hue;
            internal SkillName Skill;
            internal SiteUse Early, Late, Alternate;
        }

        internal const int WorkRadius = 48;

        // Keep only the reached columns around the workplace, never the
        // search or its links. A different floor still needs a fresh walk.
        private sealed class FieldReach
        {
            private const int Radius = WorkRadius + 8;
            private const int Size = 2 * Radius + 1;
            private readonly System.Collections.BitArray m_Seen = new System.Collections.BitArray(Size * Size);
            private readonly Point3D m_Center;
            private readonly Point3D m_Start;
            private readonly Map m_Facet;
            private readonly DateTime m_Until;

            internal FieldReach(ResidentMobile body, Point3D center, RoadGraph.Search search, DateTime now)
            {
                m_Center = center;
                m_Start = body.Location;
                m_Facet = body.Map;
                m_Until = now.AddMinutes(3);
                foreach (Point3D point in search.DiscoveredTiles)
                    if (RoadGraph.Distance(point, center) <= Radius)
                        m_Seen[Index(point)] = true;
            }

            private int Index(Point3D p)
            {
                return (p.Y - m_Center.Y + Radius) * Size + p.X - m_Center.X + Radius;
            }

            internal bool Current(ResidentMobile body, DateTime now)
            {
                return now < m_Until && body.Map == m_Facet && body.Location == m_Start;
            }

            internal bool MayReach(Point3D spot)
            {
                return RoadGraph.Distance(spot, m_Center) > Radius || m_Seen[Index(spot)];
            }
        }

        // Keep the two latest misses so alternating a shop and a visit cannot loop.
        // Remember exact tiles only for small, exhausted walks to another floor.
        private sealed class MissedVisit
        {
            internal Point3D Origin;
            internal Waypoint Stop;
            internal DateTime Until;
            internal List<Point3D> Explored;
            internal bool WorkSpot;

            internal bool Current(ResidentMobile body, DateTime now)
            {
                // Resolving a stacked floor also depends on the walker's current elevation.
                return now < Until && body.Map == Stop.Facet &&
                    (Stop.Purpose != SiteUse.Shop || body.Z == Origin.Z) &&
                    (body.Location == Origin || (Explored != null && Explored.Contains(body.Location))) && Stop.Exists();
            }

            internal bool Matches(Waypoint site)
            {
                if (Stop.Purpose != site.Purpose || Stop.Facet != site.Facet || Stop.Focus != site.Focus)
                    return false;
                // One physical station can be both map art and a usable world object.
                return WorkSpot || (Stop.Entity == site.Entity && Stop.Generation == site.Generation);
            }
        }

        private enum SupplySearch { Shops, Stalls, Gather }

        private sealed class Outing
        {
            internal int Period, Choice, Slices, Visits;
            internal string Quiet;
            internal Map QuietMap;
            internal Point3D QuietHere;
            internal long QuietUntil;
            internal SiteUse[] VisitOrder;
            internal bool ChoosingVisit
            {
                get { return Work == WorkRoute.Need.None && VisitOrder != null && Choice < 4; }
            }
            internal long Epoch;
            internal long CheckedCrossing = -1;
            internal Waypoint Target, Last, Fallback, OtherFloor, Prospect;
            internal List<Serial> VisitedStalls;
            internal Serial PreviousShop;
            internal SiteScan Scan;
            internal SiteScan MissingStation;
            internal WorkshopVisit Workshop;
            internal WorkshopVisit DeferredWorkshop;
            internal bool CheckedWorkshops;
            internal CounterVisit Counter;
            internal WorkshopOrders.MetalSupply Metal;
            internal TextileWork.Supply Textiles;
            internal SupplySearch Materials;
            internal bool AskedAboutDressings, VisitedAdventurer, OfferedBow, HeardBow, OfferedStock;
            internal ResidentEconomy.PublicOffer StockListing;
            internal long? PaidStockEpoch;

            internal void Passed(Waypoint site)
            {
                if (VisitedStalls == null)
                    VisitedStalls = new List<Serial>();
                if (!VisitedStalls.Contains(site.Entity.Serial))
                    VisitedStalls.Add(site.Entity.Serial);
            }
            internal DressingLead Dressings;
            internal ResidentEconomy.DeliveryLead Delivery;
            internal ResidentEconomy.PublicOffer Appointment;
            internal WorkRoute.Need ShopTool;
            internal bool ShopInputs;

            internal void EndComparison()
            {
                ShopTool = WorkRoute.Need.None;
                ShopInputs = false;
            }

            internal DateTime CheckOffersAfter;
            internal bool TriedFieldEdge;
            internal FieldReach Field;
            internal MissedVisit Recent, Prior, TriedVisit;
            internal MissedVisit MissedShop, PriorShopMiss;

            internal bool Missed(Waypoint site)
            {
                if ((Recent != null && Recent.Matches(site)) || (Prior != null && Prior.Matches(site)))
                    return true;
                return site.Purpose == SiteUse.Shop &&
                    ((MissedShop != null && MissedShop.Matches(site)) ||
                    (PriorShopMiss != null && PriorShopMiss.Matches(site)));
            }

            // An unfinished search says nothing about access. Give a different
            // social stop one turn, then consider the same host normally again.
            internal bool TryAnotherVisit(ResidentMobile body, Waypoint site, DateTime now)
            {
                if (TriedVisit == null || !ChoosingVisit || !TriedVisit.Matches(site))
                    return false;
                MissedVisit previous = TriedVisit;
                TriedVisit = null;
                return now < previous.Until && body.Map == site.Facet && site.Exists() &&
                    !StandingSpots.Near(body.Map, body.Location, site.Focus, Math.Min(site.Reach, 2));
            }
            internal bool UsedStation, SoldHere;
            internal bool FollowedShopkeeper;
            internal WorkRoute.Need Work, ToolSearch;
            internal bool Walking;
            internal int SearchLimit;
            internal DateTime TryFoodAfter;
            internal SettlementRecord MissedBankAfter;
            internal List<Serial> MissedBanks;
            internal Serial WaitedAtBank;
            internal ResidentMobile LeavingBank, Passing;
            internal BankVisit.StreetBounds BankStreets;
            internal WorkshopRoad BankRoad;
            internal bool TryBankLink;
        }

        private static readonly Dictionary<string, Role> Roles = new Dictionary<string, Role>();
        private static readonly Dictionary<ResidentMobile, Outing> Days = new Dictionary<ResidentMobile, Outing>();
        private static readonly int[] Facets = new int[7];
        private static int MaxPlans, LocalPlans, Planned;
        private static bool Awake;
        private static DateTime FirstLogin;
        internal static int SpeechInterval { get; private set; }
        internal static event Action<ResidentMobile, string, string> Observed;

        private static int Number(string text, int limit)
        {
            int value;
            if (!Int32.TryParse(text, out value) || value < 0 || value > limit)
                throw new InvalidDataException("Invalid daily life setting.");
            return value;
        }

        private static SiteUse Venue(string text)
        {
            SiteUse use;
            if (!Enum.TryParse(text, out use) || text != use.ToString() || !Enum.IsDefined(typeof(SiteUse), use) ||
                use == SiteUse.Special || use == SiteUse.Portal || use == SiteUse.Door ||
                use == SiteUse.Plot || use == SiteUse.Residence || use == SiteUse.Handwork)
                throw new InvalidDataException("Invalid daily stop.");
            return use;
        }

        internal static void Load(string[] jobs)
        {
            bool header = false;
            foreach (string source in File.ReadAllLines("Data/Shardfolk/Routines.cfg"))
            {
                string line = source.Trim();
                if (line.Length == 0 || line.StartsWith("#"))
                    continue;
                string[] fields = line.Split('|');
                if (!header && fields.Length == 3)
                {
                    MaxPlans = Number(fields[0], 48);
                    LocalPlans = Number(fields[1], 48);
                    SpeechInterval = Number(fields[2], 3600);
                    header = true;
                    continue;
                }
                Role role = new Role();
                if (!header || fields.Length != 7 || Array.IndexOf(jobs, fields[0]) < 0 ||
                    !Enum.TryParse(fields[2], out role.Skill) || fields[2] != role.Skill.ToString() ||
                    !Enum.IsDefined(typeof(SkillName), role.Skill))
                    throw new InvalidDataException("Invalid daily occupation.");
                role.Hour = Number(fields[1], 23);
                role.Hue = Number(fields[3], 3000);
                role.Early = Venue(fields[4]);
                role.Late = Venue(fields[5]);
                role.Alternate = Venue(fields[6]);
                Roles.Add(fields[0], role);
            }
            if (Roles.Count != jobs.Length)
                throw new InvalidDataException("Missing daily occupation.");
            WorldActors.Released += Forget;
        }

        internal static void Forget(Mobile actor)
        {
            ResidentMobile resident = actor as ResidentMobile;
            if (resident != null)
            {
                InterruptTrip(resident);
                Errands.Forget(resident);
            }
        }

        // A detour cancels a quote and route plan, not the resident's meal clock.
        internal static void InterruptTrip(ResidentMobile resident)
        {
            resident.Fitting = null;
            Days.Remove(resident);
        }

        // The stable profile, not the order of registration or the system hash seed,
        // determines preferences, including the adventurer's weapon school.
        internal static int Trait(ResidentRecord profile, int stream, int size)
        {
            uint seed = 2166136261u ^ (uint)stream;
            foreach (char c in profile.Id)
                seed = unchecked((seed ^ c) * 16777619u);
            return (int)(seed % size);
        }

        internal const int StartingSkill = 50;

        internal static bool StartingPair(ResidentRecord person, bool fresh, out SkillName main, out SkillName partner)
        {
            main = Roles[person.Job].Skill;
            partner = main;
            if (FieldWork.Logger(person))
            {
                main = SkillName.Lumberjacking;
                partner = SkillName.Carpentry;
                return true;
            }
            if (person.Job == "Crafter")
            {
                // Never choose a new trade for a saved identity, even if disabled for admission.
                if (CraftChoice.Specialty(person.Trade) == null || !Enum.TryParse(person.Trade, out main))
                    return false;
                if (FieldWork.Metalworker(person))
                    partner = SkillName.Mining;
                else if (FieldWork.Woodworker(person))
                    partner = SkillName.Lumberjacking;
                else if (main == SkillName.Tailoring)
                    partner = SkillName.ArmsLore;
                else
                    return false;
                return true;
            }
            if (!String.IsNullOrEmpty(person.Trade))
                return false;
            if (FieldWork.Miner(person) && main == SkillName.Mining)
                partner = SkillName.Blacksmith;
            else if (person.Job == "Merchant" && main == SkillName.Mercantile)
                partner = SkillName.ArmsLore;
            else if (person.Job == "Mage" && main == SkillName.Magery)
                partner = SkillName.Meditation;
            else if (person.Job == "Socialite" && main == SkillName.Musicianship)
                partner = SkillName.Begging;
            else if (person.Job == "Adventurer" && main == SkillName.Healing)
                partner = ExpeditionKit.Skill(person);
            else if (!fresh && person.Job == "Builder" && main == SkillName.Carpentry)
                partner = SkillName.Lumberjacking;
            else
                return false;
            return true;
        }

        private static void SupplyPoints(Skills skills, Skill skill, int opening, int target, int total)
        {
            if (skill.BaseFixedPoint != opening ||
                (opening < target && !skills.TryGrant(skill, target - opening, null)) ||
                skill.BaseFixedPoint != target || skills.GetBaseTotal() != total)
                throw new InvalidDataException("Starting skill grant failed.");
        }

        // Only the new character can spend the optional final 20 creation points.
        // Existing characters keep their school, earned bases and all unrelated skills.
        private static SkillOpening OpenSkills(ResidentMobile body, ResidentRecord person, bool fresh)
        {
            SkillName main, partner;
            if (!StartingPair(person, fresh, out main, out partner) || main == partner)
                return SkillOpening.CheckTrade;
            Skills skills = body.Skills;
            Skill first = skills[main], second = skills[partner];
            Skill tactics = fresh && person.Job == "Adventurer" ? skills.Tactics : null;
            int before = skills.GetBaseTotal();
            int a = Math.Max(StartingSkill * 10, first.BaseFixedPoint);
            int b = Math.Max(StartingSkill * 10, second.BaseFixedPoint);
            int left = a - first.BaseFixedPoint, right = b - second.BaseFixedPoint;
            int after = before + left + right + (tactics == null ? 0 : 200);
            if (after > skills.Cap)
                return SkillOpening.TotalCap;
            if (a > first.CapFixedPoint || b > second.CapFixedPoint || (tactics != null && tactics.CapFixedPoint < 200))
                return SkillOpening.SkillCap;
            if ((left > 0 && first.Lock != SkillLock.Up) || (right > 0 && second.Lock != SkillLock.Up) ||
                (tactics != null && tactics.Lock != SkillLock.Up))
                return SkillOpening.Locked;
            if (after == before)
                return SkillOpening.Qualified;

            // Both deficits fit before the first grant. Any unexpected refusal or
            // callback drift fails the whole generation through Admit/Bind quarantine.
            SupplyPoints(skills, first, a - left, a, before + left);
            SupplyPoints(skills, second, b - right, b, before + left + right);
            if (tactics != null)
                SupplyPoints(skills, tactics, 0, 200, after);
            if (first.BaseFixedPoint != a || second.BaseFixedPoint != b)
                throw new InvalidDataException("Starting skills changed during a grant.");
            return fresh ? SkillOpening.Created : SkillOpening.Raised;
        }

        internal static void UpgradeSkills(ResidentMobile body, ResidentRecord person)
        {
            if (body.Opening == SkillOpening.Pending)
                body.Opening = OpenSkills(body, person, false);
        }

        internal static int Prepare(ResidentMobile body, ResidentRecord profile, int craft)
        {
            if (body.Opening != SkillOpening.Pending || body.Skills.GetBaseTotal() != 0)
                throw new InvalidDataException("Starting skills require a new resident.");
            if (profile.Job == "Crafter")
                profile.Trade = CraftChoice.Choose(profile, craft).ToString();
            body.Opening = OpenSkills(body, profile, true);
            if (body.Opening != SkillOpening.Created)
                throw new InvalidDataException("Invalid starting skills.");
            Utility.AssignRandomHair(body);
            return Roles[profile.Job].Hue;
        }

        // The historical timetable is retained for comparison. Current uses completed outings.
        internal static Shift Schedule(ResidentRecord profile, int minutes, out int period)
        {
            int left;
            return Schedule(profile, minutes, out period, out left);
        }

        internal static Shift Schedule(ResidentRecord profile, int minutes, out int period, out int left)
        {
            int elapsed = minutes + 1440 - 60 * Roles[profile.Job].Hour - Trait(profile, 1, 91) + 45;
            int minute = elapsed % 1440;
            int lunch = 270 + Trait(profile, 2, 61);
            Shift shift = minute < lunch ? Shift.Early : minute < lunch + 60 ? Shift.Lunch :
                minute < 660 ? Shift.Late : minute < 930 ? Shift.Evening : Shift.Night;
            int boundary = shift == Shift.Early ? lunch : shift == Shift.Lunch ? lunch + 60 :
                shift == Shift.Late ? 660 : shift == Shift.Evening ? 930 : 1440;
            left = boundary - minute;
            period = (elapsed / 1440) * 5 + (int)shift;
            return shift;
        }

        internal static Shift Current(ResidentRecord profile, out int period)
        {
            // Route preferences change between outings. A shop can close while a worker
            // is on the way, but a change of hour never abandons an order or journey.
            ResidentMobile body = World.FindMobile(profile.Serial) as ResidentMobile;
            period = body == null ? 0 : body.OutingNumber;
            if (body != null && body.OnBreak)
                return profile.House != 0 || Trait(profile, 11, 2) == 0 ? Shift.Night : Shift.Lunch;
            return ((period + Trait(profile, 1, 2)) & 1) == 0 ? Shift.Early : Shift.Late;
        }

        internal static void ListedStock(ResidentMobile body, ResidentEconomy.PublicOffer listing)
        {
            Outing trip;
            if (Days.TryGetValue(body, out trip) && trip.Period == body.OutingNumber && trip.Choice >= 2)
                trip.StockListing = listing;
        }

        // Payment runs on the customer's turn. Only acknowledge that exact public
        // listing here. The seller keeps the normal wait, priority and rest rules.
        internal static void SoldStock(ResidentMobile body, ResidentEconomy.PublicOffer listing)
        {
            Outing trip;
            if (listing != null && Days.TryGetValue(body, out trip) && trip.OfferedStock &&
                trip.Period == body.OutingNumber && trip.StockListing == listing)
            {
                trip.StockListing = null;
                trip.PaidStockEpoch = trip.Epoch;
            }
        }

        internal static void FinishOuting(ResidentMobile body, ResidentRecord profile, string reason)
        {
            ++body.OutingNumber;
            // Rest only between tasks. An ongoing job can outlast any clock period.
            if (body.OnBreak)
                body.OnBreak = false;
            else if (++body.OutingsSinceRest >= 3 + Trait(profile, 57 + body.OutingNumber, 5))
            {
                body.OnBreak = true;
                body.OutingsSinceRest = 0;
            }
            Notice(body, "finish", reason);
        }

        internal static void Slice(bool populated)
        {
            Planned = 0;
            Locality.BeginPulse();
            Array.Clear(Facets, 0, Facets.Length);
            if (populated && !Awake)
                FirstLogin = DateTime.UtcNow;
            if (!populated && Awake)
            {
                Errands.Sleep();
                Days.Clear();
            }
            Awake = populated;
            DateTime now = DateTime.UtcNow;
            Neighborhood.Sweep(now, populated);
            int share = populated && MaxPlans > 1 && LocalPlans > 0 ? Math.Max(1, MaxPlans / 4) : 0;
            CompanionLife.Reserve(share, now);
        }

        internal static bool Nearby(ResidentMobile body)
        {
            IPooledEnumerable clients = body.GetClientsInRange(Core.GlobalMaxUpdateRange);
            try
            {
                foreach (NetState client in clients)
                    if (ResidentRegistry.IsHumanOnline(client.Mobile))
                        return true;
            }
            finally
            {
                clients.Free();
            }
            return false;
        }

        internal static bool CanWait(Mobile actor)
        {
            return Awake && MaxPlans > 1 && LocalPlans > 0 && Locality.Here(actor).Decisions > 0;
        }

        internal static bool HoldCivic(Mobile actor, DateTime utc)
        {
            if (Facets[actor.Map.MapIndex] >= Math.Max(1, LocalPlans / 2))
                return false;
            return ChargeCivic(actor, utc);
        }

        internal static bool CivicSlot(Mobile actor, DateTime utc)
        {
            // A reserved turn was already charged against all three budgets on this pulse.
            return CompanionLife.Take(actor, utc) || ChargeCivic(actor, utc);
        }

        private static bool ChargeCivic(Mobile actor, DateTime utc)
        {
            if (!Awake || Planned >= MaxPlans || !WorldActors.Playable(actor.Map) ||
                Facets[actor.Map.MapIndex] >= LocalPlans || utc < FirstLogin.AddSeconds(2 + (int)actor.Serial % 24))
                return false;
            if (!Locality.Available(actor))
                return false;
            Locality.Charge(actor);
            ++Planned;
            ++Facets[actor.Map.MapIndex];
            return true;
        }

        internal static bool Started(ResidentRecord profile, DateTime utc)
        {
            return Awake && profile != null && utc >= FirstLogin.AddSeconds(2 + Trait(profile, 7, 24));
        }

        internal static void Survey(ResidentMobile body)
        {
            Outing trip;
            if (!Awake || Planned >= MaxPlans || World.Loading || World.Saving || body.Deleted ||
                !Days.TryGetValue(body, out trip) || trip.Target != null || !WorldActors.Playable(body.Map))
                return;

            // A crafter checks for local materials before choosing a destination.
            // Share the same spare slot. Only a normal work turn can use the result.
            SiteScan scan = trip.Scan;
            bool prospecting = trip.Work == WorkRoute.Need.DiggingTool;
            if (scan == null && trip.Metal != null)
            {
                scan = trip.Metal.Pending;
                prospecting = true;
            }
            if (scan == null && trip.Textiles != null)
                scan = trip.Textiles.Pending;
            if (scan == null || !scan.CanSurvey(body.Map, prospecting) ||
                Facets[body.Map.MapIndex] >= LocalPlans || !Locality.Available(body))
                return;

            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            DateTime now = DateTime.UtcNow;
            if (!ResidentTravel.CanTravel(body, profile) || trip.Epoch != profile.IntentEpoch ||
                now.Ticks < profile.ResumeUtc || !Started(profile, now) || ResidentTravel.Busy(body) ||
                ResidentPortal.Waiting(body) || FieldWork.Busy(body) || CraftWork.Busy(body))
                return;

            int period;
            Current(profile, out period);
            if (trip.Period != period || !RoadGraph.PublicFloor(body.Map, body.Location))
                return;

            ++Planned;
            ++Facets[body.Map.MapIndex];
            Locality.Charge(body);
            scan.Survey(body.Map, prospecting);
        }

        internal static int PlanLimit { get { return MaxPlans; } }

        internal static bool HasRoom { get { return Planned < MaxPlans; } }

        internal static bool AtShare(ResidentMobile body)
        {
            return HasRoom && Facets[body.Map.MapIndex] >= LocalPlans;
        }

        internal static void Plan(ResidentMobile body, ResidentRecord profile, DateTime now, out bool retry, bool borrowed)
        {
            retry = false;
            // ActorRoutine supplies the combat bridge's local clock. Durable
            // cooldowns and the initial stagger use UTC on every host.
            now = now.ToUniversalTime();
            if (!Awake || !ResidentTravel.CanTravel(body, profile) || !Started(profile, now))
                return;
            Outing shopping;
            bool privateSteps = HomeLife.Passage(body, profile) || CounterVisit.Interrupted(body, profile) ||
                (Days.TryGetValue(body, out shopping) && shopping.Counter != null && shopping.Counter.Active);
            bool accessible = privateSteps || RoadGraph.PublicFloor(body.Map, body.Location);
            // Capacity is shared. Missing a slot starts no personal delay or reservation.
            // ActorRoutine checks the worker and the task again on the next ordinary turn.
            // An invited reply may be due before the visitor's next errand.
            // Give it the usual retry when this pulse has no room.
            bool reply = !privateSteps && Neighborhood.ReplyDue(body, now);
            bool ready = (reply || now.Ticks >= profile.ResumeUtc) && accessible &&
                (privateSteps || Locality.Here(body).Decisions > 0);
            if (borrowed && !ready)
                return;
            if (Planned >= MaxPlans || (!borrowed && Facets[body.Map.MapIndex] >= LocalPlans))
            {
                retry = ready;
                return;
            }
            if (!privateSteps && (!accessible || !Locality.Available(body)))
            {
                retry = ready;
                // A gathering trip can be interrupted inside a champion area. Only offer the
                // walk back to a nearby public work center. No errands or payments here.
                if (body.Region is Server.Engines.CannedEvil.ChampionSpawnRegion &&
                    Locality.Here(body).Decisions == 0 && now.Ticks >= profile.ResumeUtc &&
                    !HuntingTrip.Underway(profile) && RoadGraph.PublicFloor(body.Map, body.Location) &&
                    ActorRoutine.Offer(body, ActorRoutine.Activity.Travel, LeaveEncounter))
                {
                    ++Planned;
                    ++Facets[body.Map.MapIndex];
                }
                return;
            }
            if (!privateSteps && (Recital.Plan(body, profile, now) ||
                (reply && ActorRoutine.Offer(body, ActorRoutine.Activity.Social, Neighborhood.Respond)) ||
                Outfitter.Plan(body, profile, now)))
            {
                ++Planned;
                Locality.Charge(body);
                ++Facets[body.Map.MapIndex];
                return;
            }
            if (now.Ticks < profile.ResumeUtc)
                return;
            int period;
            Shift shift = Current(profile, out period);
            ActorRoutine.Activity kind = shift == Shift.Night ? ActorRoutine.Activity.Rest :
                shift == Shift.Evening || shift == Shift.Lunch ? ActorRoutine.Activity.Social : ActorRoutine.Activity.Work;
            if (BankVisit.Inside(body) || HuntingTrip.Underway(profile))
                kind = ActorRoutine.Activity.Work;
            if (ActorRoutine.Offer(body, kind, Advance))
            {
                ++Planned;
                Locality.Charge(body);
                ++Facets[body.Map.MapIndex];
            }
        }

        private static bool LeaveEncounter(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            Point3D home = WorkCenter(body, profile);
            if (home == body.Location || Locality.At(body.Map, home).Decisions == 0 ||
                !RoadGraph.PublicFloor(body.Map, home) || !ResidentTravel.StartLocal(body, home, 0, true))
                return false;

            Days.Remove(body);
            Wait(profile, now.ToUniversalTime(), 45);
            return true;
        }

        private static readonly SiteUse[] SocialStops = { SiteUse.Hangout, SiteUse.Citizen, SiteUse.Shop };

        private static SiteUse[] VisitOrder(ResidentRecord profile, int facet, DateTime now, int first, int start)
        {
            SiteUse[] stops = new SiteUse[4];
            for (int i = 0; i < stops.Length; ++i)
                stops[i] = SocialStops[(first + i) % SocialStops.Length];
            if (start == 3)
                return stops;

            // Acquaintance.Store appends visits in order, including arrivals on the same clock tick.
            int count = Math.Min(SocialStops.Length, stops.Length - start);
            bool[] seen = new bool[stops.Length];
            int latest = -1;
            foreach (ExperienceRecord note in profile.Memories)
            {
                SiteUse place;
                if (!Neighborhood.Firsthand(facet, note, now, out place))
                    continue;
                int index = Array.IndexOf(stops, place, start, count);
                if (index >= 0)
                {
                    seen[index] = true;
                    latest = index;
                }
            }
            if (!seen[start])
                return stops;

            // Keep personal preferences within each group. No stop is required or ruled out.
            SiteUse[] order = (SiteUse[])stops.Clone();
            int next = start;
            for (int i = start; i < start + count; ++i)
                if (!seen[i])
                    order[next++] = stops[i];
            for (int i = start; i < start + count; ++i)
                if (seen[i] && i != latest)
                    order[next++] = stops[i];
            order[next] = stops[latest];
            if (start == 0)
                order[3] = order[0];
            return order;
        }

        private static SiteUse Stop(ResidentMobile body, ResidentRecord profile, Shift shift, Outing trip,
            Locality area, DateTime now)
        {
            if (shift == Shift.Night || trip.Choice >= 4)
                return SiteUse.Residence;
            int choice = trip.Choice;
            if (choice == 0 && trip.Visits % 4 == 3 && shift != Shift.Lunch)
                return area.Errand;
            if (shift == Shift.Lunch || shift == Shift.Evening || profile.Job == "Socialite" || choice >= 2)
            {
                int first = Trait(profile, 9 + trip.Period, 3);
                if (shift == Shift.Lunch)
                    first = 0;
                // A memory expiring mid-walk must not change an active search or destination.
                if (trip.VisitOrder == null)
                    trip.VisitOrder = VisitOrder(profile, body.Map.MapIndex, now, first + trip.Visits, choice);
                return trip.VisitOrder[choice];
            }
            // Vary a working shift with an errand between bouts of work.
            // If the first stop failed, keep trying the other job sites first.
            if (trip.Visits % 2 == 1 && choice == 0)
            {
                SiteUse supply = profile.Job == "Merchant" || profile.Job == "Miner" ? SiteUse.Shop : SiteUse.Bank;
                return trip.Last != null && trip.Last.Purpose == supply ?
                    (supply == SiteUse.Bank ? SiteUse.Shop : SiteUse.Bank) : supply;
            }
            return Workplace(profile, shift, choice == 1);
        }

        internal static SiteUse Workplace(ResidentRecord profile, Shift shift, bool alternate)
        {
            Role role = Roles[profile.Job];
            if (FieldWork.Logger(profile))
                return alternate || shift == Shift.Late ? SiteUse.Shop : SiteUse.Tree;
            SiteUse site = alternate ? role.Alternate : shift == Shift.Early ? role.Early : role.Late;
            // Routines.cfg describes the smith's anvil and forge. Other crafts
            // need a supplier or materials when that day's first choice fails.
            if (profile.Job != "Crafter" || profile.Trade == "Blacksmith" ||
                (site != SiteUse.Anvil && site != SiteUse.Forge))
                return site;
            bool timber = profile.Trade == "Carpentry" || profile.Trade == "Bowcraft";
            if (!alternate)
                return timber ? SiteUse.Tree : SiteUse.Shop;
            if (timber)
                return shift == Shift.Early ? SiteUse.Shop : SiteUse.Tree;
            return SiteUse.Bank;
        }

        internal static bool Eligible(ResidentMobile body, Waypoint target)
        {
            if (body == null || body.Deleted || target == null || !target.Exists() || target.Facet != body.Map ||
                !MerchantWork.StreetAccess(target) ||
                !RoadGraph.CanVisit(body, target.Facet, target.Focus))
                return false;
            Mobile host = target.Entity as Mobile;
            if (host == null)
            {
                Item item = target.Entity as Item;
                if (item == null)
                    return true;
                if (!item.Visible || !item.IsAccessibleTo(body))
                    return false;
                if (target.Purpose != SiteUse.Forge && target.Purpose != SiteUse.Anvil && target.Purpose != SiteUse.Mill)
                    return true;
                // A station can be picked up or change form without moving.
                Waypoint current = item.Movable ? null : Waypoint.For(item);
                return current != null && current.Purpose == target.Purpose;
            }
            if (target.Purpose == SiteUse.Shop)
            {
                Server.Mobiles.BaseVendor vendor = host as Server.Mobiles.BaseVendor;
                if (vendor == null || !vendor.IsActiveVendor || (!vendor.IsActiveSeller && !vendor.IsActiveBuyer) ||
                    !vendor.CheckVendorAccess(body))
                    return false;
            }
            long version;
            Capability flags = WorldActors.Resolve(host, out version);
            return !host.Hidden && !host.Warmode && host.Combatant == null && host.Alive &&
                (!(host is Server.Mobiles.BaseVendor) || (flags & Capability.Trade) != 0 || target.Purpose != SiteUse.Hangout) &&
                (target.Purpose != SiteUse.Citizen || CivicWalk.Neighbor(host)) &&
                (flags & (Capability.Controlled | Capability.Summon | Capability.Contract | Capability.Clone)) == 0 &&
                version == target.Generation;
        }

        // Prefer a nearby point from this resident's real itinerary. Otherwise
        // remember the actual position, including an unmarked stretch of road.
        internal static Point3D LossSite(ResidentMobile body)
        {
            Outing trip;
            if (Days.TryGetValue(body, out trip))
            {
                Waypoint a = trip.Target;
                Waypoint b = trip.Last;
                if (a != null && a.Facet == body.Map && RoadDanger.Nearby(body.Location, a.Focus) &&
                    (b == null || b.Facet != body.Map || !RoadDanger.Nearby(body.Location, b.Focus) ||
                    RoadGraph.Distance(body.Location, a.Focus) <= RoadGraph.Distance(body.Location, b.Focus)))
                    return a.Focus;
                if (b != null && b.Facet == body.Map && RoadDanger.Nearby(body.Location, b.Focus))
                    return b.Focus;
            }
            return body.Location;
        }

        internal static bool BusyCounter(ResidentMobile visitor, Waypoint target)
        {
            if (!(target.Entity is Mobile))
                return false;

            int waiting = 0;
            IPooledEnumerable crowd = target.Facet.GetMobilesInRange(target.Focus, Math.Min(2, target.Reach));
            try
            {
                foreach (Mobile m in crowd)
                    if (m != visitor && m is ResidentMobile && m.Alive && !m.Hidden &&
                        Math.Abs(m.Z - target.Focus.Z) <= 16 && ++waiting >= 3)
                        return true;
            }
            finally
            {
                crowd.Free();
            }
            return false;
        }

        internal static void Notice(ResidentMobile body, string what, string detail)
        {
            Action<ResidentMobile, string, string> seen = Observed;
            if (seen != null)
                seen(body, what, detail);
        }

        internal static void RequestPassage(ResidentMobile waiting, ResidentMobile walker)
        {
            Outing trip;
            if (Days.TryGetValue(waiting, out trip) && trip.Passing == null && trip.Target == null &&
                !ResidentTravel.Busy(waiting) && ResidentTravel.CanTravel(waiting, ResidentRegistry.ActiveProfile(waiting)))
            {
                trip.Passing = walker;
                ActorRoutine.Wake(waiting);
            }
        }

        internal static void RequestRoom(ResidentMobile waiting, ResidentMobile visitor)
        {
            Outing trip;
            if (Days.TryGetValue(waiting, out trip) && !ResidentTravel.Busy(waiting) &&
                ResidentTravel.CanTravel(waiting, ResidentRegistry.ActiveProfile(waiting)))
            {
                trip.LeavingBank = visitor;
                Notice(waiting, "bank-landing", "requested");
            }
        }

        internal static void Wait(ResidentRecord profile, DateTime now, int seconds)
        {
            profile.ResumeUtc = now.AddSeconds(seconds).Ticks;
        }

        private static string Reflection(string career)
        {
            switch (career)
            {
                case "blacksmith": return "I'm going over the hammer strokes. A crooked edge is hard to put right.";
                case "tailor": return "I'm working out how to cut two sleeves from one length of cloth.";
                case "carpenter": return "I'm figuring the angle for a chair back. Too straight and nobody sits long.";
                case "tinker": return "I'm puzzling out a catch you could open with one hand.";
                case "bowyer": return "I'm thinking about how far to taper the ends of a bow.";
                case "Miner": return "I'm looking for a different way up to the rock face.";
                case "Woodcutter": return "I'm thinking where to make the first cut so a tree falls clear.";
                case "Mage": return "I'm going over the words of a spell under my breath.";
                case "Adventurer": return "I'm practicing my footing. I nearly crossed my feet that time.";
                case "Socialite": return "I'm trying to remember the last verse of a song.";
                case "Merchant": return "I'm figuring what I could afford to pay for my next lot.";
            }
            return null;
        }

        // A short pause on an ordinary free turn. No item use, craft, casting,
        // skill check or trip to the counter. A real commitment always comes first.
        private static bool QuietTurn(ResidentMobile body, ResidentRecord profile, Outing trip, DateTime now, int delay)
        {
            if (body.OnBreak || !ActorRoutine.OwnsStep(body) || !ResidentTravel.CanTravel(body, profile) ||
                ResidentTravel.Busy(body) || !RoadGraph.PublicFloor(body.Map, body.Location) ||
                trip.Appointment != null || trip.Workshop != null || trip.Counter != null ||
                trip.ToolSearch != WorkRoute.Need.None || HuntingTrip.Underway(profile) ||
                TextileWork.Busy(body) || Errands.Hungry(body, profile, now) ||
                ResidentEconomy.OpenOffer(body, now) != null || WorkRoute.SaleItem(body, profile) != null)
                return false;
            string career = SettlementPlan.Career(profile);
            string thought = Reflection(career);
            if (thought == null)
                return false;

            profile.Intent = "Rest";
            Wait(profile, now, delay);
            trip.Quiet = thought;
            trip.QuietMap = body.Map;
            trip.QuietHere = body.Location;
            trip.QuietUntil = profile.ResumeUtc;
            if (body.Body.IsHuman && Nearby(body))
                body.Animate(career == "Adventurer" ? 31 : 5, 5, 1, true, false, 0);
            Notice(body, "quiet", career);
            FinishOuting(body, profile, "quiet");
            return true;
        }

        internal static string QuietReply(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            Outing trip;
            if (body == null || !Days.TryGetValue(body, out trip) || trip.Quiet == null ||
                trip.QuietMap != body.Map || trip.QuietHere != body.Location || trip.Epoch != profile.IntentEpoch ||
                trip.QuietUntil <= now.Ticks || trip.QuietUntil != profile.ResumeUtc || profile.Intent != "Rest" ||
                !ResidentTravel.CanTravel(body, profile) || ResidentTravel.Busy(body))
                return null;
            return trip.Quiet;
        }

        internal static bool CanHearBow(ResidentMobile body)
        {
            Outing trip;
            return !body.OnBreak && (!Days.TryGetValue(body, out trip) || (!trip.OfferedBow && !trip.HeardBow));
        }

        // Once local detours have failed, treat foot traffic like a busy
        // landing. Alternate can continue the outing without blacklisting the door.
        internal static void CrowdedBankRoad(ResidentMobile body, long epoch, Point3D goal)
        {
            Outing trip;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person == null || person.IntentEpoch != epoch || !Days.TryGetValue(body, out trip) ||
                trip.Epoch != epoch || !trip.Walking ||
                (trip.Work != WorkRoute.Need.Cash && trip.Work != WorkRoute.Need.Store))
                return;
            Waypoint stop = trip.Target;
            if (stop == null || stop.Purpose != SiteUse.Bank || stop.Facet != body.Map ||
                stop.Focus != goal || !stop.Exists() || !BankVisit.Entrance(stop.Entity as PublicDoor) ||
                RoadGraph.Distance(WorkCenter(body, person), goal) > WorkRadius)
                return;

            trip.Target = null;
            Notice(body, "bank-road", "crowded");
        }

        internal static void MissedHost(ResidentMobile body, long epoch, Point3D goal, RoadGraph.Search route, DateTime now)
        {
            Outing trip;
            if (route.ClearApproach || route.Origin != body.Location ||
                !Days.TryGetValue(body, out trip) || !trip.Walking || trip.Epoch != epoch)
                return;

            Waypoint stop = trip.Target;
            if (stop == null || stop.Facet != body.Map || stop.Focus != goal)
                return;
            if (!route.Exhausted)
            {
                if (trip.ChoosingVisit && route.Finished && route.Path == null && route.AtStart &&
                    stop.Entity is Mobile && Array.IndexOf(SocialStops, stop.Purpose) >= 0 && stop.Exists())
                    trip.TriedVisit = new MissedVisit { Origin = body.Location, Stop = stop, Until = now.AddMinutes(3) };
                return;
            }
            if (stop.Purpose == SiteUse.Bank && stop.Entity is PublicDoor &&
                (trip.Work == WorkRoute.Need.Cash || trip.Work == WorkRoute.Need.Store) &&
                route.PublicDoorsOnly && route.AtStart)
            {
                trip.BankStreets = new BankVisit.StreetBounds(body, route, now);
                trip.TryBankLink = true;
                return;
            }
            if (!(stop.Entity is Mobile) ||
                (stop.Purpose != SiteUse.Shop && stop.Purpose != SiteUse.Citizen && stop.Purpose != SiteUse.Hangout))
                return;

            RememberMiss(body, trip, now);
            if (stop.Purpose == SiteUse.Citizen && Math.Abs(body.Z - stop.Focus.Z) > 16 && route.Expanded <= 512)
                trip.Recent.Explored = new List<Point3D>(route.DiscoveredTiles);

            // Only a completed local search can rule out every side of this counter.
            // A failed gathering or social trip must not displace both suppliers.
            if (stop.Purpose != SiteUse.Shop || !route.AtStart || route.Surveyor != body ||
                route.Expanded > 512 || !stop.Exists() || stop.Entity is Server.Mobiles.BaseHealer ||
                !TownTrade.Regular(stop.Entity as Server.Mobiles.BaseVendor) || HasApproach(route, stop))
                return;

            trip.Recent.Explored = new List<Point3D>(route.DiscoveredTiles);
            if (trip.MissedShop != null && !trip.MissedShop.Matches(stop))
                trip.PriorShopMiss = trip.MissedShop;
            trip.MissedShop = trip.Recent;
        }

        private static bool HasApproach(RoadGraph.Search route, Waypoint stop)
        {
            foreach (Point3D point in route.DiscoveredTiles)
                if (RoadGraph.Distance(point, stop.Focus) <= stop.Reach && Math.Abs(point.Z - stop.Focus.Z) <= 16)
                    return true;
            return false;
        }

        private static bool ExactWork(WorkRoute.Need work)
        {
            return work == WorkRoute.Need.Smithy;
        }

        internal static void MissedWorkSpot(ResidentMobile body, long epoch, Point3D goal, RoadGraph.Search route, DateTime now)
        {
            Outing trip;
            if (!route.Exhausted || route.ClearApproach || route.Expanded > 512 || route.Goal != goal ||
                route.Origin != body.Location || !Days.TryGetValue(body, out trip) || !trip.Walking ||
                trip.Epoch != epoch || !ExactWork(trip.Work))
                return;

            Waypoint stop = trip.Target;
            if (stop == null || stop.Facet != body.Map || stop.Purpose != WorkRoute.Purpose(trip.Work) ||
                Math.Abs(body.Z - stop.Focus.Z) <= 16 || !stop.Exists() ||
                !StandingSpots.Near(body.Map, goal, stop.Focus, stop.Reach))
                return;

            // A failed walk to one square says nothing about another side of the station.
            // Only remember a disconnected floor if no explored tile is even in range.
            if (HasApproach(route, stop))
                return;

            RememberMiss(body, trip, now);
            trip.Recent.WorkSpot = true;
            trip.Recent.Explored = new List<Point3D>(route.DiscoveredTiles);
        }

        private static void RememberMiss(ResidentMobile body, Outing trip, DateTime now)
        {
            trip.Prior = trip.Recent;
            trip.Recent = new MissedVisit { Origin = body.Location, Stop = trip.Target, Until = now.AddMinutes(3) };
        }

        internal static void FieldBoundary(ResidentMobile body, ResidentRecord profile, long epoch, Point3D goal,
            RoadGraph.Search search, DateTime now)
        {
            if (search.Exhausted && !search.ClearApproach && search.Origin == body.Location && Gathering(body, epoch, goal))
            {
                Outing trip = Days[body];
                trip.Field = new FieldReach(body, WorkCenter(body, profile), search, now);
                // A reachable tunnel can share XY with an unreachable vein above it.
                // Remember the exact target separately so other floors remain eligible.
                RememberMiss(body, trip, now);
                Notice(body, "field-boundary", search.Expanded.ToString());
            }
        }

        private static bool CanStandBeside(ResidentMobile body, Waypoint site, FieldReach field)
        {
            foreach (Point3D spot in site.Approaches())
                if ((field == null || field.MayReach(spot)) && RoadGraph.CanVisit(body, site.Facet, spot) &&
                    site.HarvestSight(spot))
                    return true;
            return false;
        }

        private static Waypoint NextSite(ResidentMobile body, Outing trip, WorkRoute.Need work, int budget)
        {
            bool gather = work == WorkRoute.Need.Mine || work == WorkRoute.Need.Timber;
            // Consecutive tiles can share the same empty vein or inaccessible floor.
            // Keep the existing tile budget and charge every rejection to this search.
            bool replacing = gather && trip.Last != null && trip.Last.Purpose == WorkRoute.Purpose(work) &&
                !FieldWork.WorthVisiting(body, trip.Last);
            int checks = gather && (trip.Field != null || replacing) ? 8 : 1;
            while (true)
            {
                Waypoint site = trip.Scan.AdvanceWithin(body, ref budget);
                if (site == null)
                    return null;
                if (trip.Missed(site) &&
                    !StandingSpots.Near(body.Map, body.Location, site.Focus, Math.Min(site.Reach, 2)))
                    Notice(body, "skip", "closed-route");
                else if (gather && !FieldWork.WorthVisiting(body, site))
                    Notice(body, "skip", "worked-out");
                else if (gather && !CanStandBeside(body, site, trip.Field))
                    Notice(body, "skip", "no-standing-room");
                else
                    return site;

                if (--checks == 0 || budget == 0 || trip.Scan.Finished || trip.Slices + 1 >= trip.SearchLimit)
                    return null;
                ++trip.Slices;
            }
        }

        private static Waypoint NextMatch(ResidentMobile body, ResidentRecord profile, Outing trip,
            WorkRoute.Need work, SiteUse use, int budget, DateTime now)
        {
            // Empty streets and unsuitable counters still count against the outing.
            // Check up to four in order while the work stays cheap. Tile searches
            // already have their own budget for terrain and standing room.
            bool working = work != WorkRoute.Need.None;
            int attempts = trip.Scan.SearchesTiles ? 1 : 4;
            long until = System.Diagnostics.Stopwatch.GetTimestamp() + System.Diagnostics.Stopwatch.Frequency / 4000;
            Waypoint next;
            while (true)
            {
                next = NextSite(body, trip, work, budget);
                if (next != null && next.Entity != null && trip.VisitedStalls != null &&
                    (work == WorkRoute.Need.BrowseStalls || ToolCounter(work) || work == WorkRoute.Need.WorkshopSupply ||
                        work == WorkRoute.Need.Factor) && trip.VisitedStalls.Contains(next.Entity.Serial))
                    next = null;
                if (working && use == SiteUse.Bank && next != null && next.Entity != null &&
                    ((trip.MissedBanks != null && trip.MissedBanks.Contains(next.Entity.Serial)) ||
                        (trip.BankStreets != null && trip.BankStreets.Excludes(body, next, now)) ||
                        RoadDanger.Avoid(profile, next.Facet, next.Focus, now)))
                    next = null;
                if (next != null && !WorkRoute.Matches(body, profile, next, work, trip.Choice))
                    next = null;
                if (next != null || --attempts == 0 || trip.Scan.Finished ||
                    trip.Slices + 1 >= trip.SearchLimit || System.Diagnostics.Stopwatch.GetTimestamp() >= until)
                    return next;
                ++trip.Slices;
            }
        }

        internal static bool WalkingToShop(ResidentMobile body, long epoch, Point3D goal)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && trip.Epoch == epoch && trip.Walking &&
                trip.Target != null && trip.Target.Purpose == SiteUse.Shop &&
                trip.Target.Facet == body.Map && trip.Target.Focus == goal;
        }

        internal static bool OptionalVisit(ResidentMobile body, long epoch, Point3D goal)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && trip.Walking && trip.Epoch == epoch &&
                trip.ChoosingVisit && trip.Target != null && trip.Target.Facet == body.Map &&
                trip.Target.Focus == goal;
        }

        internal static bool Gathering(ResidentMobile body, long epoch, Point3D goal)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && trip.Epoch == epoch && trip.Walking && !trip.TriedFieldEdge &&
                (trip.Work == WorkRoute.Need.Mine || trip.Work == WorkRoute.Need.Timber) &&
                trip.Target != null && trip.Target.Facet == body.Map && trip.Target.Focus == goal;
        }

        // Survey at most 13 by 13 tiles, once on a failed field route. A
        // reachable edge may be to either side of the closest point on a cliff.
        internal static Waypoint OtherResource(ResidentMobile body, ResidentRecord profile, Point3D goal,
            RoadGraph.Search route, DateTime now)
        {
            Outing trip = Days[body];
            Point3D home = WorkCenter(body, profile);
            const int radius = 6;
            for (int x = goal.X - radius; x <= goal.X + radius; ++x)
            {
                for (int y = goal.Y - radius; y <= goal.Y + radius; ++y)
                {
                    foreach (Waypoint site in Waypoint.Terrain(body.Map, x, y))
                    {
                        if (site.Purpose != trip.Target.Purpose || site.Focus == goal ||
                            RoadGraph.Distance(site.Focus, home) > WorkRadius || !Eligible(body, site) ||
                            RoadDanger.Avoid(profile, body.Map, site.Focus, now))
                            continue;
                        foreach (Point3D edge in site.Approaches())
                        {
                            if (route.Discovered(edge) && StandingSpots.Available(body.Map, edge, body, now) &&
                                site.HarvestSight(edge) &&
                                WorkRoute.Matches(body, profile, site, trip.Work, trip.Choice))
                                return site;
                        }
                    }
                }
            }
            return null;
        }

        // Interruptions and unrelated trips never change a worker's target.
        // Recheck the shift, site and normal travel permissions on the next turn.
        internal static void FieldMiss(ResidentMobile body, ResidentRecord profile, long epoch, Point3D goal, Waypoint site)
        {
            if (!Gathering(body, epoch, goal))
                return;
            Outing trip = Days[body];
            trip.Target = site;
            trip.Walking = false;
            trip.TriedFieldEdge = true;
            trip.Epoch = profile.IntentEpoch;
            Notice(body, "field-edge", site.Purpose.ToString());
        }

        internal static WorkRoute.Need MissingTool(ResidentMobile body)
        {
            Outing trip;
            if (!Days.TryGetValue(body, out trip))
                return WorkRoute.Need.None;
            return trip.ShopTool != WorkRoute.Need.None ? trip.ShopTool : trip.ToolSearch;
        }

        internal static bool SeekingMaterials(ResidentMobile body)
        {
            Outing trip;
            return Days.TryGetValue(body, out trip) && (trip.ShopInputs || trip.Materials == SupplySearch.Stalls) &&
                trip.ShopTool == WorkRoute.Need.None && trip.ToolSearch == WorkRoute.Need.None;
        }

        internal static WorkRoute.Need RequestedTool(ResidentMobile body)
        {
            Outing trip;
            if (!Days.TryGetValue(body, out trip))
                return WorkRoute.Need.None;
            if (trip.ShopTool != WorkRoute.Need.None)
                return trip.ShopTool;
            return trip.Work == WorkRoute.Need.BrowseStalls ? trip.ToolSearch : WorkRoute.Need.None;
        }

        private static bool ToolCounter(WorkRoute.Need work)
        {
            return work == WorkRoute.Need.DiggingTool || work == WorkRoute.Need.TimberTool ||
                work == WorkRoute.Need.Shears;
        }

        private static bool Alternate(ResidentMobile body, ResidentRecord profile, Outing trip, DateTime now)
        {
            trip.BankRoad = null;
            trip.TryBankLink = false;
            bool anotherVisit = trip.ChoosingVisit && trip.Scan != null && trip.Target == null &&
                trip.Epoch == profile.IntentEpoch;
            // An interrupted walk or a vanished offer only rules out that counter.
            bool toolStall = trip.Work == WorkRoute.Need.BrowseStalls && trip.ToolSearch != WorkRoute.Need.None;
            bool missedShop = trip.Target != null && trip.Target.Entity != null &&
                (toolStall || ToolCounter(trip.Work) ||
                (trip.Work == WorkRoute.Need.WorkshopSupply && trip.Materials == SupplySearch.Shops));
            bool missedBank = trip.Target != null && trip.Target.Entity != null &&
                (trip.Work == WorkRoute.Need.Cash || trip.Work == WorkRoute.Need.Store);
            if (missedBank)
            {
                if (trip.MissedBanks == null)
                    trip.MissedBanks = new List<Serial>();
                trip.MissedBanks.Add(trip.Target.Entity.Serial);
            }
            if (missedShop)
                trip.Passed(trip.Target);
            trip.Target = null;
            trip.Scan = null;
            trip.Slices = 0;
            trip.Walking = false;
            trip.Epoch = profile.IntentEpoch;
            BuilderWork.Release(body);
            if (missedBank)
            {
                // Leave the errand open for another entrance, without retrying this one.
                profile.Intent = "Looking for another bank entrance";
                return false;
            }
            if (missedShop)
                trip.Choice = trip.Work == WorkRoute.Need.WorkshopSupply ? 1 : 0;
            else if (trip.Choice == 0 && profile.Transactions.Count > 0 &&
                (trip.Work == WorkRoute.Need.Cash || trip.Work == WorkRoute.Need.Store))
            {
                // Trying the next supplier resets Choice. Do not let the same
                // failed bank search interrupt every step of that search.
                trip.MissedBankAfter = profile.Transactions[profile.Transactions.Count - 1];
                trip.Choice = 0;
            }
            else if (toolStall)
            {
                // No usable tool at either kind of counter. Do not restart the search this outing.
                trip.ToolSearch = WorkRoute.Need.None;
                trip.Choice = 2;
            }
            else if ((profile.Job != "Miner" || trip.Prospect != null) &&
                WorkGear.Missing(body, profile, trip.Work) != null)
            {
                trip.ToolSearch = trip.Work;
                trip.CheckOffersAfter = now;
                trip.Choice = 0;
                body.LookedFor = trip.Work;
                body.LookedUntil = now.AddMinutes(5);
                Notice(body, "tool-search", trip.Work.ToString());
            }
            else if (trip.Work == WorkRoute.Need.WorkshopSupply && trip.Materials == SupplySearch.Shops &&
                WorkshopOrders.NeedsInputs(body, profile))
            {
                trip.Materials = SupplySearch.Stalls;
                ActorRoutine.Wake(body, true);
                trip.CheckOffersAfter = now;
                trip.Choice = 0;
            }
            else if (profile.Job == "Crafter" && trip.Work == WorkRoute.Need.BrowseStalls)
            {
                // An unsuitable material offer says nothing about tools for gathering.
                trip.VisitedStalls = null;
                trip.Materials = SupplySearch.Gather;
                ActorRoutine.Wake(body, true);
                trip.Choice = 0;
            }
            else if (TextileWork.Task(trip.Work))
            {
                if (trip.Textiles != null)
                    trip.Textiles.Exhausted = true;
                trip.Choice = 1;
            }
            else if (FieldWork.Metalworker(profile) && (trip.Work == WorkRoute.Need.DiggingTool ||
                trip.Work == WorkRoute.Need.Mine || trip.Work == WorkRoute.Need.Forge))
            {
                if (trip.Metal == null)
                    trip.Metal = new WorkshopOrders.MetalSupply();
                trip.Metal.Exhausted = true;
                trip.Choice = 1;
            }
            else if (trip.Work == WorkRoute.Need.Build ||
                trip.Work == WorkRoute.Need.Furnish || trip.Work == WorkRoute.Need.InnPermit ||
                (trip.Work == WorkRoute.Need.HomeStore && !HomeShop.Supplies(body, profile, 1)))
            {
                profile.BuildAfterUtc = now.AddMinutes(3).Ticks;
                trip.Choice = 0;
                trip.Work = WorkRoute.Need.None;
            }
            else if (trip.Work == WorkRoute.Need.Inn)
            {
                // Both food searches failed. Continue the outing without claiming
                // a meal or lifting the native restrictions on a hungry worker.
                trip.TryFoodAfter = now.AddMinutes(3);
                trip.Choice = 0;
                trip.Work = WorkRoute.Need.None;
            }
            else
                ++trip.Choice;
            if (trip.Choice > 4)
            {
                trip.Choice = 0;
                int pause = 45 + Trait(profile, 15, 30);
                if (QuietTurn(body, profile, trip, now, pause))
                {
                    Notice(body, "alternate", "0");
                    Notice(body, "no-route", "quiet");
                    return true;
                }
                Wait(profile, now, pause);
                FinishOuting(body, profile, "no-route");
            }
            else if (anotherVisit && trip.ChoosingVisit)
                ActorRoutine.Wake(body, true);
            profile.Intent = "Rest";
            Notice(body, "alternate", trip.Choice.ToString());
            return false;
        }

        internal static Point3D WorkCenter(ResidentMobile body, ResidentRecord profile)
        {
            Point3D primary = HomeLife.Primary(body, profile);
            if (profile.MapIndex == body.Map.MapIndex && RoadGraph.Distance(primary, body.Location) <= 72)
                return primary;
            Point3D home = new Point3D(profile.X, profile.Y, profile.Z);
            if (profile.MapIndex != body.Map.MapIndex || RoadGraph.Distance(home, body.Location) > 72)
            {
                // Away on a long journey. Look for local company rather than routing
                // through an unrelated portal to reach a shift back in town.
                home = body.Location;
            }
            return home;
        }

        // A shopkeeper may move while the customer walks. Reacquire only
        // the same visible host, once at the old counter. Never reuse its quote.
        private static Waypoint MovedShopkeeper(ResidentMobile body, ResidentRecord profile, Waypoint old,
            Point3D home, DateTime now)
        {
            Server.Mobiles.BaseVendor seller = old.Entity as Server.Mobiles.BaseVendor;
            if (old.Mark != null || old.Purpose != SiteUse.Shop || seller == null || seller.Deleted ||
                old.Facet != body.Map || seller.Map != body.Map || !TownTrade.Regular(seller) ||
                !StandingSpots.Near(body.Map, body.Location, old.Focus, old.Reach) ||
                RoadGraph.Distance(old.Focus, seller.Location) > old.Reach || Math.Abs(old.Focus.Z - seller.Z) > 2 ||
                RoadGraph.Distance(home, seller.Location) > WorkRadius ||
                !ActorRoutine.Perceives(body, seller, old.Reach + 1) ||
                RoadDanger.Avoid(profile, body.Map, seller.Location, now))
                return null;

            Waypoint fresh = Waypoint.ForSupplies(seller);
            return fresh != null && fresh.Purpose == old.Purpose && fresh.Generation == old.Generation ? fresh : null;
        }

        internal static void UsedStation(ResidentMobile body, ResidentRecord profile)
        {
            ActorRoutine.AfterUse(body, profile);
            Outing trip;
            if (Days.TryGetValue(body, out trip))
            {
                if (trip.Workshop != null && trip.Workshop.Away)
                    trip.Workshop.Processed = true;
                else if (trip.Target != null && (trip.Work == WorkRoute.Need.Forge || trip.Work == WorkRoute.Need.Mill))
                    trip.UsedStation = true;
            }
        }

        private static bool AtWork(ResidentMobile body, ResidentRecord profile, Waypoint last,
            Point3D home, SiteUse use, DateTime now)
        {
            return last != null && last.Purpose == use && last.Facet == body.Map &&
                RoadGraph.Distance(last.Focus, home) <= WorkRadius && body.Location != last.Focus &&
                StandingSpots.Near(body.Map, body.Location, last.Focus, last.Reach) &&
                Eligible(body, last) && !RoadDanger.Avoid(profile, body.Map, last.Focus, now) &&
                ((use != SiteUse.Mountain && use != SiteUse.Tree) || last.HarvestSight(body.Location));
        }

        private static bool UsableResource(ResidentMobile body, ResidentRecord profile, Outing trip,
            Point3D home, DateTime now)
        {
            Waypoint site = trip.Prospect;
            return Eligible(body, site) && RoadGraph.Distance(home, site.Focus) <= WorkRadius &&
                !RoadDanger.Avoid(profile, body.Map, site.Focus, now) &&
                CanStandBeside(body, site, trip.Field) &&
                WorkRoute.Matches(body, profile, site, FieldWork.Logger(profile) ? WorkRoute.Need.Timber : WorkRoute.Need.Mine, 0);
        }

        private static bool VisitMarket(ResidentMobile body, ResidentRecord profile, Outing trip, DateTime now)
        {
            ResidentEconomy.PublicOffer offer = trip.Appointment;
            if (offer != null)
            {
                bool acted = ResidentEconomy.Answer(body, profile, offer, now);
                if (!acted || !offer.Listed(now))
                {
                    trip.Appointment = null;
                    trip.EndComparison();
                    Notice(body, "market", acted ? "bought-or-sold" : "missed");
                }
                return acted;
            }

            return trip.Target == null && !trip.Walking && ConsiderMarketTrip(body, profile, trip, now);
        }

        // Compare the shop we actually reached. A missed public offer must
        // leave the ordinary shop search available, including this counter.
        private static bool CompareCounter(ResidentMobile body, ResidentRecord profile, Outing trip,
            DateTime now, WorkRoute.Need work, Server.Mobiles.BaseVendor counter, out Waypoint stall)
        {
            stall = null;
            if (trip.ToolSearch != WorkRoute.Need.None || !ResidentEconomy.PublicStop(body, counter))
                return false;
            if (WorkGear.Missing(body, profile, work) != null)
                trip.ShopTool = work;
            else if (work == WorkRoute.Need.WorkshopSupply && WorkshopOrders.NeedsInputs(body, profile))
                trip.ShopInputs = true;
            else
                return false;

            double value;
            stall = MerchantWork.CompareHere(body, profile, now, out value);
            if (stall != null && value <= ResidentEconomy.CounterValue(body, profile, counter))
            {
                stall = null;
                value = 0;
            }
            bool chosen = ResidentEconomy.HasNotices && trip.CheckOffersAfter != DateTime.MaxValue &&
                ConsiderMarketTrip(body, profile, trip, now, false, counter, value);
            if (!chosen && stall != null)
                trip.ToolSearch = trip.ShopTool;
            if (trip.Appointment == null)
                trip.EndComparison();
            if (chosen)
                Notice(body, "market", "compare|" + work);
            return chosen;
        }

        private static bool ConsiderMarketTrip(ResidentMobile body, ResidentRecord profile, Outing trip,
            DateTime now, bool firstAid = false, Server.Mobiles.BaseVendor counter = null, double available = 0)
        {
            if ((!firstAid && counter == null && now < trip.CheckOffersAfter) || trip.Delivery != null || trip.Dressings != null)
                return false;
            trip.CheckOffersAfter = now.AddSeconds(15);
            ResidentEconomy.PublicOffer offer = ResidentEconomy.Destination(body, profile, now, counter, available);
            if (offer == null)
                return false;
            if (body.Map == offer.Facet && body.InRange(offer.Place, 2))
            {
                if ((!WorkshopOrders.WorkTool(offer.Product) && ResidentEconomy.SupplyName(offer.Product) == null &&
                    !(firstAid && offer.Product == typeof(Bandage))) ||
                    !ResidentEconomy.Answer(body, profile, offer, now))
                    return false;
                if (offer.Listed(now))
                    trip.Appointment = offer;
                return true;
            }
            if (!ResidentTravel.VisitOffer(body, offer))
                return false;

            trip.Target = null;
            trip.Walking = false;
            trip.Appointment = offer;
            trip.CheckOffersAfter = DateTime.MaxValue;
            trip.Work = WorkRoute.Need.None;
            trip.Scan = null;
            trip.Slices = 0;
            trip.Epoch = profile.IntentEpoch;
            Notice(body, "market", String.Join("|", "depart", offer.Trader.Value, offer.Product.Name,
                offer.Price, offer.Facet.MapIndex, offer.Place, (int)(offer.Expires - now).TotalSeconds));
            return true;
        }

        private static bool BankOpening(ResidentMobile body, DateTime now)
        {
            Outing trip;
            if (!Days.TryGetValue(body, out trip) || trip.Target == null || body.CharacterPublicDoor != null ||
                (trip.Work != WorkRoute.Need.Cash && trip.Work != WorkRoute.Need.Store))
                return false;

            PublicDoor door = trip.Target.Entity as PublicDoor;
            return door != null && door.Serial == trip.WaitedAtBank && door.Map == body.Map &&
                door.Location == trip.Target.Focus && body.InRange(door, 2) && BankVisit.Entrance(door) &&
                StandingSpots.Free(door.MapDest, door.PointDest, body, now);
        }

        private static bool UseBankDoor(ResidentMobile body, ResidentRecord profile, Outing trip, DateTime now)
        {
            Waypoint site = trip.Target;
            PublicDoor fixture = (PublicDoor)site.Entity;
            WorkRoute.Need work = trip.Work;
            if (!body.CanSee(fixture) || !body.InLOS(fixture))
                return Alternate(body, profile, trip, now);
            body.Direction = body.GetDirectionTo(site.Focus);
            if (RoadDanger.Avoid(profile, site.Facet, site.Focus, now))
                return Alternate(body, profile, trip, now);
            bool busy;
            if (!BankVisit.Enter(body, fixture, work, out busy))
            {
                // A visitor on the shared landing can finish before our next
                // normal turn. Use the same door again under all the usual checks.
                if (busy && trip.WaitedAtBank != fixture.Serial)
                {
                    trip.WaitedAtBank = fixture.Serial;
                    profile.Intent = "Waiting to enter the bank";
                    Notice(body, "bank-landing", "waiting");
                    if (BankVisit.WaitBeside(body, profile, fixture, now))
                    {
                        trip.Epoch = profile.IntentEpoch;
                        trip.Walking = trip.BankRoad != null;
                        Notice(body, "bank-landing", "stepping-aside");
                        return true;
                    }
                    ActorRoutine.AfterUse(body, profile, BankOpening);
                    return false;
                }
                if (busy)
                {
                    // A crowd is not a failed route. Let the outing choose
                    // other work without sending it to a distant entrance.
                    Notice(body, "bank-landing", "busy");
                    trip.WaitedAtBank = Serial.Zero;
                    trip.Target = null;
                    StandingSpots.Release(body);
                }
                return Alternate(body, profile, trip, now);
            }
            Days.Remove(body);
            ++profile.IntentEpoch;
            profile.Intent = "Entering the bank";
            ActorRoutine.AfterUse(body, profile);
            Notice(body, "entrance", "Bank");
            return true;
        }

        private static bool BankRoad(ResidentMobile body, ResidentRecord profile, Outing trip, DateTime now)
        {
            WorkshopRoad road = trip.BankRoad;
            ActorRoutine.Wake(body, true);
            if (trip.Walking)
            {
                Waypoint site = trip.Target;
                if (profile.IntentEpoch != trip.Epoch || !road.Open(body, profile, now) ||
                    !WorkRoute.Matches(body, profile, site, trip.Work, trip.Choice))
                    return Alternate(body, profile, trip, now);

                // The same short local retry as an ordinary walk, including
                // stepping aside when another visitor needs the landing.
                if (!StandingSpots.Near(body.Map, body.Location, site.Focus, site.Reach) || body.Location == site.Focus)
                {
                    if (trip.WaitedAtBank == site.Entity.Serial && ResidentTravel.BankWalk(body, site.Focus, site.Reach, false))
                    {
                        trip.Epoch = profile.IntentEpoch;
                        return true;
                    }
                    return Alternate(body, profile, trip, now);
                }
                return UseBankDoor(body, profile, trip, now);
            }

            bool outward = road.Return != null;
            if (trip.Epoch == profile.IntentEpoch && body.Location == road.Start && body.Map == road.Facet)
            {
                if (!road.Finished(body, profile, now) ||
                    (road.Ready && outward && !road.Return.Finished(body, profile, now)))
                    return true;
                if (road.Ready && (!outward || road.Return.Ready) && BankVisit.Depart(body, profile, road, now))
                {
                    Notice(body, "bank-road", outward ? "outbound" : "homeward");
                    if (outward)
                    {
                        trip.Walking = true;
                        trip.Epoch = profile.IntentEpoch;
                    }
                    else
                        Days.Remove(body);
                    return true;
                }
            }
            if (outward)
                return Alternate(body, profile, trip, now);
            profile.Memories.RemoveAll(x => x.Key == BankVisit.ReturnKey);
            profile.Intent = "Rest";
            Days.Remove(body);
            Notice(body, "bank-road", "return-unavailable");
            return false;
        }

        private static Outing CurrentOuting(ResidentMobile body, ResidentRecord profile, int period, Shift shift, DateTime now)
        {
            Outing trip;
            if (!Days.TryGetValue(body, out trip) || trip.Period != period)
            {
                Outing lastTrip = trip;
                trip = new Outing();
                if (lastTrip != null)
                {
                    trip.Recent = lastTrip.Recent;
                    trip.Prior = lastTrip.Prior;
                    trip.MissedShop = lastTrip.MissedShop;
                    trip.PriorShopMiss = lastTrip.PriorShopMiss;
                    trip.TriedVisit = lastTrip.TriedVisit;
                    trip.BankStreets = lastTrip.BankStreets;
                    if (lastTrip.CheckedWorkshops)
                        trip.DeferredWorkshop = lastTrip.DeferredWorkshop;
                    if (lastTrip.Work == WorkRoute.Need.None && lastTrip.Last != null &&
                        lastTrip.Last.Purpose == SiteUse.Shop && lastTrip.Last.Entity != null)
                        trip.PreviousShop = lastTrip.Last.Entity.Serial;
                }
                trip.Period = period;
                trip.Epoch = profile.IntentEpoch;
                Days[body] = trip;
                Notice(body, "task", shift.ToString());
            }
            if (trip.Recent != null && !trip.Recent.Current(body, now))
                trip.Recent = null;
            if (trip.Prior != null && !trip.Prior.Current(body, now))
                trip.Prior = null;
            if (trip.PriorShopMiss != null && !trip.PriorShopMiss.Current(body, now))
                trip.PriorShopMiss = null;
            if (trip.MissedShop != null && !trip.MissedShop.Current(body, now))
            {
                trip.MissedShop = trip.PriorShopMiss;
                trip.PriorShopMiss = null;
            }
            if (trip.BankStreets != null && !trip.BankStreets.Current(body, now))
                trip.BankStreets = null;
            if (trip.Field != null && !trip.Field.Current(body, now))
                trip.Field = null;
            return trip;
        }

        private static bool Advance(ResidentMobile body, ResidentRecord profile, DateTime now)
        {
            now = now.ToUniversalTime();
            if (!ResidentTravel.CanTravel(body, profile) || ResidentTravel.Busy(body))
                return false;
            Outing visit;
            Days.TryGetValue(body, out visit);
            if (profile.Intent == WorkshopRoad.Intent && (visit == null || visit.Workshop == null))
            {
                // A restart retains the cargo and the reason to return, never
                // an old path or permission to process the same item again.
                WorkshopVisit homeward = WorkshopVisit.Resume(body, profile);
                if (homeward == null)
                    profile.Intent = "Rest";
                else
                    Days[body] = visit = new Outing { Workshop = homeward, Period = body.OutingNumber, Epoch = profile.IntentEpoch };
            }
            if (visit != null && visit.Workshop != null)
            {
                if (!visit.Workshop.Away)
                {
                    ActorRoutine.Wake(body, true);
                    if (visit.Workshop.Plan(body, profile, now))
                        return true;
                    if (visit.Workshop.Deferred)
                        visit.DeferredWorkshop = visit.Workshop;
                    visit.Workshop = null;
                    return Alternate(body, profile, visit, now);
                }
                if (TextileWork.Busy(body) || CraftWork.Busy(body) || FieldWork.Busy(body) ||
                    visit.Workshop.Continue(body, profile, now))
                    return true;
                Days.Remove(body);
                profile.Intent = "Rest";
                FinishOuting(body, profile, visit.Workshop.Returned(body) ? "workshop" : "workshop-interrupted");
                ActorRoutine.Wake(body, true);
                return true;
            }
            if (visit != null && visit.Counter != null && visit.Counter.Active)
            {
                bool moved = visit.Counter.Continue(body, profile, now);
                if (!visit.Counter.Active)
                {
                    if (visit.Target != null)
                        visit.Passed(visit.Target);
                    if (visit.ToolSearch != WorkRoute.Need.None &&
                        WorkGear.Missing(body, profile, visit.ToolSearch) == null)
                    {
                        visit.ToolSearch = WorkRoute.Need.None;
                        visit.VisitedStalls = null;
                    }
                    visit.Last = visit.Target;
                    visit.Counter = null;
                    visit.Target = null;
                    visit.Scan = null;
                    visit.Slices = visit.Choice = 0;
                    visit.Walking = false;
                    ++visit.Visits;
                    visit.VisitOrder = null;
                    if (moved && visit.ToolSearch == WorkRoute.Need.None && profile.Job != "Crafter" &&
                        WorkRoute.SaleItem(body, profile) == null)
                        FinishOuting(body, profile, "browsed");
                }
                return moved;
            }
            if (CounterVisit.Interrupted(body, profile))
            {
                CounterVisit exit = CounterVisit.Resume(body, now);
                if (exit == null)
                {
                    profile.ResumeUtc = now.AddSeconds(4).Ticks;
                    return false;
                }
                Days[body] = new Outing { Counter = exit, Period = body.OutingNumber, Epoch = profile.IntentEpoch };
                profile.Intent = CounterVisit.Leaving;
                ActorRoutine.AfterStep(body, profile);
                return true;
            }
            int period;
            Shift shift = Current(profile, out period);
            if (BankVisit.Inside(body))
            {
                Days.Remove(body);
                return BankVisit.Continue(body, profile, now);
            }
            if (visit != null && visit.TryBankLink)
            {
                visit.TryBankLink = false;
                // Finishing the failed walk advanced its epoch once. A later
                // interruption cancels the planned detour.
                if (profile.IntentEpoch == visit.Epoch + 1)
                {
                    visit.BankRoad = visit.BankStreets.Link(body, profile, visit.Target, now);
                    if (visit.BankRoad != null)
                    {
                        visit.Walking = false;
                        visit.Epoch = profile.IntentEpoch;
                    }
                }
            }
            if (visit != null && visit.BankRoad != null)
                return BankRoad(body, profile, visit, now);

            WorkshopRoad back = BankVisit.Replan(body, profile, now);
            if (back != null)
            {
                visit = new Outing { BankRoad = back, Epoch = profile.IntentEpoch, Period = period };
                Days[body] = visit;
                return BankRoad(body, profile, visit, now);
            }
            if (BankVisit.Resume(body, profile))
            {
                Days.Remove(body);
                return true;
            }
            if (profile.House != 0 && !HuntingTrip.Underway(profile) &&
                (CityHomes.ChangeShop(body, profile, now) || HomeShop.Visit(body, profile, now)))
            {
                Days.Remove(body);
                return true;
            }
            if (HomeLife.Passage(body, profile))
            {
                Days.Remove(body);
                return HomeLife.Advance(body, profile, now, shift == Shift.Night);
            }
            if (profile.DressVersion == 0)
                Wardrobe.Finish(body, profile);
            if (HuntingTrip.Continue(body, profile, now))
            {
                Days.Remove(body);
                return true;
            }
            if (profile.Intent == ResidentTravel.CottageRoad || profile.Intent == ResidentTravel.TownRoad)
                Days.Remove(body);
            if (HomeLife.ResumeRoad(body, profile, now, shift))
            {
                Days.Remove(body);
                return true;
            }
            if (shift != Shift.Night && (ResidentEconomy.Establish(body, profile) ||
                MageCare.Treat(body, profile) || RoadCare.Treat(body, profile) ||
                MageCare.Learn(body, profile) ||
                (body.Hunger < 5 && HomeLife.Supper(body, profile, now)) ||
                Errands.Appetite(body, profile, now) || Outfitter.UsePurchase(body, profile)))
                return true;

            Outing trip = CurrentOuting(body, profile, period, shift, now);
            if (trip.Epoch != profile.IntentEpoch)
            {
                trip.PaidStockEpoch = null;
                trip.StockListing = null;
                if (trip.Appointment != null)
                {
                    trip.Appointment = null;
                    trip.EndComparison();
                    Notice(body, "market", "interrupted");
                }
                return Alternate(body, profile, trip, now);
            }

            // Check once on settling. A later request can still prompt a fresh look.
            bool settling = trip.CheckedCrossing != trip.Epoch && trip.Target == null && !trip.UsedStation &&
                !trip.Walking;
            if (trip.LeavingBank != null || trip.Passing != null || settling)
            {
                ResidentMobile visitor = trip.LeavingBank;
                ResidentMobile walker = trip.Passing;
                trip.LeavingBank = trip.Passing = null;
                if (settling)
                    trip.CheckedCrossing = trip.Epoch;
                if (trip.Appointment == null && trip.Counter == null &&
                    trip.Workshop == null && !TextileWork.Busy(body) &&
                    (visitor != null ? BankVisit.MakeRoom(body, profile, visitor, now) :
                        trip.Target == null && !trip.UsedStation && ResidentTravel.MakeRoom(body, profile, walker, now)))
                {
                    trip.Epoch = profile.IntentEpoch;
                    trip.Walking = false;
                    // A step aside need not restart a search centered on town.
                    // Recheck the purpose and center on the next work turn.
                    if (trip.Work == WorkRoute.Need.None)
                    {
                        trip.Scan = null;
                        trip.Slices = 0;
                    }
                    Notice(body, visitor != null ? "bank-landing" : walker != null ? "passing" : "clearing-crossing",
                        "stepping-aside");
                    return true;
                }
            }
            bool market = shift == Shift.Early || shift == Shift.Late;
            if (trip.PaidStockEpoch.HasValue)
            {
                bool sameTask = trip.PaidStockEpoch == trip.Epoch && trip.Choice >= 2 && trip.Appointment == null;
                trip.PaidStockEpoch = null;
                if (market && sameTask)
                {
                    FinishOuting(body, profile, "delivered");
                    return true;
                }
            }
            if (market && trip.Target == null && trip.Scan == null && trip.Appointment == null)
                WorkLots.Consolidate(body, profile, now);
            // Do not advertise the same parcel on the street while buying
            // shop supplies. Keep existing offers and agreed visits intact.
            if (market && trip.Appointment == null && profile.House != 0 &&
                HomeShop.Supplies(body, profile, trip.Choice))
                market = false;
            bool compareWork = market && CompareAtWork(body, profile, trip);
            if (market && !compareWork && VisitMarket(body, profile, trip, now))
                return true;
            if (market && profile.Job == "Merchant" &&
                ResidentEconomy.CarryDressings(body, profile, now, ref trip.Delivery, ref trip.AskedAboutDressings))
            {
                if (ResidentTravel.Busy(body))
                {
                    trip.Target = null;
                    trip.Scan = null;
                    trip.Walking = false;
                    trip.Epoch = profile.IntentEpoch;
                }
                return true;
            }
            if (market && profile.Trade == "Bowcraft" && !trip.OfferedBow &&
                ResidentEconomy.ConsiderBow(body, profile, now, ref trip.HeardBow))
                return true;
            // After trying both ordinary outlets a gatherer can already be
            // standing at a public counter. Keep it available for this outing.
            if (market && (profile.Trade == "Tinkering" || (profile.Job == "Miner" &&
                trip.Choice >= 2 && trip.Target == null && trip.Scan == null)) &&
                ResidentEconomy.OfferStock(body, profile, now, ref trip.OfferedStock))
                return true;
            if (market && ResidentEconomy.BowCounter(body, profile, now, ref trip.OfferedBow))
                return true;
            bool returning = false;
            if (market && ConsiderDressings(body, profile, trip, now, ref returning))
                return true;
            bool canAttend = market && (returning || TextileWork.ReadyForMarket(body, profile));
            if (canAttend && !returning && !trip.AskedAboutDressings && !trip.VisitedAdventurer &&
                ResidentEconomy.VisitAdventurer(body, profile, now))
            {
                trip.VisitedAdventurer = true;
                trip.Target = null;
                trip.Scan = null;
                trip.Walking = false;
                trip.Epoch = profile.IntentEpoch;
                Notice(body, "dressings", "visit");
                return true;
            }
            if (canAttend && ResidentEconomy.Attend(body, profile, now, trip.Choice > 0 || trip.Visits > 0 ||
                    (trip.Work == WorkRoute.Need.Supplies && trip.Scan != null && trip.Scan.Finished),
                    ref trip.AskedAboutDressings))
                return true;

            Point3D home = WorkCenter(body, profile);
            // The loom made a real bolt. Cutting it is a separate scissors action.
            if (market && trip.Work == WorkRoute.Need.Weave && trip.Target == null &&
                AtWork(body, profile, trip.Last, home, SiteUse.Loom, now))
            {
                trip.Work = WorkRoute.Need.None;
                string result = TextileWork.Cut(body, profile);
                if (result != null)
                {
                    Neighborhood.Outcome(profile, trip.Last, now, result);
                    return true;
                }
            }

            Locality area = Locality.At(body.Map, home);
            WorkRoute.Need work = WorkRoute.Next(body, profile, shift, trip.Choice, now >= trip.TryFoodAfter,
                trip.MissedBankAfter);
            if (work == WorkRoute.Need.Supplies && trip.Work == WorkRoute.Need.FirstAid &&
                profile.Job == "Adventurer" && Errands.Need(body, typeof(Bandage)) > 0)
                work = WorkRoute.Need.FirstAid;
            if (compareWork && BeforeDestination(body, profile, trip, now, work))
                return true;
            // Reuse a station only after actual progress and a fresh decision.
            // Miners finish their ore before delivery. Crafters can stop once a recipe is ready.
            bool processed = trip.UsedStation;
            trip.UsedStation = false;
            if (processed && trip.Choice == 0 && trip.Target == null && trip.Scan == null &&
                (work == trip.Work || (trip.Work == WorkRoute.Need.Forge && work == WorkRoute.Need.Deliver &&
                    FieldWork.Miner(profile) && FieldWork.Ore(body, profile) != null)) &&
                AtWork(body, profile, trip.Last, home, WorkRoute.Purpose(trip.Work), now))
            {
                work = trip.Work;
                trip.Target = trip.Last;
                Notice(body, work == WorkRoute.Need.Forge ? "continue-forge" : "continue-mill", trip.Last.Purpose.ToString());
            }
            // Restocking can stay on the list for a whole outing. Let an equipped
            // hunter look for work before topping up. A failed search falls through.
            if ((shift == Shift.Early || shift == Shift.Late) && trip.Scan == null && trip.Target == null &&
                (work == WorkRoute.Need.None || work == WorkRoute.Need.Supplies ||
                    (trip.Choice > 0 && work == WorkRoute.Need.Outfit)) &&
                WorkRoute.SaleItem(body, profile) == null && HuntingTrip.Begin(body, profile, now))
            {
                Days.Remove(body);
                return true;
            }
            if (trip.Choice == 0 && trip.Scan == null && trip.Target == null &&
                WorkRoute.OrdinaryFirst(body, profile, work, home, WorkRadius))
            {
                trip.Choice = 1;
                work = WorkRoute.Next(body, profile, shift, trip.Choice, now >= trip.TryFoodAfter);
                Notice(body, "ordinary", work.ToString());
            }
            // Keep the iron factor first. Finish owned raw materials before buying
            // another batch. Rejections never grant a claim on the next seller.
            bool sourcing = profile.Job == "Crafter" && (work == WorkRoute.Need.WorkshopSupply ||
                work == WorkRoute.Need.TimberTool || work == WorkRoute.Need.Timber ||
                work == WorkRoute.Need.Factor) && WorkshopOrders.NeedsInputs(body, profile);
            if (sourcing)
            {
                if (profile.Trade == "Tailoring" && TextileWork.InProgress(body, profile))
                    trip.Materials = SupplySearch.Gather;
                if (trip.Materials == SupplySearch.Shops && work != WorkRoute.Need.Factor)
                    work = WorkRoute.Need.WorkshopSupply;
                else if (trip.Materials == SupplySearch.Stalls)
                    work = WorkRoute.Need.BrowseStalls;
                else if (trip.Materials == SupplySearch.Gather && work == WorkRoute.Need.Factor)
                    work = WorkRoute.Need.WorkshopSupply;
            }
            if (work == WorkRoute.Need.WorkshopSupply && profile.Trade == "Tailoring" &&
                (!sourcing || trip.Materials == SupplySearch.Gather))
            {
                WorkshopOrders.Order order = WorkshopOrders.Select(body, profile);
                if (order != null && order.Short > 0 && order.Material == typeof(Server.Items.Cloth) &&
                    (order.Tool != null || (market && trip.Dressings != null && !trip.Dressings.Missed &&
                    trip.Dressings.Facet == body.Map && !trip.AskedAboutDressings && NeedScissorsOnly(body, profile))))
                {
                    if (trip.Textiles == null)
                        trip.Textiles = new TextileWork.Supply();
                    if (!trip.Textiles.Inspect(body, profile, home, ref work))
                    {
                        ActorRoutine.Wake(body, true);
                        return false;
                    }
                }
            }
            if (work == WorkRoute.Need.WorkshopSupply && trip.Materials == SupplySearch.Gather &&
                FieldWork.Metalworker(profile))
            {
                WorkshopOrders.Order order = WorkshopOrders.Select(body, profile);
                if (order != null && order.Tool != null && order.Short > 0 && order.Material == typeof(Server.Items.IronIngot))
                {
                    if (trip.Metal == null)
                        trip.Metal = new WorkshopOrders.MetalSupply();
                    if (!trip.Metal.Inspect(body, home, ref work))
                    {
                        ActorRoutine.Wake(body, true);
                        return false;
                    }
                }
            }
            if (sourcing && trip.Materials == SupplySearch.Gather && work == WorkRoute.Need.WorkshopSupply)
            {
                // Both markets and the gathering survey are exhausted for this outing.
                trip.Choice = 2;
                work = WorkRoute.Need.None;
            }
            if (trip.ToolSearch != WorkRoute.Need.None)
            {
                if (trip.ToolSearch == work && WorkGear.Missing(body, profile, work) != null)
                    work = WorkRoute.Need.BrowseStalls;
                else
                    trip.ToolSearch = WorkRoute.Need.None;
            }
            Waypoint supplier = null;
            if ((work == WorkRoute.Need.Supplies || work == WorkRoute.Need.Expedition) &&
                trip.Target == null && trip.Scan == null)
            {
                supplier = MerchantWork.SuppliesHere(body, profile, now);
                if (supplier != null)
                    work = WorkRoute.Need.BrowseStalls;
            }
            if (trip.Work != work)
            {
                if (trip.Work == WorkRoute.Need.Build)
                    BuilderWork.Release(body);
                trip.Work = work;
                trip.VisitOrder = null;
                trip.TriedFieldEdge = false;
                trip.Scan = null;
                trip.Slices = 0;
                trip.Target = null;
                trip.Walking = false;
            }
            if (supplier != null)
                trip.Target = supplier;
            // Confirm a resource before shopping for its tool. Looking at a
            // stand never reserves it or guarantees a path to it.
            bool buyingTool = (FieldWork.Miner(profile) && work == WorkRoute.Need.DiggingTool) ||
                (FieldWork.Logger(profile) && work == WorkRoute.Need.TimberTool);
            bool prospecting = buyingTool && trip.Prospect == null;
            if (prospecting)
                work = FieldWork.Logger(profile) ? WorkRoute.Need.Timber : WorkRoute.Need.Mine;
            else if (!buyingTool && trip.Prospect != null && trip.ToolSearch == WorkRoute.Need.None)
            {
                if ((work == WorkRoute.Need.Mine || work == WorkRoute.Need.Timber) && trip.Target == null &&
                    UsableResource(body, profile, trip, home, now))
                    trip.Target = trip.Prospect;
                trip.Prospect = null;
            }
            bool working = work != WorkRoute.Need.None;
            // Alternate a local pause with the existing social visits only after
            // the two work choices have run out. Never cut short a walk or scan.
            if (!working && trip.Choice == 2 && !trip.Walking && trip.Scan == null && trip.Target == null &&
                Trait(profile, 83 + period, 3) == 0 &&
                QuietTurn(body, profile, trip, now, 20 + Trait(profile, 91 + period, 19)))
                return true;
            SiteUse use = working ? WorkRoute.Purpose(work) : Stop(body, profile, shift, trip, area, now);
            if (shift == Shift.Night && trip.Choice == 0 && HomeLife.ReturnTonight(body, profile, now))
                use = SiteUse.Plot;
            bool near = Nearby(body);
            // A buyer who just paid may take another parcel. Check the next
            // sale afresh before spending turns searching the town again.
            if (trip.SoldHere && work == WorkRoute.Need.Deliver && use == SiteUse.Shop &&
                trip.Target == null && trip.Scan == null && AtWork(body, profile, trip.Last, home, SiteUse.Shop, now) &&
                !BusyCounter(body, trip.Last) && TownTrade.Customer(body, trip.Last, false) &&
                WorkRoute.Matches(body, profile, trip.Last, work, trip.Choice))
            {
                trip.Target = trip.Last;
                Notice(body, "continue-sale", work.ToString());
            }
            trip.SoldHere = false;
            if (work == WorkRoute.Need.Handwork && use == SiteUse.Residence)
            {
                if (trip.Target == null)
                {
                    Waypoint nearby = CraftWork.Nearby(body, profile, now);
                    bool atHome = StandingSpots.Near(body.Map, body.Location, HomeLife.Primary(body, profile), 2);
                    if (atHome && nearby == null)
                        return Alternate(body, profile, trip, now);
                    if (nearby != null && (!atHome || nearby.Focus != body.Location))
                        trip.Target = nearby;
                }
                if (trip.Target != null && trip.Target.Purpose == SiteUse.Handwork)
                    use = SiteUse.Handwork;
            }
            if (trip.Target == null)
            {
                trip.FollowedShopkeeper = false;
                if (use == SiteUse.Plot)
                {
                    trip.Target = BuilderWork.Destination(body, profile);
                    if (trip.Target == null)
                        return Alternate(body, profile, trip, now);
                }
                else if (use == SiteUse.Residence)
                {
                    Point3D task = home;
                    if (work == WorkRoute.Need.Handwork && profile.House != 0 &&
                        profile.MapIndex == body.Map.MapIndex && body.InRange(new Point3D(profile.X, profile.Y, profile.Z), 72))
                        task = HomeLife.Primary(body, profile);
                    trip.Target = new Waypoint(use, body.Map, task, 2, 0, false);
                }
                else
                {
                    bool terrain = use == SiteUse.Tree || use == SiteUse.Mountain ||
                        use == SiteUse.Forge || use == SiteUse.Anvil;
                    if (working && trip.Scan != null && !trip.Scan.Covers(body.Map, home, use))
                    {
                        trip.Scan = null;
                        trip.Slices = 0;
                    }
                    if (trip.Scan == null)
                    {
                        // A duplicate equipment search would delay the next
                        // supplier. Keep the normal shop and stall alternatives.
                        if (working && trip.MissingStation != null && trip.MissingStation.EmptyStation(body.Map, home, use))
                        {
                            Notice(body, "absent-station", work.ToString());
                            ActorRoutine.Wake(body, true);
                            return Alternate(body, profile, trip, now);
                        }
                        trip.Fallback = null;
                        trip.OtherFloor = null;
                        trip.Scan = new SiteScan(body.Map, home, use, working ? WorkRadius : terrain ? 16 : 40,
                            work == WorkRoute.Need.Supplies || work == WorkRoute.Need.FirstAid);
                        trip.SearchLimit = working ? 64 : 16;
                    }
                    Waypoint next = NextMatch(body, profile, trip, work, use,
                        terrain ? (working ? 256 : 96) : 4, now);
                    if (next != null)
                    {
                        bool repeated = !working && trip.Last != null && trip.Last.Purpose == use &&
                            trip.Last.Facet == next.Facet && trip.Last.Focus == next.Focus;
                        if (!working && trip.TryAnotherVisit(body, next, now))
                            Notice(body, "another-visit", use.ToString());
                        else if (!repeated && Eligible(body, next) && !BusyCounter(body, next))
                        {
                            if (!RoadDanger.Avoid(profile, next.Facet, next.Focus, now))
                            {
                                int rise = Math.Abs(body.Z - next.Focus.Z);
                                // Prefer a fresh contact while browsing. Keep the previous
                                // shop available if the short search finds no alternative.
                                if (!working && use == SiteUse.Shop && next.Entity != null &&
                                    trip.PreviousShop == next.Entity.Serial)
                                {
                                    trip.Fallback = next;
                                    trip.SearchLimit = Math.Min(trip.SearchLimit, trip.Slices + 3);
                                }
                                // A neighbor directly below a balcony may be in a separate room.
                                // Consider a few more hosts, keeping real stair routes eligible.
                                else if (!working && use == SiteUse.Citizen && rise > 16)
                                {
                                    if (trip.OtherFloor == null || rise < Math.Abs(body.Z - trip.OtherFloor.Focus.Z))
                                        trip.OtherFloor = next;
                                    trip.SearchLimit = Math.Min(trip.SearchLimit, trip.Slices + 3);
                                    Notice(body, "other-floor", use.ToString());
                                }
                                else
                                    trip.Target = next;
                            }
                            else if (trip.Fallback == null)
                            {
                                trip.Fallback = next;
                                Notice(body, "danger", use.ToString());
                            }
                        }
                        else
                        {
                            // A closed shop says nothing about the other counters in town.
                            // Keep the normal work search budget and yield between blocks.
                            if (!working || (use != SiteUse.Shop && use != SiteUse.PlayerShop))
                                trip.SearchLimit = Math.Min(trip.SearchLimit, trip.Slices + 3);
                            Notice(body, "skip", repeated ? "repeat" : "unavailable");
                        }
                    }
                    if (trip.Target == null)
                    {
                        if (!trip.Scan.Finished && ++trip.Slices < trip.SearchLimit)
                        {
                            // This search has more work. Yield to the normal queue
                            // and its per-facet budget, without an idle visit.
                            if (working || trip.ChoosingVisit)
                                ActorRoutine.Wake(body, true);
                            return false;
                        }
                        // Keep a safe alternative ahead of a known danger.
                        // Still run the live validity and occupancy checks below.
                        trip.Target = trip.OtherFloor ?? trip.Fallback;
                        if (trip.Target == null && working && use == SiteUse.Bank)
                            trip.Target = BankVisit.Further(body, profile, work, trip.MissedBanks, now, trip.BankStreets);
                        // Only turn to cloth after a completed shop search. A search
                        // budget expiring tells us nothing about shelves not yet seen.
                        if (trip.Target == null && market && trip.Scan.Finished && work == WorkRoute.Need.Supplies &&
                            profile.Job == "Adventurer" && Errands.Need(body, typeof(Bandage)) > 0)
                        {
                            if (ConsiderMarketTrip(body, profile, trip, now, true))
                                return true;
                            if (Errands.CutForTravel(body, profile))
                            {
                                Notice(body, "supplies", "cut bandages");
                                trip.Scan = null;
                                return true;
                            }
                            trip.Work = WorkRoute.Need.FirstAid;
                            trip.Scan = null;
                            trip.Slices = 0;
                            Notice(body, "supplies", "seek cloth or scissors");
                            return false;
                        }
                        if (trip.Target == null || prospecting)
                        {
                            if ((working || trip.Choice >= 2 || profile.Job == "Socialite") &&
                                HomeLife.VisitTown(body, profile, now))
                            {
                                Days.Remove(body);
                                return true;
                            }
                            if (working && trip.Scan.EmptyStation(body.Map, home, use))
                            {
                                trip.MissingStation = trip.Scan;
                                ActorRoutine.Wake(body, true);
                            }
                            if (working && trip.Scan.Finished && !trip.CheckedWorkshops &&
                                (use == SiteUse.Forge || use == SiteUse.Mill || use == SiteUse.Anvil ||
                                use == SiteUse.Wheel || use == SiteUse.Loom))
                            {
                                trip.CheckedWorkshops = true;
                                trip.Workshop = WorkshopVisit.Consider(body, profile, work, home, now, trip.DeferredWorkshop);
                                trip.DeferredWorkshop = null;
                                if (trip.Workshop != null)
                                {
                                    ActorRoutine.Wake(body, true);
                                    return true;
                                }
                            }
                            if (prospecting)
                            {
                                // The second shop choice needs the same resource.
                                trip.Choice = 1;
                                Notice(body, "no-prospect", trip.Scan.Finished ? "exhausted" : "limit");
                            }
                            return Alternate(body, profile, trip, now);
                        }
                        Notice(body, "only-choice", use.ToString());
                    }
                }
            }
            if (prospecting)
            {
                trip.Prospect = trip.Target;
                trip.Target = null;
                trip.Scan = null;
                trip.Slices = 0;
                ActorRoutine.Wake(body, true);
                Notice(body, "prospect", trip.Prospect.Focus.ToString());
                return false;
            }
            Waypoint site = trip.Target;
            if (trip.Walking && working && use == SiteUse.Shop && !trip.FollowedShopkeeper &&
                site.Entity != null && site.Entity.Location != site.Focus)
            {
                Waypoint fresh = MovedShopkeeper(body, profile, site, home, now);
                if (fresh != null)
                {
                    site = trip.Target = fresh;
                    trip.Walking = false;
                    trip.FollowedShopkeeper = true;
                    Notice(body, "counter-step", use.ToString());
                }
            }
            bool exact = ExactWork(work);
            if (site.Purpose != use || !Eligible(body, site) || BusyCounter(body, site) ||
                (!exact && !WorkRoute.Matches(body, profile, site, work, trip.Choice)))
                return Alternate(body, profile, trip, now);

            int reach = site.Reach;
            if (site.Entity is Mobile && use != SiteUse.PlayerShop)
            {
                reach = Math.Min(reach, 2);
                // A single tile can be in range of several stalls. Walk up to
                // the next host rather than turning in place at every visit.
                if (trip.Last != null && trip.Last.Focus != site.Focus &&
                    StandingSpots.Near(body.Map, body.Location, trip.Last.Focus, trip.Last.Reach) &&
                    !trip.Walking && StandingSpots.Near(body.Map, body.Location, site.Focus, reach))
                    reach = 1;
            }
            Point3D destination = site.Focus;
            if (use == SiteUse.PlayerShop && work == WorkRoute.Need.BrowseStalls &&
                Server.Multis.BaseHouse.FindHouseAt((Mobile)site.Entity) != null &&
                !MerchantWork.AtCounter(body, site))
            {
                if (trip.Counter == null || !trip.Counter.Matches(site))
                    trip.Counter = CounterVisit.Approach(body, site, now);
                if (trip.Counter == null)
                    return Alternate(body, profile, trip, now);
                destination = trip.Counter.Street;
                if (body.Location == destination)
                {
                    trip.Counter.Start(profile);
                    ActorRoutine.AfterStep(body, profile);
                    return true;
                }
                reach = 0;
                exact = true;
            }
            else if (exact)
            {
                if (!WorkRoute.AnvilSpot(body, site, now, out destination))
                    return Alternate(body, profile, trip, now);
                reach = 0;
            }
            bool gathering = work == WorkRoute.Need.Mine || work == WorkRoute.Need.Timber;
            if (!StandingSpots.Near(body.Map, body.Location, destination, reach) ||
                (gathering && !site.HarvestSight(body.Location)) ||
                (!site.CanStandOnFocus && body.Location == site.Focus))
            {
                bool distant = (use == SiteUse.Plot || (work == WorkRoute.Need.Handwork && profile.House != 0)) &&
                    !body.InRange(destination, WorkRadius);
                bool hauling = work == WorkRoute.Need.Spin || work == WorkRoute.Need.Weave ||
                    work == WorkRoute.Need.Mill || work == WorkRoute.Need.Forge;
                bool publicStop = use == SiteUse.Shop || use == SiteUse.Citizen ||
                    use == SiteUse.Hangout || use == SiteUse.Healer;
                if (trip.Walking || !(distant ? ResidentTravel.WalkHomeRoad(body, destination, reach) :
                    working && use == SiteUse.Bank && site.Entity is Server.Items.PublicDoor ?
                        ResidentTravel.BankWalk(body, destination, reach, false) :
                    gathering ? ResidentTravel.WalkToResource(body, site) :
                    hauling ? ResidentTravel.Haul(body, destination, reach) :
                    ResidentTravel.StartLocal(body, destination, reach, exact || site.CanStandOnFocus, publicStop)))
                    return Alternate(body, profile, trip, now);
                trip.Epoch = profile.IntentEpoch;
                trip.Walking = true;
                Notice(body, "bound", use.ToString());
                return true;
            }
            Mobile host = site.Entity as Mobile;
            Item fixture = site.Entity as Item;
            if ((host != null && !ActorRoutine.Perceives(body, host, site.Reach)) ||
                (fixture != null && (!body.CanSee(fixture) || !body.InLOS(fixture))))
                return Alternate(body, profile, trip, now);
            if (buyingTool && !UsableResource(body, profile, trip, home, now))
            {
                trip.Prospect = null;
                Notice(body, "no-prospect", "changed");
                return Alternate(body, profile, trip, now);
            }
            if (body.Location != site.Focus)
                body.Direction = body.GetDirectionTo(site.Focus);
            if (fixture is PublicDoor)
                return UseBankDoor(body, profile, trip, now);
            bool refusedSupply = false;
            bool off = shift == Shift.Lunch || shift == Shift.Evening || trip.Choice >= 2;
            if (market && !off && use == SiteUse.Shop && host is Server.Mobiles.BaseVendor &&
                (ToolCounter(work) || work == WorkRoute.Need.WorkshopSupply))
            {
                Waypoint stall;
                if (CompareCounter(body, profile, trip, now, work, (Server.Mobiles.BaseVendor)host, out stall))
                    return true;
                if (stall != null)
                {
                    // Both counters are in reach now. Commit to one normal visit.
                    trip.Work = work = WorkRoute.Need.BrowseStalls;
                    site = stall;
                    use = stall.Purpose;
                    host = (Mobile)stall.Entity;
                    body.Direction = body.GetDirectionTo(stall.Focus);
                }
            }
            // A reached shop still owns the walking target until checkout. Reconsider
            // personal purchases here after local offers, never during the approach.
            if (market && !off && use == SiteUse.Shop && host is Server.Mobiles.BaseVendor &&
                (work == WorkRoute.Need.Supplies || work == WorkRoute.Need.Expedition || work == WorkRoute.Need.Outfit ||
                    work == WorkRoute.Need.FirstAid) &&
                ConsiderMarketTrip(body, profile, trip, now, work == WorkRoute.Need.FirstAid))
                return true;
            // Only advertise surplus after the normal delivery search failed
            // and the worker actually reached a public counter on the fallback visit.
            if (market && trip.Choice >= 2 && work == WorkRoute.Need.None && profile.Job == "Miner" &&
                use == SiteUse.Shop && ResidentEconomy.OfferStock(body, profile, now, ref trip.OfferedStock))
                return true;
            bool visiting = !working || off || shift == Shift.Night || work == WorkRoute.Need.Meal ||
                work == WorkRoute.Need.Inn;
            // A failed work search can lead to a short visit. Leave time for
            // an actual conversation without treating every stop as a break.
            bool passing = trip.Choice >= 2 && !working && !body.OnBreak && profile.Job != "Socialite" &&
                (use == SiteUse.Shop || use == SiteUse.Citizen || use == SiteUse.Hangout);
            if (visiting && !passing)
            {
                int delay = shift == Shift.Night ? 90 : off ? 40 : 25;
                Wait(profile, now, delay + area.Delay + Trait(profile, trip.Visits + 20, 23));
            }
            if (shift == Shift.Night)
                profile.Intent = "Rest";
            else if (work == WorkRoute.Need.Handwork)
            {
                profile.Intent = use == SiteUse.Handwork ? "Working nearby" : "Working at home";
                Errands.Arrive(body, profile, site, now, false);
            }
            else if (use == SiteUse.Residence)
                profile.Intent = "Home";
            else
            {
                profile.Intent = (off ? "Visiting " : "Inspecting ") + use;
                if (near && host != null && (use == SiteUse.Citizen || use == SiteUse.Hangout))
                    body.Animate(32, 5, 1, true, false, 0);
                Neighborhood.Arrive(body, profile, site, now, passing);
                bool food = work == WorkRoute.Need.Meal || work == WorkRoute.Need.Inn;
                if (food)
                    trip.TryFoodAfter = now.AddMinutes(3);
                bool supplies = !off && host is Server.Mobiles.BaseVendor && (ToolCounter(work) ||
                    (profile.Job == "Crafter" && (work == WorkRoute.Need.WorkshopSupply || work == WorkRoute.Need.Factor)));
                string ticket = !visiting || supplies ? ResidentEconomy.Next(profile) : null;
                Errands.Arrive(body, profile, site, now, off, work);
                bool settled = ticket != null && ticket != ResidentEconomy.Next(profile);
                if (settled && work == WorkRoute.Need.Deliver && host != null && use == SiteUse.Shop)
                {
                    SettlementRecord sale = profile.Transactions[profile.Transactions.Count - 1];
                    trip.SoldHere = (sale.Kind == "Sale" || sale.Kind == "Recovery") &&
                        sale.State == "Settled" && sale.Counterparty == host.Serial;
                }
                refusedSupply = supplies && !settled;
                if (!visiting && (settled || refusedSupply))
                {
                    ActorRoutine.Wake(body, true);
                    ActorRoutine.Arrived(body);
                }
                // An empty target starts no swing, so no harvest callback will wake the worker.
                if (!visiting && gathering && !FieldWork.Busy(body) && !FieldWork.WorthVisiting(body, site))
                    ActorRoutine.AfterUse(body, profile);
                if (refusedSupply)
                    Notice(body, "declined-supply", host.Serial.Value.ToString());
                if (off && work == WorkRoute.Need.None && host != null)
                    Neighborhood.AskForAlms(body, profile, host, now);
            }
            Notice(body, "stop", profile.Intent);
            if (body.OnBreak || (work == WorkRoute.Need.None && !FieldWork.Busy(body) && !CraftWork.Busy(body)) ||
                (work == WorkRoute.Need.Deliver && WorkRoute.SaleItem(body, profile) == null) ||
                (work == WorkRoute.Need.BrowseStalls && trip.ToolSearch == WorkRoute.Need.None &&
                    profile.Job != "Crafter" && WorkRoute.SaleItem(body, profile) == null))
                FinishOuting(body, profile, body.OnBreak ? "rested" :
                    work == WorkRoute.Need.None ? "visit" : work == WorkRoute.Need.Deliver ? "delivered" : "browsed");
            // A catalog match is not a purchase. Try another supplier this outing
            // after a refusal, but keep a successful tool shop available for materials.
            if (trip.ToolSearch != WorkRoute.Need.None && WorkGear.Missing(body, profile, trip.ToolSearch) == null)
            {
                trip.ToolSearch = WorkRoute.Need.None;
                // Check the local shops again for the next, different need.
                trip.VisitedStalls = null;
            }
            else if (work == WorkRoute.Need.BrowseStalls || refusedSupply)
                trip.Passed(site);
            if (work == WorkRoute.Need.Handwork || work == WorkRoute.Need.Smithy)
                trip.Materials = SupplySearch.Shops;
            if (work == WorkRoute.Need.FirstAid)
                trip.Work = WorkRoute.Need.None; // Recheck ordinary stock before the next purchase.
            trip.Last = site;
            trip.TriedFieldEdge = false;
            ++trip.Visits;
            trip.VisitOrder = null;
            trip.Choice = 0;
            trip.Target = null;
            trip.Scan = null;
            trip.Slices = 0;
            trip.Walking = false;
            return true;
        }
    }
}
