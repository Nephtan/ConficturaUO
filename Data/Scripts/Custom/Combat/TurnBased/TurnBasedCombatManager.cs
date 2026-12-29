using System;
using System.Collections.Generic;
using System.IO;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Targeting;

namespace Server.Custom.Confictura
{
    public sealed class TurnPendingAction
    {
        public TurnActionLease Lease;
        public TurnActionRequest Request;
        public int Cost;

        // An executing swing or selection can end the fight before its finally
        // block settles the action. Keep its original participant for that callback.
        internal TurnParticipant SettlingOwner;
        internal Target PreviousCursor;
    }

    public sealed class TurnHostilityEdge
    {
        public Mobile Source;
        public Mobile Target;
        public bool Support;
    }

    public sealed class TurnEffectState
    {
        public TimeSpan HitsRegenRemaining;
        public TimeSpan StamRegenRemaining;
        public TimeSpan ManaRegenRemaining;
        public TimeSpan ParalyzeRemaining;
        public TimeSpan FreezeRemaining;
        public PoisonImpl.PoisonTimer PoisonTimer;
        public TimeSpan PoisonRemaining;
        public TimeSpan PoisonInterval;
        public TimeSpan SummonRemaining;
        public BandageContext BandageContext;
        public TimeSpan BandageRemaining;
    }

    public sealed class TurnParticipant
    {
        public Mobile Mobile;
        public TurnCombatGroup Group;
        public int InitiativeRoll;
        public int InitiativeTotal;
        public int Dexterity;
        public int EligibleRound;
        public bool Acted;
        public int ActionPoints;
        public DateTime LogicalTime;
        public bool HasTakenFirstTurn;
        public bool Disconnected;
        public DateTime DisconnectedSince;
        public TurnPendingAction Pending;
        public TurnEffectState Effects;
        public int AIDecisionsThisTurn;
        public int AINoProgressCount;
        public double AISimulatedSecondsThisTurn;
        public TimeSpan PendingEndEffectElapsed;
    }

    public sealed class TurnCombatGroup
    {
        public long ID;
        public int Round;
        public int CatalogVersion;
        public List<TurnParticipant> Participants;
        public List<TurnHostilityEdge> Edges;
        public TurnParticipant Current;
        public DateTime TurnDeadline;

        public TurnCombatGroup()
        {
            Participants = new List<TurnParticipant>();
            Edges = new List<TurnHostilityEdge>();
        }
    }

    internal enum TurnCombatantIntentDisposition
    {
        Native,
        OpenGroup,
        JoinActor,
        JoinTarget,
        MergeGroups,
        Select,
        Reject
    }

    internal enum TurnEffectTimerChangeDisposition
    {
        Removed,
        ActorClock,
        WallClock,
        Unknown
    }

    public sealed class TurnBasedCombatManager : ITurnBasedCombatHandler
    {
        private sealed class InitiativeComparer : IComparer<TurnParticipant>
        {
            public int Compare(TurnParticipant x, TurnParticipant y)
            {
                int result = y.InitiativeTotal.CompareTo(x.InitiativeTotal);

                if (result == 0)
                    result = y.Dexterity.CompareTo(x.Dexterity);

                if (result == 0)
                    result = x.Mobile.Serial.CompareTo(y.Mobile.Serial);

                return result;
            }
        }

        private sealed class SchedulerTimer : Timer
        {
            private readonly TurnBasedCombatManager m_Manager;

            public SchedulerTimer(TurnBasedCombatManager manager)
                : base(TimeSpan.FromMilliseconds(250.0), TimeSpan.FromMilliseconds(250.0))
            {
                m_Manager = manager;
                Priority = TimerPriority.TwoFiftyMS;
            }

            protected override void OnTick()
            {
                m_Manager.OnSchedulerTick();
            }
        }

        private static TurnBasedCombatManager m_Instance;
        private readonly Dictionary<Mobile, TurnParticipant> m_Participants;
        private readonly Dictionary<long, TurnPendingAction> m_PendingActions;
        private readonly List<TurnCombatGroup> m_Groups;
        private readonly List<Mobile> m_TestArmedMobiles;
        private TurnBasedCombatConfiguration m_Configuration;
        private SchedulerTimer m_Scheduler;
        private bool m_RuntimeEnabled;
        private bool m_ProcessingAI;
        private TurnParticipant m_AIDecision;
        private bool m_AICommitted;
        private bool m_WaitingForShot;
        private TurnMutationRequest m_ActorEffectRequest;
        private long m_NextGroupID;
        private long m_NextLeaseID;
        private DateTime m_NextHudRefresh;

        public static TurnBasedCombatManager Instance
        {
            get { return m_Instance; }
        }

        public bool Enabled
        {
            get { return m_RuntimeEnabled; }
        }

        public int GroupCount
        {
            get { return m_Groups.Count; }
        }

        public int TestArmCount
        {
            get { return m_TestArmedMobiles.Count; }
        }

        public TurnBasedCombatConfiguration Configuration
        {
            get { return m_Configuration; }
        }

        public static int ComputeInitiativeTotal(int roll, int dexterity)
        {
            return roll + (dexterity / 10);
        }

        public static int ComputeDurationAP(double seconds, int maximum)
        {
            int cost = (int)Math.Ceiling(seconds / 0.25);

            if (cost < 1)
                cost = 1;
            else if (cost > maximum)
                cost = maximum;

            return cost;
        }

        internal static int ComputeDueTickCount(
            TimeSpan remaining,
            TimeSpan elapsed,
            TimeSpan rate,
            out TimeSpan nextRemaining
        )
        {
            rate = NormalizeRate(rate);
            remaining -= elapsed;
            int count = 0;

            while (remaining <= TimeSpan.Zero)
            {
                ++count;
                remaining += rate;
            }

            nextRemaining = remaining;
            return count;
        }

        internal static DateTime ComputeRebasedCooldown(
            DateTime cooldown,
            DateTime actorTime,
            DateTime wallTime
        )
        {
            TimeSpan remaining = cooldown - actorTime;
            return remaining > TimeSpan.Zero ? wallTime + remaining : wallTime;
        }

        internal static TurnEffectTimerChangeDisposition ClassifyPoisonTimerChange(
            Type timerType,
            TurnEffectRule rule
        )
        {
            if (timerType == null)
                return TurnEffectTimerChangeDisposition.Removed;

            if (
                rule == null
                || rule.RuntimeType != timerType.FullName
                || !typeof(PoisonImpl.PoisonTimer).IsAssignableFrom(timerType)
            )
                return TurnEffectTimerChangeDisposition.Unknown;

            return rule.ClockPolicy == "ActorClock"
                ? TurnEffectTimerChangeDisposition.ActorClock
                : TurnEffectTimerChangeDisposition.WallClock;
        }

        public static void Initialize()
        {
            if (m_Instance != null)
                return;

            TurnBasedCombatManager manager = new TurnBasedCombatManager();
            m_Instance = manager;

            if (!TurnBasedCombatBridge.Register(manager))
            {
                Console.WriteLine("Turn-based combat could not register its core bridge.");
                m_Instance = null;
                return;
            }

            EventSink.Disconnected += new DisconnectedEventHandler(manager.OnDisconnected);
            EventSink.Connected += new ConnectedEventHandler(manager.OnConnected);
            EventSink.PlayerDeath += new PlayerDeathEventHandler(manager.OnPlayerDeath);
            EventSink.WorldSave += new WorldSaveEventHandler(manager.OnWorldSave);
            EventSink.Shutdown += new ShutdownEventHandler(manager.OnShutdown);

            manager.m_Scheduler = new SchedulerTimer(manager);
            manager.m_Scheduler.Start();

            if (manager.m_Configuration.Enabled)
            {
                string reason;

                if (!manager.TryEnable(out reason))
                    manager.Log("startup_enable_blocked", null, null, reason);
            }

            Console.WriteLine(
                "Turn-based combat initialized ({0}).",
                manager.m_RuntimeEnabled ? "enabled" : "disabled"
            );
        }

        private TurnBasedCombatManager()
        {
            m_Participants = new Dictionary<Mobile, TurnParticipant>();
            m_PendingActions = new Dictionary<long, TurnPendingAction>();
            m_Groups = new List<TurnCombatGroup>();
            m_TestArmedMobiles = new List<Mobile>();
            m_Configuration = TurnBasedCombatConfiguration.Load();
            m_RuntimeEnabled = false;
            m_NextGroupID = 1;
            m_NextLeaseID = 1;
            m_NextHudRefresh = DateTime.Now;
        }

        public bool IsParticipant(Mobile mobile)
        {
            return mobile != null && m_Participants.ContainsKey(mobile);
        }

        public TurnParticipant GetParticipant(Mobile mobile)
        {
            if (mobile == null)
                return null;

            TurnParticipant participant;
            m_Participants.TryGetValue(mobile, out participant);
            return participant;
        }

        internal static TurnCombatantIntentDisposition ClassifyCombatantIntent(
            bool enabled,
            bool actorParticipant,
            bool targetParticipant,
            bool sameGroup,
            bool actorCurrent,
            bool seedAllowed,
            bool joinAllowed
        )
        {
            if (!enabled)
                return TurnCombatantIntentDisposition.Native;

            if (!actorParticipant && !targetParticipant)
                return seedAllowed
                    ? TurnCombatantIntentDisposition.OpenGroup
                    : TurnCombatantIntentDisposition.Native;

            if (!actorParticipant)
                return joinAllowed
                    ? TurnCombatantIntentDisposition.JoinActor
                    : TurnCombatantIntentDisposition.Reject;

            if (!actorCurrent)
                return TurnCombatantIntentDisposition.Reject;

            if (!targetParticipant)
                return joinAllowed
                    ? TurnCombatantIntentDisposition.JoinTarget
                    : TurnCombatantIntentDisposition.Reject;

            if (!sameGroup)
                return TurnCombatantIntentDisposition.MergeGroups;

            return TurnCombatantIntentDisposition.Select;
        }

        internal static Mobile ResolveEffectivePlayerPrincipal(Mobile mobile)
        {
            List<Mobile> visited = new List<Mobile>();
            Mobile current = mobile;

            while (current != null && !visited.Contains(current))
            {
                visited.Add(current);

                if (current.Player)
                    return current;

                BaseCreature creature = current as BaseCreature;

                if (creature == null)
                    return null;

                current = creature.GetMaster();
            }

            return null;
        }

        internal static bool IsDifferentPlayerSide(Mobile actor, Mobile target)
        {
            Mobile actorPrincipal = ResolveEffectivePlayerPrincipal(actor);
            Mobile targetPrincipal = ResolveEffectivePlayerPrincipal(target);
            return actorPrincipal != null
                && targetPrincipal != null
                && actorPrincipal != targetPrincipal;
        }

        internal static TurnCombatantChangeMode GetCombatantChangeMode(
            TurnCombatantIntentDisposition disposition
        )
        {
            switch (disposition)
            {
                case TurnCombatantIntentDisposition.OpenGroup:
                case TurnCombatantIntentDisposition.JoinActor:
                case TurnCombatantIntentDisposition.Reject:
                    return TurnCombatantChangeMode.Reject;
                case TurnCombatantIntentDisposition.JoinTarget:
                case TurnCombatantIntentDisposition.MergeGroups:
                case TurnCombatantIntentDisposition.Select:
                    return TurnCombatantChangeMode.SelectionOnly;
                default:
                    return TurnCombatantChangeMode.Native;
            }
        }

        public TurnCombatGroup GetGroup(Mobile mobile)
        {
            TurnParticipant participant = GetParticipant(mobile);
            return participant == null ? null : participant.Group;
        }

        public bool ArmTestMobile(Mobile mobile)
        {
            if (!IsActive(mobile) || mobile.Player || GetParticipant(mobile) != null)
                return false;

            bool added = !m_TestArmedMobiles.Contains(mobile);

            if (added)
                m_TestArmedMobiles.Add(mobile);

            if (added)
                Log("test_arm_added", null, mobile, "Process-local PvE regression arm.");

            return added;
        }

        public bool DisarmTestMobile(Mobile mobile)
        {
            bool removed = mobile != null && m_TestArmedMobiles.Remove(mobile);

            if (removed)
                Log("test_arm_removed", null, mobile, null);

            return removed;
        }

        public bool IsTestArmed(Mobile mobile)
        {
            return mobile != null && m_TestArmedMobiles.Contains(mobile);
        }

        private bool CanSeedGroup(Mobile actor, Mobile target)
        {
            return IsDifferentPlayerSide(actor, target)
                || IsTestArmed(actor)
                || IsTestArmed(target);
        }

        private bool CanJoinInteraction(Mobile actor, Mobile target)
        {
            if (!IsActive(actor) || !IsActive(target))
                return false;

            return IsJoinWithinBoundary(
                actor.Map == target.Map,
                actor.InRange(target, m_Configuration.NpcJoinRange),
                actor.InLOS(target),
                m_Configuration.RequireJoinLineOfSight
            );
        }

        internal static bool IsJoinWithinBoundary(
            bool sameMap,
            bool withinJoinRange,
            bool hasLineOfSight,
            bool requireLineOfSight
        )
        {
            return sameMap
                && withinJoinRange
                && (!requireLineOfSight || hasLineOfSight);
        }

        public TurnCombatantChangeMode DecideCombatantChange(TurnCombatantChangeRequest request)
        {
            if (!m_RuntimeEnabled || request == null || request.NewCombatant == null)
                return TurnCombatantChangeMode.Native;

            Mobile actor = request.Actor;
            Mobile target = request.NewCombatant;

            if (
                actor == null
                || actor.Deleted
                || !actor.Alive
                || target.Deleted
                || !target.Alive
            )
                return TurnCombatantChangeMode.Reject;

            TurnParticipant actorParticipant = GetParticipant(actor);
            TurnParticipant targetParticipant = GetParticipant(target);
            TurnCombatantIntentDisposition disposition = ClassifyCombatantIntent(
                true,
                actorParticipant != null,
                targetParticipant != null,
                actorParticipant != null
                    && targetParticipant != null
                    && actorParticipant.Group == targetParticipant.Group,
                actorParticipant != null && actorParticipant.Group.Current == actorParticipant,
                CanSeedGroup(actor, target),
                CanJoinInteraction(actor, target)
            );

            switch (disposition)
            {
                case TurnCombatantIntentDisposition.OpenGroup:
                {
                    TurnCombatGroup group = CreateGroup(actor, target);
                    Log("combatant_intent_opened", group, actor, "Opening selection rejected until initiative.");
                    return GetCombatantChangeMode(disposition);
                }
                case TurnCombatantIntentDisposition.JoinActor:
                {
                    TurnCombatGroup group = targetParticipant.Group;
                    AddParticipant(group, actor, group.Round + 1);
                    AddFollowers(group, actor, group.Round + 1);
                    AddEdge(group, actor, target, false);
                    RefreshGroup(group);
                    Log("combatant_actor_joined", group, actor, "EligibleRound=" + (group.Round + 1));
                    return GetCombatantChangeMode(disposition);
                }
                case TurnCombatantIntentDisposition.JoinTarget:
                {
                    TurnCombatGroup group = actorParticipant.Group;
                    AddParticipant(group, target, group.Round + 1);
                    AddFollowers(group, target, group.Round + 1);
                    AddEdge(group, actor, target, false);
                    RefreshGroup(group);
                    Log("combatant_target_joined", group, target, "EligibleRound=" + (group.Round + 1));
                    return GetCombatantChangeMode(disposition);
                }
                case TurnCombatantIntentDisposition.MergeGroups:
                {
                    TurnCombatGroup group = actorParticipant.Group;
                    MergeGroups(group, targetParticipant.Group);
                    AddEdge(group, actor, target, false);
                    RefreshGroup(group);
                    return GetCombatantChangeMode(disposition);
                }
                case TurnCombatantIntentDisposition.Select:
                {
                    AddEdge(actorParticipant.Group, actor, target, false);
                    RefreshGroup(actorParticipant.Group);
                    return GetCombatantChangeMode(disposition);
                }
                case TurnCombatantIntentDisposition.Reject:
                {
                    Log("combatant_selection_blocked", actorParticipant.Group, actor, "Not current actor.");
                    return GetCombatantChangeMode(disposition);
                }
                default:
                    return GetCombatantChangeMode(disposition);
            }
        }

        internal bool OwnsAIPulse(Mobile mobile)
        {
            return m_ProcessingAI && m_AIDecision != null && m_AIDecision.Mobile == mobile &&
                m_AIDecision.Group.Current == m_AIDecision && IsCurrentActor(mobile);
        }

        public bool IsCurrentActor(Mobile mobile)
        {
            TurnParticipant participant = GetParticipant(mobile);
            return participant != null && participant.Group.Current == participant;
        }

        public TurnActionDecision BeginAction(TurnActionRequest request)
        {
            if (!m_RuntimeEnabled)
                return TurnActionDecision.Allow();

            if (request.Actor == null || request.Actor.Deleted)
                return TurnActionDecision.Block("That actor is no longer available.");

            if (m_AICommitted && m_AIDecision != null && m_AIDecision.Mobile == request.Actor)
                return TurnActionDecision.Block("The current AI decision already took an action.");

            if (request.Kind == TurnActionKind.Attack)
                return BeginAttack(request);

            Mobile target = request.Target as Mobile;
            TurnParticipant actorParticipant = GetParticipant(request.Actor);
            TurnParticipant targetParticipant = GetParticipant(target);

            if ((request.Harmful || request.Beneficial) && target != null)
            {
                TurnActionDecision interaction = PrepareInteraction(
                    request,
                    ref actorParticipant,
                    ref targetParticipant
                );

                if (interaction != null)
                    return interaction;
            }

            if (actorParticipant == null)
                return TurnActionDecision.Allow();

            if (actorParticipant.Group.Current != actorParticipant)
                return TurnActionDecision.Block("It is not your turn.");

            if (
                request.Kind == TurnActionKind.Spell
                && request.RequestedAP == 0
                && actorParticipant.Pending != null
            )
                return TurnActionDecision.Allow();

            if (
                actorParticipant.Pending != null
                && TurnBasedCombatBridge.IsActionLeaseActive(actorParticipant.Pending.Lease)
            )
            {
                TurnActionRule nestedRule = m_Configuration.ResolveAction(request);

                if (nestedRule == null)
                    return TurnActionDecision.Block("That nested action is not classified for turn-based combat.");

                if (!nestedRule.Allowed)
                    return TurnActionDecision.Block(nestedRule.FailureMessage);

                return TurnActionDecision.Allow();
            }

            return ReserveAction(actorParticipant, request);
        }

        private TurnActionDecision PrepareInteraction(
            TurnActionRequest request,
            ref TurnParticipant actorParticipant,
            ref TurnParticipant targetParticipant
        )
        {
            Mobile actor = request.Actor;
            Mobile target = (Mobile)request.Target;

            if (target == null || target.Deleted || !target.Alive)
                return TurnActionDecision.Block("That target is no longer available.");

            if (request.Harmful && !actor.CanBeHarmful(target, false))
                return TurnActionDecision.Block("You may not harm that target.");

            if (actorParticipant == null && targetParticipant == null)
            {
                if (!request.Harmful)
                    return null;

                if (!CanSeedGroup(actor, target))
                    return null;

                TurnCombatGroup group = CreateGroup(actor, target);
                Log("group_opened", group, actor, "Opening action deferred until initiative.");
                return new TurnActionDecision(
                    false,
                    true,
                    null,
                    "Combat begins. The opening action is deferred until initiative."
                );
            }

            if (actorParticipant == null && targetParticipant != null)
            {
                bool classifiedSupport = request.Beneficial
                    && ResolveEffectivePlayerPrincipal(actor) != null;

                if ((!request.Harmful && !classifiedSupport) || !CanJoinInteraction(actor, target))
                    return TurnActionDecision.Block("That outsider cannot join this combat from here.");

                actorParticipant = AddParticipant(
                    targetParticipant.Group,
                    actor,
                    targetParticipant.Group.Round + 1
                );
                AddFollowers(targetParticipant.Group, actor, targetParticipant.Group.Round + 1);
                AddEdge(targetParticipant.Group, actor, target, request.Beneficial);
                Log("outsider_joined", targetParticipant.Group, actor, "Action deferred to next round.");
                RefreshGroup(targetParticipant.Group);
                return new TurnActionDecision(
                    false,
                    true,
                    null,
                    "You join the combat and will act next round."
                );
            }

            if (actorParticipant != null && targetParticipant == null)
            {
                if (actorParticipant.Group.Current != actorParticipant)
                    return TurnActionDecision.Block("It is not your turn.");

                bool classifiedSupport = request.Beneficial
                    && ResolveEffectivePlayerPrincipal(target) != null;

                if ((!request.Harmful && !classifiedSupport) || !CanJoinInteraction(actor, target))
                    return TurnActionDecision.Block("That outsider cannot join this combat from here.");

                targetParticipant = AddParticipant(
                    actorParticipant.Group,
                    target,
                    actorParticipant.Group.Round + 1
                );
                AddFollowers(actorParticipant.Group, target, actorParticipant.Group.Round + 1);
                Log("target_joined", actorParticipant.Group, target, "Joined from current actor action.");
            }
            else if (
                actorParticipant != null
                && targetParticipant != null
                && actorParticipant.Group != targetParticipant.Group
            )
            {
                if (actorParticipant.Group.Current != actorParticipant)
                    return TurnActionDecision.Block("It is not your turn.");

                MergeGroups(actorParticipant.Group, targetParticipant.Group);
                targetParticipant = GetParticipant(target);
            }

            AddEdge(actorParticipant.Group, actor, target, request.Beneficial);
            RefreshGroup(actorParticipant.Group);
            return null;
        }

        private TurnActionDecision BeginAttack(TurnActionRequest request)
        {
            Mobile actor = request.Actor;
            Mobile target = request.Target as Mobile;

            if (target == null || target.Deleted || !target.Alive)
                return TurnActionDecision.Block("That target is no longer available.");

            if (!actor.CanBeHarmful(target, false))
                return TurnActionDecision.Block("You may not harm that target.");

            TurnParticipant actorParticipant = GetParticipant(actor);
            TurnParticipant targetParticipant = GetParticipant(target);

            if (actorParticipant == null && targetParticipant == null)
            {
                if (!CanSeedGroup(actor, target))
                    return TurnActionDecision.Allow();

                TurnCombatGroup group = CreateGroup(actor, target);
                Log("group_opened", group, actor, "Attack deferred until initiative.");
                return new TurnActionDecision(
                    false,
                    true,
                    null,
                    "Combat begins. Attack again on your turn."
                );
            }

            if (actorParticipant == null)
            {
                if (!CanJoinInteraction(actor, target))
                    return TurnActionDecision.Block("That outsider cannot join this combat from here.");

                actorParticipant = AddParticipant(
                    targetParticipant.Group,
                    actor,
                    targetParticipant.Group.Round + 1
                );
                AddFollowers(targetParticipant.Group, actor, targetParticipant.Group.Round + 1);
                AddEdge(targetParticipant.Group, actor, target, false);
                RefreshGroup(targetParticipant.Group);
                return new TurnActionDecision(
                    false,
                    true,
                    null,
                    "You join the combat and will act next round."
                );
            }

            if (actorParticipant.Group.Current != actorParticipant)
                return TurnActionDecision.Block("It is not your turn.");

            if (targetParticipant == null)
            {
                if (!CanJoinInteraction(actor, target))
                    return TurnActionDecision.Block("That outsider cannot join this combat from here.");

                targetParticipant = AddParticipant(
                    actorParticipant.Group,
                    target,
                    actorParticipant.Group.Round + 1
                );
                AddFollowers(actorParticipant.Group, target, actorParticipant.Group.Round + 1);
            }
            else if (targetParticipant.Group != actorParticipant.Group)
            {
                MergeGroups(actorParticipant.Group, targetParticipant.Group);
            }

            AddEdge(actorParticipant.Group, actor, target, false);

            string failure;
            ExecuteWeaponAttack(actorParticipant, target, out failure);

            return new TurnActionDecision(false, true, null, failure);
        }

        private TurnActionDecision ReserveAction(TurnParticipant participant, TurnActionRequest request)
        {
            if (m_AICommitted && m_AIDecision == participant)
                return TurnActionDecision.Block("The current AI decision already took an action.");

            if (participant.Pending != null)
                return TurnActionDecision.Block("Finish or cancel your current target first.");

            TurnActionRule rule = m_Configuration.ResolveAction(request);

            if (rule == null)
            {
                Log("unknown_action_blocked", participant.Group, participant.Mobile, request.Kind.ToString());
                return TurnActionDecision.Block("That action is not classified for turn-based combat.");
            }

            if (!rule.Allowed)
                return TurnActionDecision.Block(rule.FailureMessage);

            int cost = request.RequestedAP >= 0 ? request.RequestedAP : rule.APValue;

            if (cost < 0)
                cost = 0;
            else if (cost > m_Configuration.ActionPoints)
                cost = m_Configuration.ActionPoints;

            if (participant.ActionPoints < cost)
                return TurnActionDecision.Block("You do not have enough action points.");

            TurnActionLease lease = new TurnActionLease(m_NextLeaseID++);
            TurnPendingAction pending = new TurnPendingAction();
            pending.Lease = lease;
            pending.Request = request;
            pending.Cost = cost;
            pending.PreviousCursor = request.Actor.Target;

            participant.ActionPoints -= cost;
            participant.Pending = pending;
            m_PendingActions[lease.ID] = pending;

            Log(
                "action_reserved",
                participant.Group,
                participant.Mobile,
                request.Kind + " AP=" + cost
            );
            RefreshGroup(participant.Group);
            return new TurnActionDecision(true, false, lease, null);
        }

        public void CompleteAction(TurnActionLease lease, TurnActionResult result)
        {
            TurnPendingAction pending;

            if (!m_PendingActions.TryGetValue(lease.ID, out pending))
                return;

            TurnParticipant current = GetParticipant(result.Actor);
            TurnParticipant participant = pending.SettlingOwner ?? current;
            m_PendingActions.Remove(lease.ID);

            if (participant == null || participant.Pending != pending)
                return;

            bool refund = result.Phase == TurnActionPhase.Refund || result.Phase == TurnActionPhase.Cancel;

            if (refund)
                participant.ActionPoints += pending.Cost;
            else if (participant == m_AIDecision)
                m_AICommitted = true;

            participant.Pending = null;

            Log(
                refund ? "action_refunded" : "action_committed",
                participant.Group,
                participant.Mobile,
                pending.Request.Kind + " AP=" + pending.Cost
            );

            if (participant != current || !m_Groups.Contains(participant.Group))
                return;

            if (participant.ActionPoints <= 0 && participant.Group.Current == participant)
                EndTurn(participant.Mobile, false);
            else
                RefreshGroup(participant.Group);
        }

        public TurnActionLease GetPendingActionLease(Mobile mobile)
        {
            TurnParticipant participant = GetParticipant(mobile);

            if (
                participant == null
                || participant.Group.Current != participant
                || participant.Pending == null
            )
                return null;

            return participant.Pending.Lease;
        }

        public bool AuthorizeMutation(TurnMutationRequest request)
        {
            if (!m_RuntimeEnabled || request.Target == null)
                return true;

            if (m_ActorEffectRequest != null && Object.ReferenceEquals(request, m_ActorEffectRequest))
                return true;

            TurnParticipant targetParticipant = GetParticipant(request.Target);
            TurnParticipant actorParticipant = GetParticipant(request.Actor);

            if (targetParticipant == null && actorParticipant == null)
            {
                if (
                    request.Actor != null
                    && request.Actor != request.Target
                    && request.Kind == TurnMutationKind.Damage
                    && request.Actor.Alive
                    && request.Target.Alive
                    && request.Actor.CanBeHarmful(request.Target, false)
                    && CanSeedGroup(request.Actor, request.Target)
                )
                {
                    TurnCombatGroup group = CreateGroup(request.Actor, request.Target);
                    Log("mutation_opened_group", group, request.Actor, request.Kind.ToString());
                    return false;
                }

                return true;
            }

            if (targetParticipant != null && actorParticipant == null)
            {
                if (
                    request.Actor != null
                    && request.Actor != request.Target
                    && CanJoinInteraction(request.Actor, request.Target)
                    && (
                        request.Kind == TurnMutationKind.Damage
                        || ResolveEffectivePlayerPrincipal(request.Actor) != null
                    )
                )
                {
                    AddParticipant(
                        targetParticipant.Group,
                        request.Actor,
                        targetParticipant.Group.Round + 1
                    );
                    AddEdge(
                        targetParticipant.Group,
                        request.Actor,
                        request.Target,
                        request.Kind == TurnMutationKind.Healing
                    );
                    Log("mutation_outsider_joined", targetParticipant.Group, request.Actor, request.Kind.ToString());
                }

                Log("mutation_blocked", targetParticipant.Group, request.Target, request.Kind.ToString());
                return false;
            }

            if (actorParticipant != null && targetParticipant == null)
            {
                if (
                    actorParticipant.Group.Current != actorParticipant
                    || actorParticipant.Pending == null
                    || !CanJoinInteraction(request.Actor, request.Target)
                    || (
                        request.Kind != TurnMutationKind.Damage
                        && ResolveEffectivePlayerPrincipal(request.Target) == null
                    )
                )
                    return false;

                targetParticipant = AddParticipant(
                    actorParticipant.Group,
                    request.Target,
                    actorParticipant.Group.Round + 1
                );
                AddEdge(
                    actorParticipant.Group,
                    request.Actor,
                    request.Target,
                    request.Kind == TurnMutationKind.Healing
                );
                return true;
            }

            if (actorParticipant != null && targetParticipant != null)
            {
                if (actorParticipant.Group != targetParticipant.Group)
                {
                    if (actorParticipant.Group.Current != actorParticipant)
                        return false;

                    MergeGroups(actorParticipant.Group, targetParticipant.Group);
                }

                return actorParticipant.Group.Current == actorParticipant && actorParticipant.Pending != null;
            }

            return false;
        }

        public DateTime GetActorTime(Mobile mobile, DateTime wallTime)
        {
            TurnParticipant participant = GetParticipant(mobile);
            return participant == null ? wallTime : participant.LogicalTime;
        }

        public TimeSpan GetActorInterval(Mobile mobile)
        {
            return TimeSpan.FromSeconds(m_Configuration.ActorSeconds);
        }

        public void TargetFinished(Mobile mobile, Target target, bool invoked)
        {
            TurnParticipant participant = GetParticipant(mobile);

            if (participant == null || participant.Pending == null)
                return;

            // Assigning a new cursor cancels the old one synchronously.
            // Its callback must not settle the new action.
            TurnPendingAction pending = participant.Pending;
            if (target == pending.PreviousCursor || (pending.Lease.Cursor != null && target != pending.Lease.Cursor))
                return;

            CompleteAction(
                pending.Lease,
                new TurnActionResult(
                    mobile,
                    target,
                    invoked ? TurnActionPhase.Commit : TurnActionPhase.Refund,
                    invoked
                )
            );
        }

        public void EffectScheduled(Mobile mobile, TurnMutationKind kind, TimeSpan duration)
        {
            TurnParticipant participant = GetParticipant(mobile);

            if (participant == null)
                return;

            TurnEffectRule rule = m_Configuration.ResolveEffect(kind, mobile);

            if (rule == null)
            {
                EmergencyDisable("Unclassified participant effect: " + kind, null);
                return;
            }

            if (rule.ClockPolicy != "ActorClock")
                return;

            if (kind == TurnMutationKind.Paralysis)
                participant.Effects.ParalyzeRemaining = duration;
            else if (kind == TurnMutationKind.Freeze)
                participant.Effects.FreezeRemaining = duration;

            mobile.SuspendTurnBasedStatusTimers();
            Log("effect_scheduled", participant.Group, mobile, kind + " duration=" + duration);
        }

        public void EffectTimerChanged(Mobile mobile, TurnMutationKind kind, Timer timer)
        {
            TurnParticipant participant = GetParticipant(mobile);

            if (participant == null)
                return;

            if (kind == TurnMutationKind.Healing)
            {
                if (timer == null)
                {
                    participant.Effects.BandageContext = null;
                    participant.Effects.BandageRemaining = TimeSpan.Zero;
                    Log("bandage_cleared", participant.Group, mobile, null);
                    return;
                }

                TurnEffectRule bandageRule = timer == null
                    ? null
                    : m_Configuration.ResolveEffect(kind, timer);
                BandageContext context = BandageContext.GetClockContext(mobile);

                if (
                    timer == null
                    || bandageRule == null
                    || bandageRule.RuntimeType != timer.GetType().FullName
                    || bandageRule.ClockPolicy != "ActorClock"
                    || context == null
                )
                {
                    EmergencyDisable("Unclassified participant bandage timer.", null);
                    return;
                }

                participant.Effects.BandageContext = context;
                participant.Effects.BandageRemaining = context.SuspendForTurnBased();
                Log(
                    "bandage_captured",
                    participant.Group,
                    mobile,
                    "remaining=" + participant.Effects.BandageRemaining
                );
                return;
            }

            if (kind != TurnMutationKind.Poison)
                return;

            TurnEffectRule rule = timer == null
                ? null
                : m_Configuration.ResolveEffect(kind, timer);
            TurnEffectTimerChangeDisposition disposition = ClassifyPoisonTimerChange(
                timer == null ? null : timer.GetType(),
                rule
            );

            if (disposition == TurnEffectTimerChangeDisposition.Removed)
            {
                CapturePoison(participant, null);
                Log("poison_cleared", participant.Group, mobile, null);
                return;
            }

            if (disposition == TurnEffectTimerChangeDisposition.Unknown)
            {
                EmergencyDisable(
                    "Unclassified participant poison timer: " + timer.GetType().FullName,
                    null
                );
                return;
            }

            if (disposition == TurnEffectTimerChangeDisposition.WallClock)
                return;

            CapturePoison(participant, timer as PoisonImpl.PoisonTimer);
        }

        public void MobileRelocated(Mobile mobile, Point3D oldLocation, Map oldMap, bool forced)
        {
            TurnParticipant participant = GetParticipant(mobile);

            if (participant == null)
                return;

            bool tactical = participant.Group.Current == participant
                && participant.Pending != null
                && TurnBasedCombatBridge.IsActionLeaseActive(participant.Pending.Lease)
                && mobile.Map == oldMap
                && mobile.InRange(oldLocation, m_Configuration.EscapeRange);

            if (tactical)
            {
                Log("participant_tactical_relocation", participant.Group, mobile, oldMap + " " + oldLocation);
                return;
            }

            Log("participant_relocated", participant.Group, mobile, oldMap + " " + oldLocation);
            RemoveParticipant(participant, "relocated", true);
        }

        public void MobileDeleted(Mobile mobile)
        {
            m_TestArmedMobiles.Remove(mobile);
            TurnParticipant participant = GetParticipant(mobile);

            if (participant != null)
                RemoveParticipant(participant, "deleted", true);
        }

        public void EmergencyDisable(string reason, Exception exception)
        {
            string detail = reason;

            if (exception != null)
                detail += ": " + exception.GetType().FullName + ": " + exception.Message;

            Disable(detail);
        }

        public bool TryEnable(out string reason)
        {
            reason = null;

            if (!TurnBasedCombatBridge.IsHandlerReady(this))
            {
                reason = TurnBasedCombatBridge.IsFaulted
                    ? "Core bridge faulted and requires a server restart: " + TurnBasedCombatBridge.FaultReason
                    : "Core bridge handler is not registered.";
                return false;
            }

            if (m_RuntimeEnabled)
                return true;

            if (!m_Configuration.CheckCompatibilityGate(out reason))
                return false;

            m_RuntimeEnabled = true;
            Log("enabled", null, null, "Global runtime enable.");
            return true;
        }

        public void Disable(string reason)
        {
            m_RuntimeEnabled = false;
            m_TestArmedMobiles.Clear();
            DissolveAll(reason == null ? "disabled" : reason, true);
            Log("disabled", null, null, reason);
        }

        public bool Reload(out string reason)
        {
            reason = null;

            if (m_Groups.Count != 0)
            {
                reason = "Configuration reload is refused while combat groups exist.";
                return false;
            }

            try
            {
                TurnBasedCombatConfiguration configuration = TurnBasedCombatConfiguration.Load();
                configuration.CatalogVersion = m_Configuration.CatalogVersion + 1;
                m_Configuration = configuration;
                Log("configuration_reloaded", null, null, "Version=" + configuration.CatalogVersion);
                return true;
            }
            catch (Exception ex)
            {
                reason = ex.Message;
                return false;
            }
        }

        public bool EndTurn(Mobile mobile, bool voluntary)
        {
            TurnParticipant participant = GetParticipant(mobile);

            if (participant == null || participant.Group.Current != participant)
                return false;

            if (participant.Pending != null)
                RefundPending(participant, TurnActionPhase.Cancel);

            if (participant.PendingEndEffectElapsed > TimeSpan.Zero)
            {
                ProcessActorEffects(
                    participant,
                    participant.PendingEndEffectElapsed,
                    "EndOfTurn"
                );
                participant.PendingEndEffectElapsed = TimeSpan.Zero;
                if (GetParticipant(mobile) != participant || participant.Group.Current != participant)
                    return true;
            }

            participant.ActionPoints = 0;
            participant.Acted = true;
            ClearRunningState(mobile);
            Log(voluntary ? "turn_ended" : "turn_exhausted", participant.Group, mobile, null);
            AdvanceTurn(participant.Group);
            return true;
        }

        public bool TryEscape(Mobile mobile, out string reason)
        {
            reason = null;
            TurnParticipant participant = GetParticipant(mobile);

            if (participant == null || participant.Group.Current != participant)
            {
                reason = "You may only escape during your turn.";
                return false;
            }

            if (participant.ActionPoints <= 0)
            {
                reason = "You have no action points remaining.";
                return false;
            }

            for (int i = 0; i < participant.Group.Edges.Count; ++i)
            {
                TurnHostilityEdge edge = participant.Group.Edges[i];

                if (edge.Support)
                    continue;

                Mobile hostile = null;

                if (edge.Source == mobile)
                    hostile = edge.Target;
                else if (edge.Target == mobile)
                    hostile = edge.Source;

                if (hostile == null || hostile.Deleted || !hostile.Alive)
                    continue;

                if (
                    hostile.Map == mobile.Map
                    && (
                        mobile.InRange(hostile, m_Configuration.EscapeRange)
                        || mobile.InLOS(hostile)
                    )
                )
                {
                    reason = "A living hostile is still within range or line of sight.";
                    return false;
                }
            }

            participant.ActionPoints = 0;
            RemoveParticipant(participant, "escaped", true);
            return true;
        }

        public bool ForceDissolve(Mobile mobile, string reason)
        {
            TurnCombatGroup group = GetGroup(mobile);

            if (group == null)
                return false;

            DissolveGroup(group, reason == null ? "staff dissolve" : reason, true);
            return true;
        }

        private TurnCombatGroup CreateGroup(Mobile actor, Mobile target)
        {
            TurnCombatGroup group = new TurnCombatGroup();
            group.ID = m_NextGroupID++;
            group.Round = 1;
            group.CatalogVersion = m_Configuration.CatalogVersion;
            m_Groups.Add(group);

            AddParticipant(group, actor, 1);
            AddParticipant(group, target, 1);
            AddFollowers(group, actor, 1);
            AddFollowers(group, target, 1);
            AddEdge(group, actor, target, false);
            group.Participants.Sort(new InitiativeComparer());
            StartNextActor(group);
            return group;
        }

        private TurnParticipant AddParticipant(TurnCombatGroup group, Mobile mobile, int eligibleRound)
        {
            TurnParticipant existing = GetParticipant(mobile);

            if (existing != null)
                return existing;

            TurnParticipant participant = new TurnParticipant();
            participant.Mobile = mobile;
            participant.Group = group;
            participant.InitiativeRoll = Utility.RandomMinMax(1, 20);
            participant.Dexterity = mobile.Dex;
            participant.InitiativeTotal = ComputeInitiativeTotal(
                participant.InitiativeRoll,
                mobile.Dex
            );
            participant.EligibleRound = eligibleRound;
            participant.LogicalTime = DateTime.Now;
            participant.Effects = CaptureEffects(mobile);
            participant.Disconnected = mobile.Player && mobile.NetState == null;
            participant.DisconnectedSince = participant.Disconnected ? DateTime.Now : DateTime.MinValue;

            group.Participants.Add(participant);
            group.Participants.Sort(new InitiativeComparer());
            m_Participants[mobile] = participant;
            mobile.SuspendTurnBasedStatusTimers();
            Shardfolk.CreatureEffect.Capture(mobile as BaseCreature);
            Shardfolk.ResidentMobile resident = mobile as Shardfolk.ResidentMobile;
            if (resident != null && resident.Impact != null)
                resident.Impact.Capture();
            Server.Spells.Spell casting = mobile.Spell as Server.Spells.Spell;
            if (casting != null)
                casting.HoldCast(participant.LogicalTime);

            Log(
                "initiative",
                group,
                mobile,
                "d20=" + participant.InitiativeRoll + " total=" + participant.InitiativeTotal
            );
            return participant;
        }

        private void AddFollowers(TurnCombatGroup group, Mobile seed, int eligibleRound)
        {
            if (seed == null || seed.Map == null || seed.Map == Map.Internal)
                return;

            List<Mobile> masters = new List<Mobile>();
            masters.Add(seed);

            BaseCreature seedCreature = seed as BaseCreature;

            if (seedCreature != null)
            {
                Mobile master = seedCreature.GetMaster();

                if (master != null && master.Map == seed.Map && master.InRange(seed, m_Configuration.EscapeRange))
                {
                    AddParticipant(group, master, eligibleRound);
                    AddEdge(group, master, seed, true);
                    masters.Add(master);
                }
            }

            for (int masterIndex = 0; masterIndex < masters.Count; ++masterIndex)
            {
                Mobile master = masters[masterIndex];
                IPooledEnumerable mobiles = master.Map.GetMobilesInRange(
                    master.Location,
                    m_Configuration.EscapeRange
                );

                foreach (Mobile candidate in mobiles)
                {
                    BaseCreature creature = candidate as BaseCreature;

                    if (creature == null || creature.Deleted || !creature.Alive)
                        continue;

                    Mobile owner = creature.GetMaster();

                    if (owner == master || (owner != null && GetParticipant(owner) != null))
                    {
                        if (GetParticipant(creature) == null)
                        {
                            AddParticipant(group, creature, eligibleRound);
                            AddEdge(group, master, creature, true);
                            masters.Add(creature);
                        }
                    }
                }

                mobiles.Free();

                PlayerMobile playerMaster = master as PlayerMobile;

                if (playerMaster != null)
                {
                    List<Mobile> followers = playerMaster.AllFollowers;

                    for (int followerIndex = 0; followerIndex < followers.Count; ++followerIndex)
                    {
                        BaseCreature follower = followers[followerIndex] as BaseCreature;

                        if (
                            follower == null
                            || follower.Deleted
                            || !follower.Alive
                            || follower.Map != master.Map
                            || GetParticipant(follower) != null
                        )
                            continue;

                        bool linked = GetParticipant(follower.Combatant) != null
                            || GetParticipant(follower.ControlTarget) != null;

                        if (linked)
                        {
                            AddParticipant(group, follower, eligibleRound);
                            AddEdge(group, master, follower, true);
                            masters.Add(follower);
                        }
                    }
                }
            }
        }

        private void AddEdge(TurnCombatGroup group, Mobile source, Mobile target, bool support)
        {
            for (int i = 0; i < group.Edges.Count; ++i)
            {
                TurnHostilityEdge edge = group.Edges[i];

                if (edge.Source == source && edge.Target == target && edge.Support == support)
                    return;
            }

            TurnHostilityEdge newEdge = new TurnHostilityEdge();
            newEdge.Source = source;
            newEdge.Target = target;
            newEdge.Support = support;
            group.Edges.Add(newEdge);
        }

        private void MergeGroups(TurnCombatGroup primary, TurnCombatGroup absorbed)
        {
            if (primary == null || absorbed == null || primary == absorbed)
                return;

            for (int i = 0; i < absorbed.Participants.Count; ++i)
            {
                TurnParticipant participant = absorbed.Participants[i];
                bool waitingForNextRound = participant.EligibleRound > absorbed.Round;
                participant.Group = primary;
                participant.EligibleRound = waitingForNextRound
                    ? primary.Round + 1
                    : primary.Round;
                primary.Participants.Add(participant);
            }

            for (int i = 0; i < absorbed.Edges.Count; ++i)
            {
                TurnHostilityEdge edge = absorbed.Edges[i];
                AddEdge(primary, edge.Source, edge.Target, edge.Support);
            }

            primary.Participants.Sort(new InitiativeComparer());
            m_Groups.Remove(absorbed);
            Log("groups_merged", primary, primary.Current == null ? null : primary.Current.Mobile, "Absorbed=" + absorbed.ID);
            RefreshGroup(primary);
        }

        private void StartNextActor(TurnCombatGroup group)
        {
            if (group == null || !m_Groups.Contains(group))
                return;

            RemoveInvalidParticipants(group);

            if (!m_Groups.Contains(group))
                return;

            PruneDisengagedEdgesAndSplit(group);

            if (!m_Groups.Contains(group))
                return;

            if (group.Participants.Count == 0 || !HasHostility(group))
            {
                DissolveGroup(group, "no living hostility edges", false);
                return;
            }

            TurnParticipant next = null;

            for (int i = 0; i < group.Participants.Count; ++i)
            {
                TurnParticipant candidate = group.Participants[i];

                if (!candidate.Acted && candidate.EligibleRound <= group.Round && IsActive(candidate.Mobile))
                {
                    next = candidate;
                    break;
                }
            }

            if (next == null)
            {
                ++group.Round;

                for (int i = 0; i < group.Participants.Count; ++i)
                    group.Participants[i].Acted = false;

                for (int i = 0; i < group.Participants.Count; ++i)
                {
                    TurnParticipant candidate = group.Participants[i];

                    if (candidate.EligibleRound <= group.Round && IsActive(candidate.Mobile))
                    {
                        next = candidate;
                        break;
                    }
                }
            }

            if (next == null)
            {
                DissolveGroup(group, "no eligible living actors", false);
                return;
            }

            group.Current = next;
            next.ActionPoints = m_Configuration.ActionPoints;
            next.AIDecisionsThisTurn = 0;
            next.AINoProgressCount = 0;
            next.AISimulatedSecondsThisTurn = 0.0;

            if (next.HasTakenFirstTurn)
            {
                TimeSpan elapsed = TimeSpan.FromSeconds(m_Configuration.ActorSeconds);
                next.LogicalTime += elapsed;
                next.PendingEndEffectElapsed = elapsed;
                ProcessActorEffects(next, elapsed, "StartOfTurn");

                // A delayed effect may remove the last hostile, or move the
                // turn to another participant, while its caster remains alive.
                if (group.Current != next || next.Group != group || GetParticipant(next.Mobile) != next)
                    return;

                if (!IsActive(next.Mobile))
                {
                    if (GetParticipant(next.Mobile) != null)
                        RemoveParticipant(next, "actor-time effect removal", false);

                    if (m_Groups.Contains(group) && group.Current == null)
                        StartNextActor(group);

                    return;
                }
            }
            else
            {
                next.HasTakenFirstTurn = true;
            }

            group.TurnDeadline = DateTime.Now + TimeSpan.FromSeconds(m_Configuration.PlayerTimeoutSeconds);
            next.Mobile.SendMessage(
                0x59,
                "Your turn: {0} AP. Round {1}.",
                next.ActionPoints,
                group.Round
            );
            Log("turn_started", group, next.Mobile, "AP=" + next.ActionPoints);
            RefreshGroup(group);
        }

        private void AdvanceTurn(TurnCombatGroup group)
        {
            if (group == null || !m_Groups.Contains(group))
                return;

            if (group.Current != null)
                group.Current.Acted = true;

            group.Current = null;
            StartNextActor(group);
        }

        private void OnSchedulerTick()
        {
            if (!m_RuntimeEnabled)
                return;

            List<TurnCombatGroup> groups = new List<TurnCombatGroup>(m_Groups);

            for (int i = 0; i < groups.Count; ++i)
            {
                TurnCombatGroup group = groups[i];

                if (!m_Groups.Contains(group))
                    continue;

                RemoveInvalidParticipants(group);

                if (m_Groups.Contains(group))
                    PruneDisengagedEdgesAndSplit(group);

                if (!m_Groups.Contains(group))
                    continue;

                TurnParticipant current = group.Current;

                if (current == null)
                {
                    StartNextActor(group);
                    continue;
                }

                if (current.Disconnected)
                {
                    EndTurn(current.Mobile, false);
                    continue;
                }

                if (current.Mobile.Player)
                {
                    if (DateTime.Now >= group.TurnDeadline)
                    {
                        if (current.Mobile.Target != null)
                            current.Mobile.Target.Timeout(current.Mobile);

                        EndTurn(current.Mobile, false);
                        current.Mobile.SendMessage("Your combat turn timed out.");
                    }
                }
                else
                {
                    ProcessAITurn(current);
                }
            }

            if (DateTime.Now >= m_NextHudRefresh)
            {
                m_NextHudRefresh = DateTime.Now + TimeSpan.FromMilliseconds(
                    m_Configuration.HudRefreshMilliseconds
                );

                for (int i = 0; i < m_Groups.Count; ++i)
                    RefreshGroup(m_Groups[i]);
            }
        }

        private void ProcessAITurn(TurnParticipant participant)
        {
            if (m_ProcessingAI || participant.Group.Current != participant)
                return;

            BaseCreature creature = participant.Mobile as BaseCreature;

            bool routine = Shardfolk.ActorRoutine.OwnsRoutine(participant.Mobile);
            if (!routine && (creature == null || creature.AIObject == null))
            {
                EndTurn(participant.Mobile, false);
                return;
            }

            TurnAIRule aiRule = m_Configuration.ResolveAI(creature);

            if (!routine && (aiRule == null || aiRule.Strategy == "Blocked"))
            {
                Log(
                    "unknown_ai_blocked",
                    participant.Group,
                    participant.Mobile,
                    creature.GetType().FullName + "/" + creature.AIObject.GetType().FullName
                );
                EndTurn(participant.Mobile, false);
                return;
            }

            m_ProcessingAI = true;
            DateTime sliceEnd = DateTime.Now + TimeSpan.FromMilliseconds(
                m_Configuration.SchedulerSliceMilliseconds
            );

            try
            {
                while (
                    participant.Group.Current == participant
                    && participant.ActionPoints > 0
                    && participant.AISimulatedSecondsThisTurn < m_Configuration.ActorSeconds
                    && participant.AIDecisionsThisTurn < m_Configuration.MaxAIDecisionsPerTurn
                    && DateTime.Now <= sliceEnd
                )
                {
                    m_AIDecision = participant;
                    m_AICommitted = false;
                    m_WaitingForShot = false;
                    ++participant.AIDecisionsThisTurn;
                    BaseAI shell = creature == null ? null : creature.AIObject;
                    double pulseSeconds = routine ? 0.5 : Math.Max(0.05, creature.CurrentSpeed);
                    participant.AISimulatedSecondsThisTurn += pulseSeconds;
                    int oldAP = participant.ActionPoints;
                    Point3D oldLocation = participant.Mobile.Location;
                    Mobile oldCombatant = participant.Mobile.Combatant;

                    if (routine ? !Shardfolk.ActorRoutine.Turn(participant.Mobile)
                        : shell == null || !shell.ProcessTurnBasedPulse() || creature.AIObject != shell)
                    {
                        EndTurn(participant.Mobile, false);
                        return;
                    }

                    if (participant.Group.Current != participant)
                        return;

                    Mobile combatant = participant.Mobile.Combatant;

                    if (!m_AICommitted && combatant != null && IsParticipant(combatant) && participant.Pending == null &&
                        oldAP == participant.ActionPoints && oldLocation == participant.Mobile.Location &&
                        !participant.Mobile.Frozen && !participant.Mobile.Paralyzed &&
                        participant.Mobile.Spell == null && participant.Mobile.Target == null &&
                        (routine ? Shardfolk.ActorRoutine.MayDefend(participant.Mobile, combatant) :
                            !creature.BardPacified && shell.Action != ActionType.Flee && shell.Action != ActionType.Backoff))
                    {
                        string failure;
                        ExecuteWeaponAttack(participant, combatant, out failure);
                    }

                    // A burst of AI decisions can finish before the native standstill
                    // interval. Yield to the next scheduler tick with the same AP.
                    if (m_WaitingForShot && !m_AICommitted)
                        break;

                    if (
                        !m_AICommitted && oldAP == participant.ActionPoints
                        && oldLocation == participant.Mobile.Location
                        && oldCombatant == participant.Mobile.Combatant
                    )
                        ++participant.AINoProgressCount;
                    else
                        participant.AINoProgressCount = 0;

                    if (participant.AINoProgressCount >= 3)
                    {
                        EndTurn(participant.Mobile, false);
                        return;
                    }
                }

                if (
                    participant.Group.Current == participant
                    && (
                        participant.ActionPoints <= 0
                        || participant.AISimulatedSecondsThisTurn >= m_Configuration.ActorSeconds
                        || participant.AIDecisionsThisTurn >= m_Configuration.MaxAIDecisionsPerTurn
                    )
                )
                    EndTurn(participant.Mobile, false);
            }
            finally
            {
                m_AIDecision = null;
                m_AICommitted = false;
                m_WaitingForShot = false;
                m_ProcessingAI = false;
            }
        }

        private bool ExecuteWeaponAttack(
            TurnParticipant participant,
            Mobile target,
            out string failure
        )
        {
            failure = null;
            Mobile actor = participant.Mobile;
            IWeapon weapon = actor.Weapon;

            if (weapon == null || target == null || target.Deleted || !target.Alive)
            {
                failure = "There is no valid target to attack.";
                return false;
            }

            if (!actor.InRange(target, weapon.MaxRange) || !actor.InLOS(target))
            {
                failure = "That target is out of weapon range or line of sight.";
                return false;
            }

            if (!actor.CanBeHarmful(target, false))
            {
                failure = "You may not harm that target.";
                return false;
            }

            int cost = m_Configuration.ActionPoints;
            BaseWeapon baseWeapon = weapon as BaseWeapon;

            if (baseWeapon != null)
            {
                cost = ComputeDurationAP(
                    baseWeapon.GetDelay(actor).TotalSeconds,
                    m_Configuration.ActionPoints
                );
            }

            TurnActionRequest request = new TurnActionRequest(
                actor,
                target,
                weapon,
                TurnActionKind.Attack,
                cost,
                true,
                false
            );
            TurnActionDecision decision = ReserveAction(participant, request);

            if (!decision.Allowed)
            {
                failure = decision.Message;
                return false;
            }

            bool succeeded = false;
            IDisposable scope = TurnBasedCombatBridge.BeginMutation(
                new TurnMutationRequest(actor, null, TurnMutationKind.Action, 0, 0)
            );

            try
            {
                if (scope == null)
                    return false;

                actor.Combatant = target;
                weapon.OnBeforeSwing(actor, target);
                actor.RevealingAction();
                if (participant.Pending == null || participant.Pending.Lease != decision.Lease)
                    return false;

                // OnBeforeSwing can clear an invalid Moving Shot. In that case the
                // weapon would only request a retry. Refund through the same lease.
                if ((weapon is BaseRanged || weapon is BaseWizardStaff || weapon is BaseKilrathi) &&
                    !BaseRanged.ReadyAfterMoving(actor))
                {
                    if (m_AIDecision == participant)
                        m_WaitingForShot = true;
                    failure = "Stand still for a moment before firing.";
                    return false;
                }

                participant.Pending.SettlingOwner = participant;
                Server.Custom.Confictura.Shardfolk.CompanionParty.OrderedAttack(actor, target);
                weapon.OnSwing(actor, target);
                succeeded = true;
                return true;
            }
            finally
            {
                if (scope != null)
                    scope.Dispose();

                CompleteAction(
                    decision.Lease,
                    new TurnActionResult(
                        actor,
                        target,
                        succeeded ? TurnActionPhase.Commit : TurnActionPhase.Refund,
                        succeeded
                    )
                );
            }
        }

        private TurnEffectState CaptureEffects(Mobile mobile)
        {
            TurnEffectState effects = new TurnEffectState();
            using (new RegenRates.RatePreview(mobile))
            {
                mobile.SuspendTurnBasedRegeneration(
                    out effects.HitsRegenRemaining,
                    out effects.StamRegenRemaining,
                    out effects.ManaRegenRemaining
                );
            }
            effects.ParalyzeRemaining = mobile.GetTurnBasedParalyzeRemaining();
            effects.FreezeRemaining = mobile.GetTurnBasedFreezeRemaining();

            BaseCreature creature = mobile as BaseCreature;

            if (creature != null && creature.Summoned)
                effects.SummonRemaining = creature.SuspendTurnBasedUnsummonTimer();

            Timer poisonTimer = mobile.PoisonTimer;
            PoisonImpl.PoisonTimer poison = poisonTimer as PoisonImpl.PoisonTimer;

            if (poison != null)
            {
                effects.PoisonTimer = poison;
                effects.PoisonRemaining = Remaining(poison);
                effects.PoisonInterval = NormalizeRate(poison.Interval);
                poison.Stop();
            }

            BandageContext bandage = BandageContext.GetClockContext(mobile);

            if (bandage != null)
            {
                effects.BandageContext = bandage;
                effects.BandageRemaining = bandage.SuspendForTurnBased();
            }

            return effects;
        }

        private void CapturePoison(TurnParticipant participant, PoisonImpl.PoisonTimer poison)
        {
            participant.Effects.PoisonTimer = poison;

            if (poison == null)
            {
                participant.Effects.PoisonRemaining = TimeSpan.Zero;
                participant.Effects.PoisonInterval = TimeSpan.Zero;
                return;
            }

            participant.Effects.PoisonRemaining = Remaining(poison);
            participant.Effects.PoisonInterval = NormalizeRate(poison.Interval);
            poison.Stop();
            Log("poison_captured", participant.Group, participant.Mobile, null);
        }

        internal IDisposable BeginResidentImpact(TurnParticipant participant, Mobile target)
        {
            TurnParticipant patient = GetParticipant(target);
            if (patient == null || patient.Group != participant.Group ||
                !Shardfolk.ResidentRegistry.IsResident(participant.Mobile))
                return null;
            return BeginActorEffectMutation(participant, target);
        }

        internal IDisposable BeginCreatureEffect(TurnParticipant participant, Mobile target)
        {
            TurnParticipant patient = GetParticipant(target);
            if (patient == null || patient.Group != participant.Group || !(participant.Mobile is BaseCreature))
                return null;
            return BeginActorEffectMutation(participant, target);
        }

        private IDisposable BeginActorEffectMutation(TurnParticipant participant, Mobile target)
        {
            if (
                participant == null || target == null
                || GetParticipant(participant.Mobile) != participant
                || participant.Group == null || !m_Groups.Contains(participant.Group)
                || participant.Group.Current != participant
            )
                return null;

            // Actor-clock effects run after the previous action lease has ended.
            // Only this exact internal request may open a scope without a pending action.
            TurnMutationRequest previous = m_ActorEffectRequest;
            TurnMutationRequest request = new TurnMutationRequest(
                participant.Mobile, target, TurnMutationKind.Effect, 0, 0
            );
            m_ActorEffectRequest = request;

            try
            {
                return TurnBasedCombatBridge.BeginMutation(request);
            }
            finally
            {
                m_ActorEffectRequest = previous;
            }
        }

        private void ProcessActorEffects(
            TurnParticipant participant,
            TimeSpan elapsed,
            string tickPhase
        )
        {
            TurnEffectState effects = participant.Effects;
            Mobile mobile = participant.Mobile;
            IDisposable scope = BeginActorEffectMutation(participant, mobile);

            if (scope == null)
                return;

            try
            {
                if (tickPhase == "StartOfTurn")
                {
                    Shardfolk.BattleMagic.Advance(participant);
                    if (participant.Group.Current != participant || !IsActive(mobile))
                        return;
                    Shardfolk.CreatureEffect.Advance(participant);
                    if (participant.Group.Current != participant || !IsActive(mobile))
                        return;
                    Server.Spells.Spell casting = mobile.Spell as Server.Spells.Spell;
                    if (casting != null)
                        casting.AdvanceCast(participant.LogicalTime);
                    if (participant.Group.Current != participant || !IsActive(mobile))
                        return;
                }

                bool regenerationEnabled = IsEffectEnabled(
                    participant,
                    TurnMutationKind.Regeneration,
                    mobile,
                    tickPhase
                );

                if (regenerationEnabled)
                {
                    ProcessRegeneration(
                        participant,
                        elapsed,
                        ref effects.HitsRegenRemaining,
                        Mobile.GetHitsRegenRate(mobile),
                        TurnMutationKind.Hits
                    );
                    TimeSpan rate;
                    using (new RegenRates.RatePreview(mobile))
                        rate = Mobile.GetStamRegenRate(mobile);

                    ProcessRegeneration(participant, elapsed, ref effects.StamRegenRemaining, rate, TurnMutationKind.Stamina);

                    using (new RegenRates.RatePreview(mobile))
                        rate = Mobile.GetManaRegenRate(mobile);

                    ProcessRegeneration(participant, elapsed, ref effects.ManaRegenRemaining, rate, TurnMutationKind.Mana);
                }

                if (
                    IsEffectEnabled(participant, TurnMutationKind.Paralysis, mobile, tickPhase)
                    && mobile.Paralyzed
                    && effects.ParalyzeRemaining > TimeSpan.Zero
                )
                {
                    effects.ParalyzeRemaining -= elapsed;

                    if (effects.ParalyzeRemaining <= TimeSpan.Zero)
                        mobile.Paralyzed = false;
                }

                if (
                    IsEffectEnabled(participant, TurnMutationKind.Freeze, mobile, tickPhase)
                    && mobile.Frozen
                    && effects.FreezeRemaining > TimeSpan.Zero
                )
                {
                    effects.FreezeRemaining -= elapsed;

                    if (effects.FreezeRemaining <= TimeSpan.Zero)
                        mobile.Frozen = false;
                }

                if (
                    mobile.Poisoned
                    && IsEffectEnabled(
                        participant,
                        TurnMutationKind.Poison,
                        effects.PoisonTimer,
                        tickPhase
                    )
                    && effects.PoisonTimer != null
                )
                {
                    effects.PoisonRemaining -= elapsed;

                    while (
                        effects.PoisonTimer != null
                        && mobile.Poisoned
                        && effects.PoisonRemaining <= TimeSpan.Zero
                    )
                    {
                        PoisonImpl.PoisonTimer timer = effects.PoisonTimer;
                        int oldTicks = timer.RemainingTicks;
                        timer.ProcessTurnBasedTick();
                        Log(
                            "poison_tick",
                            participant.Group,
                            mobile,
                            "old=" + oldTicks + " new=" + timer.RemainingTicks
                        );

                        if (!mobile.Poisoned || mobile.PoisonTimer != timer)
                        {
                            CapturePoison(participant, mobile.PoisonTimer as PoisonImpl.PoisonTimer);
                            break;
                        }

                        effects.PoisonRemaining += effects.PoisonInterval;
                    }
                }

                if (
                    effects.BandageContext != null
                    && IsEffectEnabled(
                        participant,
                        TurnMutationKind.Healing,
                        effects.BandageContext.Timer,
                        tickPhase
                    )
                )
                {
                    BandageContext bandage = effects.BandageContext;
                    // A self scope does not cover the captured bandage's other patient.
                    IDisposable patientScope = BeginActorEffectMutation(participant, bandage.Patient);

                    if (patientScope != null)
                    {
                        try
                        {
                            effects.BandageRemaining = BandageContext.AdvanceTurnBasedRemaining(
                                effects.BandageRemaining,
                                elapsed
                            );

                            if (bandage.AdvanceTurnBased(elapsed))
                            {
                                Log("bandage_completed", participant.Group, mobile, null);

                                // Completion callbacks may have installed a newer bandage.
                                if (effects.BandageContext == bandage)
                                {
                                    effects.BandageContext = null;
                                    effects.BandageRemaining = TimeSpan.Zero;
                                }
                            }
                        }
                        finally
                        {
                            patientScope.Dispose();
                        }
                    }
                }

                BaseCreature creature = mobile as BaseCreature;

                if (
                    creature != null
                    && creature.Summoned
                    && IsEffectEnabled(
                        participant,
                        TurnMutationKind.Effect,
                        creature,
                        tickPhase
                    )
                )
                {
                    effects.SummonRemaining -= elapsed;

                    if (effects.SummonRemaining <= TimeSpan.Zero && !creature.Deleted)
                        creature.Delete();
                }

                Log("effect_clock_advanced", participant.Group, mobile, "elapsed=" + elapsed);
            }
            finally
            {
                scope.Dispose();
            }
        }

        private bool IsEffectEnabled(
            TurnParticipant participant,
            TurnMutationKind kind,
            object context,
            string tickPhase
        )
        {
            TurnEffectRule rule = m_Configuration.ResolveEffect(kind, context);

            if (rule == null)
            {
                Log("unknown_effect_blocked", participant.Group, participant.Mobile, kind.ToString());
                return false;
            }

            return rule.ClockPolicy == "ActorClock" && rule.TickPhase == tickPhase;
        }

        private void ProcessRegeneration(
            TurnParticipant participant,
            TimeSpan elapsed,
            ref TimeSpan remaining,
            TimeSpan rate,
            TurnMutationKind kind
        )
        {
            Mobile mobile = participant.Mobile;
            rate = NormalizeRate(rate);
            TimeSpan nextRemaining;
            int dueTicks = ComputeDueTickCount(remaining, elapsed, rate, out nextRemaining);
            remaining = nextRemaining;

            for (int tick = 0; tick < dueTicks; ++tick)
            {
                int oldValue;
                int newValue;

                if (kind == TurnMutationKind.Hits && mobile.CanRegenHits && mobile.Hits < mobile.HitsMax)
                {
                    oldValue = mobile.Hits;
                    ++mobile.Hits;
                    newValue = mobile.Hits;
                }
                else if (kind == TurnMutationKind.Stamina && mobile.CanRegenStam && mobile.Stam < mobile.StamMax)
                {
                    oldValue = mobile.Stam;
                    ++mobile.Stam;
                    newValue = mobile.Stam;

                    // As in the wall timers, practice belongs to the post-increment rate callback.
                    if (newValue > oldValue)
                        Mobile.GetStamRegenRate(mobile);
                }
                else if (kind == TurnMutationKind.Mana && mobile.CanRegenMana && mobile.Mana < mobile.ManaMax)
                {
                    oldValue = mobile.Mana;
                    ++mobile.Mana;
                    newValue = mobile.Mana;

                    if (newValue > oldValue)
                        Mobile.GetManaRegenRate(mobile);
                }
                else
                {
                    oldValue = kind == TurnMutationKind.Hits
                        ? mobile.Hits
                        : (kind == TurnMutationKind.Stamina ? mobile.Stam : mobile.Mana);
                    newValue = oldValue;
                }

                Log(
                    "resource_tick",
                    participant.Group,
                    mobile,
                    kind + " old=" + oldValue + " new=" + newValue + " next=" + remaining
                );
            }
        }

        private void RemoveInvalidParticipants(TurnCombatGroup group)
        {
            List<TurnParticipant> remove = new List<TurnParticipant>();

            for (int i = 0; i < group.Participants.Count; ++i)
            {
                TurnParticipant participant = group.Participants[i];
                Mobile mobile = participant.Mobile;

                if (
                    !IsActive(mobile)
                    || (
                        participant.Disconnected
                        && participant.DisconnectedSince != DateTime.MinValue
                        && DateTime.Now
                            >= participant.DisconnectedSince
                                + TimeSpan.FromSeconds(m_Configuration.DisconnectGraceSeconds)
                    )
                )
                    remove.Add(participant);
            }

            for (int i = 0; i < remove.Count; ++i)
                RemoveParticipant(remove[i], "invalid", false);
        }

        internal static bool ShouldPruneEdge(
            bool sameMap,
            bool withinDisengageRange,
            bool hasLineOfSight
        )
        {
            return !sameMap || (!withinDisengageRange && !hasLineOfSight);
        }

        internal static int CountConnectedComponents(bool[,] adjacency)
        {
            int count = adjacency.GetLength(0);

            if (count != adjacency.GetLength(1))
                return 0;

            bool[] visited = new bool[count];
            int components = 0;

            for (int i = 0; i < count; ++i)
            {
                if (visited[i])
                    continue;

                ++components;
                Queue<int> pending = new Queue<int>();
                visited[i] = true;
                pending.Enqueue(i);

                while (pending.Count > 0)
                {
                    int current = pending.Dequeue();

                    for (int adjacent = 0; adjacent < count; ++adjacent)
                    {
                        if (!visited[adjacent] && adjacency[current, adjacent])
                        {
                            visited[adjacent] = true;
                            pending.Enqueue(adjacent);
                        }
                    }
                }
            }

            return components;
        }

        private void PruneDisengagedEdgesAndSplit(TurnCombatGroup group)
        {
            for (int i = group.Edges.Count - 1; i >= 0; --i)
            {
                TurnHostilityEdge edge = group.Edges[i];
                bool sameMap = IsActive(edge.Source)
                    && IsActive(edge.Target)
                    && edge.Source.Map == edge.Target.Map;
                bool inRange = sameMap
                    && edge.Source.InRange(edge.Target, m_Configuration.DisengageRange);
                bool inLOS = sameMap && edge.Source.InLOS(edge.Target);

                if (!ShouldPruneEdge(sameMap, inRange, inLOS))
                    continue;

                group.Edges.RemoveAt(i);
                Log(
                    "edge_disengaged",
                    group,
                    edge.Source,
                    "target=" + edge.Target.Serial + " support=" + edge.Support
                );
            }

            List<TurnParticipant> isolated = new List<TurnParticipant>();

            for (int i = 0; i < group.Participants.Count; ++i)
            {
                TurnParticipant participant = group.Participants[i];
                bool connected = false;

                for (int edgeIndex = 0; edgeIndex < group.Edges.Count; ++edgeIndex)
                {
                    TurnHostilityEdge edge = group.Edges[edgeIndex];

                    if (edge.Source == participant.Mobile || edge.Target == participant.Mobile)
                    {
                        connected = true;
                        break;
                    }
                }

                if (!connected)
                    isolated.Add(participant);
            }

            for (int i = 0; i < isolated.Count && m_Groups.Contains(group); ++i)
                RemoveParticipant(isolated[i], "automatic disengagement", false);

            if (!m_Groups.Contains(group) || group.Participants.Count < 2)
                return;

            List<List<TurnParticipant>> components = new List<List<TurnParticipant>>();
            List<TurnParticipant> visited = new List<TurnParticipant>();

            for (int i = 0; i < group.Participants.Count; ++i)
            {
                TurnParticipant seed = group.Participants[i];

                if (visited.Contains(seed))
                    continue;

                visited.Add(seed);

                List<TurnParticipant> component = new List<TurnParticipant>();
                Queue<TurnParticipant> pending = new Queue<TurnParticipant>();
                pending.Enqueue(seed);

                while (pending.Count > 0)
                {
                    TurnParticipant current = pending.Dequeue();
                    component.Add(current);

                    for (int edgeIndex = 0; edgeIndex < group.Edges.Count; ++edgeIndex)
                    {
                        TurnHostilityEdge edge = group.Edges[edgeIndex];
                        Mobile adjacentMobile = null;

                        if (edge.Source == current.Mobile)
                            adjacentMobile = edge.Target;
                        else if (edge.Target == current.Mobile)
                            adjacentMobile = edge.Source;

                        TurnParticipant adjacent = GetParticipant(adjacentMobile);

                        if (
                            adjacent != null
                            && adjacent.Group == group
                            && !visited.Contains(adjacent)
                        )
                        {
                            visited.Add(adjacent);
                            pending.Enqueue(adjacent);
                        }
                    }
                }

                components.Add(component);
            }

            if (components.Count <= 1)
                return;

            List<TurnParticipant> retained = components[0];

            if (group.Current != null)
            {
                for (int i = 0; i < components.Count; ++i)
                {
                    if (components[i].Contains(group.Current))
                    {
                        retained = components[i];
                        break;
                    }
                }
            }

            List<TurnCombatGroup> created = new List<TurnCombatGroup>();

            for (int i = 0; i < components.Count; ++i)
            {
                List<TurnParticipant> component = components[i];

                if (component == retained)
                    continue;

                TurnCombatGroup split = new TurnCombatGroup();
                split.ID = m_NextGroupID++;
                split.Round = group.Round;
                split.CatalogVersion = group.CatalogVersion;
                split.TurnDeadline = group.TurnDeadline;

                for (int participantIndex = 0; participantIndex < component.Count; ++participantIndex)
                {
                    TurnParticipant participant = component[participantIndex];
                    group.Participants.Remove(participant);
                    participant.Group = split;
                    split.Participants.Add(participant);
                }

                for (int edgeIndex = group.Edges.Count - 1; edgeIndex >= 0; --edgeIndex)
                {
                    TurnHostilityEdge edge = group.Edges[edgeIndex];

                    if (ContainsMobile(component, edge.Source) && ContainsMobile(component, edge.Target))
                    {
                        group.Edges.RemoveAt(edgeIndex);
                        split.Edges.Add(edge);
                    }
                }

                split.Participants.Sort(new InitiativeComparer());
                m_Groups.Add(split);
                created.Add(split);
                Log("group_split", split, null, "source=" + group.ID);
            }

            group.Participants.Sort(new InitiativeComparer());
            Log("group_split_retained", group, group.Current == null ? null : group.Current.Mobile, null);

            for (int i = 0; i < created.Count; ++i)
                StartNextActor(created[i]);

            if (m_Groups.Contains(group))
                RefreshGroup(group);
        }

        private static bool ContainsMobile(List<TurnParticipant> participants, Mobile mobile)
        {
            for (int i = 0; i < participants.Count; ++i)
            {
                if (participants[i].Mobile == mobile)
                    return true;
            }

            return false;
        }

        private void RemoveParticipant(TurnParticipant participant, string reason, bool advance)
        {
            if (participant == null || !m_Participants.ContainsKey(participant.Mobile))
                return;

            TurnCombatGroup group = participant.Group;
            bool wasCurrent = group.Current == participant;

            if (participant.Pending != null)
                RefundPending(participant, TurnActionPhase.Cancel);

            m_Participants.Remove(participant.Mobile);
            group.Participants.Remove(participant);

            for (int i = group.Edges.Count - 1; i >= 0; --i)
            {
                if (
                    group.Edges[i].Source == participant.Mobile
                    || group.Edges[i].Target == participant.Mobile
                )
                    group.Edges.RemoveAt(i);
            }

            ResumeEffects(participant);
            RebaseCooldowns(participant);
            ClearRunningState(participant.Mobile);
            participant.Mobile.Combatant = null;
            participant.Mobile.CloseGump(typeof(TurnBasedCombatGump));
            Log("participant_removed", group, participant.Mobile, reason);

            if (wasCurrent)
                group.Current = null;

            if (group.Participants.Count == 0 || !HasHostility(group))
            {
                DissolveGroup(group, reason, false, participant.Mobile);
            }
            else if (wasCurrent && advance)
            {
                StartNextActor(group);
            }
            else
            {
                RefreshGroup(group);
            }
        }

        private void ResumeEffects(TurnParticipant participant)
        {
            Mobile mobile = participant.Mobile;
            TurnEffectState effects = participant.Effects;
            IDisposable scope = TurnBasedCombatBridge.BeginMutation(
                new TurnMutationRequest(mobile, mobile, TurnMutationKind.Administrative, 0, 0)
            );

            if (scope == null)
                return;

            try
            {
                if (mobile.Paralyzed)
                {
                    TimeSpan remaining = effects.ParalyzeRemaining;
                    mobile.Paralyzed = false;

                    if (remaining > TimeSpan.Zero)
                        mobile.Paralyze(remaining);
                }

                if (mobile.Frozen)
                {
                    TimeSpan remaining = effects.FreezeRemaining;
                    mobile.Frozen = false;

                    if (remaining > TimeSpan.Zero)
                        mobile.Freeze(remaining);
                }

                PoisonImpl.PoisonTimer poison = mobile.PoisonTimer as PoisonImpl.PoisonTimer;

                if (poison != null && mobile.Poisoned)
                {
                    poison.Delay = effects.PoisonRemaining > TimeSpan.Zero
                        ? effects.PoisonRemaining
                        : NormalizeRate(poison.Interval);
                    poison.Start();
                }

                BaseCreature creature = mobile as BaseCreature;

                if (creature != null && creature.Summoned && !creature.Deleted)
                    creature.ResumeTurnBasedUnsummonTimer(effects.SummonRemaining);

                if (effects.BandageContext != null)
                    effects.BandageContext.ResumeFromTurnBased();

                using (new RegenRates.RatePreview(mobile))
                {
                    mobile.ResumeTurnBasedRegeneration(
                        effects.HitsRegenRemaining,
                        effects.StamRegenRemaining,
                        effects.ManaRegenRemaining
                    );
                }
            }
            finally
            {
                scope.Dispose();
            }
        }

        private void RebaseCooldowns(TurnParticipant participant)
        {
            DateTime wallTime = DateTime.Now;
            BaseCreature creature = participant.Mobile as BaseCreature;
            if (creature != null)
            {
                creature.LeaveActorClock(participant.LogicalTime, wallTime);
                if (creature.AIObject != null)
                    creature.AIObject.ReturnToWallTime(participant.LogicalTime, wallTime);
            }
            Server.Spells.Spell casting = participant.Mobile.Spell as Server.Spells.Spell;
            if (casting != null)
                casting.ReleaseCast(participant.LogicalTime, wallTime);
            Shardfolk.ActorRoutine.ReturnToWallTime(participant.Mobile, participant.LogicalTime, wallTime);
            participant.Mobile.NextSkillTime = ComputeRebasedCooldown(
                participant.Mobile.NextSkillTime,
                participant.LogicalTime,
                wallTime
            );
            participant.Mobile.NextSpellTime = ComputeRebasedCooldown(
                participant.Mobile.NextSpellTime,
                participant.LogicalTime,
                wallTime
            );
            participant.Mobile.NextActionTime = ComputeRebasedCooldown(
                participant.Mobile.NextActionTime,
                participant.LogicalTime,
                wallTime
            );
            participant.Mobile.NextCombatTime = ComputeRebasedCooldown(
                participant.Mobile.NextCombatTime,
                participant.LogicalTime,
                wallTime
            );
        }

        private void RefundPending(TurnParticipant participant, TurnActionPhase phase)
        {
            TurnPendingAction pending = participant.Pending;
            if (pending == null || pending.SettlingOwner != null)
                return;

            Mobile actor = participant.Mobile;
            Target cursor = pending.Lease.Cursor;
            if (cursor != null && actor.Target == cursor &&
                !TurnBasedCombatBridge.IsActionLeaseActive(pending.Lease))
            {
                // Cancel runs the normal target cleanup and may itself refund
                // this lease. Leave any replacement target and action alone.
                cursor.Cancel(actor, TargetCancelType.Canceled);
                if (actor.Target == null && actor.NetState != null)
                    Target.Cancel(actor);
                if (participant.Pending != pending)
                    return;
            }

            CompleteAction(
                pending.Lease,
                new TurnActionResult(actor, null, phase, false)
            );
        }

        // A synchronous hit can remove the last opponent inside Target.Invoke.
        // An open cursor by itself is not a completed action.
        private static bool FinishedByAction(TurnParticipant actor, Mobile departed)
        {
            TurnPendingAction pending = actor.Pending;
            return departed != null && departed != actor.Mobile && pending != null
                && actor.Group.Current == actor
                && (pending.Request.Kind == TurnActionKind.Spell || pending.Lease.Cursor != null)
                && TurnBasedCombatBridge.IsActionLeaseActive(pending.Lease)
                && TurnBasedCombatBridge.IsTargetIntentValid(actor.Mobile)
                && departed.Hits == 0 && (departed.Deleted || !departed.Alive)
                && departed.LastKiller == actor.Mobile;
        }

        private static bool ResolvingDispel(TurnParticipant actor, TurnPendingAction pending)
        {
            // These two area effects remove summons directly in OnCast. Neither
            // opens a cursor, so the spell or its enclosing item always settles on return.
            Server.Spells.Spell spell = actor.Mobile.Spell as Server.Spells.Spell;
            if (!(spell is Server.Spells.Chivalry.DispelEvilSpell || spell is Server.Spells.Song.MagicFinaleSong)
                || spell.Caster != actor.Mobile || spell.State != Server.Spells.SpellState.Sequencing
                || pending.Lease.Cursor != null)
                return false;

            return (pending.Request.Kind == TurnActionKind.Spell && pending.Request.Context == spell)
                || (pending.Request.Kind == TurnActionKind.ItemUse && spell.Scroll != null
                    && pending.Request.Context == spell.Scroll);
        }

        private void DissolveGroup(
            TurnCombatGroup group,
            string reason,
            bool resumeNativeCombat,
            Mobile departed = null
        )
        {
            if (group == null || !m_Groups.Contains(group))
                return;

            List<TurnParticipant> participants = new List<TurnParticipant>(group.Participants);
            m_Groups.Remove(group);

            for (int i = 0; i < participants.Count; ++i)
            {
                TurnParticipant participant = participants[i];

                TurnPendingAction pending = participant.Pending;
                if (departed != null && group.Current == participant && pending != null
                    && TurnBasedCombatBridge.IsActionLeaseActive(pending.Lease)
                    && (pending.Lease.ResolvingTarget || ResolvingDispel(participant, pending)))
                {
                    // The executing selection or instant cast will report its own result.
                    pending.SettlingOwner = participant;
                }
                else if (FinishedByAction(participant, departed))
                {
                    CompleteAction(
                        participant.Pending.Lease,
                        new TurnActionResult(participant.Mobile, departed, TurnActionPhase.Commit, true)
                    );
                }
                else if (participant.Pending != null)
                    RefundPending(participant, TurnActionPhase.Cancel);

                m_Participants.Remove(participant.Mobile);
                ResumeEffects(participant);
                RebaseCooldowns(participant);
                ClearRunningState(participant.Mobile);

                if (resumeNativeCombat)
                    participant.Mobile.ResumeTurnBasedCombatScheduling();
                else
                    participant.Mobile.Combatant = null;

                participant.Mobile.CloseGump(typeof(TurnBasedCombatGump));
                participant.Mobile.SendMessage("Turn-based combat ended: {0}.", reason);
            }

            group.Participants.Clear();
            group.Edges.Clear();
            group.Current = null;
            Log("group_dissolved", group, null, reason);
        }

        private void DissolveAll(string reason, bool resumeNativeCombat)
        {
            List<TurnCombatGroup> groups = new List<TurnCombatGroup>(m_Groups);

            for (int i = 0; i < groups.Count; ++i)
                DissolveGroup(groups[i], reason, resumeNativeCombat);
        }

        private bool HasHostility(TurnCombatGroup group)
        {
            for (int i = 0; i < group.Edges.Count; ++i)
            {
                TurnHostilityEdge edge = group.Edges[i];

                if (
                    !edge.Support
                    && IsActive(edge.Source)
                    && IsActive(edge.Target)
                    && GetParticipant(edge.Source) != null
                    && GetParticipant(edge.Target) != null
                )
                    return true;
            }

            return false;
        }

        private static bool IsActive(Mobile mobile)
        {
            return mobile != null
                && !mobile.Deleted
                && mobile.Alive
                && mobile.Map != null
                && mobile.Map != Map.Internal;
        }

        private static void ClearRunningState(Mobile mobile)
        {
            if (mobile == null)
                return;

            mobile.Direction = ClearRunningDirection(mobile.Direction);
            mobile.ClearFastwalkStack();
        }

        internal static Direction ClearRunningDirection(Direction direction)
        {
            return direction & Direction.Mask;
        }

        private static TimeSpan NormalizeRate(TimeSpan rate)
        {
            return rate > TimeSpan.Zero ? rate : TimeSpan.FromMilliseconds(1.0);
        }

        private static TimeSpan Remaining(Timer timer)
        {
            TimeSpan remaining = timer.Next - DateTime.Now;
            return remaining > TimeSpan.Zero ? remaining : NormalizeRate(timer.Delay);
        }

        private void RefreshGroup(TurnCombatGroup group)
        {
            if (group == null || !m_Groups.Contains(group))
                return;

            for (int i = 0; i < group.Participants.Count; ++i)
            {
                Mobile mobile = group.Participants[i].Mobile;

                if (mobile.Player && mobile.NetState != null)
                {
                    mobile.CloseGump(typeof(TurnBasedCombatGump));
                    mobile.SendGump(new TurnBasedCombatGump(mobile, group));
                }
            }
        }

        private void OnDisconnected(DisconnectedEventArgs e)
        {
            TurnParticipant participant = GetParticipant(e.Mobile);

            if (participant != null)
            {
                participant.Disconnected = true;
                participant.DisconnectedSince = DateTime.Now;

                if (participant.Group.Current == participant)
                    EndTurn(e.Mobile, false);
            }
        }

        private void OnConnected(ConnectedEventArgs e)
        {
            TurnParticipant participant = GetParticipant(e.Mobile);

            if (participant != null)
            {
                participant.Disconnected = false;
                participant.DisconnectedSince = DateTime.MinValue;
                RefreshGroup(participant.Group);
            }
        }

        private void OnPlayerDeath(PlayerDeathEventArgs e)
        {
            TurnParticipant participant = GetParticipant(e.Mobile);

            if (participant != null)
                RemoveParticipant(participant, "death", true);
        }

        private void OnWorldSave(WorldSaveEventArgs e)
        {
            if (m_Groups.Count > 0)
                Log("world_save", null, null, "ActiveGroups=" + m_Groups.Count + " retained in memory.");
        }

        private void OnShutdown(ShutdownEventArgs e)
        {
            Disable("server shutdown");
        }

        public void Log(string eventName, TurnCombatGroup group, Mobile mobile, string detail)
        {
            string line = String.Format(
                "{0:o}\tevent={1}\tgroup={2}\tmobile={3}\tdetail={4}",
                DateTime.Now,
                eventName,
                group == null ? "-" : group.ID.ToString(),
                mobile == null ? "-" : mobile.Serial + ":" + mobile.Name,
                detail == null ? "-" : detail.Replace('\t', ' ')
            );

            Console.WriteLine(line);

            if (!m_Configuration.LogEnabled)
                return;

            try
            {
                string directory = Path.Combine(Core.BaseDirectory, "Logs");
                Directory.CreateDirectory(directory);
                File.AppendAllText(
                    Path.Combine(directory, "TurnBasedCombat.log"),
                    line + Environment.NewLine
                );
            }
            catch (Exception ex)
            {
                Console.WriteLine("Turn-based combat log write failed: {0}", ex.Message);
            }
        }
    }
}
