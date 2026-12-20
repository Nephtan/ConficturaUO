using System;
using System.Collections.Generic;
using Server.Engines.PartySystem;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Combat belongs to the current pair of bodies. Nothing in a saved itinerary
    // can grant permission to attack, re-create a kill or award a substitute prize.
    internal sealed class HuntRound
    {
        private static readonly Dictionary<Mobile, HuntRound> Active = new Dictionary<Mobile, HuntRound>();
        private readonly ResidentMobile m_Hunter;
        private readonly ResidentRecord m_Profile;
        private readonly DungeonRoad m_Road;
        private readonly Item m_Source;
        private readonly long m_Epoch;
        private readonly DateTime m_Until;
        internal readonly BaseCreature Foe;
        private bool m_Shared;
        private int m_Pulses;

        internal static event Action<ResidentMobile, BaseCreature, string> Observed;

        public static void Initialize()
        {
            EventSink.AggressiveAction += Contact;
            WorldActors.Released += Release;
        }

        private HuntRound(ResidentMobile body, ResidentRecord profile, DungeonRoad road, BaseCreature foe, Item source)
        {
            m_Hunter = body;
            m_Profile = profile;
            m_Road = road;
            m_Epoch = profile.IntentEpoch;
            Foe = foe;
            m_Source = source;
            m_Until = DateTime.UtcNow.AddMinutes(3);
        }

        private void Note(string action)
        {
            Action<ResidentMobile, BaseCreature, string> observe = Observed;
            if (observe != null)
                observe(m_Hunter, Foe, action);
        }

        private static void Release(Mobile actor)
        {
            ResidentMobile resident = actor as ResidentMobile;
            if (resident != null && resident.Hunt != null)
                resident.Hunt.Close("released");
        }

        private static void Contact(AggressiveActionEventArgs e)
        {
            if (Active.Count == 0)
                return;
            Mark(e.Aggressor, e.Aggressed);
            Mark(e.Aggressed, e.Aggressor);
        }

        private static void Mark(Mobile participant, Mobile other)
        {
            HuntRound fight;
            if (participant != null && Active.TryGetValue(participant, out fight) &&
                other != fight.Foe && other != fight.m_Hunter)
                fight.m_Shared = true;
        }

        private bool Current()
        {
            return !m_Shared && m_Profile.IntentEpoch == m_Epoch && m_Hunter.Hunt == this &&
                ResidentRegistry.ActiveProfile(m_Hunter) == m_Profile && m_Profile.Controller == 0 &&
                Party.Get(m_Hunter) == null && m_Hunter.DungeonEntry == m_Road &&
                ResidentEconomy.Terms.Enabled && !ResidentRegistry.Paused &&
                m_Hunter.Alive && !m_Hunter.Deleted && !m_Hunter.Hidden && !m_Hunter.Blessed &&
                !m_Hunter.NoAutoAttack && HuntChoice.Within(m_Road, m_Hunter) &&
                DateTime.UtcNow < m_Until && m_Road.Current();
        }

        internal bool Allows()
        {
            return Current() && HuntChoice.Eligible(m_Hunter, Foe, m_Road) &&
                DungeonRoad.Source(Foe) == m_Source && !ResidentDefense.Retreat(m_Hunter, m_Profile, Foe);
        }

        internal static bool Start(ResidentMobile body, ResidentRecord person, DungeonRoad road)
        {
            DungeonRoad crossed = body.DungeonEntry;
            if (crossed == null || crossed.Inward.Portal != road.Inward.Portal ||
                crossed.Outward.Portal != road.Outward.Portal || body.Hunt != null ||
                !ActorRoutine.OwnsStep(body) || !ResidentDefense.Supplied(body, person) ||
                !ResidentTravel.CanTravel(body, person) || ResidentTravel.Busy(body) ||
                !HuntingTrip.Equipped(body, person) || !HuntChoice.Within(crossed, body) ||
                !crossed.Permitted(body) || !HuntChoice.Watched(crossed))
                return false;
            BaseCreature foe = HuntChoice.Nearest(body, crossed);
            Item source = DungeonRoad.Source(foe);
            if (source == null || Active.ContainsKey(foe) || Active.ContainsKey(body))
                return false;
            HuntRound fight = new HuntRound(body, person, crossed, foe, source);
            Active.Add(body, fight);
            Active.Add(foe, fight);
            body.Hunt = fight;
            fight.Note("selected");
            if (body.CanBeHarmful(foe, false))
                body.Attack(foe);
            if (body.Combatant != foe && !TurnBasedCombatBridge.IsParticipant(body))
            {
                fight.Close("refused");
                return false;
            }
            fight.Note("started");
            return true;
        }

        private void Close(string reason)
        {
            if (m_Hunter.Hunt != this)
                return;
            Active.Remove(Foe);
            Active.Remove(m_Hunter);
            m_Hunter.Hunt = null;
            if (m_Hunter.Combatant == Foe)
                m_Hunter.Combatant = null;
            if (m_Hunter.Alive && m_Hunter.Combatant == null)
                m_Hunter.Warmode = false;
            Note(reason);
        }

        internal bool Pulse()
        {
            if (Foe.Deleted || !Foe.Alive)
            {
                Close("ended");
                return false;
            }
            if (++m_Pulses > 180 || !Allows() || !m_Hunter.CanBeHarmful(Foe, false) ||
                (m_Hunter.Combatant != null && m_Hunter.Combatant != Foe))
            {
                Close("withdrew");
                return false;
            }
            return true;
        }
    }
}
