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
        }

        private static readonly List<Exchange> Recent = new List<Exchange>();
        internal static event Action<ResidentMobile, ResidentMobile, string> Spoken;
        private const string Visit = "public-visit/";
        private const string Heard = "neighbor/";
        private const string Met = "met/";

        private static void Remember(ResidentRecord person, string key, string fact, int subject, DateTime now, int minutes)
        {
            person.Memories.RemoveAll(m => m.ExpiresUtc <= now.Ticks || m.Key == key);
            while (person.Memories.Count >= 24)
            {
                int oldest = 0;
                for (int i = 1; i < person.Memories.Count; ++i)
                    if (person.Memories[i].SeenUtc < person.Memories[oldest].SeenUtc)
                        oldest = i;
                person.Memories.RemoveAt(oldest);
            }
            ExperienceRecord memory = new ExperienceRecord();
            memory.Key = key;
            memory.Fact = fact;
            memory.Subject = subject;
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
                case SiteUse.Hangout: return "an inn or tavern";
                case SiteUse.PlayerShop: return "a local stall";
            }
            return null;
        }

        private static bool Available(ResidentMobile speaker)
        {
            ResidentRecord record = ResidentRegistry.ActiveProfile(speaker);
            return record != null && !speaker.Squelched && speaker.Body.IsHuman && speaker.Alive &&
                !ResidentTravel.Busy(speaker) && !ResidentPortal.Waiting(speaker) &&
                ResidentTravel.CanTravel(speaker, record) && RoadGraph.PublicFloor(speaker.Map, speaker.Location);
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
                    if (ResidentRegistry.IsHumanOnline(viewer) && !viewer.Hidden &&
                        ActorRoutine.Perceives(viewer, first, 10) && ActorRoutine.Perceives(viewer, second, 10))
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
            from.Say(text);
            Action<ResidentMobile, ResidentMobile, string> report = Spoken;
            if (report != null)
                report(from, to, text);
        }

        internal static void Sweep(DateTime now, bool awake)
        {
            for (int i = Recent.Count - 1; i >= 0; --i)
            {
                Exchange chat = Recent[i];
                if (!awake || now > chat.Until || ResidentRegistry.Paused)
                    chat.Answered = true;
                if (now >= chat.Quiet || chat.First.Deleted || chat.Second.Deleted)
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
                ExperienceRecord stop = profile.Memories.FindLast(m => m.Key != null &&
                    m.Key.StartsWith(Visit, StringComparison.Ordinal) && m.ExpiresUtc > utc.Ticks &&
                    m.SeenUtc <= utc.Ticks && m.Value == body.Map.MapIndex);
                string answer = "Just taking a moment for myself.";
                if (stop != null)
                {
                    SiteUse place;
                    if (Enum.TryParse(stop.Fact, out place) && Place(place) != null)
                    {
                        answer = "I stopped by " + Place(place) + ".";
                        Remember(other, Heard + profile.Id, stop.Fact, body.Serial, utc, 5);
                    }
                }
                Remember(profile, Met + other.Id, other.Job, chat.First.Serial, utc, 240);
                Speak(body, chat.First, answer);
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
                site.Entity == null ? 0 : (int)site.Entity.Serial, now, 12);
            profile.Memories[profile.Memories.Count - 1].Value = site.Facet.MapIndex;
            if (!nearby || DailyLife.SpeechInterval <= 0 || Recent.Count >= 128 || !Available(body))
                return;
            foreach (Exchange recent in Recent)
                if (recent.First == body || recent.Second == body ||
                    (recent.Map == body.Map && body.InRange(recent.Place, 16)))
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
                    if (peer.Intent == "Rest" || Recent.Exists(x => x.First == other || x.Second == other) ||
                        profile.Memories.Exists(x => x.Key == Met + peer.Id && x.SeenUtc > now.AddMinutes(-8).Ticks))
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
            chat.Quiet = now.AddSeconds(Math.Max(15, DailyLife.SpeechInterval));
            Recent.Add(chat);
            bool familiar = profile.Memories.Exists(m => m.Key == Met + listener.Id && m.ExpiresUtc > now.Ticks);
            Remember(profile, Met + listener.Id, listener.Job, friend.Serial, now, 240);
            string greeting = familiar ? "Good to see you again, " + friend.Name + ". How's your day?" :
                DailyLife.Trait(profile, 11, 2) == 0 ? "Where have you been today, " + friend.Name + "?" :
                "Taking a break, " + friend.Name + "?";
            Speak(body, friend, greeting);
        }
    }
}
