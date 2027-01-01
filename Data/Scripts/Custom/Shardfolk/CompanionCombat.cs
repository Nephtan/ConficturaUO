using System;
using System.Collections.Generic;
using Server.Engines.PartySystem;
using Server.Mobiles;
using Server.Network;
using Server.Targets;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class CompanionParty
    {
        private Focus m_Pick;
        private BaseCreature m_OrderedFoe;
        private BaseCreature m_Confirm;
        private DateTime m_ConfirmUntil;
        private bool m_Confirmed;

        // A pending order belongs to these exact seats, not future members in the same slots.
        internal sealed class Focus
        {
            private readonly List<CompanionParty> m_Actors = new List<CompanionParty>();
            private readonly Mobile m_From;
            private readonly NetState m_Session;
            private readonly Map m_Facet;
            private readonly DateTime m_Until;
            private readonly string m_Channel;
            private readonly AIControlMobileTarget m_Cursor;

            private Focus(Mobile from, AIControlMobileTarget cursor, string channel)
            {
                m_From = from;
                m_Session = from.NetState;
                m_Facet = from.Map;
                m_Until = DateTime.UtcNow.AddSeconds(30);
                m_Channel = channel;
                m_Cursor = cursor;
            }

            internal static bool Begin(List<CompanionParty> mine, Mobile from, SpeechEventArgs speech, bool direct)
            {
                if (from.Blessed || from.TargetLocked || from.Frozen || from.Paralyzed)
                    return false;

                AIControlMobileTarget cursor = from.Target as AIControlMobileTarget;
                bool shared = cursor != null && speech != null && cursor.FromSpeech(speech);
                if (from.Target != null && !shared)
                {
                    from.SendMessage("Finish your current target first.");
                    return true;
                }
                if (!shared)
                    cursor = new AIControlMobileTarget(null, OrderType.Attack);

                Focus request = new Focus(from, cursor, speech != null ? "spoken" : direct ? "private" : "party");
                foreach (CompanionParty seat in mine)
                {
                    if (!seat.CanDirect(from, speech != null && speech.Type == MessageType.Whisper ? 1 : 14))
                        continue;
                    BaseCreature hire = seat.m_Body as BaseCreature;
                    if (hire != null && !hire.IsOfflineDouble)
                    {
                        // A named pet command can fail its initial control check. Never reroll it here.
                        if (speech != null && speech.Keywords != null && (speech.HasKeyword(0x15D) || speech.HasKeyword(0x15E)) &&
                            hire.AIObject.WasNamed(speech.Speech) && !shared)
                            continue;
                        if (shared && !cursor.Take(hire.AIObject))
                            continue;
                    }
                    seat.DropPick();
                    request.m_Actors.Add(seat);
                    seat.m_Pick = request;
                    LocalTalk.Interrupt(seat.m_Body);
                }
                if (request.m_Actors.Count == 0)
                    return false;
                cursor.Companions = request;
                if (!shared)
                    from.Target = cursor;
                from.SendMessage("Choose a foe within twelve tiles.");
                return true;
            }

            internal void Aim(Mobile from, Mobile foe)
            {
                if (from == m_From && from.NetState == m_Session && from.Map == m_Facet &&
                    DateTime.UtcNow < m_Until && m_Cursor.Companions == this)
                {
                    List<CompanionParty> warnings = new List<CompanionParty>();
                    foreach (CompanionParty seat in m_Actors.ToArray())
                        if (seat.m_Pick == this && seat.CanDirect(from, 14))
                            seat.Attack(foe as BaseCreature, m_Channel, warnings);
                    if (warnings.Count > 0)
                    {
                        string line = "That could kill us. Repeat on the same foe within twenty seconds.";
                        if (warnings.Count > 1)
                        {
                            List<string> names = new List<string>();
                            foreach (CompanionParty ally in warnings)
                                names.Add(ally.m_Body.Name);
                            line = String.Join(", ", names.ToArray()) + " need confirmation. Repeat on the same foe within twenty seconds.";
                        }
                        if (warnings.Count > 1 && m_Channel == "spoken")
                            from.SendMessage(line);
                        else
                            warnings[0].Reply(line, m_Channel == "spoken", m_Channel == "private");
                    }
                }
            }

            internal bool Active()
            {
                return m_From.Target == m_Cursor && m_Cursor.Companions == this &&
                    m_From.Map == m_Facet && m_From.NetState == m_Session && DateTime.UtcNow < m_Until;
            }

            internal void Remove(CompanionParty seat)
            {
                m_Actors.Remove(seat);
                if (m_Actors.Count != 0 || m_Cursor.Companions != this)
                    return;
                m_Cursor.Companions = null;
                if (m_From.Target == m_Cursor && !m_Cursor.HasOtherOrders)
                    m_Cursor.Timeout(m_From);
            }

            internal void Finish()
            {
                foreach (CompanionParty seat in m_Actors)
                    if (seat.m_Pick == this)
                        seat.m_Pick = null;
                m_Actors.Clear();
                m_Cursor.Companions = null;
            }
        }

        private void DropPick()
        {
            Focus pick = m_Pick;
            m_Pick = null;
            if (pick != null)
                pick.Remove(this);
        }

        private bool Bound()
        {
            CompanionParty seat;
            return m_Joined && Seats.TryGetValue(m_Body, out seat) && seat == this &&
                m_Owner.AccessLevel == AccessLevel.Player && Current() &&
                (m_Profile == null || m_Profile.Controller == m_Owner.Serial && m_Profile.Intent == "Party");
        }

        private bool CanDirect(Mobile from, int range)
        {
            BaseCreature hire = m_Body as BaseCreature;
            return from == m_Owner && !World.Saving && !World.Loading && Bound() &&
                !from.Blessed && !from.Frozen && !from.Paralyzed && !from.TargetLocked &&
                !m_Body.Hidden && !m_Body.Blessed && !m_Body.Frozen && !m_Body.Paralyzed &&
                ActorRoutine.Perceives(m_Body, from, range) && from.CanSee(m_Body) &&
                (hire == null || hire.Commandable && hire.AIObject != null &&
                    hire.ControlOrder != OrderType.Transfer && hire.ControlOrder != OrderType.Release);
        }

        private bool WithUs(Mobile other)
        {
            if (other == null || other.Deleted)
                return false;
            BaseCreature pet = other as BaseCreature;
            if (pet != null && (pet.Controlled || pet.Summoned))
            {
                Mobile holder = pet.GetMaster();
                if (holder != null && m_Group.Contains(holder) && Party.Get(holder) == m_Group)
                    return true;
            }
            return m_Group.Contains(other) && Party.Get(other) == m_Group;
        }

        private bool Uncontested(BaseCreature foe)
        {
            if (foe.Combatant != null && foe.Combatant != foe && !WithUs(foe.Combatant))
                return false;
            foreach (DamageEntry damage in foe.DamageEntries)
            {
                if (damage.HasExpired)
                    continue;
                if (damage.Damager != foe && !WithUs(damage.Damager))
                    return false;
                if (damage.Responsible != null)
                    foreach (DamageEntry share in damage.Responsible)
                        if (!WithUs(share.Damager))
                            return false;
            }
            foreach (AggressorInfo hit in foe.Aggressors)
                if (!hit.Expired && hit.Attacker != foe && !WithUs(hit.Attacker))
                    return false;
            foreach (AggressorInfo hit in foe.Aggressed)
                if (!hit.Expired && hit.Defender != foe && !WithUs(hit.Defender))
                    return false;
            return true;
        }

        // A double assists a nearby, participating human. A party roster, an attack
        // command or a monster picking a stationary bystander is not participation.
        private bool JoinedFight(BaseCreature foe)
        {
            if (m_PartyHits == null)
                return false;
            DateTime now = DateTime.UtcNow;
            // Present can dispatch Disconnected and remove seats during this check.
            for (int i = 0, count = m_Group.Count; i < count && m_Group.Count == count; ++i)
            {
                PartyMemberInfo member = m_Group[i];
                Mobile player = member.Mobile;
                if (!Present(player) || player.Hidden || player.Blessed || player.Map != foe.Map ||
                    !player.InRange(foe, 14) || !player.InLOS(foe) || !player.CanSee(foe))
                    continue;
                PartyHit hit;
                foreach (DamageEntry damage in foe.DamageEntries)
                    if (damage.Damager == player && damage.DamageGiven > 0 && !damage.HasExpired &&
                        m_PartyHits.TryGetValue(damage, out hit) && hit.Member == member &&
                        hit.At <= now && now - hit.At <= AssistanceWindow)
                        return true;
            }
            return false;
        }

        // Validate both the guide and the actor. A double can never stand in
        // for the original character for damage attribution or legal rights.
        private bool Legal(BaseCreature foe)
        {
            return foe != null && foe != m_Body && !foe.Hidden && !foe.Player && foe.Account == null &&
                !foe.IsOfflineDouble && (!m_Double || JoinedFight(foe)) &&
                !foe.IsBonded && !foe.IsPrisoner && !foe.BardPacified && foe.BardTarget == null &&
                !foe.InitialInnocent && foe.Party == null && !foe.IsCitizen() &&
                ResidentDefense.WildTarget(m_Body, foe) && m_Body.Map == m_Owner.Map &&
                m_Body.InRange(m_Owner, 24) && foe.InRange(m_Owner, 24) && Uncontested(foe) &&
                !m_Owner.Blessed && !m_Owner.IsHarmfulCriminal(foe) && !m_Body.IsHarmfulCriminal(foe) &&
                m_Owner.CanBeHarmful(foe, false);
        }

        private bool LiveOrder(BaseCreature foe)
        {
            return foe != null && m_OrderedFoe == foe && Bound() && Legal(foe) &&
                ActorRoutine.Perceives(m_Body, foe, 16) &&
                (!m_Automatic || (Interested(foe, Threatens(foe)) && m_PostMap == null &&
                    (m_Profile != null || m_Double || PatrolOrder((BaseCreature)m_Body)))) &&
                (m_Confirmed || ResidentDefense.Threat(foe) < 3.0 * ResidentDefense.Power(m_Body));
        }

        private void Answer(string channel, string order, string response)
        {
            if (response != null)
                Reply(response, channel == "spoken", channel == "private");
            Action<Mobile, Mobile, string> sink = Ordered;
            if (sink != null)
                sink(m_Owner, m_Body, channel + "/" + order);
        }

        private void Attack(BaseCreature foe, string channel, List<CompanionParty> warnings)
        {
            BaseCreature hire = m_Body as BaseCreature;
            ResidentMobile body = m_Body as ResidentMobile;
            if (!Legal(foe) || !ActorRoutine.Perceives(m_Owner, foe, 12) ||
                !ActorRoutine.Perceives(m_Body, foe, 16) ||
                (hire == null ? !body.WorldPermits(foe) || body.NoAutoAttack : !hire.PartyWorldPermits(foe, false, false)))
            {
                m_Confirm = null;
                Answer(channel, "Refuse", "I can't attack that.");
                return;
            }
            if (body != null && !ExpeditionKit.Stocked(body))
            {
                m_Confirm = null;
                Type ammo = ExpeditionKit.Supply(body);
                Answer(channel, "Refuse", ammo == typeof(Server.Items.Arrow) ? "I'm out of arrows." :
                    ammo == typeof(Server.Items.Bolt) ? "I'm out of bolts." : "I need ammunition.");
                return;
            }
            double danger = ResidentDefense.Threat(foe) / ResidentDefense.Power(m_Body);
            DateTime now = DateTime.UtcNow;
            if (danger >= 3.0 && (m_Confirm != foe || now >= m_ConfirmUntil))
            {
                m_Confirm = foe;
                m_ConfirmUntil = now.AddSeconds(20);
                FirstWarning(foe, now);
                warnings.Add(this);
                Answer(channel, "Warn", null);
                return;
            }

            m_Confirm = null;
            if (m_Double)
            {
                m_PostMap = null;
                m_Regroup = false;
            }
            else if (hire != null)
            {
                hire.AIObject.EndPickTarget(m_Owner, foe, OrderType.Attack);
                if (hire.ControlOrder != OrderType.Attack || hire.ControlTarget != foe || !Bound())
                    return;
            }
            else
            {
                m_PostMap = null;
                m_RallyMap = null;
                m_Regroup = false;
                ActorRoutine.Alert(body);
            }
            ForgetPassage();
            m_HelpUntil = DateTime.MinValue;
            m_Automatic = false;
            m_OrderedFoe = foe;
            m_Confirmed = danger >= 3.0;
            Answer(channel, "Attack", m_Confirmed ? "As you wish. Stay close!" :
                danger >= 1.0 && FirstWarning(foe, now) ? "This one looks dangerous. Watch my back!" : "I'm on it.");
        }

        private void EndAttack()
        {
            BaseCreature previous = m_OrderedFoe;
            bool automatic = m_Automatic;
            m_OrderedFoe = null;
            m_Automatic = false;
            m_Confirmed = false;
            if (!automatic)
                m_Confirm = null;
            if (previous == null || m_Body.Deleted)
                return;

            BaseCreature hire = m_Body as BaseCreature;
            if (hire != null)
            {
                if (automatic || m_Double)
                {
                    if (hire.FocusMob == previous)
                        hire.FocusMob = null;
                    if (hire.Combatant == previous)
                    {
                        hire.Combatant = null;
                        hire.Warmode = false;
                    }
                }
                else if (hire.ControlMaster == m_Owner && hire.ControlOrder == OrderType.Attack && hire.ControlTarget == previous)
                {
                    hire.ControlTarget = m_Owner;
                    hire.ControlOrder = OrderType.Follow;
                }
            }
            else if (m_Body.Combatant == previous)
            {
                m_Body.Combatant = null;
                m_Body.Warmode = false;
            }
        }

        private void CheckOrders()
        {
            if (m_Pick != null && !m_Pick.Active())
                DropPick();
            if (m_Confirm != null && (m_Confirm.Deleted || DateTime.UtcNow >= m_ConfirmUntil))
                m_Confirm = null;
            if (m_OrderedFoe == null)
                return;

            BaseCreature hire = m_Body as BaseCreature;
            // Reassess stock between actions. The last arrow is spent before its hit resolves.
            if ((m_Profile != null && !ExpeditionKit.Stocked((ResidentMobile)m_Body)) ||
                (!m_Automatic && !m_Double && hire != null && (hire.ControlOrder != OrderType.Attack || hire.ControlTarget != m_OrderedFoe)) ||
                !LiveOrder(m_OrderedFoe))
                EndAttack();
        }

        // Once clear of immediate melee danger a withdrawing resident should
        // use the formation, not keep fleeing past a visible, safe rally point.
        internal static bool FallBack(ResidentMobile body, Mobile threat, out bool moved)
        {
            moved = false;
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat) || !seat.Bound() || seat.m_OrderedFoe != null ||
                seat.m_PostMap != null ||
                !ActorRoutine.Perceives(body, seat.m_Owner, 18) || !ActorRoutine.OwnsClock(body))
                return false;

            // Head toward the safe side of a nearby leader. When cornered
            // inside the buffer, let normal escape try its sideways steps.
            bool close = body.InRange(threat, 4) || seat.m_Owner.InRange(threat, 6);
            moved = seat.March(body, close ? threat : null);
            return moved || !body.InRange(threat, 3);
        }

        internal static bool Closing(BaseCreature hire)
        {
            CompanionParty seat;
            return Seats.Count != 0 && Seats.TryGetValue(hire, out seat) &&
                seat.m_OrderedFoe != null && (seat.m_Automatic || seat.m_Double || hire.ControlTarget == seat.m_OrderedFoe) &&
                hire.Combatant == seat.m_OrderedFoe && seat.LiveOrder(seat.m_OrderedFoe);
        }

        internal static bool BlocksOrder(BaseCreature hire, Mobile target)
        {
            CompanionParty seat;
            if (hire.IsOfflineDouble && target != hire)
                return !Seats.TryGetValue(hire, out seat) || !seat.m_Double || target == null ||
                    target != seat.m_OrderedFoe || !seat.LiveOrder(seat.m_OrderedFoe);
            if (Seats.Count == 0 || !Seats.TryGetValue(hire, out seat) || target == hire)
                return false;
            if (Watches(hire))
                return !seat.m_Automatic || target != seat.m_OrderedFoe || !seat.LiveOrder(seat.m_OrderedFoe);
            return seat.m_OrderedFoe != null && seat.m_OrderedFoe == target && !seat.LiveOrder(seat.m_OrderedFoe);
        }

        internal static bool Assigned(ResidentMobile body)
        {
            CompanionParty seat;
            return Seats.TryGetValue(body, out seat) && seat.Bound();
        }

        internal static BaseCreature OrderFor(ResidentMobile body)
        {
            CompanionParty seat;
            return Seats.TryGetValue(body, out seat) && seat.LiveOrder(seat.m_OrderedFoe) ? seat.m_OrderedFoe : null;
        }

        internal static void Attribute(ResidentMobile body, Mobile victim)
        {
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat) || victim == null || victim != seat.m_OrderedFoe ||
                !seat.LiveOrder(seat.m_OrderedFoe))
                return;

            foreach (AggressorInfo prior in body.Aggressors)
                if (prior.Attacker == victim && !prior.Expired)
                    return;
            foreach (AggressorInfo attack in body.Aggressed)
                if (attack.Defender == victim && !attack.Expired)
                {
                    seat.m_Owner.DoHarmful(victim, true);
                    return;
                }
        }
    }
}
