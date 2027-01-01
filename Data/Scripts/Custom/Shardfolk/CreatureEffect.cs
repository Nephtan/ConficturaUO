using System;
using System.Collections.Generic;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // These are continuations of a native creature action. They never choose an
    // action or acquire a new target. Transfer only the remaining delay at entry/exit.
    internal sealed class CreatureEffect
    {
        internal enum Kind
        {
            Treatment,
            Breath,
            Impact,
            Throw
        }

        private readonly BaseCreature m_Actor;
        private readonly BaseAI m_Owner;
        private readonly Mobile m_Target;
        private readonly Map m_Map;
        private readonly Kind m_Kind;
        private DateTime m_Due;
        private Timer m_Timer;
        private int m_Epoch;
        private bool m_Stopped;

        internal CreatureEffect(BaseCreature actor, Mobile target, Kind kind, TimeSpan delay)
        {
            m_Actor = actor;
            m_Owner = actor.AIObject;
            m_Target = target;
            m_Map = actor.Map;
            m_Kind = kind;
            m_Due = TurnBasedCombatBridge.GetTime(actor) + delay;
            if (actor.PendingEffects == null)
                actor.PendingEffects = new List<CreatureEffect>();
            actor.PendingEffects.Add(this);
            if (!TurnBasedCombatBridge.IsParticipant(actor))
                Start(delay);
        }

        private void Start(TimeSpan remaining)
        {
            Suspend();
            int epoch = m_Epoch;
            m_Timer = Timer.DelayCall(remaining < TimeSpan.Zero ? TimeSpan.Zero : remaining, delegate
            {
                if (!m_Stopped && epoch == m_Epoch && !TurnBasedCombatBridge.IsParticipant(m_Actor))
                    Complete(null);
            });
        }

        private void Suspend()
        {
            ++m_Epoch;
            if (m_Timer != null)
                m_Timer.Stop();
            m_Timer = null;
        }

        internal void Stop()
        {
            if (m_Stopped)
                return;
            m_Stopped = true;
            Suspend();
            m_Actor.PendingEffects.Remove(this);
            if (m_Actor.PendingEffects.Count == 0)
                m_Actor.PendingEffects = null;
            if (m_Kind == Kind.Treatment)
                m_Actor.ClearTreatment(this);
        }

        internal static void Cancel(BaseCreature actor)
        {
            while (actor.PendingEffects != null)
                actor.PendingEffects[actor.PendingEffects.Count - 1].Stop();
        }

        internal static void Capture(BaseCreature actor)
        {
            if (actor != null && actor.PendingEffects != null)
                foreach (CreatureEffect entry in actor.PendingEffects)
                    entry.Suspend();
        }

        internal static void Resume(BaseCreature actor, DateTime logical, DateTime wall)
        {
            if (actor.PendingEffects == null)
                return;
            if (actor.Deleted || !actor.Alive)
            {
                Cancel(actor);
                return;
            }
            foreach (CreatureEffect entry in actor.PendingEffects)
            {
                entry.m_Due = TurnBasedCombatManager.ComputeRebasedCooldown(entry.m_Due, logical, wall);
                entry.Start(entry.m_Due - wall);
            }
        }

        internal static void Advance(TurnParticipant participant)
        {
            BaseCreature actor = participant.Mobile as BaseCreature;
            if (actor == null || actor.PendingEffects == null)
                return;
            // Completion can replace a treatment, launch the next stage or delete the actor.
            foreach (CreatureEffect entry in actor.PendingEffects.ToArray())
                if (!entry.m_Stopped && entry.m_Due <= participant.LogicalTime)
                    entry.Complete(participant);
        }

        private void Complete(TurnParticipant participant)
        {
            Stop();
            if (m_Actor.Deleted || !m_Actor.Alive || m_Actor.AIObject != m_Owner ||
                m_Target == null || m_Target.Deleted || m_Map == null || m_Map == Map.Internal ||
                m_Actor.Map != m_Map || m_Target.Map != m_Map)
                return;

            IDisposable scope = null;
            if (participant != null)
            {
                scope = TurnBasedCombatManager.Instance.BeginCreatureEffect(participant, m_Target);
                if (scope == null)
                    return;
            }

            try
            {
                switch (m_Kind)
                {
                    case Kind.Treatment:
                        m_Actor.Heal(m_Target);
                        break;
                    case Kind.Breath:
                        m_Actor.BreathEffect_Callback(m_Target);
                        break;
                    case Kind.Impact:
                        m_Actor.BreathDamage_Callback(m_Target);
                        break;
                    case Kind.Throw:
                        OmniAI omni = m_Owner as OmniAI;
                        if (omni != null && m_Target == m_Actor.Combatant &&
                            ActorRoutine.Perceives(m_Actor, m_Target, 12) && m_Actor.CanBeHarmful(m_Target, false))
                            omni.ShurikenDamage();
                        break;
                }
            }
            finally
            {
                if (scope != null)
                    scope.Dispose();
            }
        }
    }
}
