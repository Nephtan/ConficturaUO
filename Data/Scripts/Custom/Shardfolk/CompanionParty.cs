using System;
using System.Collections.Generic;
using Server.ContextMenus;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Engines.PartySystem;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    // A seat is transient. It never replaces the contract, owner or control slots of a hire.
    internal sealed partial class CompanionParty
    {
        private static readonly Dictionary<Mobile, CompanionParty> Seats = new Dictionary<Mobile, CompanionParty>();
        private static CompanionParty[] m_View;

        private static CompanionParty[] View()
        {
            // Checking an online owner can deliver a disconnect event and dismantle a group.
            if (m_View == null)
            {
                m_View = new CompanionParty[Seats.Count];
                Seats.Values.CopyTo(m_View, 0);
            }
            return m_View;
        }

        private readonly Mobile m_Body, m_Owner, m_Leader;
        private readonly Party m_Group;
        private readonly ResidentRecord m_Profile;
        private readonly Item m_Contract;
        private readonly Mobile m_Original;
        private bool m_Double { get { return m_Original != null; } }
        private readonly long m_Binding;
        private readonly DeclineTimer m_Offer;
        private Timer m_Decision;
        private Consent m_Prompt;
        private bool m_Joining, m_Joined;

        private CompanionParty(Mobile body, Mobile owner, Party group, DeclineTimer offer)
        {
            m_Body = body;
            m_Owner = owner;
            m_Group = group;
            m_Leader = group.Leader;
            m_Offer = offer;
            m_Profile = ResidentRegistry.ActiveProfile(body as ResidentMobile);
            m_Stance = body is CharacterClone ? Stance.Defensive :
                m_Profile == null ? Stance.Native : Stance.Aggressive;
            BaseCreature hire = body as BaseCreature;
            if (hire != null)
                m_Contract = hire.CompanionToken;
            CharacterClone clone = body as CharacterClone;
            if (clone != null)
                m_Original = clone.Original;
            WorldActors.Resolve(body, out m_Binding);
        }

        private sealed class Consent : Gump
        {
            private readonly CompanionParty m_Seat;

            internal Consent(CompanionParty seat) : base(60, 60)
            {
                m_Seat = seat;
                AddPage(0);
                AddBackground(0, 0, 385, 162, 5054);
                AddLabel(20, 15, 1152, "Add a hired companion?");
                AddLabel(20, 45, 1152, "Requested by " + seat.m_Owner.Name);
                AddLabel(20, 68, 1152, "Traveling with " + seat.m_Body.Name);
                AddButton(22, 112, 4005, 4007, 1, GumpButtonType.Reply, 0);
                AddLabel(60, 112, 1152, "Approve");
                AddButton(200, 112, 4017, 4019, 0, GumpButtonType.Reply, 0);
                AddLabel(238, 112, 1152, "Decline");
            }

            public override void OnResponse(NetState sender, RelayInfo info)
            {
                if (sender == null || sender.Mobile != m_Seat.m_Leader || sender.Mobile.NetState != sender ||
                    m_Seat.m_Prompt != this || !m_Seat.Pending())
                    return;

                m_Seat.m_Prompt = null;
                m_Seat.Decide(info != null && info.ButtonID == 1);
            }
        }

        private static bool Employed(Mobile owner, BaseCreature hire)
        {
            if (hire == null || hire.Deleted || !hire.Alive || hire.IsDeadPet || !hire.Controlled ||
                hire.ControlMaster != owner || hire.Summoned || hire.SummonMaster != null ||
                hire.IsStabled || hire.StableCustodian != null || hire.ControlSlots > owner.FollowersMax ||
                owner.Followers > owner.FollowersMax)
                return false;

            return HenchmanFunctions.IsHenchman(hire) && HenchmanFunctions.Deployed(hire) &&
                HenchmanFunctions.HasRoomForHenchman(owner, hire);
        }

        internal static bool HasSeat(Mobile body)
        {
            return Seats.ContainsKey(body);
        }

        internal static bool Known(Mobile body)
        {
            return body is ResidentMobile || body is CharacterClone || HenchmanFunctions.IsHenchman(body as BaseCreature);
        }

        internal static void Entries(Mobile from, BaseCreature hire, List<ContextMenuEntry> list)
        {
            if (!from.Alive || !hire.Alive || Core.Expansion < Expansion.AOS || !Known(hire))
                return;

            Party group = Party.Get(from);
            if (group != null && group.Leader == from && group.Contains(hire))
                list.Add(new RemoveFromPartyEntry(from, hire));
            else if (hire.Party == null && !(from.Party is Mobile) && (hire is CharacterClone ?
                ((CharacterClone)hire).Available && (group == null || group.Leader == from) : Employed(from, hire)))
                list.Add(new AddToPartyEntry(from, hire));
        }

        internal static void Request(Mobile owner, Mobile body)
        {
            Party group = Party.Get(owner);
            if (body is CharacterClone && group != null && group.Leader == owner &&
                group.Count + group.Candidates.Count >= Party.Capacity)
            {
                owner.SendLocalizedMessage(1008095);
                return;
            }
            if (group != null && group.Leader != owner)
            {
                if (body is ResidentMobile || body is CharacterClone || !group.Contains(owner) || !Employed(owner, body as BaseCreature))
                {
                    owner.SendLocalizedMessage(1005453);
                    return;
                }
                if (group.Count + group.Candidates.Count >= Party.Capacity)
                {
                    owner.SendLocalizedMessage(1008095);
                    return;
                }
                Party.Invite(group.Leader, body, owner);
            }
            else
                Party.Invite(owner, body);
        }

        private static bool Present(Mobile person)
        {
            return ResidentRegistry.IsHumanOnline(person) && person.Alive && WorldActors.Playable(person.Map);
        }

        private static string Refusal(Mobile leader, Mobile body, Mobile owner, Party group, bool answering)
        {
            if (World.Saving || World.Loading || ResidentRegistry.Paused || !Present(leader) || !Present(owner) ||
                (leader != owner && (group == null || group.Leader != leader || !group.Contains(owner) ||
                    Party.Get(owner) != group)))
                return "I cannot join you right now.";

            long binding;
            Capability kind = WorldActors.Resolve(body, out binding);
            if (kind == Capability.None || !ActorRoutine.Perceives(leader, body, 12) ||
                !ActorRoutine.Perceives(owner, body, 12) || !body.CanSee(owner) || !body.CanSee(leader))
                return "Come closer where we can see each other.";

            CharacterClone copy = body as CharacterClone;
            if (copy != null)
            {
                if (owner != leader || (kind & Capability.Clone) == 0 || !copy.Available)
                    return "I cannot join you right now.";
                if (owner.Kills >= 1)
                    return "I won't travel with a murderer.";
                if (copy.Combatant != null || copy.Aggressors.Count != 0 || copy.Aggressed.Count != 0 ||
                    copy.Poisoned || copy.Hits * 2 <= copy.HitsMax || copy.Paralyzed || copy.Frozen ||
                    copy.BardPacified || copy.BardProvoked || copy.Spell != null || copy.Target != null ||
                    copy.Holding != null || BandageContext.GetClockContext(copy) != null ||
                    TurnBasedCombatBridge.IsParticipant(copy))
                    return "I need to get clear and recover first.";
                return null;
            }

            BaseCreature hire = body as BaseCreature;
            if (hire != null)
            {
                if ((kind & Capability.Contract) == 0 || !Employed(owner, hire))
                    return "Only the holder of an active hire can enroll this companion.";
                if (!answering && leader != owner && leader.HasGump(typeof(Consent)))
                    return "The party leader is considering another request.";
                return null;
            }

            ResidentMobile resident = body as ResidentMobile;
            ResidentRecord profile = ResidentRegistry.ActiveProfile(resident);
            if (profile == null || owner != leader || (kind & Capability.Resident) == 0)
                return "This person is unavailable.";
            if (owner.Kills >= 1)
                return "I won't travel with a murderer.";
            if (Math.Max(ResidentDefense.Martial(resident), resident.Skills.Magery.Value) < 40)
                return "I need more practice in combat or magery before I can join you.";
            if (!ResidentTravel.CanTravel(resident, profile) || resident.Hunt != null || resident.Unseen != null ||
                FieldWork.Busy(resident) || CraftWork.Busy(resident) || ResidentPortal.Waiting(resident) ||
                resident.Treatment != null || resident.Attempt != null || resident.Impact != null ||
                BandageContext.GetContext(resident) != null || BankVisit.Inside(resident) ||
                ResidentEconomy.Busy || StallOrder.Busy || BuilderWork.Busy || profile.HeldItem != 0 ||
                profile.Transactions.Exists(t => t.State == "Pending"))
                return "I need to finish what I'm doing first.";

            if (group != null)
            {
                int count = 0;
                foreach (PartyMemberInfo member in group.Members)
                    if (member.Mobile is ResidentMobile)
                        ++count;
                foreach (Mobile other in group.Candidates)
                    if (other is ResidentMobile && other != body)
                        ++count;
                if (count >= 3)
                    return "You already have three residents with you or considering an offer.";
            }
            return null;
        }

        internal static bool CanOffer(Mobile leader, Mobile body, Mobile owner, Party group)
        {
            if (owner == null || !Known(body) || Seats.ContainsKey(body))
                return false;
            string reason = Refusal(leader, body, owner, group, false);
            if (reason == null)
                return true;
            owner.SendMessage("{0} - {1}", body.Name, reason);
            return false;
        }

        internal static void Offer(Mobile body, Mobile owner, Party group, DeclineTimer ticket)
        {
            CompanionParty seat = new CompanionParty(body, owner, group, ticket);
            Seats.Add(body, seat);
            m_View = null;
            if (owner != group.Leader)
            {
                seat.m_Prompt = new Consent(seat);
                group.Leader.SendGump(seat.m_Prompt);
                owner.SendMessage("Your request has gone to the party leader.");
            }
            else
            {
                owner.SendLocalizedMessage(1008090);
                seat.m_Decision = Timer.DelayCall(TimeSpan.FromMilliseconds(Utility.RandomMinMax(1200, 3000)),
                    delegate { seat.Decide(true); });
            }
        }

        private bool Pending()
        {
            return !m_Joined && DeclineTimer.Current(m_Body) == m_Offer && m_Offer.Group == m_Group &&
                m_Body.Party == m_Leader && m_Group.Candidates.Contains(m_Body) && Party.Get(m_Leader) == m_Group &&
                m_Group.Leader == m_Leader && m_Group.Contains(m_Leader);
        }

        private bool SameIdentity()
        {
            if (m_Profile != null)
                return ResidentRegistry.ActiveProfile(m_Body as ResidentMobile) == m_Profile;
            CharacterClone clone = m_Body as CharacterClone;
            if (clone != null)
                return clone.Original == m_Original && clone.Available;
            return Employed(m_Owner, m_Body as BaseCreature) && ((BaseCreature)m_Body).CompanionToken == m_Contract;
        }

        private void Decide(bool approve)
        {
            if (!Pending())
                return;

            long binding;
            string refusal = approve ? Refusal(m_Leader, m_Body, m_Owner, m_Group, true) : "The leader declined the request.";
            if (refusal == null && (!SameIdentity() || WorldActors.Resolve(m_Body, out binding) == Capability.None ||
                binding != m_Binding))
                refusal = "This companion is no longer available.";

            if (refusal != null)
            {
                m_Owner.SendMessage("{0} - {1}", m_Body.Name, refusal);
                m_Offer.Cancel();
                return;
            }

            m_Joining = true;
            try
            {
                Party.Answer(m_Body, m_Leader, true);
            }
            finally
            {
                m_Joining = false;
                if (!m_Joined)
                    m_Offer.Cancel();
            }
        }

        internal static bool Accepting(Mobile body, Party group)
        {
            CompanionParty seat;
            return Seats.TryGetValue(body, out seat) && seat.m_Joining && group == seat.m_Group && seat.Pending();
        }

        internal static void Join(Mobile body)
        {
            CompanionParty seat = Seats[body];
            seat.m_Joined = true;
            CharacterClone copy = body as CharacterClone;
            if (copy != null)
            {
                LocalTalk.Interrupt(copy);
                copy.Outing = null;
            }
            ResidentMobile resident = body as ResidentMobile;
            if (resident != null)
            {
                ResidentTravel.Cancel(resident);
                DailyLife.Forget(resident);
                ++seat.m_Profile.IntentEpoch;
                seat.m_Profile.Controller = seat.m_Owner.Serial;
                seat.m_Profile.Intent = "Party";
                ActorRoutine.Wake(resident);
            }
        }

        internal static void Retire(Mobile body, DeclineTimer offer)
        {
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat) || seat.m_Offer != offer)
                return;
            if (seat.m_Decision != null)
                seat.m_Decision.Stop();
            seat.m_Decision = null;
            if (seat.m_Prompt != null && seat.m_Leader.FindGump(typeof(Consent)) == seat.m_Prompt)
                seat.m_Leader.CloseGump(typeof(Consent));
            seat.m_Prompt = null;
            if (!seat.m_Joined)
            {
                Seats.Remove(body);
                m_View = null;
            }
        }

        internal static bool Left(Party group, Mobile body)
        {
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat) || !seat.m_Joined || seat.m_Group != group)
                return false;
            Seats.Remove(body);
            m_View = null;
            seat.DropPick();
            seat.ForgetPassage();
            if (seat.m_Care != null)
                seat.m_Care.Cancel();
            seat.EndAttack();
            CharacterClone copy = body as CharacterClone;
            if (copy != null)
            {
                copy.CancelCare();
                copy.FocusMob = null;
                copy.Combatant = null;
                copy.Warmode = false;
            }
            ResidentMobile resident = body as ResidentMobile;
            if (resident != null)
            {
                ++seat.m_Profile.IntentEpoch;
                seat.m_Profile.Controller = 0;
                seat.m_Profile.Intent = resident.Alive ? "Rest" : "Ghost";
                ActorRoutine.Wake(resident);
            }
            return true;
        }

        internal static PlayerMobile Guide(CharacterClone copy)
        {
            CompanionParty seat;
            return Seats.TryGetValue(copy, out seat) && seat.Bound() ? seat.m_Leader as PlayerMobile : null;
        }

        // Clear a hire's invitation or membership before its body or contract changes hands.
        internal static void Dismiss(BaseCreature body)
        {
            CompanionParty seat;
            if (Seats.Count != 0 && Seats.TryGetValue(body, out seat))
                seat.Withdraw();
        }

        private void Withdraw()
        {
            CompanionParty active;
            if (!Seats.TryGetValue(m_Body, out active) || active != this)
                return;
            if (!m_Joined)
                m_Offer.Cancel();
            else if (m_Group.Contains(m_Body))
                m_Group.Remove(m_Body);
            else
                Left(m_Group, m_Body);
        }

        internal static void Depart(Mobile person)
        {
            if (Seats.Count == 0 || person == null)
                return;
            foreach (CompanionParty seat in View())
            {
                if (seat.m_Care != null && seat.m_Care.Patient == person)
                    seat.m_Care.Cancel();
                if (seat.m_Body == person || seat.m_Owner == person || seat.m_Leader == person)
                    seat.Withdraw();
            }
        }

        private bool Current()
        {
            return !ResidentRegistry.Paused && !m_Body.Deleted && m_Body.Alive && WorldActors.Playable(m_Body.Map) &&
                m_Group.Leader == m_Leader && Present(m_Owner) && Present(m_Leader) &&
                Party.Get(m_Owner) == m_Group && m_Group.Contains(m_Owner) &&
                Party.Get(m_Leader) == m_Group && m_Group.Contains(m_Leader) && SameIdentity() &&
                (m_Joined ? Party.Get(m_Body) == m_Group && m_Group.Contains(m_Body) : Pending());
        }

        internal static void Check()
        {
            if (Seats.Count == 0)
                return;

            foreach (CompanionParty seat in View())
            {
                if (!seat.Current())
                    seat.Withdraw();
                else if (seat.m_Joined)
                    seat.CheckOrders();
            }
        }

        // A resident has no native follower slot. A lone hire nevertheless needs to
        // check the other places in the party before stepping alongside its owner.
        internal static bool NearbyResident(PlayerMobile owner)
        {
            Party group = Party.Get(owner);
            if (group == null || group.Leader != owner)
                return false;

            foreach (PartyMemberInfo member in group.Members)
            {
                CompanionParty seat;
                Mobile actor = member.Mobile;
                if (actor is ResidentMobile && Seats.TryGetValue(actor, out seat) && seat.m_Joined &&
                    seat.m_Owner == owner && seat.m_Group == group && actor.Alive && actor.Map == owner.Map &&
                    actor.InRange(owner, 4) && owner.CanSee(actor))
                    return true;
            }
            return false;
        }

        private Point3D m_Rally;
        private Map m_RallyMap;

        private int Station()
        {
            // Keep the leading square free. Give mages the rear and let the
            // others approach from opposite sides, using party order to break ties.
            int index = 0;
            foreach (PartyMemberInfo member in m_Group.Members)
            {
                CompanionParty other;
                if (member.Mobile == m_Body)
                    break;
                if (member.Mobile is ResidentMobile && Seats.TryGetValue(member.Mobile, out other) &&
                    other.m_Owner == m_Owner && other.m_Joined && (other.m_Profile.Job == "Mage") == (m_Profile.Job == "Mage"))
                    ++index;
            }
            int offset = m_Profile.Job == "Mage" ? (index == 0 ? 4 : index == 1 ? 3 : 5) :
                (index == 0 ? 6 : index == 1 ? 2 : 5);
            return ((int)m_Owner.Direction + offset) & 7;
        }

        private DateTime m_RoomUntil;

        // A companion at its preferred station can block a one-tile doorway.
        // Ask only a fellow resident on the actual inward step to yield. It
        // will choose a legal neighboring square on its own next walking pulse.
        private void AskForRoom(ResidentMobile body)
        {
            if (!CanWalk(body))
                return;
            RoadGraph.Link next = RoadGraph.For(body.Map).Probe(body, body.Location, body.GetDirectionTo(m_Owner), null);
            if (next == null || next.Door != null || RoadGraph.Distance(next.End, m_Owner.Location) != 2)
                return;

            // CanWalk checks the connection and may withdraw both seats.
            for (int i = 0, count = m_Group.Count; i < count && m_Group.Count == count; ++i)
            {
                ResidentMobile other = m_Group[i].Mobile as ResidentMobile;
                CompanionParty ahead;
                if (other != null && other.Map == body.Map && other.Location == next.End &&
                    Seats.TryGetValue(other, out ahead) && ahead.m_Owner == m_Owner && ahead.m_Group == m_Group &&
                    ahead.m_Passage == null && ahead.CanWalk(other))
                {
                    ahead.m_RoomUntil = DateTime.UtcNow.AddSeconds(1);
                    return;
                }
            }
        }

        private bool March(ResidentMobile body, Mobile avoid, bool yieldSpace = false)
        {
            if (!ActorRoutine.Perceives(body, m_Owner, 18) || !ActorRoutine.OwnsClock(body))
                return false;

            if (m_RallyMap != m_Owner.Map || m_Rally != m_Owner.Location)
                m_RallyMap = null;
            if (avoid == null && !body.InRange(m_Owner, 3))
                return ResidentDefense.Approach(body, m_Owner.Location);

            bool close = m_Regroup || m_RallyMap != null;
            Point3D? clear = SharedLanding();
            if (yieldSpace && clear == null && CanWalk(body))
                clear = body.Location;
            bool moved = CompanionFormation.TakePlace(body, m_Owner, Station(), close ? 1 : 2, avoid, clear);
            if (m_Regroup && !body.Deleted && body.Map == m_Owner.Map && body.InRange(m_Owner, 1) &&
                !RoadGraph.Occupied(body.Map, body.Location, body))
            {
                m_Regroup = false;
                m_RallyMap = m_Owner.Map;
                m_Rally = m_Owner.Location;
            }
            return moved;
        }

        internal static bool Follow(ResidentMobile body, out bool moved)
        {
            moved = false;
            CompanionParty seat;
            if (!Seats.TryGetValue(body, out seat))
                return false;

            if (!seat.m_Joined || !seat.Current() || Finishing(body))
                return true;
            bool yieldSpace = DateTime.UtcNow < seat.m_RoomUntil;
            seat.m_RoomUntil = DateTime.MinValue;
            if (seat.m_Passage != null && seat.OnTheWay(body, out moved))
                return true;
            if (seat.m_PostMap != null)
            {
                if (seat.m_PostMap == body.Map && body.Location != seat.m_Post && body.InRange(seat.m_Post, 12))
                    moved = ResidentDefense.Approach(body, seat.m_Post);
                return true;
            }
            if (seat.LeaveLanding(body, out moved))
                return true;
            bool visible = ActorRoutine.Perceives(body, seat.m_Owner, 18);
            bool close = visible && body.InRange(seat.m_Owner, 3);
            if (!visible || (!close && seat.m_Rejoin != null))
                moved = seat.Rejoin(body);
            else
            {
                seat.m_Rejoin = null;
                moved = seat.March(body, null, yieldSpace && body.InRange(seat.m_Owner, 2));
                if (!moved && close && !body.InRange(seat.m_Owner, 2))
                    seat.AskForRoom(body);
                // If a straight approach failed, start a detour on the next
                // pulse. Never attempt two moves on the same actor clock.
                if (!moved && !close && seat.CanWalk(body))
                    seat.m_Rejoin = new FootRoute { Facet = body.Map, Expected = body.Location };
            }
            return true;
        }
    }
}
