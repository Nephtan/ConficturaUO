using System;
using System.Collections.Generic;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    // Only the final, unclaimed utterance may start one exchange. Delivering
    // a reply never submits another command or speech event.
    internal static partial class LocalTalk
    {
        internal enum Topic { None, Place, Work, Day, Memory, Local, News, Study, Greeting, Thanks, Farewell, Trade, Origin, Banking, Shopping, Healer, Forge, Anvil, Supplies,
            Joy, Sound, Taste, Rest, Journey, Craft, Song, Company, Season, Wish, Scent, Tale, Why, Performance }
        internal enum Voice
        {
            None, Resident, Tavern, Patron, Shop, Teacher, Healer, Guard, Herald, Trainer, Bank,
            Official, Courier, Story, Citizen, Artisan, Traveler, EnRoute, Animal, Hostile, Double, Henchman
        }

        private sealed class Pause
        {
            internal Mobile Visitor, Actor;
            internal DateTime Until, RoomUntil;
            internal Topic Answer;
            internal NetState Listener;
            internal Region Area;
            internal long Generation;
            internal bool Followed, Hinted;
        }

        private static readonly List<Pause> Recent = new List<Pause>();
        internal static event Action<Mobile, Mobile, string> Observed;

        public static void Initialize()
        {
            ConfigureTalk();
            EventSink.SpeechResolved += Heard;
            EventSink.Disconnected += Disconnected;
            EventSink.AggressiveAction += Contact;
            Mobile.WorldPresenceChanged += Interrupt;
        }

        internal static Topic Question(string text)
        {
            if (String.IsNullOrEmpty(text))
                return Topic.None;
            string words = text.Trim().ToLowerInvariant();
            switch (words)
            {
                case "play a song":
                case "play a song?":
                case "play a song.":
                case "can you play a song?": return Topic.Performance;
                case "supplies?":
                case "what supplies do i need?": return Topic.Supplies;
                case "where are we?": return Topic.Place;
                case "where can i shop?": return Topic.Shopping;
                case "where can i keep my gold?": return Topic.Banking;
                case "where is a healer?": return Topic.Healer;
                case "where is a forge?": return Topic.Forge;
                case "where is an anvil?": return Topic.Anvil;
                case "where are you from?":
                case "where do you live?":
                case "where is home?":
                case "where's home?": return Topic.Origin;
                case "how is business?":
                case "how's business?":
                case "are you trading?": return Topic.Trade;
                case "what is your trade?":
                case "what do you do?": return Topic.Work;
                case "how is your day?":
                case "how's your day?": return Topic.Day;
                case "have we met?":
                case "do you remember me?": return Topic.Memory;
                case "what's it like here?":
                case "what is it like here?": return Topic.Local;
                case "what have you seen?": return Topic.News;
                case "who taught you?":
                case "how did you learn?": return Topic.Study;
            }
            Topic interest = Interest(words);
            if (interest != Topic.None)
                return interest;
            if (words.EndsWith("!") || words.EndsWith("."))
                words = words.Substring(0, words.Length - 1).TrimEnd();
            switch (words)
            {
                case "hey":
                case "gm":
                case "good morning":
                case "good afternoon":
                case "good evening":
                case "hai":
                case "hiya":
                case "heya":
                case "howdy":
                case "ahoy":
                case "hi":
                case "hello":
                case "hail":
                case "well met":
                case "greetings":
                case "good day": return Topic.Greeting;
                case "thank":
                case "ty":
                case "thx":
                case "thanks":
                case "thank you":
                case "many thanks": return Topic.Thanks;
                case "bye":
                case "cya":
                case "later":
                case "gn":
                case "good night":
                case "goodbye":
                case "farewell":
                case "safe travels": return Topic.Farewell;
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
            if (c == null || c is PlayerBarkeeper || c is HouseVisitor || c is EpicPet ||
                c is Warriors || c is DragonRider || c is Humanoid)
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
            if (c is Citizens && c.Body.IsHuman && Occupation(c) != null)
                return Voice.Artisan;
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

        // A training display and a working tradesperson already act through
        // their own OnThink. Speaking to them must leave that routine in charge.
        internal static string Occupation(Mobile actor)
        {
            if (actor is TradesmanAlchemist)
                return "I'm an alchemist. Most of my time goes into measuring and mixing.";
            if (actor is TradesmanBard)
                return "I make music. A good tune will get a whole room singing.";
            if (actor is TradesmanButcher)
                return "I'm a butcher. Even a quiet morning takes some preparation.";
            if (actor is TradesmanCook)
                return "I'm a cook. I like a table with a little room for one more.";
            if (actor is TradesmanLeather)
                return "I work with hides. Each one takes a little different handling.";
            if (actor is TradesmanLogger)
                return "I cut timber. A straight trunk makes good boards.";
            if (actor is TradesmanLumber)
                return "I work with timber. I like to see what a carpenter makes of it.";
            if (actor is TradesmanMiner)
                return "I dig for ore. I'm always hoping for a promising vein.";
            if (actor is TradesmanSmelter)
                return "I smelt ore. I know the heat of a furnace well.";
            if (actor is TradesmanSmith)
                return "I'm a smith. The sound of a hammer carries a long way.";
            if (actor is TrainingBow)
                return "I'm here to practice archery.";
            if (actor is TrainingFishing)
                return "I'm learning to fish. It takes quite a bit of patience.";
            if (actor is TrainingMagery)
                return "I'm practicing magic. I go through a great many reagents.";
            if (actor is TrainingSingle)
                return "I'm here for a little practice. Every day helps.";
            if (actor is TrainingSpirits)
                return "I spend time in quiet contemplation.";
            return null;
        }

        internal static string Profession(ResidentRecord person)
        {
            switch (person.Job)
            {
                case "Miner": return FieldWork.Logger(person) ? "I'm a woodcutter." : "I'm a miner.";
                case "Builder": return "I'm a builder.";
                case "Merchant": return "I'm a merchant.";
                case "Mage": return "I study magic.";
                case "Adventurer": return "I'm an adventurer.";
                case "Socialite": return "I bring people together.";
                case "Crafter":
                    switch (person.Trade)
                    {
                        case "Bowcraft": return "I'm a bowyer.";
                        case "Tailoring": return "I'm a tailor.";
                        case "Blacksmith": return "I'm a smith.";
                        case "Tinkering": return "I'm a tinker.";
                        case "Carpentry": return "I'm a carpenter.";
                        default: return "I work with my hands.";
                    }
                default: return null;
            }
        }

        private static readonly string[] PatronReplies =
        {
            "I listen. A story gets better every time somebody tells it over supper.",
            "I keep the bench warm and the keeper in business.",
            "I trade stories. I'll spare you the one about the singing mule.",
            "I'm here for the company. I can eat alone at home.",
            "I try to work out which of the travelers is telling the truth.",
            "I like a seat by the door. You hear the news before anyone else.",
            "I come for the songs. Give me a good chorus and I'll stay all evening.",
            "I play a little dice. Better ask somebody else how to win.",
            "I listen for news of the roads. Somebody here always has an opinion.",
            "I swap tall tales for a laugh. A fair trade, I think.",
            "I come to hear the sailors talk. Every fish gets bigger by the telling."
        };

        private static readonly string[] TravelerReplies =
        {
            "I travel light. Even a copper feels heavy after a long climb.",
            "I explore old roads. The ones that disappear on the map are my favorites.",
            "I like to find my way by the stars. Clouds make for an early night.",
            "I travel for the view. One more hill, I always tell myself.",
            "I look for ruins. A crooked line of stones is sometimes an old wall.",
            "I wander. A crossroads and a little daylight are all I need.",
            "I'm an adventurer. I mark the wells on my map before anything else.",
            "I like to follow rivers. Sooner or later there's a crossing.",
            "I explore caves. I count my steps between turns.",
            "I walk the back roads. There's more time to notice things.",
            "I travel from town to town. I ask about the bridges before I set out."
        };

        private static readonly string[] PatronDay =
        {
            "Good so far. I'm waiting to find out how the story ends.",
            "Comfortable. I've no plans to give up my seat just yet.",
            "I've almost forgotten the tune. A very good day indeed.",
            "Better for having someone to talk to. How's yours?",
            "I've heard both sides and I still can't decide who to believe.",
            "Quite pleasant. I like watching the world go by.",
            "I'm in the mood for a song. Do you know a good one?",
            "My luck's bound to turn. At least that's what I keep telling myself.",
            "I'm still deciding which road I'd take if I set out tomorrow.",
            "Good, though I could use a new tale to tell.",
            "Fine. I'm trying to picture a fish the size of a ship."
        };

        private static readonly string[] TravelerDay =
        {
            "Easy enough. I'm glad I left the heavy things behind.",
            "A little puzzled. I wish the folk who drew maps marked the forks more clearly.",
            "I'm looking forward to a clear night.",
            "My feet are tired. My eyes could go another mile.",
            "I'm wondering who lived here long before us.",
            "I'm in no hurry to choose my next turning.",
            "Well enough. I like to plan the next stretch while I rest.",
            "I'm happy as long as I can hear running water now and then.",
            "I've been trying to remember a turn I forgot to mark.",
            "Quiet. That's how I like it.",
            "I'm planning my next crossing. I'd welcome a bit of advice."
        };

        private static readonly string[] PatronTrade =
        {
            "Only stories. My coin is for supper.",
            "No goods to offer. I'm here for the company.",
            "I'd swap a joke for a better one. Nothing for sale, though.",
            "No, I'm a customer too.",
            "Just a bit of gossip, if you count that."
        };

        private static readonly string[] TravelerTrade =
        {
            "No, I carry only what I need.",
            "Nothing for sale. I need the room in my pack.",
            "I'm keeping my supplies for the road.",
            "No wares today. I could use directions, though.",
            "I'd trade tales of the road, but I've no goods to sell."
        };

        // Stable per speaker across saves. Neighboring actors can share a job
        // without giving an identical account of it or affecting the world RNG.
        private static string PersonalReply(Mobile actor, string[] choices)
        {
            int identity = actor == null ? 0 : (int)actor.Serial;
            return choices[(identity & Int32.MaxValue) % choices.Length];
        }

        private static string Work(Voice role, ResidentRecord person, Mobile actor)
        {
            switch (role)
            {
                case Voice.Resident: return Profession(person) + " " + Neighborhood.Interest(person);
                case Voice.Tavern: return "I keep the place running. Travelers are always looking for company.";
                case Voice.Patron: return PersonalReply(actor, PatronReplies);
                case Voice.Shop: return "I mind the shop. I like to know what people need before they ask.";
                case Voice.Teacher: return "There's much to learn. First tell me what you've been practicing.";
                case Voice.Healer: return "I tend to those who come to me in need.";
                case Voice.Guard: return "I'm on watch. I'll keep my eyes on the street.";
                case Voice.Herald: return "I carry the news. There's always another tale to tell.";
                case Voice.Trainer: return "I look after animals. What have you brought me?";
                case Voice.Bank: return "I keep accounts. Mind who can hear me when you ask for your balance.";
                case Voice.Official: return "I deal in the deeds a city needs.";
                case Voice.Courier: return "I carry messages. Choose Talk if you'd like to hear about deliveries.";
                case Voice.Story: return "Give me a moment. Some stories take a little telling.";
                case Voice.Artisan: return Occupation(actor);
                case Voice.Citizen:
                    Citizens citizen = actor as Citizens;
                    if (citizen != null && citizen.CitizenService != 0 && !String.IsNullOrEmpty(citizen.CitizenPhrase))
                        return "I've got something to offer. Choose Talk and I'll explain.";
                    return "I keep an ear out for rumors. Ask me through Talk.";
                case Voice.Traveler: return PersonalReply(actor, TravelerReplies);
                case Voice.EnRoute: return "I've a path to follow. Walk with me if you like.";
            }
            return null;
        }

        internal static bool LessonAvailable(BaseCreature teacher, Mobile pupil)
        {
            if (teacher == null || !teacher.CanTeach || pupil == null || !pupil.Alive ||
                pupil.Kills >= 1 || pupil.Criminal)
                return false;

            // Check the same menu threshold and the non-granting quote path. Do not
            // install or replace a pending lesson when answering a question.
            Skills skills = teacher.Skills;
            for (int i = 0; i < skills.Length && i < pupil.Skills.Length; ++i)
            {
                Skill skill = skills[i];
                int points = 0;
                if (skill != null && skill.Base >= 60.0 &&
                    teacher.CheckTeachSkills(skill.SkillName, pupil, 0, ref points, false) ==
                        BaseCreature.TeachResult.Success && points > 0)
                    return true;
            }
            return false;
        }

        // These are preferences, not claims about a visit, purchase or completed job.
        internal static string WorkingDay(ResidentRecord person, DailyLife.Shift shift)
        {
            bool early = shift == DailyLife.Shift.Early;
            switch (person.Job)
            {
                case "Miner":
                    if (FieldWork.Logger(person))
                        return early ? "I'm looking for straight timber today. Do you know a good stand?" :
                            "I've been asking around to see who needs logs.";
                    return early ? "Give me a sharp pick and a patch of bare rock and I'm happy." :
                        "I could go for a wash. I can almost taste the dust.";
                case "Builder":
                    return early ? "I'm thinking about windows. I like a kitchen that catches the morning light." :
                        "I'm ready for a seat by the fire. I always plan the hearth first.";
                case "Merchant":
                    return early ? "I'm wondering what will sell today. What would catch your eye?" :
                        "This is when I start thinking about tomorrow's prices.";
                case "Mage":
                    return early ? "I like to study early, while I can still keep the words straight." :
                        "I'd welcome a little conversation. Spellbooks make poor company.";
                case "Adventurer":
                    return early ? "I'm itching to get out on the road. Where would you go?" :
                        "I'm thinking about supper. Even a hard biscuit sounds good by now.";
                case "Socialite":
                    return early ? "I'm hoping to hear a good story today. Have you got one?" :
                        "I like this part of the day. People start to have time to talk.";
                case "Crafter":
                    switch (person.Trade)
                    {
                        case "Bowcraft":
                            return early ? "I'm in the mood to make something light enough for a young archer." :
                                "I'm glad of a break. It takes a steady eye to spot a crooked shaft.";
                        case "Tailoring":
                            return early ? "I'm trying to decide whether blue or green looks better on a cloak." :
                                "I'm wishing for a brighter lamp. Fine stitches are hard on the eyes.";
                        case "Blacksmith":
                            return early ? "I like the thought of a warm forge before the day gets hot." :
                                "A cool drink sounds good. I get enough heat at the forge.";
                        case "Tinkering":
                            return early ? "I'm wondering how small I could make a working clock." :
                                "I'm about ready to put my feet up and let the clocks mind themselves.";
                        case "Carpentry":
                            return early ? "I'd like to spend the day carving something just for the pleasure of it." :
                                "I've been thinking about chairs. A comfortable one would do me good.";
                        default:
                            return early ? "I'm looking forward to getting my hands busy." :
                                "I could use a little rest for my hands.";
                    }
                default:
                    return Neighborhood.Interest(person);
            }
        }

        internal static string Reply(Mobile actor, Mobile listener, Voice role, Topic topic, DateTime utc, out bool personal)
        {
            personal = topic == Topic.Memory;
            if (role == Voice.None || topic == Topic.None)
                return null;
            if (topic == Topic.Origin && role != Voice.Resident)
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
                case Topic.Greeting:
                    if (resident == null)
                        return "Good day to you.";
                    if (Acquaintance.Recall(resident, listener, utc) != null)
                        return "Welcome back. It's good to see you.";
                    switch (Neighborhood.Disposition(person))
                    {
                        case Neighborhood.Manner.Reserved: return "Well met.";
                        case Neighborhood.Manner.Curious: return "Hello there. What brings you this way?";
                        case Neighborhood.Manner.Practical: return "Good day. Have you come on business?";
                        default: return "Hello. I don't think we've met.";
                    }
                case Topic.Thanks: return "You're welcome.";
                case Topic.Farewell: return "Safe travels.";
                case Topic.Trade:
                    BaseVendor vendor = actor as BaseVendor;
                    if (vendor != null && vendor.IsActiveVendor)
                    {
                        if (!(listener is PlayerMobile) || !vendor.CheckVendorAccess(listener))
                            return "I can't trade with you just now.";
                        if (vendor is CustomHairstylist)
                            return listener.RaceID < 1 ? "Choose Hire for a cut or a change of color. I don't sell bottled dyes." :
                                "I don't have a style to suit you.";
                        if (vendor is Server.Factions.FactionHorseVendor)
                            return "I deal in horses for my faction.";
                        if (vendor.IsActiveSeller && vendor.IsActiveBuyer)
                            return "Choose Buy or Sell to see what we can trade.";
                        if (vendor.IsActiveSeller)
                            return "Choose Buy to see what I have.";
                        if (vendor.IsActiveBuyer)
                            return "Choose Sell to see what I can take.";
                    }
                    if (role == Voice.Patron)
                        return PersonalReply(actor, PatronTrade);
                    if (role == Voice.Traveler)
                        return PersonalReply(actor, TravelerTrade);
                    if (person != null)
                        return ResidentEconomy.TradeReply(listener, resident, out personal);
                    return Work(role, null, actor);
                case Topic.Memory:
                    if (resident != null)
                        return Acquaintance.Recall(resident, listener, utc) ?? "I don't recall us speaking before.";
                    return "Remind me where we met.";
                case Topic.Shopping: return LocalGuide.PointOut(listener, actor, SiteUse.Shop);
                case Topic.Banking: return LocalGuide.PointOut(listener, actor, SiteUse.Bank);
                case Topic.Healer: return LocalGuide.PointOut(listener, actor, SiteUse.Healer);
                case Topic.Forge: return LocalGuide.PointOut(listener, actor, SiteUse.Forge);
                case Topic.Anvil: return LocalGuide.PointOut(listener, actor, SiteUse.Anvil);
                case Topic.Origin:
                    string place = Locality.Origin(person);
                    return place == null ? "I like to keep that to myself." : "I call " + place + " home.";
                case Topic.Place:
                    return "We're in " + Locality.Label(actor.Map, actor.Location) + ".";
                case Topic.News:
                    string report = person == null ? null : Neighborhood.LastVisit(actor, person, utc);
                    return report ?? Locality.Here(actor).Voice;
                case Topic.Local:
                    return Locality.Here(actor).Voice;
                case Topic.Day:
                    if (role == Voice.Patron)
                        return PersonalReply(actor, PatronDay);
                    if (role == Voice.Traveler)
                        return PersonalReply(actor, TravelerDay);
                    if (person != null)
                    {
                        if (RoadDanger.Withdrew(person, utc))
                            return "I had to turn back from a fight. I'll give that stretch a wide berth for a while.";
                        string pause = DailyLife.QuietReply(resident, person, utc);
                        if (pause != null)
                            return pause;
                        int period;
                        DailyLife.Shift shift = DailyLife.Current(person, out period);
                        switch (shift)
                        {
                            case DailyLife.Shift.Night: return "It's my time to rest. Can we talk later?";
                            case DailyLife.Shift.Lunch: return "I'm taking a little time for myself before I get back to work.";
                            case DailyLife.Shift.Evening: return "My workday's over. I'm glad of a bit of company.";
                        }
                        return Neighborhood.LastVisit(actor, person, utc) ?? WorkingDay(person, shift);
                    }
                    return Work(role, person, actor);
                case Topic.Study:
                    if (role != Voice.Resident && LessonAvailable(actor as BaseCreature, listener))
                        return "Practice comes first. Look at my training options to see what I can teach.";
                    return "A little practice every day does more than one long lesson.";
                default:
                    return Work(role, person, actor);
            }
        }

        internal static bool Eligible(Mobile visitor, Mobile actor, int range)
        {
            if (ResidentRegistry.Paused || World.Loading || World.Saving ||
                !ResidentRegistry.IsHumanOnline(visitor) || visitor.Hidden || !visitor.Alive ||
                visitor.Squelched || visitor.Warmode || visitor.Combatant != null ||
                actor == null || actor.Deleted || Ignored(visitor, actor) || actor.Hidden || actor.Squelched || actor.Warmode ||
                actor.Frozen || actor.Paralyzed || !actor.Alive || actor.Combatant != null ||
                actor.Spell != null || actor.Target != null || actor.Holding != null ||
                actor.Region != visitor.Region || !ActorRoutine.Perceives(visitor, actor, range) ||
                !ActorRoutine.Perceives(actor, visitor, range) || Locality.Interval(actor) == 0 ||
                !RoadGraph.PublicFloor(actor.Map, actor.Location) || !RoadGraph.PublicFloor(visitor.Map, visitor.Location) ||
                TurnBasedCombatBridge.IsParticipant(actor) || TurnBasedCombatBridge.IsParticipant(visitor))
                return false;
            BaseCreature creature = actor as BaseCreature;
            return creature == null || (!creature.BardPacified && !creature.BardProvoked);
        }

        // Whole names are distinctive. A given name like Will needs an
        // address cue. Recognition alone never claims the line.
        private static readonly string[] CommonNames =
            ("will rose mark bill pat grace hope joy faith may june april august rob sue frank art " +
             "jack ray dawn rich chase hunter robin holly ivy reed ash wren willow rowan sable finn brant " +
             "amber angel autumn summer bell brook cliff crystal daisy dean drew earl gale glen heather iris jade " +
             "lily max miles nick olive pearl penny sage sandy skip sky stone violet wade warren").Split(' ');

        private static bool AddressCue(string words, int start, int end)
        {
            string tail = words.Substring(end).TrimStart();
            if (tail.Length > 0 && ",:!?".IndexOf(tail[0]) >= 0)
                return true;
            string head = words.Substring(0, start).TrimEnd();
            if (head.Length == 0)
                return tail.TrimEnd('.', '!', '?', ',', ':', ';', ' ').Length == 0;
            if (head[head.Length - 1] == '@')
                return true;
            head = head.TrimEnd(',', ' ');
            for (int i = head.Length - 1; i >= 0 && head.Length - i <= 14; --i)
            {
                if (i != 0 && Char.IsLetterOrDigit(head[i - 1]))
                    continue;
                Topic cue = Question(head.Substring(i));
                if (cue == Topic.Greeting || cue == Topic.Thanks || cue == Topic.Farewell)
                    return true;
            }
            return false;
        }

        internal static bool Mentions(string words, string fullName)
        {
            if (String.IsNullOrEmpty(words) || String.IsNullOrEmpty(fullName) || words.Length > 120)
                return false;
            string name = fullName.Trim();
            while (name.Length > 0)
            {
                bool common = Array.IndexOf(CommonNames, name.ToLowerInvariant()) >= 0;
                int start = 0;
                while ((start = words.IndexOf(name, start, StringComparison.OrdinalIgnoreCase)) >= 0)
                {
                    int end = start + name.Length;
                    if ((start == 0 || !Char.IsLetterOrDigit(words[start - 1])) &&
                        (end == words.Length || !Char.IsLetterOrDigit(words[end])) &&
                        (!common || AddressCue(words, start, end)))
                        return true;
                    ++start;
                }
                int space = name.IndexOf(' ');
                if (space <= 0)
                    break;
                name = name.Substring(0, space);
            }
            return false;
        }

        internal static bool Names(string address, string fullName)
        {
            if (String.IsNullOrEmpty(address) || String.IsNullOrEmpty(fullName))
                return false;
            if (String.Equals(address, fullName, StringComparison.OrdinalIgnoreCase))
                return true;
            return fullName.IndexOf(' ') == address.Length &&
                fullName.StartsWith(address, StringComparison.OrdinalIgnoreCase);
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
                    // A visible namesake still creates ambiguity even if that
                    // person's own script would decline to speak.
                    if (m == visitor || !Names(name, m.Name) || !ActorRoutine.Perceives(visitor, m, range))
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
            if (!(speaker is ResidentMobile) && speaker != null &&
                !String.Equals(name, speaker.Name, StringComparison.OrdinalIgnoreCase))
                return null;
            return speaker;
        }

        internal static bool RoomCourtesy(string address, Topic topic)
        {
            if (String.IsNullOrEmpty(address) ||
                (topic != Topic.Greeting && topic != Topic.Thanks && topic != Topic.Farewell))
                return false;
            return String.Equals(address, "everyone", StringComparison.OrdinalIgnoreCase) ||
                String.Equals(address, "friends", StringComparison.OrdinalIgnoreCase) ||
                String.Equals(address, "folks", StringComparison.OrdinalIgnoreCase);
        }

        // A greeting to the room can get one spoken reply. Prefer a
        // nearby sociable resident. Leave ambiguous personal addresses alone.
        private static Mobile InTheRoom(Mobile visitor, string name, DateTime now)
        {
            if (Pending(visitor) || Recent.Exists(x => x.Visitor == visitor && x.RoomUntil > now))
                return null;
            int seen = 0;
            int best = Int32.MinValue;
            ResidentMobile speaker = null;
            IPooledEnumerable near = visitor.GetMobilesInRange(6);
            try
            {
                foreach (Mobile other in near)
                {
                    if (++seen > 128)
                        return null;
                    if (visitor == other)
                        continue;
                    if (Names(name, other.Name) && ActorRoutine.Perceives(visitor, other, 6))
                        return null;
                    ResidentMobile resident = other as ResidentMobile;
                    if (resident == null || Speaking(resident, now) || Pending(resident) ||
                        !Neighborhood.FreeToGreet(resident, now) || !Eligible(visitor, resident, 6))
                        continue;
                    ResidentRecord person = ResidentRegistry.ActiveProfile(resident);
                    if (!Neighborhood.HasTime(person, now))
                        continue;
                    int distance = Math.Max(Math.Abs(resident.X - visitor.X), Math.Abs(resident.Y - visitor.Y));
                    int score = (Neighborhood.Initiates(person) ? 3 : 0) - distance;
                    if (person.Job == "Socialite")
                        ++score;
                    if (speaker == null || score > best || (score == best && (int)resident.Serial < (int)speaker.Serial))
                    {
                        speaker = resident;
                        best = score;
                    }
                }
            }
            finally
            {
                near.Free();
            }
            return speaker;
        }

        internal static bool Speaking(Mobile actor, DateTime now)
        {
            return Recent.Exists(x => x.Actor == actor && x.Until > now);
        }

        internal static void Sweep(DateTime utc)
        {
            ClearConversations(utc);
            CompanionMemory.Sweep(utc);
            for (int i = Recent.Count - 1; i >= 0; --i)
            {
                Pause window = Recent[i];
                if ((window.Until > utc || window.RoomUntil > utc) && !window.Actor.Deleted && !window.Visitor.Deleted)
                    continue;

                CompanionReply answer;
                if (Waiting.TryGetValue(window.Actor, out answer) && answer.Window == window)
                    answer.Close(false);
                else
                    Recent.RemoveAt(i);
            }
        }

        // speech.mul can tag parts of an ordinary given name (for example
        // "ja" in James) as well as the question. Native handlers go first.
        private static bool ConversationWord(int word, Topic topic)
        {
            switch (word)
            {
                case 0x115: return topic == Topic.Healer; // "heal"
                case 0x129: return topic == Topic.Origin; // "you live"
                case 0x004: return topic == Topic.Memory; // "member" in "remember"
                case 0x0FA: return topic == Topic.Farewell;
                case 0x18A: return topic == Topic.Study;  // "learn"
                case 0x1BF: return topic == Topic.Tale;   // "stories"
                case 0x1F2: return topic == Topic.Joy;    // "stars"
                case 0x0F8: // "what do you do", "job" in Jobey
                case 0x005: case 0x00A: case 0x00B: case 0x00F: case 0x011: case 0x012:
                case 0x016: case 0x017: case 0x02B: case 0x103: case 0x113: case 0x114:
                case 0x116: case 0x117: case 0x119: case 0x12F: case 0x133: case 0x134:
                case 0x13B: case 0x1C3: case 0x1C9: case 0x1D2: case 0x1DA: case 0x1E1:
                case 0x1EB: case 0x1F7: case 0x1F9:
                    return true;
                default:
                    return false;
            }
        }

        internal static Topic Address(string speech, out string name)
        {
            string noun;
            return Address(speech, out name, out noun);
        }

        private static Topic Address(string speech, out string name, out string noun)
        {
            noun = "-";
            name = null;
            if (String.IsNullOrEmpty(speech) || speech.Length > 120)
                return Topic.None;
            string words = speech.Trim();
            Topic topic = Topic.None;
            int comma = words.IndexOf(',');
            int colon = words.IndexOf(':');
            int separator = comma < 0 ? colon : comma;
            int prefix = words.StartsWith("@", StringComparison.Ordinal) ? 1 : 0;
            if (prefix > 0 && separator < 0)
                separator = words.IndexOf(' ');
            if (separator > prefix && separator - prefix <= 60)
            {
                string question = words.Substring(separator + 1).Trim().ToLowerInvariant();
                topic = Question(question);
                if (topic != Topic.None)
                {
                    name = words.Substring(prefix, separator - prefix).TrimEnd();
                    if (topic == Topic.Joy)
                        noun = Detail(question);
                }
            }
            if (topic == Topic.None && separator < 0 && words.Length > prefix + 1 &&
                words.EndsWith("?", StringComparison.Ordinal) && words.IndexOf(' ') < 0 &&
                Question(words) == Topic.None)
            {
                name = words.Substring(prefix, words.Length - prefix - 1);
                if (!Array.TrueForAll(name.ToCharArray(), Char.IsLetter))
                    return Topic.None;
                topic = Topic.Greeting;
            }
            if (topic == Topic.None)
            {
                if (prefix > 0 || colon >= 0)
                    return Topic.None;
                // Also accept "Hello, Mira!" or "Hail Mira". Freeform speech
                // and native orders are never inferred from a name substring.
                int cut = comma < 0 ? words.IndexOf(' ') : comma;
                if (cut <= 0 || cut > 14)
                    return Topic.None;
                topic = Question(words.Substring(0, cut));
                if (comma < 0)
                {
                    int space = words.IndexOf(' ', cut + 1);
                    if (space > cut && space <= 14)
                    {
                        Topic two = Question(words.Substring(0, space));
                        if (two == Topic.Greeting || two == Topic.Thanks || two == Topic.Farewell)
                        {
                            topic = two;
                            cut = space;
                        }
                    }
                }
                if (topic != Topic.Greeting && topic != Topic.Thanks && topic != Topic.Farewell)
                    return Topic.None;
                name = words.Substring(cut + 1).Trim();
                if (name.EndsWith("!") || name.EndsWith("."))
                    name = name.Substring(0, name.Length - 1);
            }
            if (String.IsNullOrEmpty(name) || name.Length > 60 || name.IndexOf(',') >= 0 ||
                name.IndexOf(':') >= 0 || name.IndexOf('@') >= 0 || !Mentions(words, name))
                return Topic.None;
            return topic;
        }

        internal static Topic Parse(SpeechEventArgs e, out string name)
        {
            string noun;
            return Parse(e, out name, out noun);
        }

        internal static Topic Parse(SpeechEventArgs e, out string name, out string noun)
        {
            noun = "-";
            name = null;
            if (e.Claimed || e.Handled || e.Blocked ||
                (e.Type != MessageType.Regular && e.Type != MessageType.Whisper) ||
                String.IsNullOrEmpty(e.Speech) || e.Speech.Length > 120)
                return Topic.None;
            Topic topic = Address(e.Speech, out name, out noun);
            if (topic == Topic.None)
                return Topic.None;
            if (e.Keywords != null)
            {
                foreach (int word in e.Keywords)
                    if (!ConversationWord(word, topic))
                        return Topic.None;
            }
            return topic;
        }

        // Keep the parsed topic, never the speech buffer. Rebuild the answer from
        // current facts on the world thread after a short conversational pause.
        private sealed class CompanionReply
        {
            internal Pause Window;
            internal DateTime Deadline;
            internal NetState Session;
            internal Mobile Controller;
            internal Item Token;
            internal string Name;
            internal long Generation;
            internal Region Place;
            internal int Range;
            internal Topic Subject;
            internal Voice Role;
            internal Timer Delay;
            internal DialogueProvider.Request Work;
            internal string Address, Language, Occupation, Scene, Noun;
            internal bool Partner;

            internal void Finish()
            {
                Mobile actor = Window.Actor, visitor = Window.Visitor;
                CompanionReply current;
                if (!Waiting.TryGetValue(actor, out current) || current != this)
                    return;

                DateTime now = DateTime.UtcNow;
                long binding;
                WorldActors.Resolve(actor, out binding);
                BaseCreature companion = actor as BaseCreature;
                if (Core.Closing || now >= Deadline || binding != Generation ||
                    visitor.NetState != Session || visitor.Region != Place ||
                    (companion != null && (companion.ControlMaster != Controller || companion.CompanionToken != Token)) ||
                    actor.Name != Name || visitor.Language != Language || !Eligible(visitor, actor, Range) ||
                    (Partner ? CompanionTalk.Identify(actor) : Identify(actor)) != Role ||
                    Addressed(visitor, Address, Range) != actor || (Work != null && (!Opted(visitor) ||
                    RoleName(actor, Role) != Occupation || Mood(actor, Role) != Scene)))
                {
                    Close(false);
                    return;
                }

                string reply = null;
                if (Work != null && !DialogueProvider.Poll(Work, Subject, Noun, out reply))
                {
                    Delay = Timer.DelayCall(TimeSpan.FromMilliseconds(75), Finish);
                    return;
                }
                bool personal = false;
                bool assisted = reply != null && (Role != Voice.Double || reply.Length <= 103);
                if (!assisted)
                    reply = Personal(Subject) ? Flavor(actor, visitor, Role, Subject, now, Noun) :
                        CompanionTalk.Reply(actor, visitor, Role, Subject, now, out personal);
                if (Role == Voice.Double && !String.IsNullOrEmpty(reply))
                    reply = "[Offline double] " + reply;
                bool valid = !String.IsNullOrEmpty(reply) && reply.Length <= 120;
                if (Close(valid) && valid)
                    Deliver(Window, Role, Subject, reply, now, Range, Noun, personal, assisted);
            }

            internal bool Close(bool answered)
            {
                CompanionReply current;
                if (!Waiting.TryGetValue(Window.Actor, out current) || current != this)
                    return false;

                Waiting.Remove(Window.Actor);
                Waiting.Remove(Window.Visitor);
                Delay.Stop();
                DialogueProvider.Cancel(Work);
                if (!answered && !Window.Followed)
                    Recent.Remove(Window);
                return true;
            }
        }

        // One outstanding answer per speaker and per listener. The normal
        // conversation limit also bounds the number of scheduled callbacks.
        private static readonly Dictionary<Mobile, CompanionReply> Waiting =
            new Dictionary<Mobile, CompanionReply>();

        internal static bool Pending(Mobile m)
        {
            return m != null && Waiting.ContainsKey(m);
        }

        internal static void Interrupt(Mobile m)
        {
            CompanionReply reply;
            if (Waiting.Count != 0 && m != null && Waiting.TryGetValue(m, out reply))
                reply.Close(false);
        }

        internal static void InterruptAll()
        {
            List<KeyValuePair<Mobile, NetState>> previous = new List<KeyValuePair<Mobile, NetState>>(OptedIn);
            Exchanges.Clear();
            OptedIn.Clear();
            OneDetail.Clear();
            foreach (KeyValuePair<Mobile, NetState> pair in previous)
            {
                NetState session = pair.Value;
                if (!Core.Closing && session != null && session.Running && session.Socket != null &&
                    pair.Key.NetState == session && session.Mobile == pair.Key && ResidentRegistry.IsHumanOnline(pair.Key))
                    pair.Key.SendMessage("Assisted conversation has stopped. Use [FolkTalk on when it is available again.");
            }
            if (Waiting.Count == 0)
                return;

            foreach (CompanionReply reply in new List<CompanionReply>(Waiting.Values))
                reply.Close(false);
        }

        private static void Contact(AggressiveActionEventArgs e)
        {
            Interrupt(e.Aggressor);
            Interrupt(e.Aggressed);
            if (e.Aggressor != null)
                Exchanges.Remove(e.Aggressor);
            if (e.Aggressed != null)
                Exchanges.Remove(e.Aggressed);
        }

        private static void Disconnected(DisconnectedEventArgs e)
        {
            Reset(e.Mobile);
        }

        private static void Heard(SpeechEventArgs e)
        {
            if (ResidentRegistry.Paused)
                return;

            Listen(e);
        }

        private static void Listen(SpeechEventArgs e)
        {
            if (!ResidentRegistry.IsHumanOnline(e.Mobile) || CompanionParty.Spoken(e))
                return;
            if (Muted.Contains(e.Mobile))
                return;
            string name, noun;
            Topic topic = Parse(e, out name, out noun);
            DateTime detailUntil = DateTime.MinValue;
            if (topic != Topic.None && OneDetail.TryGetValue(e.Mobile, out detailUntil))
                OneDetail.Remove(e.Mobile);
            int range = e.Type == MessageType.Whisper ? 1 : 6;
            Mobile visitor = e.Mobile;
            DateTime now = DateTime.UtcNow;
            bool follow = false;
            if (topic == Topic.None)
            {
                if (e.Claimed || e.Handled || e.Blocked || (e.Type != MessageType.Regular &&
                    e.Type != MessageType.Whisper) || String.IsNullOrEmpty(e.Speech) || e.Speech.Length > 16 ||
                    (e.Keywords != null && e.Keywords.Length != 0) || Question(e.Speech) != Topic.Why)
                    return;
                Exchange prior = Prior(visitor, now);
                if (prior == null)
                    return;
                topic = Topic.Why;
                name = prior.Label;
                range = Math.Min(range, prior.Range);
                follow = true;
            }
            Pause previous = Recent.Find(x => x.Visitor == visitor && x.Until > now);
            if (previous == null && Recent.Count >= 128)
                return;
            bool group = RoomCourtesy(name, topic) && !e.Speech.TrimStart().StartsWith("@", StringComparison.Ordinal);
            if (group && (previous != null || e.Type != MessageType.Regular || visitor.AccessLevel != AccessLevel.Player))
                return;
            Mobile actor = group ? InTheRoom(visitor, name, now) : Addressed(visitor, name, range);
            if (actor == null || (previous == null ? Speaking(actor, now) : previous.Actor != actor))
                return;
            Voice voice = Identify(actor);
            if (voice == Voice.None)
                voice = CompanionTalk.Identify(actor);
            if (voice == Voice.None || (topic == Topic.Supplies && voice != Voice.Double) || !Eligible(visitor, actor, range))
                return;

            bool companion = voice == Voice.Double || voice == Voice.Henchman;
            bool social = Personal(topic) && voice != Voice.Animal && voice != Voice.Hostile;
            if (topic == Topic.Why)
            {
                Exchange prior = Prior(visitor, now);
                if (!social || prior == null || prior.Actor != actor || (!follow && prior.Range < range))
                    return;
            }

            if (previous != null && !ContinueNow(previous, voice, topic))
                return;

            bool personal = false;
            if (topic == Topic.Performance)
            {
                if (voice != Voice.Resident || visitor.AccessLevel != AccessLevel.Player)
                    return;
                string offer = Recital.Ask((ResidentMobile)actor, visitor, range, now, out personal);
                Pause recital = Begin(e, actor, now, null);
                Deliver(recital, voice, topic, offer, now, range, noun, personal);
                return;
            }

            // A named preference needs a specific answer. Keep it local unless shared for this question.
            // ClassicUO also sends IVL for English speech. Only recognized topics reach this point.
            bool external = social && topic != Topic.Why && e.Type == MessageType.Regular && Opted(visitor) &&
                (noun == "-" || (DialogueProvider.Details && detailUntil > now)) &&
                (String.Equals(visitor.Language, "ENU", StringComparison.OrdinalIgnoreCase) ||
                String.Equals(visitor.Language, "IVL", StringComparison.OrdinalIgnoreCase));
            if (companion || external)
            {
                long binding;
                WorldActors.Resolve(actor, out binding);
                if (binding == 0 || Pending(actor) || Pending(visitor))
                    return;

                BaseCreature body = actor as BaseCreature;
                CompanionReply answer = new CompanionReply();
                answer.Window = Begin(e, actor, now, previous);
                answer.Deadline = now.AddSeconds(6);
                answer.Session = visitor.NetState;
                answer.Controller = body == null ? null : body.ControlMaster;
                answer.Token = body == null ? null : body.CompanionToken;
                answer.Place = visitor.Region;
                answer.Generation = binding;
                answer.Name = actor.Name;
                answer.Address = name;
                answer.Language = visitor.Language;
                answer.Partner = companion;
                answer.Range = range;
                answer.Subject = topic;
                answer.Noun = noun;
                answer.Role = voice;
                Waiting.Add(actor, answer);
                Waiting.Add(visitor, answer);
                if (external)
                {
                    answer.Occupation = RoleName(actor, voice);
                    answer.Scene = Mood(actor, voice);
                    if (answer.Occupation != null)
                        answer.Work = DialogueProvider.Start(visitor, actor,
                            answer.Occupation + "|" + topic + "|" + answer.Scene + "|" + noun);
                }
                answer.Delay = Timer.DelayCall(TimeSpan.FromMilliseconds(companion ? 1250 : 125), answer.Finish);
                return;
            }

            string reply = social ? Flavor(actor, visitor, voice, topic, now, noun) : Reply(actor, visitor, voice, topic, now, out personal);
            if (String.IsNullOrEmpty(reply) || reply.Length > 120)
                return;

            Pause turn = Begin(e, actor, now, previous);
            if (group)
                turn.RoomUntil = now.AddSeconds(20);
            Deliver(turn, voice, topic, reply, now, range, noun, personal);
        }

        private static bool ContinueNow(Pause turn, Voice voice, Topic topic)
        {
            if ((voice != Voice.Resident && voice != Voice.Double) || turn.RoomUntil != DateTime.MinValue ||
                turn.Visitor.NetState != turn.Listener || turn.Visitor.Region != turn.Area || topic == Topic.Performance)
                return false;
            long generation;
            WorldActors.Resolve(turn.Actor, out generation);
            if (generation == 0 || generation != turn.Generation)
                return false;

            bool question = topic != Topic.Greeting && topic != Topic.Thanks && topic != Topic.Farewell &&
                topic != Topic.Why;
            // The first answer must reach this listener before one related question can skip the pause.
            if (!turn.Followed && !Pending(turn.Actor) && !Pending(turn.Visitor) &&
                ((turn.Answer == Topic.Greeting && question) ||
                (Personal(turn.Answer) && turn.Answer != Topic.Why && topic == Topic.Why)))
                return true;

            if (!turn.Hinted)
            {
                turn.Hinted = true;
                turn.Visitor.SendMessage("Give them a moment before asking again.");
            }
            return false;
        }

        private static Pause Begin(SpeechEventArgs e, Mobile actor, DateTime now, Pause previous)
        {
            Pause pause = previous;
            if (pause == null)
            {
                pause = new Pause();
                pause.Actor = actor;
                pause.Visitor = e.Mobile;
                pause.Listener = e.Mobile.NetState;
                pause.Area = e.Mobile.Region;
                if (actor is ResidentMobile || actor is Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone)
                    WorldActors.Resolve(actor, out pause.Generation);
                Recent.Add(pause);
            }
            else
                pause.Followed = true;
            pause.Until = now.AddSeconds(6);
            e.ClaimResponse();
            ResidentStats.Add(ResidentEvent.ClaimedSpeech);
            return pause;
        }

        // Mirror the audience of Mobile.DoSpeech, without re-entering its speech handlers.
        // Say and Whisper use the general overhead range, which is wider for both channels.
        internal static void Speak(Mobile actor, string text, bool whisper)
        {
            MessageType type = whisper ? MessageType.Whisper : MessageType.Regular;
            int hue = whisper ? actor.WhisperHue : actor.SpeechHue;
            IPooledEnumerable listeners = actor.GetClientsInRange(whisper ? 1 : 15);
            Packet packet = null;
            try
            {
                foreach (NetState client in listeners)
                {
                    Mobile listener = client.Mobile;
                    if (listener == null || listener.NetState != client || !listener.CanSee(actor) ||
                        (!Mobile.NoSpeechLOS && listener.Player && !listener.InLOS(actor)))
                        continue;

                    if (packet == null)
                        packet = Packet.Acquire(new UnicodeMessage(actor.Serial, actor.Body, type, hue,
                            3, actor.Language, actor.Name, text));
                    client.Send(packet);
                }
            }
            finally
            {
                Packet.Release(packet);
                listeners.Free();
            }
        }

        private static void Deliver(Pause turn, Voice voice, Topic topic, string reply,
            DateTime now, int range, string noun, bool personal, bool assisted = false)
        {
            Mobile visitor = turn.Visitor, actor = turn.Actor;
            NetState session = visitor.NetState;
            if (session == null || !session.Running || session.Socket == null || session.Mobile != visitor)
                return;
            bool gesture = voice == Voice.Animal || voice == Voice.Hostile;
            if (!personal && (voice == Voice.Resident || voice == Voice.Double))
                Speak(actor, reply, range == 1);
            else
                actor.PrivateOverheadMessage(gesture ? MessageType.Emote : MessageType.Regular,
                    gesture ? actor.EmoteHue : actor.SpeechHue, false, reply, session);
            turn.Answer = topic;
            ResidentStats.Add(ResidentEvent.Answered);
            ResidentStats.Add(assisted ? ResidentEvent.Assisted : ResidentEvent.Authored);
            if (topic == Topic.Greeting)
                ResidentStats.Add(ResidentEvent.Greeting);
            if (voice == Voice.Resident)
                Acquaintance.Spoke((ResidentMobile)actor, visitor, now);
            else if (voice == Voice.Henchman || voice == Voice.Double)
                CompanionMemory.Spoke(actor, visitor, now);
            if (!gesture)
                ContinueWith(visitor, actor, topic, range, now, noun, session);
            Action<Mobile, Mobile, string> sink = Observed;
            if (sink != null)
                sink(visitor, actor, voice + "/" + topic);
        }
    }
}
