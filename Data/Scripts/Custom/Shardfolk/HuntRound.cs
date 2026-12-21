using System;
using System.Collections.Generic;
using Server.Engines.PartySystem;
using Server.Mobiles;
using Server.Items;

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
        private readonly int m_InitialHits;

        internal static event Action<ResidentMobile, BaseCreature, string> Observed;
        internal static event Action<ResidentMobile, DungeonRoad, BaseCreature> Searching;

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
            m_InitialHits = foe.Hits;
            m_Source = source;
            m_Until = DateTime.UtcNow.AddMinutes(3);
        }

        private void Note(string action)
        {
            ResidentWatch.Record(m_Hunter, action == "gold" ? "hunt collected " + m_Loot.LastGold + " gold" :
                "hunt " + action);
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
            return Current() && Foe.AIObject != null && Foe.AIObject.RespondingToHunter && HuntChoice.Eligible(m_Hunter, Foe, m_Road) &&
                DungeonRoad.Source(Foe) == m_Source && !ResidentDefense.Retreat(m_Hunter, m_Profile, Foe);
        }

        // Keep only this opponent on its normal AI timer, even if the sector sleeps.
        internal static bool Engaged(BaseCreature foe)
        {
            HuntRound round;
            return Active.TryGetValue(foe, out round) && round.Foe == foe && round.Current();
        }

        internal static bool Start(ResidentMobile body, ResidentRecord person, DungeonRoad road, out bool empty)
        {
            empty = false;
            DungeonRoad crossed = body.DungeonEntry;
            if (crossed == null || crossed.Inward.Portal != road.Inward.Portal ||
                crossed.Outward.Portal != road.Outward.Portal || body.Hunt != null || body.Unseen != null ||
                !ActorRoutine.OwnsStep(body) || !ResidentDefense.Supplied(body, person) ||
                !ResidentTravel.CanTravel(body, person) || ResidentTravel.Busy(body) ||
                !HuntingTrip.Equipped(body, person) || !HuntChoice.Within(crossed, body) ||
                !crossed.Permitted(body))
                return false;
            if (ResidentRegistry.ActiveProfile(body) != person || person.Controller != 0 || Party.Get(body) != null ||
                (person.Job != "Mage" && person.Job != "Adventurer") || body.Blessed || body.NoAutoAttack)
                return false;
            BaseCreature foe = HuntChoice.Nearest(body, crossed, true);
            Action<ResidentMobile, DungeonRoad, BaseCreature> search = Searching;
            if (search != null)
            {
                search(body, crossed, foe);
                foe = HuntChoice.Nearest(body, crossed, true);
            }
            if (foe == null)
            {
                empty = true;
                return false;
            }
            Item source = DungeonRoad.Source(foe);
            if (source == null || Active.ContainsKey(foe) || Active.ContainsKey(body) || foe.AIObject == null)
                return false;
            foe.AIObject.Activate();
            if (foe.Deleted || foe.AIObject == null || !foe.AIObject.RespondingToHunter)
                return false;
            bool dormant = foe.Hidden;
            if (dormant)
            {
                // Mirror BaseCreature's sight transition for this opponent only.
                // Do not run RevealingAction, which also removes spell effects.
                foe.CantWalk = foe.NoWalker;
                foe.Hidden = false;
                if (!HuntChoice.Eligible(body, foe, crossed) || !body.CheckAttack(foe) ||
                    !body.WorldPermits(foe) || DungeonRoad.Source(foe) != source)
                {
                    RestoreDormancy(foe);
                    return false;
                }
            }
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
                if (dormant)
                    RestoreDormancy(foe);
                return false;
            }
            fight.Note("started");
            return true;
        }

        private static void RestoreDormancy(BaseCreature foe)
        {
            if (!foe.Deleted && foe.Alive && !foe.Controlled && foe.Combatant == null && !foe.Hidden &&
                Server.Misc.MyServerSettings.LineOfSight(foe, false))
            {
                foe.CantWalk = true;
                foe.Hidden = true;
            }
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

        private HuntLoot m_Loot;

        // Evaluate while the dying creature still has its original controller,
        // damage and aggression records. Never add resident entries to human rights.
        internal static void Died(Mobile owner, Corpse remains)
        {
            HuntRound fight;
            if (Active.Count == 0 || !Active.TryGetValue(owner, out fight) || owner != fight.Foe ||
                fight.m_Loot != null || owner.LastKiller != fight.m_Hunter)
                return;
            try
            {
                ResidentStats.Add(ResidentEvent.Kill);
                BaseCreature foe = fight.Foe;
                ResidentMobile hunter = fight.m_Hunter;
                if (!fight.Current() || !HuntChoice.Within(fight.m_Road, foe) ||
                    !HuntChoice.Wild(foe) || DungeonRoad.Source(foe) != fight.m_Source ||
                    !HuntChoice.Exclusive(hunter, foe) || foe.DamageEntries.Count != 1 ||
                    foe.DamageEntries[0].Damager != hunter || foe.DamageEntries[0].HasExpired ||
                    foe.DamageEntries[0].DamageGiven < fight.m_InitialHits ||
                    remains.Aggressors.Count != 0 || remains.Killer != hunter || remains.Owner != foe ||
                    remains.Map != hunter.Map || remains.Location != foe.Location)
                {
                    fight.Note("no-rights");
                    return;
                }
                fight.m_Loot = new HuntLoot(hunter, fight.m_Profile, remains, fight.m_Source.Serial);
                fight.Note("earned");
            }
            catch (Exception error)
            {
                fight.m_Shared = true;
                ResidentRegistry.Quarantine("Corpse check failed. " + error.GetType().Name);
            }
        }

        internal static bool Lifting(Mobile source, Corpse remains)
        {
            ResidentMobile body = source as ResidentMobile;
            HuntRound fight = body == null ? null : body.Hunt;
            return fight != null && fight.m_Loot != null && fight.m_Loot.Lifting(remains) &&
                fight.Current() && fight.m_Loot.Available(fight.Foe);
        }

        internal int LootSpawner
        {
            get { return m_Loot == null ? 0 : m_Loot.Spawner; }
        }

        internal bool Payment(ResidentRecord person, int corpse, int item, int amount)
        {
            return m_Profile == person && m_Loot != null && m_Loot.Paying(corpse, item, amount) &&
                Current() && m_Loot.Available(Foe) && ResidentDefense.Supplied(m_Hunter, m_Profile);
        }

        internal bool Gather()
        {
            if (m_Loot == null)
                return false;
            try
            {
                if (!Current() || !Foe.Deleted || !m_Loot.Available(Foe) ||
                    !ResidentDefense.Supplied(m_Hunter, m_Profile) ||
                    (m_Hunter.Combatant != null && m_Hunter.Combatant != Foe))
                {
                    Close("left-corpse");
                    return false;
                }
                if (m_Hunter.Combatant == Foe)
                    m_Hunter.Combatant = null;
                if (TurnBasedCombatBridge.IsParticipant(m_Hunter))
                    return true;
                string action = m_Loot.Next();
                if (action == null)
                {
                    m_Hunter.ClearedFoe = true;
                    Close("finished");
                    return false;
                }
                Note(action);
                return true;
            }
            catch (Exception error)
            {
                Close("interrupted");
                ResidentRegistry.Quarantine("Loot interrupted. Check the last matched save. " + error.GetType().Name);
                return true;
            }
        }

        internal bool Pulse()
        {
            if (Foe.Deleted || !Foe.Alive)
            {
                Close("ended");
                return false;
            }
            if (++m_Pulses > 180 || !ExpeditionKit.Stocked(m_Hunter) || !Allows() || !m_Hunter.CanBeHarmful(Foe, false) ||
                (m_Hunter.Combatant != null && m_Hunter.Combatant != Foe))
            {
                Close("withdrew");
                return false;
            }
            return true;
        }
    }
}
