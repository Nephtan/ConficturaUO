using System;
using System.Collections.Generic;
using Server.Commands;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static partial class LocalTalk
    {
        private sealed class Exchange
        {
            internal NetState Login;
            internal Mobile Actor;
            internal long Binding;
            internal DateTime Until;
            internal Region Area;
            internal string Label;
            internal Topic Last;
            internal string Noun;
            internal int Range;
        }

        private static readonly Dictionary<Mobile, Exchange> Exchanges = new Dictionary<Mobile, Exchange>();
        private static readonly Dictionary<Mobile, NetState> OptedIn = new Dictionary<Mobile, NetState>();
        private static readonly Dictionary<Mobile, DateTime> OneDetail = new Dictionary<Mobile, DateTime>();
        private static readonly List<Mobile> Muted = new List<Mobile>();
        private static readonly string[] Nouns = { "rain", "bread", "music", "stars", "winter", "spring",
            "summer", "autumn", "fire", "wood", "iron", "sea", "books", "tea", "flowers", "birds", "wind" };

        private static void ConfigureTalk()
        {
            DialogueProvider.Open();
            CommandSystem.Register("FolkTalk", AccessLevel.Player, SetTalk);
        }

        [Usage("FolkTalk [on|local|mute|share|forget]")]
        [Description("Manage personal conversations for this login. Game commands and service windows are unchanged.")]
        private static void SetTalk(CommandEventArgs e)
        {
            if (e == null || !ResidentRegistry.IsHumanOnline(e.Mobile))
                return;
            Mobile from = e.Mobile;
            string setting = e.Length == 0 ? "status" : e.Length == 1 ? e.GetString(0).ToLowerInvariant() : "";
            if (setting == "status")
            {
                from.SendMessage(Muted.Contains(from) ? "Personal conversation is muted." :
                    Opted(from) ? "Assisted conversation is on for this login." : "Personal conversation is local.");
                from.SendMessage("Use [FolkTalk on, local, mute, share or forget. Ask someone by name, for example Mira, what brings you joy?");
                from.SendMessage("People nearby can hear you and spoken replies from Shardfolk and offline doubles. Whisper at close range.");
                from.SendMessage("Use the full name. A resident or double can answer one question right after a greeting.");
                from.SendMessage("Or ask why right after a personal answer. Otherwise wait six seconds, or twenty for the room.");
                from.SendMessage("On allows a fictional role, mood and question topic. Share adds one approved word for one question.");
                return;
            }
            if (setting == "forget")
            {
                EndTurn(from);
                Exchanges.Remove(from);
                OneDetail.Remove(from);
                from.SendMessage("Your current conversation is closed. Shared adventures are still remembered.");
                return;
            }
            if (setting == "share")
            {
                if (!Opted(from) || !DialogueProvider.Details)
                    from.SendMessage("Sharing a detail requires both assisted conversation and the operator's permission.");
                else
                {
                    OneDetail[from] = DateTime.UtcNow.AddSeconds(45);
                    from.SendMessage("For one addressed question within 45 seconds I can include a word like rain or music. Your sentence stays here.");
                }
                return;
            }
            if (setting != "on" && setting != "local" && setting != "mute")
            {
                from.SendMessage("Use [FolkTalk for your conversation options.");
                return;
            }
            Reset(from);
            if (setting == "mute")
            {
                Muted.Add(from);
                from.SendMessage("Personal conversation muted for this login.");
            }
            else if (setting == "on" && DialogueProvider.Available && from.AccessLevel == AccessLevel.Player)
            {
                OptedIn[from] = from.NetState;
                from.SendMessage("Assisted conversation enabled for this login. Only fictional roles, moods and topics may go to the service.");
                from.SendMessage("Use [FolkTalk local to stop. Whispers, commands, personal memories and trades stay here.");
            }
            else
                from.SendMessage("Personal conversation is local.");
        }

        private static bool Opted(Mobile visitor)
        {
            NetState session;
            return DialogueProvider.Available && OptedIn.TryGetValue(visitor, out session) &&
                session != null && session == visitor.NetState && visitor.AccessLevel == AccessLevel.Player;
        }

        private static void EndTurn(Mobile person)
        {
            Interrupt(person);
            foreach (Pause turn in Recent)
                if (turn.Visitor == person)
                    turn.Followed = true;
        }

        private static void Reset(Mobile person)
        {
            if (person == null)
                return;
            EndTurn(person);
            Exchanges.Remove(person);
            OptedIn.Remove(person);
            OneDetail.Remove(person);
            Muted.Remove(person);
        }

        private static bool Ignored(Mobile person, Mobile actor)
        {
            if (Muted.Contains(person))
                return true;
            Knives.Chat3.Data data = Knives.Chat3.Data.Datas[person] as Knives.Chat3.Data;
            return data != null && (data.Banned || data.Ignores.Contains(actor) || data.GIgnores.Contains(actor));
        }

        private static void ClearConversations(DateTime now)
        {
            DialogueProvider.Sweep();
            if (Exchanges.Count == 0)
                return;

            List<Mobile> done = null;
            foreach (KeyValuePair<Mobile, Exchange> pair in Exchanges)
            {
                Exchange exchange = pair.Value;
                // Mobile.NetState can raise Disconnected synchronously, which removes this very entry.
                // Inspect only the captured login here. Delivery rechecks the current player and session.
                NetState login = exchange.Login;
                if (exchange.Until <= now || exchange.Actor.Deleted || pair.Key.Deleted ||
                    login == null || !login.Running || login.Socket == null || login.Mobile != pair.Key)
                {
                    if (done == null)
                        done = new List<Mobile>();
                    done.Add(pair.Key);
                }
            }
            if (done != null)
                foreach (Mobile visitor in done)
                    Exchanges.Remove(visitor);
        }

        private static bool Personal(Topic topic)
        {
            return (int)topic >= (int)Topic.Joy && (int)topic <= (int)Topic.Why;
        }

        private static string Detail(string words)
        {
            if (words.StartsWith("do you like ", StringComparison.Ordinal) && words.EndsWith("?"))
            {
                string noun = words.Substring(12, words.Length - 13);
                if (Array.IndexOf(Nouns, noun) >= 0)
                    return noun;
            }
            return "-";
        }

        private static Topic Interest(string words)
        {
            switch (words)
            {
                case "what brings you joy?":
                case "what makes you happy?":
                case "what do you like?": return Topic.Joy;
                case "what sound do you like?":
                case "what is your favorite sound?":
                case "what sound do you enjoy most?": return Topic.Sound;
                case "what is your favorite food?":
                case "what do you like to eat?":
                case "what's for supper?": return Topic.Taste;
                case "how do you relax?":
                case "how do you unwind?": return Topic.Rest;
                case "what do you like about traveling?":
                case "what do you like about the road?": return Topic.Journey;
                case "do you like your work?":
                case "what do you like about your craft?": return Topic.Craft;
                case "what is your favorite song?":
                case "what music do you like?": return Topic.Song;
                case "what makes good company?": return Topic.Company;
                case "what is your favorite season?": return Topic.Season;
                case "what do you dream about?": return Topic.Wish;
                case "what is your favorite smell?": return Topic.Scent;
                case "what kind of tale do you enjoy?":
                case "what stories do you like?": return Topic.Tale;
                case "why?":
                case "how so?": return Topic.Why;
            }
            return Detail(words) == "-" ? Topic.None : Topic.Joy;
        }

        private static void ContinueWith(Mobile visitor, Mobile actor, Topic topic, int range, DateTime now, string noun, NetState session)
        {
            if (topic == Topic.Why)
                return;
            if (!Personal(topic))
            {
                Exchanges.Remove(visitor);
                return;
            }
            long generation;
            WorldActors.Resolve(actor, out generation);
            if (generation != 0 && (Exchanges.Count < 128 || Exchanges.ContainsKey(visitor)))
                Exchanges[visitor] = new Exchange { Login = session, Actor = actor, Binding = generation,
                    Until = now.AddSeconds(45), Last = topic, Noun = noun, Area = visitor.Region, Label = actor.Name, Range = range };
        }

        private static Exchange Prior(Mobile visitor, DateTime now)
        {
            Exchange context;
            if (!Exchanges.TryGetValue(visitor, out context) || context.Login != visitor.NetState ||
                context.Until <= now || visitor.Region != context.Area || context.Actor.Deleted ||
                context.Label != context.Actor.Name)
                return null;
            long current;
            WorldActors.Resolve(context.Actor, out current);
            return current == context.Binding ? context : null;
        }

        private static string RoleName(Mobile actor, Voice role)
        {
            if (role != Voice.Resident)
                return role.ToString();
            ResidentRecord p = ResidentRegistry.ActiveProfile(actor as ResidentMobile);
            if (p == null)
                return null;
            return p.Job == "Crafter" && !String.IsNullOrEmpty(p.Trade) ? p.Trade : FieldWork.Occupation(p);
        }

        private static string Mood(Mobile actor, Voice role)
        {
            if (role == Voice.Double || role == Voice.Henchman || role == Voice.Guard)
                return "Duty";
            if (role == Voice.EnRoute || role == Voice.Traveler)
                return "Road";
            if (role == Voice.Tavern || role == Voice.Patron)
                return "Tavern";
            if (role == Voice.Shop || Locality.Here(actor).Kind == "Market")
                return "Market";
            if (actor.Party != null)
                return "Company";
            return "Quiet";
        }

        private static string Preference(string noun, bool why)
        {
            switch (noun)
            {
                case "rain": return why ?
                    "It makes even a crowded room sound quiet." :
                    "I love the patter of rain on a roof, once I'm on the dry side of it.";
                case "bread": return why ?
                    "The crust is the best part. You get more of it at the end." :
                    "Yes. Give me the heel of a warm loaf of bread and a little butter.";
                case "music": return why ?
                    "It keeps my feet moving at the end of a long day." :
                    "I like music you can whistle on the way home.";
                case "stars": return why ?
                    "It's one small thing I can take my time over." :
                    "I like looking for the first stars before the sky goes dark.";
                case "winter": return why ?
                    "You can sit for hours and listen to the wood crackle." :
                    "I like winter well enough when there's a warm fire waiting.";
                case "spring": return why ?
                    "I've usually had quite enough of grey by then." :
                    "I love spring, especially the first green tips on the trees.";
                case "summer": return why ?
                    "There's still light enough for a good long walk." :
                    "I like summer evenings, once the stones have cooled.";
                case "autumn": return why ?
                    "A good apple and a bit of cheese make a fine lunch." :
                    "I like autumn best when the apples are crisp.";
                case "fire": return why ?
                    "I can spend an hour watching the shapes in the coals." :
                    "I like a small fire and a chair close enough to warm my toes.";
                case "wood": return why ?
                    "It makes me think of a well-kept workshop." :
                    "I like the smell of freshly cut wood.";
                case "iron": return why ?
                    "I can follow the rhythm of a smith's hammer from a street away." :
                    "I like the clear ring of iron on iron.";
                case "sea": return why ?
                    "I like the salt air more than the roll of a deck." :
                    "I love the sea from the safety of a pier.";
                case "books": return why ?
                    "It feels like reading with someone who sat here years ago." :
                    "I like old books with notes in the margins.";
                case "tea": return why ?
                    "A hot cup gives my hands a chance to warm up." :
                    "I like my tea strong, with just a little honey.";
                case "flowers": return why ?
                    "A bit of colour can lift my spirits for miles." :
                    "I like wild flowers along a rough stretch of road.";
                case "birds": return why ?
                    "For a few minutes the whole town belongs to them." :
                    "I like hearing birds just before sunrise.";
                case "wind": return why ?
                    "You can hear the cool air coming before you feel it." :
                    "I like the wind in the treetops on a hot day.";
            }
            return null;
        }

        private static string Flavor(Mobile actor, Mobile visitor, Voice voice, Topic topic, DateTime now, string noun)
        {
            if (topic == Topic.Why)
            {
                Exchange prior = Prior(visitor, now);
                if (prior == null || prior.Actor != actor)
                    return null;
                if (prior.Noun != "-")
                    return Preference(prior.Noun, true);
                switch (prior.Last)
                {
                    case Topic.Taste: return "Even plain food tastes good after a long walk.";
                    case Topic.Sound: return "Sometimes a familiar sound is all it takes to feel at home.";
                    case Topic.Song: return "A few notes can bring a whole evening back to me.";
                    case Topic.Company: return "A quiet listener notices the bits most folk miss.";
                    case Topic.Tale: return "I like watching the faces round the fire when the ending catches them by surprise.";
                    case Topic.Season: return "The air changes first. I always notice it on the way out in the morning.";
                    case Topic.Scent: return "One breath can take me straight back to a place I thought I'd forgotten.";
                    case Topic.Wish: return "Some days I barely get a moment to call my own.";
                    case Topic.Craft: return "I like seeing the difference a little practice makes.";
                    case Topic.Journey: return "The same road looks different each time I walk it.";
                    default: return "It takes my mind off the day's worries for a while.";
                }
            }
            if (noun != "-")
                return Preference(noun, false);
            switch (topic)
            {
                case Topic.Sound: return "I like hearing rain on the roof when I'm warm inside.";
                case Topic.Taste: return "Fresh bread. I always want the first slice while the crust is still hot.";
                case Topic.Rest: return "Give me a quiet corner and a good story and I'm happy.";
                case Topic.Journey: return "The first glimpse of chimney smoke after a long day on the road.";
                case Topic.Song: return "I love a tune the whole room can join in on.";
                case Topic.Company: return "Someone who knows when to tell a story and when to listen.";
                case Topic.Season: return "Autumn. I like the smell of fallen leaves.";
                case Topic.Wish: return "A warm hearth and a day with nowhere I have to be.";
                case Topic.Scent: return "Wood smoke on a cold morning.";
                case Topic.Tale: return "I like a tale where the fool gets the last laugh.";
            }
            switch (RoleName(actor, voice))
            {
                case "Woodcutter": return "I like the sound of an axe biting cleanly into wood.";
                case "Miner": return "There's a note a pick makes when it strikes good ore. That sound makes my day.";
                case "Blacksmith": return "I like the moment the iron begins to yield under my hammer.";
                case "Tailoring": return "I love seeing the final stitch disappear into a neat seam.";
                case "Tinkering": return "Hearing a stubborn gear turn smoothly at last.";
                case "Bowcraft": return "I love the feel of a bow bending evenly for the first time.";
                case "Carpentry": return "The smell of fresh shavings and a joint that fits on the first try.";
                case "Builder": return "I like seeing a roof go up before the rain comes.";
                case "Merchant": case "Shop": return "I enjoy meeting people from places I've never seen.";
                case "Socialite": case "Tavern": return "I like hearing a table of strangers start laughing together.";
                case "Mage": return "I love finding a little note another reader left in the margin.";
                case "Adventurer": case "Henchman": case "Double": return "Dry boots and good company make a long road much shorter.";
                default: return "A little time to myself at the end of the day, with the kettle on.";
            }
        }
    }
}
