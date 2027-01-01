using System;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class CompanionParty
    {
        // Default to the upstream behavior for residents. Until a hirer chooses
        // a stance, a paid companion keeps its native order and AI unchanged.
        private enum Stance { Native, Aggressive, Defensive, Passive }

        private Stance m_Stance;
        private bool m_Automatic;
        private DateTime m_ScanAfter;
        private DateTime m_RegroupUntil;
        private int m_WarnedSerial;
        private DateTime m_WarnedUntil;

        private bool FirstWarning(BaseCreature foe, DateTime now)
        {
            // Different owners receive separate private warnings. The limit
            // lasts only for this seat and never suppresses a confirmation.
            foreach (Server.Engines.PartySystem.PartyMemberInfo member in m_Group.Members)
            {
                CompanionParty seat;
                if (Seats.TryGetValue(member.Mobile, out seat) && seat.m_Joined &&
                    seat.m_Owner == m_Owner && seat.m_WarnedSerial == foe.Serial.Value &&
                    now < seat.m_WarnedUntil)
                    return false;
            }
            m_WarnedSerial = foe.Serial.Value;
            m_WarnedUntil = now.AddSeconds(12);
            return true;
        }

        internal static bool StanceSpeech(Mobile from, BaseCreature hire, string text)
        {
            CompanionParty seat;
            if (Seats.Count == 0 || String.IsNullOrEmpty(text) || text.Length > 128 ||
                !Seats.TryGetValue(hire, out seat) || !seat.m_Joined || seat.m_Owner != from)
                return false;

            string words = text.Trim().TrimEnd('!', '.', '?').TrimEnd();
            int count = Starts(words, "all") ? 3 : Address(words, hire.Name);
            return count > 0 && Parse(words.Substring(count).TrimStart(' ', ',', ':')) == Instruction.Aggressive;
        }

        private void SetStance(Instruction order, SpeechEventArgs speech, string channel, ref bool replied)
        {
            if (!CanDirect(m_Owner, speech != null && speech.Type == MessageType.Whisper ? 1 : 14))
                return;

            BaseCreature hire = m_Double ? null : m_Body as BaseCreature;
            if (hire != null)
            {
                // BaseAI already checked loyalty for a native 'guard me'.
                bool native = order == Instruction.Defensive && speech != null && speech.Keywords != null &&
                    (speech.HasKeyword(0x166) || speech.HasKeyword(0x16B) ||
                    (speech.HasKeyword(0x15C) && hire.AIObject.WasNamed(speech.Speech)));
                if (native ? hire.ControlOrder != OrderType.Guard : !hire.CheckControlChance(m_Owner))
                    return;
            }

            DropPick();
            m_Confirm = null;
            m_Stance = order == Instruction.Passive ? Stance.Passive :
                order == Instruction.Defensive ? Stance.Defensive : Stance.Aggressive;
            if (m_Automatic || m_Stance == Stance.Passive)
                EndAttack();

            if (m_Stance == Stance.Passive)
            {
                if (hire != null && hire.ControlOrder == OrderType.Attack)
                {
                    hire.ControlTarget = m_Owner;
                    hire.ControlOrder = OrderType.Follow;
                }
                m_Body.Combatant = null;
                m_Body.Warmode = false;
                if (m_Body is BaseCreature)
                    ((BaseCreature)m_Body).FocusMob = null;
            }
            m_ScanAfter = DateTime.MinValue;
            if (m_Profile != null)
                ActorRoutine.Alert((ResidentMobile)m_Body);
            string answer = m_Stance == Stance.Passive ? "I'll wait for your attack order." :
                m_Stance == Stance.Defensive ? "I'll defend the party." :
                m_Double ? "I'll help engage the foes you fight." : "I'll engage nearby hostiles.";
            Answer(channel, order.ToString(), replied ? null : answer);
            replied = true;
        }

        private static bool PatrolOrder(BaseCreature hire)
        {
            if (hire.IsOfflineDouble)
                return true;
            return hire.ControlOrder == OrderType.Guard || hire.ControlOrder == OrderType.Come ||
                (hire.ControlOrder == OrderType.Follow && hire.ControlTarget == hire.ControlMaster);
        }

        internal static bool Watches(BaseCreature hire)
        {
            CompanionParty seat;
            return Seats.Count > 0 && Seats.TryGetValue(hire, out seat) && seat.m_Joined &&
                seat.m_Stance != Stance.Native && (seat.m_Double || hire.ControlMaster == seat.m_Owner) &&
                !hire.BardProvoked && hire.ControlOrder != OrderType.Attack &&
                hire.ControlOrder != OrderType.Transfer && hire.ControlOrder != OrderType.Release;
        }

        private bool Threatens(BaseCreature foe)
        {
            if (foe.Combatant != null && WithUs(foe.Combatant))
                return true;
            foreach (AggressorInfo attack in foe.Aggressed)
                if (!attack.Expired && attack.Attacker == foe && WithUs(attack.Defender) &&
                    DateTime.Now - attack.LastCombatTime <= TimeSpan.FromSeconds(15))
                    return true;
            return false;
        }

        private bool Interested(BaseCreature foe, bool threat)
        {
            if (m_Stance == Stance.Native || m_Stance == Stance.Passive ||
                m_Owner.Hidden || m_Body.Hidden || m_Body.Blessed || m_Body.NoAutoAttack ||
                m_Body.Hits * 100L <= m_Body.HitsMax * 35L ||
                !m_Body.InRange(m_Owner, 14) || !foe.InRange(m_Owner, 14))
                return false;
            if (m_Double)
                return JoinedFight(foe) && (threat || m_Stance == Stance.Aggressive || m_Owner.Combatant == foe);
            if (threat)
                return true;
            return m_Stance == Stance.Aggressive && foe.InRange(m_Owner, 8) &&
                (foe.FightMode == FightMode.Closest || foe.FightMode == FightMode.Strongest ||
                    foe.FightMode == FightMode.Weakest);
        }

        // Only the actor's own pulse may choose a new engagement. A passive
        // stance never supplies an implicit target, even in response to a hit.
        private BaseCreature Scan()
        {
            if (World.Saving || World.Loading || !Bound() || !ActorRoutine.OwnsClock(m_Body))
                return null;
            BaseCreature hire = m_Body as BaseCreature;
            if (m_OrderedFoe != null && !m_Automatic)
                return null;
            if (m_Automatic && !LiveOrder(m_OrderedFoe))
                EndAttack();

            DateTime now = DateTime.UtcNow;
            bool regrouping = hire != null ? hire.ControlOrder == OrderType.Come && !hire.InRange(m_Owner, 1) : m_Regroup;
            if (m_Stance == Stance.Native || m_Stance == Stance.Passive || m_PostMap != null ||
                (regrouping && now < m_RegroupUntil) || m_Body.NoAutoAttack || m_Body.Hidden ||
                m_Body.Blessed || m_Body.Frozen || m_Body.Paralyzed || m_Owner.Hidden ||
                m_Body.Map != m_Owner.Map || !m_Body.InRange(m_Owner, 14) || m_Body.Spell != null ||
                m_Body.Target != null || m_Body.Hits * 100L <= m_Body.HitsMax * 35L)
                return m_OrderedFoe;
            ResidentMobile resident = m_Body as ResidentMobile;
            if (resident != null && (!ResidentDefense.Fighter(resident, m_Profile) || !ExpeditionKit.Stocked(resident)))
                return null;
            if (hire != null && !m_Double && (!hire.Commandable || !PatrolOrder(hire)))
                return null;
            if (m_OrderedFoe != null && Threatens(m_OrderedFoe))
                return m_OrderedFoe;
            if (now < m_ScanAfter && !TurnBasedCombatBridge.IsParticipant(m_Body))
                return m_OrderedFoe;
            m_ScanAfter = now.AddSeconds(1);

            BaseCreature best = null;
            int score = Int32.MaxValue;
            IPooledEnumerable nearby = m_Body.GetMobilesInRange(12);
            try
            {
                foreach (Mobile other in nearby)
                {
                    BaseCreature foe = other as BaseCreature;
                    if (foe == null || foe == m_Body || !foe.Alive || foe.Deleted || foe.Hidden ||
                        foe.Controlled || foe.Summoned || foe.Blessed || foe.Party != null)
                        continue;
                    bool threat = Threatens(foe);
                    int rank = (threat ? 0 : 32) + RoadGraph.Distance(m_Body.Location, foe.Location);
                    if (rank > score || (rank == score && best != null && best.Serial < foe.Serial) ||
                        !Interested(foe, threat) || !ActorRoutine.Perceives(m_Body, foe, 12) ||
                        ResidentDefense.Threat(foe) >= 3.0 * ResidentDefense.Power(m_Body) || !Legal(foe) ||
                        (resident != null ? !resident.WorldPermits(foe) :
                        !hire.PartyWorldPermits(foe, false, false) ||
                            (foe.IsScaryToPets && hire.IsScaredOfScaryThings)))
                        continue;
                    best = foe;
                    score = rank;
                }
            }
            finally
            {
                nearby.Free();
            }

            if (best != null && best != m_OrderedFoe)
            {
                m_Confirmed = false;
                m_Automatic = true;
                m_OrderedFoe = best;
                if (ResidentDefense.Threat(best) >= ResidentDefense.Power(m_Body) && FirstWarning(best, now))
                    Reply("This one looks dangerous. Watch my back!", true, false);
            }
            return m_OrderedFoe;
        }

        internal static void Assess(ResidentMobile body)
        {
            CompanionParty seat;
            if (Seats.TryGetValue(body, out seat) && seat.m_Joined && seat.m_Profile != null)
                seat.Scan();
        }

        // This is a normal AI decision. Never synthesize a pet order or attack
        // on the leader's behalf. Revalidate the engagement again at impact.
        internal static Mobile DoubleOpponent(BaseCreature body)
        {
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat) || !seat.m_Double || !seat.Bound())
                return null;
            seat.CheckOrders();
            if (seat.m_OrderedFoe == null)
                seat.Scan();
            BaseCreature foe = seat.m_OrderedFoe;
            return foe != null && seat.LiveOrder(foe) && body.CanBeHarmful(foe, false) ? foe : null;
        }

        internal static void TravelTogether(BaseCreature body, BaseAI ai)
        {
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat) || !seat.m_Double || !seat.Bound() || seat.m_PostMap != null ||
                seat.m_OrderedFoe != null || (seat.m_Care != null && seat.m_Care.Active()) || body.Frozen || body.Paralyzed ||
                body.Spell != null || body.Target != null || body.BardPacified || body.BardProvoked ||
                !ActorRoutine.OwnsClock(body) || !ActorRoutine.Perceives(body, seat.m_Leader, body.RangePerception))
                return;

            bool arrived;
            if (!CompanionFormation.Approach(ai, body, seat.m_Leader, out arrived))
            {
                // Checking formation can dispatch a disconnect and end this seat.
                if (!seat.Bound())
                    return;
                arrived = ai.WalkMobileRange(seat.m_Leader, 1, (seat.m_Leader.Direction & Direction.Running) != 0, 1, 1);
            }
            if (arrived)
                seat.m_Regroup = false;
        }

        // Use the ordinary guard combat path without replacing a hire's
        // underlying control order or spending another follower slot.
        internal static bool Guard(BaseCreature body, out Mobile foe)
        {
            foe = null;
            if (!Watches(body) || !PatrolOrder(body))
                return false;
            CompanionParty seat = Seats[body];
            foe = seat.Scan();
            if (foe != null && body.CanBeHarmful(foe, false))
                return true;
            foe = null;
            if (body.Combatant != null)
                body.Combatant = null;
            body.FocusMob = null;
            return body.ControlOrder == OrderType.Guard;
        }

        internal static Mobile GuardTarget(BaseCreature hire)
        {
            CompanionParty seat;
            return Seats.Count != 0 && Seats.TryGetValue(hire, out seat) && (seat.m_Double || seat.m_Automatic) &&
                seat.LiveOrder(seat.m_OrderedFoe) ? seat.m_OrderedFoe : null;
        }
    }
}
