using System;
using System.Collections.Generic;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    // A creature with a shell is always scheduled by that shell. Only accountless
    // residents and active, controller-less citizens use the bounded queue.
    internal static class ActorRoutine
    {
        internal delegate void Observer(Mobile actor, BaseAI shell, string decision, DateTime time);
        internal static event Observer Observed;

        internal enum Activity { Travel, Work, Social, Rest }
        internal delegate bool Step(ResidentMobile body, ResidentRecord profile, DateTime now);
        internal delegate void Planner(ResidentMobile body, ResidentRecord profile, DateTime now);
        internal static event Planner Planning;

        private sealed class Request
        {
            public Activity Kind;
            public Step Execute;
            public Map Map;
            public Point3D Origin;
            public long Epoch;
            public DateTime Expires;
        }

        private enum PlanTurn { Other, Served, Waiting }

        private sealed class Entry
        {
            public PlanTurn Plan;
            public LinkedListNode<Entry> Slot;
            public LinkedListNode<Entry> Claim;
            public Standby Pending;
            public LinkedListNode<Entry> Signal;
            public Standby Notified;
            public Func<ResidentMobile, DateTime, bool> Opening;
            public bool Urgent;
            public Mobile Actor;
            public DateTime Due;
            public DateTime NextCare;
            public DateTime TryReturn;
            public DateTime NextCast;
            public ResidentDefense.RetreatLine Retreat;
            public bool Busy;
            public Request Next;
            public CivicWalk Walk;
            public ResidentReturn.Survey Terrain;
        }

        private static readonly Dictionary<Mobile, Entry> Entries = new Dictionary<Mobile, Entry>();
        private static readonly LinkedList<Entry> Waiting = new LinkedList<Entry>();
        private static readonly List<Entry> Round = new List<Entry>(48);
        private struct Standby
        {
            internal Entry Owner;
            internal ResidentRecord Profile;
            internal Map Map;
            internal Point3D Origin;
            internal long Epoch;
            internal DateTime Due;
        }

        private static readonly List<Standby> Deferred = new List<Standby>(48);
        private static readonly LinkedList<Entry> Signals = new LinkedList<Entry>();
        private static readonly LinkedList<Entry> Claims = new LinkedList<Entry>();
        private static readonly List<ResidentMobile> Surveys = new List<ResidentMobile>(48);
        private static readonly List<Entry> Walkers = new List<Entry>();
        private static Timer m_Timer;

        public static void Initialize()
        {
            if (m_Timer == null)
                m_Timer = Timer.DelayCall(TimeSpan.FromSeconds(1), TimeSpan.FromMilliseconds(200), Tick);
        }

        internal static void Trace(Mobile actor, BaseAI shell, string decision)
        {
            ResidentMobile resident = actor as ResidentMobile;
            if (resident != null && shell == null)
            {
                if (decision == "defend")
                    ResidentStats.Add(ResidentEvent.Defense);
                else if (decision == "flee")
                    ResidentStats.Add(ResidentEvent.Flee);
                else if (decision == "shelter")
                    ResidentStats.Add(ResidentEvent.Shelter);
                ResidentWatch.Observe(resident, decision);
            }
            Observer sink = Observed;
            if (sink != null)
                sink(actor, shell, decision, TurnBasedCombatBridge.GetTime(actor));
        }

        internal static bool OwnsClock(Mobile actor)
        {
            if (!TurnBasedCombatBridge.IsParticipant(actor))
                return true;
            TurnBasedCombatManager manager = TurnBasedCombatManager.Instance;
            return manager != null && manager.OwnsAIPulse(actor);
        }

        internal static bool OwnsRoutine(Mobile actor)
        {
            if (actor == null || actor.Deleted || actor.Map == null || actor.Map == Map.Internal)
                return false;

            ResidentMobile body = actor as ResidentMobile;
            if (body != null)
                return ResidentRegistry.ActiveProfile(body) != null;

            BaseCreature citizen = actor as BaseCreature;
            return citizen != null && citizen.AI == AIType.AI_Citizen && citizen.AIObject == null
                && !citizen.Controlled && !citizen.Summoned && citizen.ControlMaster == null
                && citizen.SummonMaster == null && !citizen.Player && citizen.Account == null;
        }

        internal static void RegisterCitizen(BaseCreature creature)
        {
            if (!World.Loading && OwnsRoutine(creature) && creature.Map.GetSector(creature).Active)
                Register(creature);
        }

        internal static void Activating(BaseCreature creature)
        {
            // Sector.Activate calls OnSectorActivate before setting Active.
            // Enqueue only. Tick verifies actual sector state before acting.
            if (!World.Loading && OwnsRoutine(creature))
                Register(creature);
        }

        internal static void RegisterResident(ResidentMobile body)
        {
            if (OwnsRoutine(body))
                Register(body);
        }

        private static void Register(Mobile actor)
        {
            if (Entries.ContainsKey(actor))
                return;

            Entry entry = new Entry();
            entry.Actor = actor;
            entry.Due = TurnBasedCombatBridge.GetTime(actor) + TimeSpan.FromMilliseconds(100 + ((int)actor.Serial % 31) * 100);
            Entries.Add(actor, entry);
            entry.Slot = Waiting.AddLast(entry);
        }

        private static void ClearSignal(Entry entry)
        {
            if (entry.Signal == null || entry.Signal.List == null)
                return;
            Signals.Remove(entry.Signal);
            entry.Notified = new Standby();
            entry.Opening = null;
            entry.Urgent = false;
        }

        // Keep one reminder per resident. An alert can promote a routine reminder.
        private static void Prompt(Entry entry, ResidentMobile body, bool urgent)
        {
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person == null || body.Deleted || !body.Alive || ResidentRegistry.Paused ||
                TurnBasedCombatBridge.IsParticipant(body))
                return;

            if (entry.Signal == null)
                entry.Signal = new LinkedListNode<Entry>(entry);
            else if (entry.Signal.List != null)
            {
                if (SameTask(entry.Notified, body, person) && (!urgent || entry.Urgent))
                    return;
                ClearSignal(entry);
            }

            entry.Notified = new Standby { Profile = person, Map = body.Map,
                Origin = body.Location, Epoch = person.IntentEpoch };
            entry.Urgent = urgent;
            if (urgent)
                Signals.AddFirst(entry.Signal);
            else
                Signals.AddLast(entry.Signal);
        }

        internal static void Arrived(ResidentMobile body)
        {
            Entry entry;
            if (Entries.TryGetValue(body, out entry))
                Prompt(entry, body, false);
        }

        // The signal never contains an action. Reuse a normal slot at its legal time.
        private static void TakeSignals(int budget)
        {
            int inspect = Math.Min(Signals.Count, 12);
            int places = Math.Min(budget / 2, 3);
            while (inspect-- > 0 && places > 0)
            {
                Entry entry = Signals.First.Value;
                ResidentMobile body = (ResidentMobile)entry.Actor;
                ResidentRecord person = ResidentRegistry.ActiveProfile(body);
                if (entry.Slot.List != Waiting || body.Deleted || !body.Alive ||
                    !SameTask(entry.Notified, body, person) || ResidentRegistry.Paused ||
                    TurnBasedCombatBridge.IsParticipant(body) ||
                    (!entry.Urgent && (!Available(body, person) || (entry.Claim != null && entry.Claim.List != null))))
                {
                    ClearSignal(entry);
                    continue;
                }
                DateTime now = TurnBasedCombatBridge.GetTime(body);
                bool early = now < entry.Due;
                if (entry.Busy || (early && entry.Opening == null) || (!entry.Urgent &&
                    (now < body.NextActionTime || (!ResidentTravel.Busy(body) && now.ToUniversalTime().Ticks < person.ResumeUtc))) ||
                    (early && (ResidentTravel.Busy(body) || !entry.Opening(body, now.ToUniversalTime()))))
                {
                    Signals.RemoveFirst();
                    Signals.AddLast(entry.Signal);
                    continue;
                }

                // A real opening can replace the idle interval only. The
                // ordinary decision still has to acquire a slot and recheck it.
                if (early)
                    entry.Due = now;
                ClearSignal(entry);
                Waiting.Remove(entry.Slot);
                Round.Add(entry);
                --places;
            }
        }

        internal static void Alert(ResidentMobile body)
        {
            Entry entry;
            if (Entries.TryGetValue(body, out entry) && !entry.Busy && !TurnBasedCombatBridge.IsParticipant(body))
            {
                DateTime limit = DateTime.Now.AddMilliseconds(400);
                if (entry.Due > limit)
                    entry.Due = limit;
                Prompt(entry, body, true);
            }
        }

        internal static void Wake(ResidentMobile body, bool progressed = false)
        {
            Entry entry;
            if (Entries.TryGetValue(body, out entry) && (!entry.Busy || (progressed && OwnsStep(body))) &&
                !TurnBasedCombatBridge.IsParticipant(body))
            {
                entry.Due = DateTime.MinValue;
                if (!progressed)
                    Prompt(entry, body, false);
            }
        }

        // Keep a successful use on the same timetable as PacketHandlers.UseReq.
        // Both clocks must be ready before the next ordinary work decision.
        internal static void AfterUse(ResidentMobile body, ResidentRecord profile,
            Func<ResidentMobile, DateTime, bool> opening = null)
        {
            ContinueAfter(body, profile, 500, opening);
        }

        internal static void AfterStep(ResidentMobile body, ResidentRecord profile)
        {
            ContinueAfter(body, profile, 400, null);
        }

        private static void ContinueAfter(ResidentMobile body, ResidentRecord profile, int milliseconds,
            Func<ResidentMobile, DateTime, bool> opening)
        {
            Entry entry;
            if (!OwnsStep(body) || !Entries.TryGetValue(body, out entry) || TurnBasedCombatBridge.IsParticipant(body))
                return;

            DateTime ready = TurnBasedCombatBridge.GetTime(body).AddMilliseconds(milliseconds);
            if (body.NextActionTime > ready)
                ready = body.NextActionTime;
            if (opening == null || entry.Due < ready)
                entry.Due = ready;
            profile.ResumeUtc = ready.ToUniversalTime().Ticks;
            Prompt(entry, body, false);
            if (!entry.Urgent && entry.Signal != null && entry.Signal.List != null)
                entry.Opening = opening;
        }

        internal static void ReturnToWallTime(Mobile actor, DateTime logical, DateTime wall)
        {
            CompanionParty.RebaseCare(actor, logical, wall);
            Entry entry;
            if (Entries.TryGetValue(actor, out entry))
            {
                entry.Retreat = null;
                entry.Due = TurnBasedCombatManager.ComputeRebasedCooldown(entry.Due, logical, wall);
                entry.NextCare = TurnBasedCombatManager.ComputeRebasedCooldown(entry.NextCare, logical, wall);
                entry.NextCast = TurnBasedCombatManager.ComputeRebasedCooldown(entry.NextCast, logical, wall);
            }

            ResidentMobile resident = actor as ResidentMobile;
            if (resident != null)
            {
                if (resident.Impact != null)
                    resident.Impact.Release(logical, wall);
                if (resident.Attempt != null && resident.Target != null)
                    resident.Attempt.Prompt(resident.Target);
                if (resident.Treatment != null && resident.Target != null)
                    MageCare.Prompt(resident);
            }
        }

        internal static bool Offer(ResidentMobile body, Activity kind, Step execute)
        {
            Entry entry;
            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            if (profile == null || execute == null || !Entries.TryGetValue(body, out entry) ||
                !entry.Busy || entry.Next != null || !Available(body, profile))
                return false;

            Request request = new Request();
            request.Map = body.Map;
            request.Origin = body.Location;
            request.Kind = kind;
            request.Execute = execute;
            request.Epoch = profile.IntentEpoch;
            request.Expires = TurnBasedCombatBridge.GetTime(body) + TimeSpan.FromSeconds(1);
            entry.Next = request;
            return true;
        }

        private static bool Available(ResidentMobile body, ResidentRecord profile)
        {
            return OwnsRoutine(body) && CanAct(body) && !FieldWork.Busy(body) && !CraftWork.Busy(body) && !ResidentPortal.Waiting(body) && !body.Hidden && !body.Warmode &&
                body.Combatant == null && body.Aggressors.Count == 0 && body.Aggressed.Count == 0 &&
                profile.Controller == 0 && !TurnBasedCombatBridge.IsParticipant(body) &&
                !World.Saving && !World.Loading && ResidentRegistry.ActiveProfile(body) == profile;
        }

        internal static bool OwnsStep(ResidentMobile body)
        {
            Entry entry;
            return Entries.TryGetValue(body, out entry) && entry.Busy && entry.Next != null &&
                (entry.Next.Kind == Activity.Work || entry.Next.Kind == Activity.Social);
        }

        // Give each facet first use of its share. A deferred worker can use
        // a spare slot this pulse, but must still qualify for the same work.
        private static void ShareUnused()
        {
            for (int i = 0; i < Deferred.Count && DailyLife.HasRoom; ++i)
            {
                Standby claim = Deferred[i];
                Entry entry = claim.Owner;
                ResidentMobile body = (ResidentMobile)entry.Actor;
                Entry current;
                if (entry.Plan != PlanTurn.Waiting || entry.Due != DateTime.MinValue || entry.Busy ||
                    !Entries.TryGetValue(body, out current) || current != entry || body.Deleted ||
                    !SameTask(claim, body, ResidentRegistry.ActiveProfile(body)) ||
                    !Available(body, claim.Profile) || ResidentTravel.Busy(body))
                    continue;

                entry.Busy = true;
                try
                {
                    DateTime now = TurnBasedCombatBridge.GetTime(body);
                    entry.Due = claim.Due;
                    entry.Plan = PlanTurn.Other;
                    TryActivity(entry, now, true);
                    if (body.Hunt != null)
                        entry.Due = now.AddMilliseconds(400);
                }
                finally
                {
                    entry.Busy = false;
                }
            }
        }

        private static bool TryActivity(Entry entry, DateTime now, bool borrowed = false)
        {
            Planner plan = Planning;
            ResidentMobile body = entry.Actor as ResidentMobile;
            if (body == null)
                return false;
            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            if (profile == null || !Available(body, profile))
                return false;

            try
            {
                if (!borrowed && entry.Terrain == null)
                    entry.Terrain = new ResidentReturn.Survey();
                if (!borrowed && entry.Terrain.Check(body, profile, DateTime.UtcNow))
                    return true;
                if (borrowed || !ResidentTravel.Plan(body))
                {
                    if (!borrowed && plan != null)
                        plan(body, profile, now);
                    if (entry.Next == null)
                    {
                        bool retry;
                        DailyLife.Plan(body, profile, now, out retry, borrowed);
                        if (entry.Next != null)
                            entry.Plan = PlanTurn.Served;
                        else if (retry)
                        {
                            if (!borrowed && DailyLife.AtShare(body))
                                Deferred.Add(new Standby { Owner = entry, Profile = profile, Map = body.Map,
                                    Origin = body.Location, Epoch = profile.IntentEpoch, Due = entry.Due });
                            Remember(entry, body, profile);
                            entry.Plan = PlanTurn.Waiting;
                            entry.Due = DateTime.MinValue;
                            return true;
                        }
                    }
                }
                Request request = entry.Next;
                if (request == null)
                    return false;

                if (request.Map != body.Map || request.Origin != body.Location || request.Epoch != profile.IntentEpoch ||
                    !Available(body, profile) || request.Expires < TurnBasedCombatBridge.GetTime(body))
                {
                    Trace(body, null, "cancel");
                    return true;
                }

                bool changed = request.Execute(body, profile, now);
                Trace(body, null, changed ? request.Kind.ToString() : "wait");
                return true;
            }
            catch (Exception error)
            {
                ResidentRegistry.Quarantine("Activity stopped. Inspect the last matched save. " + error.GetType().Name);
                return true;
            }
            finally
            {
                entry.Next = null;
            }
        }

        private static bool CanAct(Mobile actor)
        {
            if (ResidentRegistry.Paused || !actor.Alive || actor.Frozen || actor.Paralyzed ||
                actor.Spell != null || actor.Target != null || actor.Holding != null)
                return false;
            BaseCreature creature = actor as BaseCreature;
            return creature == null || (!creature.BardPacified && !creature.BardProvoked &&
                creature.CurrentWayPoint == null && creature.ControlOrder == OrderType.None);
        }

        internal static bool Perceives(Mobile actor, Mobile target, int range)
        {
            return target != null && actor != target && !target.Deleted && target.Alive &&
                actor.Map == target.Map && actor.InRange(target, range) && actor.CanSee(target) &&
                actor.InLOS(target);
        }

        internal static bool MayDefend(Mobile actor, Mobile target)
        {
            BaseCreature attacker = target as BaseCreature;
            if (!(actor is ResidentMobile) || !OwnsRoutine(actor) || !CanAct(actor) ||
                attacker == null || attacker.Controlled || attacker.Summoned || attacker.ControlMaster != null ||
                attacker.SummonMaster != null || attacker.BardProvoked || attacker.Player ||
                !Perceives(actor, target, 12) || !actor.CanBeHarmful(target, false))
                return false;

            ResidentMobile hunter = (ResidentMobile)actor;
            if (CompanionParty.OrderFor(hunter) == target || (hunter.Hunt != null && hunter.Hunt.Foe == target))
                return true;
            foreach (AggressorInfo attack in actor.Aggressors)
                if (!attack.Expired && attack.Attacker == target && attack.Defender == actor)
                    return true;
            return false;
        }

        private static Mobile Visitor(Mobile actor)
        {
            Mobile best = null;
            double distance = Double.MaxValue;
            IPooledEnumerable near = actor.GetClientsInRange(5);
            try
            {
                foreach (NetState state in near)
                {
                    Mobile target = state.Mobile;
                    if (!ResidentRegistry.IsHumanOnline(target) || !Perceives(actor, target, 5))
                        continue;
                    double d = actor.GetDistanceToSqrt(target);
                    if (d < distance || (d == distance && (int)target.Serial < (int)best.Serial))
                    {
                        distance = d;
                        best = target;
                    }
                }
            }
            finally
            {
                near.Free();
            }
            return best;
        }

        private static bool HasPlayer()
        {
            foreach (NetState state in NetState.Instances)
                if (ResidentRegistry.IsHumanOnline(state.Mobile))
                    return true;
            return false;
        }

        // A ready traveler can miss several due steps while the general decision queue turns.
        // Reuse the ordinary rotated order, actor deadline, checks and movement callback.
        private static void WalkReady()
        {
            long until = System.Diagnostics.Stopwatch.GetTimestamp() + System.Diagnostics.Stopwatch.Frequency / 250;
            try
            {
                foreach (Entry entry in Waiting)
                {
                    ResidentMobile body = entry.Actor as ResidentMobile;
                    if (body != null && !entry.Busy && ResidentTravel.ReadyToWalk(body) &&
                        TurnBasedCombatBridge.GetTime(body) >= entry.Due)
                        Walkers.Add(entry);
                }

                foreach (Entry entry in Walkers)
                {
                    if (System.Diagnostics.Stopwatch.GetTimestamp() >= until)
                        break;

                    ResidentMobile body = (ResidentMobile)entry.Actor;
                    Entry active;
                    if (!Entries.TryGetValue(body, out active) || active != entry || !OwnsRoutine(body) ||
                        !ResidentTravel.ReadyToWalk(body) || body.Hunt != null ||
                        !ResidentTravel.CanTravel(body, ResidentRegistry.ActiveProfile(body)))
                        continue;
                    Decide(entry, false);
                }
            }
            finally
            {
                Walkers.Clear();
            }
        }

        private static void Tick()
        {
            if (World.Loading || World.Saving)
                return;

            CompanionParty.Check();
            ResidentRegistry.Settle();
            bool populated = HasPlayer();
            bool running = !ResidentRegistry.Paused;
            bool canSearch = running;
            DateTime utc = DateTime.UtcNow;
            DailyLife.Slice(running);
            ResidentTravel.Slice(running);
            ResidentReturn.Slice();
            Surveys.Clear();
            try
            {
                RunRound(populated, canSearch, utc);
                if (running)
                    ShareUnused();
            }
            finally
            {
                foreach (Entry entry in Round)
                {
                    if (entry == null)
                        continue;
                    Waiting.AddLast(entry.Slot);
                    if (entry.Plan != PlanTurn.Waiting)
                        ReleaseClaim(entry);
                }
                Round.Clear();
                Deferred.Clear();
            }
            FinishRound(running);
        }

        private static void ReleaseClaim(Entry entry)
        {
            if (entry.Claim != null && entry.Claim.List != null)
            {
                Claims.Remove(entry.Claim);
                entry.Pending = new Standby();
            }
        }

        private static bool SameTask(Standby claim, ResidentMobile body, ResidentRecord profile)
        {
            return claim.Map == body.Map && claim.Origin == body.Location &&
                profile != null && claim.Profile == profile && claim.Epoch == profile.IntentEpoch;
        }

        private static void Remember(Entry entry, ResidentMobile body, ResidentRecord profile)
        {
            if (entry.Claim == null)
                entry.Claim = new LinkedListNode<Entry>(entry);
            if (entry.Claim.List != null)
            {
                if (SameTask(entry.Pending, body, profile))
                    return;
                ReleaseClaim(entry);
            }

            entry.Pending = new Standby { Profile = profile, Map = body.Map,
                Origin = body.Location, Epoch = profile.IntentEpoch };
            Claims.AddLast(entry.Claim);
        }

        // Only move queue positions. The ordinary round still checks the actor
        // and replans in place. At least half of a full round stays in rotation.
        private static void TakeRound()
        {
            int budget = Math.Min(Waiting.Count, 48);
            TakeSignals(budget);
            int inspect = Math.Min(budget - Round.Count, Math.Min(24 - Round.Count, DailyLife.PlanLimit));
            LinkedListNode<Entry> next = Claims.First;
            while (next != null && inspect-- > 0)
            {
                Entry entry = next.Value;
                next = next.Next;
                if (entry.Slot.List != Waiting)
                    continue;
                ResidentMobile body = (ResidentMobile)entry.Actor;
                if (entry.Plan != PlanTurn.Waiting || entry.Due != DateTime.MinValue || entry.Busy ||
                    body.Deleted || !SameTask(entry.Pending, body, ResidentRegistry.ActiveProfile(body)) ||
                    !Available(body, entry.Pending.Profile) || ResidentTravel.Busy(body))
                {
                    ReleaseClaim(entry);
                    continue;
                }

                Waiting.Remove(entry.Slot);
                Round.Add(entry);
            }
            while (Round.Count < budget)
            {
                Round.Add(Waiting.First.Value);
                Waiting.RemoveFirst();
            }
        }

        private static void RunRound(bool populated, bool canSearch, DateTime utc)
        {
            TakeRound();
            for (int i = 0; i < Round.Count; ++i)
            {
                Entry entry = Round[i];
                Mobile actor = entry.Actor;
                if (!OwnsRoutine(actor) || (!(actor is ResidentMobile) && !actor.Map.GetSector(actor).Active))
                {
                    ReleaseClaim(entry);
                    ClearSignal(entry);
                    Entries.Remove(actor);
                    Round[i] = null;
                    continue;
                }

                entry.Plan = PlanTurn.Other;
                // Only residents work in an empty world. Town actors retain their sector and player checks.
                if (!populated && !(actor is ResidentMobile))
                    continue;
                if (!TurnBasedCombatBridge.IsParticipant(actor))
                {
                    ResidentMobile resident = actor as ResidentMobile;
                    if (resident != null && !resident.Alive)
                    {
                        // Manifest by the ordinary ghost rule. Dead actors never plan jobs or surveys.
                        if (!ResidentRegistry.Paused && !resident.Hidden && !resident.Warmode)
                            resident.Warmode = true;
                        ResidentRecord ghost = ResidentRegistry.ActiveProfile(resident);
                        if (canSearch && !ResidentRegistry.Paused && ghost != null && ghost.DiedUtc > 0 &&
                            ghost.ReturnUtc <= utc.Ticks && entry.TryReturn <= utc && !entry.Busy)
                        {
                            // At most one 200-tile healer search on this world slice.
                            canSearch = false;
                            entry.Busy = true;
                            entry.TryReturn = utc.AddSeconds(5);
                            try
                            {
                                HealingPlace.Recover(resident, ghost, utc);
                                if (resident.GhostWalk != null && !ResidentPortal.Waiting(resident))
                                    entry.TryReturn = utc.AddSeconds(0.4);
                            }
                            catch (Exception error)
                            {
                                ResidentRegistry.Quarantine("Resident recovery stopped. Check the last matched save. " + error.GetType().Name);
                            }
                            finally
                            {
                                entry.Busy = false;
                            }
                        }
                        continue;
                    }
                    if (actor is ResidentMobile && !entry.Busy && TurnBasedCombatBridge.GetTime(actor) < entry.Due)
                        Surveys.Add((ResidentMobile)actor);
                    else
                        Decide(entry, false);
                }
            }
        }

        private static void FinishRound(bool running)
        {
            if (running && Waiting.Count > 48)
                WalkReady();

            // Only spare planning slots can survey nearby venues. The actor's
            // deadline and all movement, trade and combat clocks stay unchanged.
            try
            {
                foreach (ResidentMobile body in Surveys)
                    DailyLife.Survey(body);
            }
            catch (Exception error)
            {
                ResidentRegistry.Quarantine("Venue survey stopped. Inspect the last matched save. " + error.GetType().Name);
            }
            finally
            {
                Surveys.Clear();
            }
        }

        internal static bool Turn(Mobile actor)
        {
            if (!OwnsRoutine(actor) || !TurnBasedCombatBridge.IsParticipant(actor) || !OwnsClock(actor))
                return false;
            Register(actor);
            return Decide(Entries[actor], true);
        }

        private static bool Decide(Entry entry, bool turn)
        {
            Mobile actor = entry.Actor;
            DateTime now = TurnBasedCombatBridge.GetTime(actor);
            // LogicalTime stays fixed throughout a turn. The manager already
            // budgets each defensive pulse and pays movement or attack AP.
            bool defending = turn && actor is ResidentMobile &&
                (actor.Aggressors.Count != 0 || actor.Aggressed.Count != 0 || ((ResidentMobile)actor).Hunt != null ||
                    CompanionParty.OrderFor((ResidentMobile)actor) != null);
            if (entry.Busy || (!defending && now < entry.Due))
                return false;

            ClearSignal(entry);
            entry.Busy = true;
            ResidentMobile resident = actor as ResidentMobile;
            string before = resident == null ? null : resident.LastDecision;
            long began = resident != null ? ResidentTiming.Start() : -1;
            try
            {
                if (resident != null)
                {
                    BattleMagic.Reconcile(resident);
                    if (turn && (MageCare.Resolve(resident) || BattleMagic.Resolve(resident)))
                        return true;
                }
                if (!CanAct(actor))
                    return false;

                bool walking = !turn && ResidentTravel.Busy(actor as ResidentMobile);
                entry.Due = now + TimeSpan.FromSeconds(turn ? 1 : walking ? 0.4 : 4 + (int)actor.Serial % 4);
                if (resident != null && resident.Hunt != null && resident.Hunt.Gather())
                {
                    entry.Due = now.AddMilliseconds(400);
                    Trace(actor, null, "gather");
                    return false;
                }
                if (resident != null)
                {
                    CompanionParty.Assess(resident);
                    string treatment = CompanionParty.Aid(resident, ref entry.NextCare);
                    if (treatment != null)
                    {
                        entry.Due = now.AddMilliseconds(400);
                        Trace(actor, null, treatment);
                        return true;
                    }
                }
                bool hunting = resident != null && resident.Hunt != null && resident.Hunt.Pulse();
                if (resident != null && (hunting || resident.Aggressors.Count != 0 || resident.Aggressed.Count != 0 ||
                    CompanionParty.OrderFor(resident) != null))
                {
                    bool continueTurn;
                    string response = ResidentDefense.React(resident, ref entry.NextCare, ref entry.NextCast, ref entry.Retreat, out continueTurn);
                    if (response != null)
                    {
                        entry.Due = now.AddMilliseconds(turn ? 500 : 400);
                        Trace(actor, null, response);
                        if (turn && continueTurn && entry.Retreat != null)
                            ResidentDefense.TryLeave(resident, entry.Retreat);
                        return continueTurn;
                    }
                }
                if (actor.Combatant != null)
                {
                    bool defend = MayDefend(actor, actor.Combatant);
                    Trace(actor, null, defend ? "defend" : "yield");
                    return defend;
                }

                bool moved;
                if (resident != null && CompanionParty.Follow(resident, out moved))
                {
                    entry.Due = now.AddMilliseconds(400);
                    Trace(actor, null, moved ? "party-follow" : "party-wait");
                    return moved;
                }

                if (!turn && TryActivity(entry, now))
                {
                    if (resident != null && resident.Hunt != null)
                        entry.Due = now.AddMilliseconds(400);
                    return false;
                }

                // Service NPCs keep their post, interaction menus and speech ownership.
                Mobile viewer = Visitor(actor);
                BaseCreature civilian = actor as BaseCreature;
                if (!turn && viewer == null && CivicWalk.Eligible(civilian))
                {
                    if (entry.Walk == null)
                        entry.Walk = new CivicWalk();
                    if (entry.Walk.Step(civilian, now.ToUniversalTime()))
                    {
                        Trace(actor, null, "visit");
                        return false;
                    }
                }
                if (viewer != null && !actor.Hidden && !actor.Warmode &&
                    (actor is Citizens || actor is ResidentMobile || actor is Courier))
                {
                    actor.Direction = actor.GetDirectionTo(viewer);
                    Trace(actor, null, "attend");
                }
                else
                    Trace(actor, null, "watch");
                return false;
            }
            finally
            {
                entry.Busy = false;
                if (began >= 0)
                    ResidentTiming.Record(began, resident, before);
            }
        }
    }
}
