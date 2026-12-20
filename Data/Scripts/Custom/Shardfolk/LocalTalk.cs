using System;
using System.Collections.Generic;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    // Only the final, unclaimed utterance may start one exchange. Authored
    // answers are private to the questioner and never execute a game command.
    internal static class LocalTalk
    {
        internal enum Topic { None, Place, Work, Day, Memory, Local, News, Study }
        internal enum Voice
        {
            None, Resident, Tavern, Patron, Shop, Teacher, Healer, Guard, Herald, Trainer, Bank,
            Official, Courier, Story, Citizen, Traveler, EnRoute, Animal, Hostile
        }

        private sealed class Pause
        {
            internal Mobile Visitor, Actor;
            internal DateTime Until;
        }

        private static readonly List<Pause> Recent = new List<Pause>();
        internal static event Action<Mobile, Mobile, string> Observed;

        public static void Initialize()
        {
            EventSink.SpeechResolved += Heard;
        }

        internal static Topic Question(string text)
        {
            if (String.IsNullOrEmpty(text))
                return Topic.None;
            switch (text.Trim().ToLowerInvariant())
            {
                case "where are we?": return Topic.Place;
                case "what do you do?": return Topic.Work;
                case "how is your day?":
                case "how's your day?": return Topic.Day;
                case "do you remember me?": return Topic.Memory;
                case "what's it like here?":
                case "what is it like here?": return Topic.Local;
                case "what have you seen?": return Topic.News;
                case "how did you learn?": return Topic.Study;
            }
            return Topic.None;
        }

        private static bool Traveler(Mobile actor)
        {
            return actor is Adventurers || actor is AdventurerNorth || actor is AdventurerSouth ||
                actor is AdventurerEast || actor is AdventurerWest;
        }

        internal static Voice Identify(Mobile actor)
        {
            long binding;
            Capability roles = WorldActors.Resolve(actor, out binding);
            if (binding == 0 || (roles & (Capability.Contract | Capability.Clone | Capability.Summon |
                Capability.Controlled | Capability.Familiar | Capability.PlayerShop)) != 0)
                return Voice.None;
            if (actor is ResidentMobile)
                return Voice.Resident;

            BaseCreature c = actor as BaseCreature;
            if (c == null || c is PlayerBarkeeper || c is HouseVisitor || c is EpicPet || c is DragonRider || c is Humanoid)
                return Voice.None;

            if (c is TownGuards)
                return Voice.Guard;
            if (c is BaseHealer)
                return Voice.Healer;
            if (c is Banker)
                return Voice.Bank;
            if (c is TownHerald)
                return Voice.Herald;
            if (c is CityManager)
                return Voice.Official;
            if (c is AnimalTrainer)
                return Voice.Trainer;
            if (c is Courier)
                return Voice.Courier;
            if (c is XmlQuestNPC || c is EpicCharacter || c is Xardok || c is BaseNPC ||
                c is TimeLord || c is GodOfLegends || c is ShardGreeter)
                return Voice.Story;
            if (Waypoint.GatheringHost(c))
                return c is BaseVendor ? Voice.Tavern : Voice.Patron;
            if (c is WonderousDealer || c is LegendaryDealer || c is PowerDealer ||
                c is ExaltedDealer || c is MythicalDealer)
                return Voice.Teacher;
            if ((roles & Capability.Trade) != 0)
                return Voice.Shop;
            if (Traveler(c))
                return c.CurrentWayPoint != null ? Voice.EnRoute : Voice.Traveler;
            if (CivicWalk.Neighbor(c))
                return c.CurrentWayPoint != null ? Voice.EnRoute : Voice.Citizen;
            if (c.AlwaysMurderer || c.FightMode == FightMode.Closest || c.FightMode == FightMode.Strongest ||
                c.FightMode == FightMode.Weakest || c.FightMode == FightMode.Good)
                return Voice.Hostile;
            if (c.Body.IsAnimal || c.AI == AIType.AI_Animal)
                return Voice.Animal;
            if (c.Body.IsHuman && (roles & Capability.Teacher) != 0)
                return Voice.Teacher;
            if (c.Body.IsHuman && (c is BasePerson || c is BaseVendor))
                return Voice.Story;
            return Voice.None;
        }

        private static string Work(Voice role, ResidentRecord person)
        {
            switch (role)
            {
                case Voice.Resident: return Neighborhood.Interest(person);
                case Voice.Tavern: return "I keep the place running. Travelers are always looking for company.";
                case Voice.Patron: return "Mostly I listen. A tavern is a good place to pick up stories.";
                case Voice.Shop: return "I mind the shop. If you want to see today's stock, ask to buy.";
                case Voice.Teacher: return "There's much to learn. First tell me what you've been practicing.";
                case Voice.Healer: return "I tend to those who come to me in need.";
                case Voice.Guard: return "I'm on watch. I'll keep my eyes on the street.";
                case Voice.Herald: return "I carry the news. There's always another tale to tell.";
                case Voice.Trainer: return "I look after animals. What have you brought me?";
                case Voice.Bank: return "I keep accounts. Yours are between you and the bank.";
                case Voice.Official: return "I deal in the deeds a city needs.";
                case Voice.Courier: return "I carry messages. Choose Talk if you'd like to hear about deliveries.";
                case Voice.Story: return "Give me a moment. Some stories take a little telling.";
                case Voice.Citizen: return "I keep an ear out for rumors. Ask me through Talk.";
                case Voice.Traveler: return "I travel. The next stretch of road might take me anywhere.";
                case Voice.EnRoute: return "I've a path to follow. Walk with me if you like.";
            }
            return null;
        }

        internal static string Reply(Mobile actor, Mobile listener, Voice role, Topic topic, DateTime utc)
        {
            if (role == Voice.None || topic == Topic.None)
                return null;
            if (role == Voice.Animal)
                return "*looks up at the sound of your voice*";
            if (role == Voice.Hostile)
                return "*watches you warily*";
            ResidentMobile resident = actor as ResidentMobile;
            ResidentRecord person = ResidentRegistry.ActiveProfile(resident);
            if (role == Voice.Resident && person == null)
                return null;

            switch (topic)
            {
                case Topic.Memory:
                    if (resident != null)
                        return Acquaintance.Recall(resident, listener, utc) ?? "I don't recall us speaking before.";
                    return "Remind me where we met.";
                case Topic.Place:
                    return "We're in " + Locality.Label(actor.Map, actor.Location) + ".";
                case Topic.News:
                    string report = person == null ? null : Neighborhood.LastVisit(actor, person, utc);
                    return report ?? Locality.Here(actor).Voice;
                case Topic.Local:
                    return Locality.Here(actor).Voice;
                case Topic.Day:
                    if (person != null)
                    {
                        int period;
                        switch (DailyLife.Current(person, out period))
                        {
                            case DailyLife.Shift.Night: return "It's my time to rest. Can we talk later?";
                            case DailyLife.Shift.Lunch: return "I'm taking a little time for myself before I get back to work.";
                            case DailyLife.Shift.Evening: return "My workday's over. I'm glad of a bit of company.";
                        }
                    }
                    return Work(role, person);
                case Topic.Study:
                    BaseCreature teacher = actor as BaseCreature;
                    if (teacher != null && teacher.CanTeach)
                        return "Practice comes first. Look at my training options to see what I can teach.";
                    return "A little practice every day does more than one long lesson.";
                default:
                    return Work(role, person);
            }
        }

        internal static bool Eligible(Mobile visitor, Mobile actor, int range)
        {
            if (ResidentRegistry.Paused || World.Loading || World.Saving ||
                !ResidentRegistry.IsHumanOnline(visitor) || visitor.Hidden || !visitor.Alive ||
                visitor.Squelched || visitor.Warmode || visitor.Combatant != null ||
                actor == null || actor.Deleted || actor.Hidden || actor.Squelched || actor.Warmode ||
                actor.Frozen || actor.Paralyzed || !actor.Alive || actor.Combatant != null ||
                actor.Spell != null || actor.Target != null || actor.Holding != null ||
                actor.Region != visitor.Region || !ActorRoutine.Perceives(visitor, actor, range) ||
                !ActorRoutine.Perceives(actor, visitor, range) || Locality.Here(actor).Voice == null ||
                !RoadGraph.PublicFloor(actor.Map, actor.Location) || !RoadGraph.PublicFloor(visitor.Map, visitor.Location) ||
                TurnBasedCombatBridge.IsParticipant(actor) || TurnBasedCombatBridge.IsParticipant(visitor))
                return false;
            BaseCreature creature = actor as BaseCreature;
            return creature == null || (!creature.BardPacified && !creature.BardProvoked);
        }

        internal static Mobile Addressed(Mobile visitor, string name, int range)
        {
            Mobile speaker = null;
            int seen = 0;
            IPooledEnumerable near = visitor.GetMobilesInRange(range);
            try
            {
                foreach (Mobile m in near)
                {
                    if (++seen > 128)
                        return null;
                    if (m == visitor || !String.Equals(name, m.Name, StringComparison.OrdinalIgnoreCase) ||
                        !ActorRoutine.Perceives(visitor, m, range))
                        continue;
                    if (speaker != null)
                        return null;
                    speaker = m;
                }
            }
            finally
            {
                near.Free();
            }
            return speaker;
        }

        internal static void Sweep(DateTime utc)
        {
            for (int i = Recent.Count - 1; i >= 0; --i)
                if (Recent[i].Until <= utc || Recent[i].Actor.Deleted || Recent[i].Visitor.Deleted)
                    Recent.RemoveAt(i);
        }

        internal static Topic Parse(SpeechEventArgs e, out string name)
        {
            name = null;
            if (e.Claimed || e.Handled || e.Blocked ||
                (e.Type != MessageType.Regular && e.Type != MessageType.Whisper) ||
                String.IsNullOrEmpty(e.Speech) || e.Speech.Length > 120 ||
                (e.Keywords != null && e.Keywords.Length > 0))
                return Topic.None;
            int cut = e.Speech.IndexOf(',');
            if (cut < 1 || cut > 60)
                return Topic.None;
            Topic topic = Question(e.Speech.Substring(cut + 1));
            if (topic == Topic.None)
                return Topic.None;
            name = e.Speech.Substring(0, cut).Trim();
            return name.Length == 0 ? Topic.None : topic;
        }

        private static void Heard(SpeechEventArgs e)
        {
            if (ResidentRegistry.Paused || !ResidentRegistry.IsHumanOnline(e.Mobile))
                return;
            string name;
            Topic topic = Parse(e, out name);
            if (topic == Topic.None)
                return;

            int range = e.Type == MessageType.Whisper ? 1 : 6;
            Mobile visitor = e.Mobile;
            DateTime now = DateTime.UtcNow;
            if (Recent.Count >= 128 || Recent.Exists(x => x.Visitor == visitor && x.Until > now))
                return;
            Mobile actor = Addressed(visitor, name, range);
            if (actor == null || Recent.Exists(x => x.Actor == actor && x.Until > now))
                return;
            Voice voice = Identify(actor);
            if (voice == Voice.None || !Eligible(visitor, actor, range))
                return;
            string reply = Reply(actor, visitor, voice, topic, now);
            if (String.IsNullOrEmpty(reply) || reply.Length > 120)
                return;

            Pause pause = new Pause();
            pause.Actor = actor;
            pause.Visitor = visitor;
            pause.Until = now.AddSeconds(6);
            Recent.Add(pause);
            e.ClaimResponse();
            bool gesture = voice == Voice.Animal || voice == Voice.Hostile;
            actor.PrivateOverheadMessage(gesture ? MessageType.Emote : MessageType.Regular,
                gesture ? actor.EmoteHue : actor.SpeechHue, false, reply, visitor.NetState);
            if (voice == Voice.Resident)
                Acquaintance.Spoke((ResidentMobile)actor, visitor, now);
            Action<Mobile, Mobile, string> sink = Observed;
            if (sink != null)
                sink(visitor, actor, voice + "/" + topic);
        }
    }
}
