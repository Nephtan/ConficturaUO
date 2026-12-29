using System;
using System.Collections.Generic;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Engines.PartySystem;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed partial class CompanionParty
    {
        private enum Instruction
        {
            None, Follow, Stay, Come, Status, Leave, Help, Attack, Heal, Aggressive, Defensive, Passive, Collect
        }

        private Point3D m_Post;
        private Map m_PostMap;
        private bool m_Regroup;

        internal static event Action<Mobile, Mobile, string> Ordered;

        private static Instruction Parse(string words)
        {
            switch (words.ToLowerInvariant())
            {
                case "follow":
                case "follow me":
                    return Instruction.Follow;
                case "stay":
                case "hold":
                case "wait":
                case "stop":
                case "stay here":
                    return Instruction.Stay;
                case "come":
                case "come here":
                case "regroup":
                case "to me":
                    return Instruction.Come;
                case "attack":
                case "kill":
                case "get":
                case "attack that":
                case "kill that":
                case "get them":
                case "attack this":
                    return Instruction.Attack;
                case "heal":
                case "heal me":
                case "cure":
                case "cure me":
                    return Instruction.Heal;
                case "aggressive":
                case "attack at will":
                    return Instruction.Aggressive;
                case "defensive":
                case "guard":
                case "guard me":
                case "defend":
                case "protect me":
                    return Instruction.Defensive;
                case "passive":
                case "hold fire":
                case "peace":
                    return Instruction.Passive;
                case "report":
                case "status":
                    return Instruction.Status;
                case "collect obelisk":
                    return Instruction.Collect;
                case "leave":
                case "dismiss":
                case "go home":
                case "you're dismissed":
                    return Instruction.Leave;
                case "help":
                case "orders":
                case "commands":
                    return Instruction.Help;
                default:
                    return Instruction.None;
            }
        }

        private static bool Starts(string words, string name)
        {
            return !String.IsNullOrEmpty(name) && words.Length > name.Length &&
                words.StartsWith(name, StringComparison.OrdinalIgnoreCase) &&
                (words[name.Length] == ' ' || words[name.Length] == ',' || words[name.Length] == ':');
        }

        private static int Address(string words, string name)
        {
            if (String.IsNullOrEmpty(name))
                return 0;
            if (Starts(words, name))
                return name.Length;
            int first = name.IndexOf(' ');
            return first > 0 && Starts(words, name.Substring(0, first)) ? first : 0;
        }

        // Both native command handlers call this only on a player's validated chat packet.
        // NPC replies and system notifications never pass through the command interpreter.
        internal static void Chat(Party group, Mobile from, Mobile to, string text)
        {
            Listen(group, from, to, text, null);
        }

        internal static bool Spoken(SpeechEventArgs e)
        {
            if (Seats.Count == 0 || e.Handled || e.Blocked || e.Claimed ||
                (e.Type != MessageType.Regular && e.Type != MessageType.Whisper))
                return false;
            return Listen(Party.Get(e.Mobile), e.Mobile, null, e.Speech, e);
        }

        private static bool Listen(Party group, Mobile from, Mobile to, string text, SpeechEventArgs speech)
        {
            if (Seats.Count == 0 || group == null || from == null || from.AccessLevel != AccessLevel.Player ||
                World.Saving || World.Loading || ResidentRegistry.Paused || !Present(from) ||
                Party.Get(from) != group || !group.Contains(from) || String.IsNullOrEmpty(text) || text.Length > 128)
                return false;

            string words = text.Trim().TrimEnd('!', '.', '?').TrimEnd();
            List<CompanionParty> mine = new List<CompanionParty>();
            int longest = 0;
            CompanionParty named = null;
            bool ambiguous = false;
            for (int i = 0; i < group.Count; ++i)
            {
                Mobile actor = group[i].Mobile;
                if (to != null && to != actor)
                    continue;

                CompanionParty seat;
                if (!Seats.TryGetValue(actor, out seat) || !seat.m_Joined || seat.m_Group != group || seat.m_Owner != from)
                    continue;

                // The manifest may retain a slot number. Never reinterpret a number in public chat.
                if (to != null)
                {
                    string prefix = (i + 1).ToString(System.Globalization.CultureInfo.InvariantCulture) + " ";
                    if (words.StartsWith(prefix, StringComparison.Ordinal))
                        words = words.Substring(prefix.Length).TrimStart();
                }

                mine.Add(seat);
                int length = Address(words, actor.Name);
                if (length > longest)
                {
                    longest = length;
                    named = seat;
                    ambiguous = false;
                }
                else if (length > 0 && length == longest)
                    ambiguous = true;
            }
            if (mine.Count == 0 || (words.Length > 0 && Char.IsDigit(words[0])))
                return false;

            bool addressed = to != null;
            if (Starts(words, "all"))
            {
                addressed = false;
                words = words.Substring(3);
            }
            else if (named != null)
            {
                if (ambiguous)
                    return false;
                mine.Clear();
                mine.Add(named);
                addressed = true;
                words = words.Substring(longest);
            }
            else if (speech != null)
                return false;

            Instruction order = Parse(words.TrimStart(' ', ',', ':'));
            if (order == Instruction.None)
                return false;

            if (order == Instruction.Collect)
            {
                if (!addressed || mine.Count != 1 || !mine[0].BeginCollection(from, speech))
                    return false;
                if (speech != null)
                    speech.ClaimResponse();
                return true;
            }

            if (order == Instruction.Attack)
            {
                bool selected = Focus.Begin(mine, from, speech, to != null);
                if (selected && speech != null)
                    speech.ClaimResponse();
                return selected;
            }

            List<CompanionParty> helpers = order == Instruction.Heal ? new List<CompanionParty>() : null;
            // Record each order but let just one member give an identical answer.
            bool replied = false;
            bool heard = false;
            foreach (CompanionParty seat in mine)
            {
                if (!seat.Current() || !seat.m_Joined)
                    continue;
                int range = speech == null ? 14 : speech.Type == MessageType.Whisper ? 1 : 15;
                if ((speech != null || (order != Instruction.Leave && order != Instruction.Status && order != Instruction.Help)) &&
                    (!ActorRoutine.Perceives(seat.m_Body, from, range) || !from.CanSee(seat.m_Body)))
                    continue;

                if (speech != null && !heard)
                    speech.ClaimResponse();
                heard = true;
                if (helpers != null)
                    helpers.Add(seat);
                else
                    seat.Instruct(order, speech, to != null, ref replied);
                if (order == Instruction.Help)
                    break;
            }
            if (helpers != null && heard)
                RequestCare(helpers, speech != null ? "spoken" : to != null ? "private" : "party");
            return heard;
        }

        private string Status()
        {
            BaseCreature hire = m_Body as BaseCreature;
            int wraps = hire != null && m_Contract is HenchmanItem ? hire.Hunger :
                m_Body.Backpack == null ? 0 : m_Body.Backpack.GetAmount(typeof(Bandage));
            string action = hire != null && !hire.IsOfflineDouble ? hire.ControlOrder.ToString() :
                m_OrderedFoe != null ? "Attacking" : m_PostMap != null ? "Holding position" :
                m_Passage != null ? "Heading for the crossing" : m_Rejoin != null ? "Finding a way back" :
                m_Body.Map != m_Owner.Map ? "Waiting for a crossing" : m_Regroup ? "Regrouping" : "Following";
            return String.Format("HP {0}/{1}, mana {2}/{3}, {4} bandages. {5}. {6}.",
                m_Body.Hits, m_Body.HitsMax, m_Body.Mana, m_Body.ManaMax, wraps, action, m_Stance);
        }

        private void Reply(string message, bool spoken, bool direct)
        {
            if (spoken)
                m_Body.PrivateOverheadMessage(MessageType.Regular, m_Body.SpeechHue, false, message, m_Owner.NetState);
            else if (direct)
                m_Owner.Send(new PartyTextMessage(false, m_Body, message));
            else
                m_Group.SendPublicMessage(m_Body, message);
        }

        // Native speech has already reached BaseAI. Do not roll loyalty twice or replace a pet target.
        private static bool NativeMovement(BaseCreature body, SpeechEventArgs speech)
        {
            if (speech == null || speech.Keywords == null || body.AIObject == null)
                return false;

            foreach (int word in speech.Keywords)
            {
                if (word == 0x164 || word == 0x165 || word == 0x167 || word == 0x16C || word == 0x170)
                    return true;
                if ((word == 0x155 || word == 0x15A || word == 0x161 || word == 0x163 || word == 0x16F) &&
                    body.AIObject.WasNamed(speech.Speech))
                    return true;
            }
            return false;
        }

        private void Instruct(Instruction order, SpeechEventArgs speech, bool direct, ref bool replied)
        {
            string channel = speech != null ? "spoken" : direct ? "private" : "party";
            BaseCreature hire = m_Body is CharacterClone ? null : m_Body as BaseCreature;
            LocalTalk.Interrupt(m_Body);
            string answer;
            switch (order)
            {
                case Instruction.Aggressive:
                case Instruction.Defensive:
                case Instruction.Passive:
                    SetStance(order, speech, channel, ref replied);
                    return;
                case Instruction.Help:
                    answer = m_Body is CharacterClone ?
                        "Try follow, stay, come, attack, heal, cure, defensive, passive, status or leave. I only help with your fights." :
                        "Try follow, stay, come, attack, heal, cure, aggressive, defensive, passive, status or leave. Say my name or all, or use party chat.";
                    if (m_Profile != null && m_Leader == m_Owner)
                        answer += " Name one companion to collect obelisk.";
                    break;
                case Instruction.Status:
                    answer = Status();
                    break;
                case Instruction.Leave:
                    answer = hire == null ? "I'll head back. Good hunting!" : "I'll leave the party. Our agreement still stands.";
                    break;
                default:
                    if (hire != null)
                    {
                        if (NativeMovement(hire, speech))
                        {
                            if (hire.ControlOrder != OrderType.Attack)
                            {
                                DropPick();
                                EndAttack();
                            }
                            return;
                        }
                        if (!hire.Commandable || hire.AIObject == null || !hire.InRange(m_Owner, 14) ||
                            hire.ControlOrder == OrderType.Release || hire.ControlOrder == OrderType.Transfer ||
                            !hire.CheckControlChance(m_Owner))
                            return;
                        hire.ControlTarget = order == Instruction.Follow ? m_Owner : null;
                        hire.ControlOrder = order == Instruction.Follow ? OrderType.Follow :
                            order == Instruction.Stay ? OrderType.Stay : OrderType.Come;
                    }
                    else
                    {
                        m_PostMap = order == Instruction.Stay ? m_Body.Map : null;
                        m_Post = m_Body.Location;
                        m_Regroup = order == Instruction.Come;
                        m_RallyMap = null;
                    }
                    if (order == Instruction.Stay)
                        ForgetPassage();
                    m_HelpUntil = DateTime.MinValue;
                    m_RegroupUntil = order == Instruction.Come ? DateTime.UtcNow.AddSeconds(15) : DateTime.MinValue;
                    DropPick();
                    m_Confirm = null;
                    EndAttack();
                    answer = order == Instruction.Stay ? "I'll hold here." :
                        order == Instruction.Come ? "On my way." : "Right behind you.";
                    break;
            }
            bool individual = order == Instruction.Status || order == Instruction.Leave;
            Answer(channel, order.ToString(), !replied || individual ? answer : null);
            replied = true;
            if (order == Instruction.Leave)
                Withdraw();
        }

        // A single directed use, scoped to this membership, connection and physical item.
        private Item m_Collecting;

        private bool BeginCollection(Mobile from, SpeechEventArgs speech)
        {
            int range = speech != null && speech.Type == MessageType.Whisper ? 1 : 4;
            if (EtherLeader() != from || !CanDirect(from, range))
                return false;
            if (from.Target != null)
                from.SendMessage("Finish your other target first.");
            else
            {
                from.Target = new CollectionTarget(this, from);
                from.Target.BeginTimeout(from, TimeSpan.FromSeconds(30));
                from.SendMessage("Choose the spare Obelisk Tip on a corpse or the filled pedestal for {0}.", m_Body.Name);
            }
            return true;
        }

        private sealed class CollectionTarget : Target
        {
            private readonly CompanionParty m_Seat;
            private readonly NetState m_Connection;
            private readonly Map m_Map;
            private readonly DateTime m_Expires = DateTime.UtcNow.AddSeconds(30);

            internal CollectionTarget(CompanionParty seat, Mobile leader) : base(2, false, TargetFlags.None)
            {
                m_Seat = seat;
                m_Connection = leader.NetState;
                m_Map = leader.Map;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (from != m_Seat.m_Leader || from.NetState != m_Connection || from.Map != m_Map ||
                    DateTime.UtcNow >= m_Expires)
                    return;
                if (m_Seat.Collect(from, targeted as Item))
                    from.SendMessage("{0} collected that piece.", m_Seat.m_Body.Name);
                else
                    from.SendMessage("Both of you must be close and able to use it. Complete that step first.");
            }
        }

        private static bool HasElement(ObeliskTip tip, int kind)
        {
            return tip != null && (kind == 1 && tip.HasAir > 0 || kind == 2 && tip.HasFire > 0 ||
                kind == 3 && tip.HasEarth > 0 || kind == 4 && tip.HasWater > 0);
        }

        private static bool Spare(PlayerMobile leader, ResidentMobile body, Item item)
        {
            if (body.SkillEther != 0 || body.StatCap > 250 || body.Backpack == null ||
                item == null || item.Deleted || item.InSecureTrade || item.Map != body.Map ||
                CloneThings.IsReplica(item))
                return false;
            ObeliskTip theirs = PersonalTip(leader);
            bool titan = leader.StatCap >= 300;
            if (item is ObeliskOnCorpse)
            {
                Corpse corpse = item.Parent as Corpse;
                return (titan || theirs != null) && corpse != null && !corpse.Deleted && corpse.Parent == null &&
                    !corpse.IsCriminalAction(leader) && !corpse.IsCriminalAction(body) &&
                    corpse.CanLoot(leader, item) && corpse.CanLoot(body, item) &&
                    body.Backpack.FindItemByType(typeof(ObeliskTip)) == null;
            }
            AddonComponent part = item as AddonComponent;
            PaganBase pedestal = part == null ? null : part.Addon as PaganBase;
            if (pedestal == null || pedestal.Deleted || pedestal.Map != body.Map ||
                !pedestal.Components.Contains(part) || pedestal.ItemType < 1 || pedestal.ItemType > 4 ||
                !leader.InRange(pedestal, 2) || !body.InRange(pedestal, 2))
                return false;
            ObeliskTip mine = PersonalTip(body);
            return mine != null && !HasElement(mine, pedestal.ItemType) &&
                (titan || HasElement(theirs, pedestal.ItemType));
        }

        private static bool CanReachPiece(Mobile actor, Item piece)
        {
            return actor.InRange(piece.GetWorldLocation(), 2) && actor.CanSee(piece) && actor.InLOS(piece) &&
                piece.IsAccessibleTo(actor) && piece.CheckItemUse(actor, piece);
        }

        private bool Collect(Mobile from, Item piece)
        {
            PlayerMobile leader = EtherLeader();
            ResidentMobile body = m_Body as ResidentMobile;
            if (leader == null || leader != from || body == null || !CanDirect(from, 4) || m_Collecting != null ||
                !Spare(leader, body, piece) || !CanReachPiece(leader, piece) || !CanReachPiece(body, piece))
                return false;
            m_Collecting = piece;
            try
            {
                body.Use(piece);
                return piece.Deleted && PersonalTip(body) != null;
            }
            finally { m_Collecting = null; }
        }

        internal static bool DirectedCollection(ResidentMobile body, Item piece)
        {
            CompanionParty seat;
            return piece != null && Seats.TryGetValue(body, out seat) && seat.m_Collecting == piece &&
                seat.EtherLeader() != null && seat.CanDirect(seat.m_Leader, 4) &&
                Spare((PlayerMobile)seat.m_Leader, body, piece);
        }
    }
}
