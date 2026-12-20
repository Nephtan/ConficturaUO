using System;
using System.Collections.Generic;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    // A public exchange has one invitation and at most one answer. Neither line
    // runs the player's command, quest, keyword or creature speech handlers.
    internal static class Neighborhood
    {
        private sealed class Exchange
        {
            internal ResidentMobile First, Second;
            internal long FirstIntent, SecondIntent;
            internal Point3D Place;
            internal Map Map;
            internal DateTime Open, Until, Quiet;
            internal bool Answered;
            internal string Opening, Reply, Topic;
            internal DateTime Forget;
        }

        private static readonly List<Exchange> Recent = new List<Exchange>();
        internal static event Action<ResidentMobile, ResidentMobile, string> Spoken;
        private const string Visit = "public-visit/";
        private const string Heard = "neighbor/";
        private const string Met = "met/";

        private static bool Social(ExperienceRecord memory)
        {
            return memory.Key != null && (memory.Key.StartsWith(Visit, StringComparison.Ordinal) ||
                memory.Key.StartsWith(Heard, StringComparison.Ordinal) || memory.Key.StartsWith(Met, StringComparison.Ordinal));
        }

        internal static bool ForgetOldest(ResidentRecord person)
        {
            ExperienceRecord oldest = null;
            foreach (ExperienceRecord item in person.Memories)
                if (Social(item) && (oldest == null || item.SeenUtc < oldest.SeenUtc))
                    oldest = item;
            return oldest != null && person.Memories.Remove(oldest);
        }

        // Only a firsthand visit is public. Remember who supplied hearsay for
        // private recognition, but never present it as a visit of our own.
        private static void Remember(ResidentRecord person, string key, string fact, int subject, DateTime now, int minutes, int facet)
        {
            person.Memories.RemoveAll(m => Social(m) && (m.ExpiresUtc <= now.Ticks || m.Key == key));
            while (person.Memories.Count >= 24 || person.Memories.FindAll(Social).Count >= 12)
                if (!ForgetOldest(person))
                    return;
            ExperienceRecord memory = new ExperienceRecord();
            memory.Key = key;
            memory.Fact = fact;
            memory.Subject = subject;
            memory.Value = facet;
            memory.SeenUtc = now.Ticks;
            memory.ExpiresUtc = now.AddMinutes(minutes).Ticks;
            person.Memories.Add(memory);
        }

        private static string Place(SiteUse use)
        {
            switch (use)
            {
                case SiteUse.Citizen: return "a neighbor";
                case SiteUse.Bank: return "the bank";
                case SiteUse.Shop: return "a shop";
                case SiteUse.Tree: return "a stand of timber";
                case SiteUse.Dock: return "the waterfront";
                case SiteUse.Healer: return "a healer";
                case SiteUse.Forge: return "a forge";
                case SiteUse.Anvil: return "an anvil";
                case SiteUse.Mountain: return "a seam of rock";
                case SiteUse.Hangout: return "a gathering spot";
                case SiteUse.PlayerShop: return "a local stall";
            }
            return null;
        }

        private static bool Available(ResidentMobile speaker)
        {
            ResidentRecord record = ResidentRegistry.ActiveProfile(speaker);
            return record != null && !speaker.Squelched && speaker.Body.IsHuman && speaker.Alive &&
                !speaker.Hidden && Locality.Interval(speaker) != 0 &&
                !ResidentTravel.Busy(speaker) && !ResidentPortal.Waiting(speaker) &&
                ResidentTravel.CanTravel(speaker, record) && RoadGraph.PublicFloor(speaker.Map, speaker.Location);
        }

        internal static bool Witness(Mobile viewer, Mobile first, Mobile second)
        {
            return ResidentRegistry.IsHumanOnline(viewer) && viewer.Alive && !viewer.Hidden &&
                ActorRoutine.Perceives(viewer, first, 10) && ActorRoutine.Perceives(viewer, second, 10);
        }

        private static bool Audience(ResidentMobile first, ResidentMobile second)
        {
            if (!Available(first) || !Available(second) || first.Region != second.Region ||
                !ActorRoutine.Perceives(first, second, 6) || !ActorRoutine.Perceives(second, first, 6))
                return false;
            IPooledEnumerable viewers = first.GetClientsInRange(10);
            try
            {
                foreach (NetState client in viewers)
                {
                    Mobile viewer = client.Mobile;
                    if (Witness(viewer, first, second))
                        return true;
                }
            }
            finally
            {
                viewers.Free();
            }
            return false;
        }

        private static void Speak(ResidentMobile from, ResidentMobile to, string text)
        {
            from.Direction = from.GetDirectionTo(to);
            // Say uses noLineOfSight=true. A single eligible spectator must not
            // let others hear a conversation through a wall or from another room.
            IPooledEnumerable viewers = from.GetClientsInRange(10);
            try
            {
                foreach (NetState client in viewers)
                    if (Witness(client.Mobile, from, to))
                        from.PrivateOverheadMessage(MessageType.Regular, from.SpeechHue, false, text, client);
            }
            finally
            {
                viewers.Free();
            }
            Action<ResidentMobile, ResidentMobile, string> report = Spoken;
            if (report != null)
                report(from, to, text);
        }

        internal static void Sweep(DateTime now, bool awake)
        {
            LocalTalk.Sweep(now);
            for (int i = Recent.Count - 1; i >= 0; --i)
            {
                Exchange chat = Recent[i];
                if (!awake || now > chat.Until || ResidentRegistry.Paused)
                    chat.Answered = true;
                if (now >= chat.Forget || chat.First.Deleted || chat.Second.Deleted)
                    Recent.RemoveAt(i);
            }
        }

        internal static bool Answer(ResidentMobile body, DateTime utc)
        {
            foreach (Exchange chat in Recent)
                if (chat.Second == body && !chat.Answered && utc >= chat.Open && utc <= chat.Until)
                    return ActorRoutine.Offer(body, ActorRoutine.Activity.Social, Respond);
            return false;
        }

        private static bool Repeated(ResidentMobile body, string wording)
        {
            foreach (Exchange recent in Recent)
                if (recent.Map == body.Map && body.InRange(recent.Place, 16) &&
                    (recent.Opening == wording || recent.Reply == wording))
                    return true;
            return false;
        }

        internal static bool Welcome(ResidentMobile host, Mobile first, Mobile second, DateTime utc)
        {
            const string line = "Two familiar faces. Good to see you together again.";
            int period;
            if (!Available(host) || Recent.Count >= 128 || Repeated(host, line) ||
                DailyLife.Current(ResidentRegistry.ActiveProfile(host), out period) == DailyLife.Shift.Night ||
                Recent.Exists(x => utc < x.Quiet && (x.First == host || x.Second == host ||
                    (x.Map == host.Map && host.InRange(x.Place, 16)))))
                return false;
            Exchange greeting = new Exchange();
            greeting.First = greeting.Second = host;
            greeting.Place = host.Location;
            greeting.Map = host.Map;
            greeting.Answered = true;
            greeting.Reply = line;
            int interval = Locality.Interval(host);
            greeting.Quiet = utc.AddSeconds(interval);
            greeting.Forget = utc.AddSeconds(Math.Max(360, interval));
            Recent.Add(greeting);
            host.PrivateOverheadMessage(MessageType.Regular, host.SpeechHue, false, line, first.NetState);
            host.PrivateOverheadMessage(MessageType.Regular, host.SpeechHue, false, line, second.NetState);
            return true;
        }

        private static readonly string[] Openings =
        {
            "Where have you been, {0}?", "How goes the day, {0}?", "What's keeping you busy, {0}?",
            "Any news, {0}?", "What brings you this way, {0}?", "How are things, {0}?",
            "What have you been up to, {0}?", "{0}, have you a moment?"
        };

        private static string Greeting(ResidentMobile body, ResidentRecord profile, bool familiar, int seed)
        {
            const string reunion = "Good to see you again, {0}. How are you?";
            if (familiar && !Repeated(body, reunion))
                return reunion;
            int first = DailyLife.Trait(profile, seed, Openings.Length);
            for (int i = 0; i < Openings.Length; ++i)
            {
                string choice = Openings[(first + i) % Openings.Length];
                if (!Repeated(body, choice))
                    return choice;
            }
            return null;
        }

        internal static string Interest(ResidentRecord r)
        {
            switch (r.Job)
            {
                case "Miner": return "I like to know where the nearest forge is.";
                case "Builder": return "I'm keeping an eye out for a good building site.";
                case "Merchant": return "I'm curious what folks are buying.";
                case "Mage": return "I'm always on the lookout for reagents.";
                case "Adventurer": return "I'm thinking about my next journey.";
                case "Crafter":
                    switch (r.Trade)
                    {
                        case "Bowcraft": return "I'm always looking for straight grain.";
                        case "Tailoring": return "I'm looking for ideas for a new pattern.";
                        case "Blacksmith": return "I could spend all day at the anvil.";
                        case "Tinkering": return "I'm thinking of a new design for a clock.";
                        default: return "I'm partial to working with wood.";
                    }
                default: return "I like to see who's about.";
            }
        }

        private static string Firsthand(Mobile actor, ExperienceRecord stop, DateTime utc)
        {
            SiteUse use;
            if (stop.Key == null || stop.Key != Visit + stop.Fact || stop.ExpiresUtc <= utc.Ticks ||
                stop.SeenUtc > utc.Ticks || stop.Value != actor.Map.MapIndex ||
                !Enum.TryParse(stop.Fact, out use) || use.ToString() != stop.Fact)
                return null;
            return Place(use);
        }

        internal static string LastVisit(Mobile actor, ResidentRecord profile, DateTime utc)
        {
            for (int i = profile.Memories.Count - 1; i >= 0; --i)
            {
                string place = Firsthand(actor, profile.Memories[i], utc);
                if (place != null)
                    return "I stopped by " + place + ".";
            }
            return null;
        }

        private static string News(ResidentMobile body, ResidentRecord profile, ResidentRecord listener, DateTime utc, Exchange chat)
        {
            for (int i = profile.Memories.Count - 1; i >= 0; --i)
            {
                ExperienceRecord stop = profile.Memories[i];
                string detail = Firsthand(body, stop, utc);
                if (detail == null)
                    continue;
                if (listener.Memories.Exists(m => m.Key == Heard + profile.Id && m.Fact == stop.Fact &&
                    m.SeenUtc >= stop.SeenUtc && m.ExpiresUtc > utc.Ticks))
                    continue;
                if (Recent.Exists(x => x.Map == body.Map && body.InRange(x.Place, 16) && x.Topic == stop.Fact))
                    continue;
                SiteUse place = (SiteUse)Enum.Parse(typeof(SiteUse), stop.Fact);
                chat.Topic = stop.Fact;
                string answer = DailyLife.Trait(profile, 13 + (int)place, 2) == 0 ?
                    "I stopped by " + detail + "." : "I've been over to " + detail + ".";
                Remember(listener, Heard + profile.Id, stop.Fact, body.Serial, utc, 5, stop.Value);
                return answer;
            }
            string local = Locality.Here(body).Voice;
            if (local != null && !Repeated(body, local))
                return local;
            string interest = Interest(profile);
            return Repeated(body, interest) ? null : interest;
        }

        private static bool Respond(ResidentMobile body, ResidentRecord profile, DateTime local)
        {
            DateTime utc = local.ToUniversalTime();
            foreach (Exchange chat in Recent)
            {
                if (chat.Second != body || chat.Answered || utc < chat.Open)
                    continue;
                chat.Answered = true;
                if (utc > chat.Until || !Audience(chat.First, body) || body.Map != chat.Map ||
                    profile.IntentEpoch != chat.SecondIntent)
                    return false;
                ResidentRecord other = ResidentRegistry.ActiveProfile(chat.First);
                if (other == null || chat.FirstIntent != other.IntentEpoch)
                    return false;
                chat.Reply = News(body, profile, other, utc, chat);
                if (chat.Reply == null)
                    return false;
                Remember(profile, Met + other.Id, other.Job, chat.First.Serial, utc, 240, chat.Map.MapIndex);
                Speak(body, chat.First, chat.Reply);
                return true;
            }
            return false;
        }

        internal static void Arrive(ResidentMobile body, ResidentRecord profile, Waypoint site, DateTime now, bool nearby)
        {
            string fact = Place(site.Purpose);
            if (fact == null)
                return;
            Remember(profile, Visit + site.Purpose, site.Purpose.ToString(),
                site.Entity == null ? 0 : (int)site.Entity.Serial, now, 12, site.Facet.MapIndex);
            if (!nearby || Recent.Count >= 128 || !Available(body))
                return;
            foreach (Exchange recent in Recent)
                if (now < recent.Quiet && (recent.First == body || recent.Second == body ||
                    (recent.Map == body.Map && body.InRange(recent.Place, 16))))
                    return;

            ResidentMobile friend = null;
            IPooledEnumerable neighbors = body.GetMobilesInRange(6);
            try
            {
                foreach (Mobile actor in neighbors)
                {
                    ResidentMobile other = actor as ResidentMobile;
                    if (other == null || other == body || !Audience(body, other))
                        continue;
                    ResidentRecord peer = ResidentRegistry.ActiveProfile(other);
                    int period;
                    if (!DailyLife.Started(peer, now) || peer.Intent == "Rest" ||
                        DailyLife.Current(peer, out period) == DailyLife.Shift.Night ||
                        Recent.Exists(x => now < x.Quiet && (x.First == other || x.Second == other)) ||
                        Recent.Exists(x => (x.First == other && x.Second == body) || (x.First == body && x.Second == other)) ||
                        profile.Memories.Exists(x => x.Key == Met + peer.Id && x.SeenUtc > now.AddMinutes(-8).Ticks) ||
                        peer.Memories.Exists(x => x.Key == Met + profile.Id && x.SeenUtc > now.AddMinutes(-8).Ticks))
                        continue;
                    if (friend == null || body.GetDistanceToSqrt(other) < body.GetDistanceToSqrt(friend))
                        friend = other;
                }
            }
            finally
            {
                neighbors.Free();
            }
            if (friend == null)
                return;
            ResidentRecord listener = ResidentRegistry.ActiveProfile(friend);
            Exchange chat = new Exchange();
            chat.First = body;
            chat.Second = friend;
            chat.FirstIntent = profile.IntentEpoch;
            chat.SecondIntent = listener.IntentEpoch;
            chat.Map = body.Map;
            chat.Place = body.Location;
            chat.Open = now.AddSeconds(1);
            chat.Until = now.AddSeconds(10);
            int interval = Math.Max(Locality.Interval(body), Locality.Interval(friend));
            chat.Quiet = now.AddSeconds(interval);
            chat.Forget = now.AddSeconds(Math.Max(480, interval));
            bool familiar = profile.Memories.Exists(m => m.Key == Met + listener.Id && m.ExpiresUtc > now.Ticks);
            chat.Opening = Greeting(body, profile, familiar, (int)friend.Serial);
            if (chat.Opening == null)
                return;
            Recent.Add(chat);
            Remember(profile, Met + listener.Id, listener.Job, friend.Serial, now, 240, chat.Map.MapIndex);
            Speak(body, friend, String.Format(chat.Opening, friend.Name));
        }
    }
}
