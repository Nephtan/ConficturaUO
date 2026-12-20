using System;
using Server.Engines.PartySystem;

namespace Server.Custom.Confictura.Shardfolk
{
    // Private memories are keyed to a specific character, never a display name,
    // address, account or party object. They are not a source of public news.
    internal static class Acquaintance
    {
        private const string Prefix = "personal/";
        internal static event Action<ResidentMobile, Mobile, string> Observed;

        private static void Note(ResidentMobile body, Mobile visitor, string what)
        {
            Action<ResidentMobile, Mobile, string> sink = Observed;
            if (sink != null)
                sink(body, visitor, what);
        }

        private static bool Recognizable(Mobile actor)
        {
            return ResidentRegistry.IsHumanOnline(actor) && actor.AccessLevel == AccessLevel.Player &&
                actor.Alive && !actor.Hidden && actor.CreationTime != DateTime.MinValue;
        }

        private static string Key(Mobile actor)
        {
            return ((int)actor.Serial).ToString() + "/" + actor.CreationTime.Ticks;
        }

        private static bool Personal(ExperienceRecord item)
        {
            return item.Key != null && item.Key.StartsWith(Prefix, StringComparison.Ordinal);
        }

        internal static ExperienceRecord Find(ResidentRecord profile, string key, DateTime now)
        {
            return profile.Memories.Find(x => x.Key == key && x.SeenUtc <= now.Ticks && now.Ticks < x.ExpiresUtc);
        }

        private static int Priority(string key)
        {
            if (key == HuntingTrip.Key)
                return 3;
            if (key.StartsWith(Prefix + "aid/", StringComparison.Ordinal) ||
                key.StartsWith(RoadDanger.Prefix, StringComparison.Ordinal))
                return 2;
            return key.StartsWith(Prefix + "pair/", StringComparison.Ordinal) ||
                key.StartsWith(Prefix + "battle/", StringComparison.Ordinal) ? 1 : 0;
        }

        // A crowd of passers-by should not displace an actual act of kindness.
        internal static bool Save(ResidentRecord profile, string key, string meaning, int subject, int value, DateTime now)
        {
            if (String.IsNullOrEmpty(key) || !key.StartsWith(Prefix, StringComparison.Ordinal))
                return false;
            profile.Memories.RemoveAll(x => Personal(x) && (x.ExpiresUtc <= now.Ticks || x.Key == key));
            while (profile.Memories.FindAll(Personal).Count >= 12 || profile.Memories.Count >= 24)
            {
                ExperienceRecord oldest = null;
                int limit = Priority(key);
                foreach (ExperienceRecord item in profile.Memories)
                {
                    if (!Personal(item))
                        continue;
                    int rank = Priority(item.Key);
                    if (rank < limit || (rank == limit && (oldest == null || item.SeenUtc < oldest.SeenUtc)))
                    {
                        oldest = item;
                        limit = rank;
                    }
                }
                if (oldest == null)
                    return false;
                profile.Memories.Remove(oldest);
            }
            ExperienceRecord record = new ExperienceRecord();
            record.Key = key;
            record.Fact = meaning;
            record.Subject = subject;
            record.Value = value;
            record.SeenUtc = now.Ticks;
            record.ExpiresUtc = now.AddHours(key.StartsWith(RoadDanger.Prefix, StringComparison.Ordinal) ? 6 : 12).Ticks;
            profile.Memories.Add(record);
            return true;
        }

        internal static void Help(ResidentMobile body, Mobile visitor, string outcome, int amount)
        {
            if (visitor == null || visitor == body || amount <= 0 || !Recognizable(visitor) ||
                World.Loading || World.Saving || ResidentRegistry.Paused ||
                !ActorRoutine.Perceives(body, visitor, 12) || (outcome != "healed" && outcome != "cured" && outcome != "revived"))
                return;
            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            if (profile != null && Save(profile, Prefix + "aid/" + Key(visitor), outcome, visitor.Serial, amount, DateTime.UtcNow))
                Note(body, visitor, outcome);
        }

        internal static void Battle(ResidentRecord profile, Mobile visitor, Mobile foe, DateTime now)
        {
            if (!Recognizable(visitor))
                return;
            string key = Prefix + "battle/" + Key(visitor) + "/" + foe.GetType().Name;
            if (Find(profile, key, now) == null)
                Save(profile, key, "fought", visitor.Serial, 1, now);
        }

        internal static string Recall(ResidentMobile body, Mobile visitor, DateTime now)
        {
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person == null || !Recognizable(visitor))
                return null;
            ExperienceRecord help = Find(person, Prefix + "aid/" + Key(visitor), now);
            if (help != null && help.Subject == visitor.Serial && help.Value > 0)
            {
                if (help.Fact == "revived")
                    return "You brought me back. I won't forget that.";
                if (help.Fact == "cured")
                    return "You cured my poisoning. I haven't forgotten.";
                if (help.Fact == "healed")
                    return "You helped me when I was hurt. Thank you.";
            }
            string battle = Prefix + "battle/" + Key(visitor) + "/";
            foreach (ExperienceRecord item in person.Memories)
                if (item.Subject == visitor.Serial && item.Fact == "fought" && item.Key != null &&
                    item.Key.StartsWith(battle, StringComparison.Ordinal) &&
                    item.SeenUtc <= now.Ticks && now.Ticks < item.ExpiresUtc)
                    return "I remember you. We faced a dangerous foe together.";
            if (Find(person, Prefix + "met/" + Key(visitor), now) != null)
                return "We've spoken before. It's good to see you again.";
            return null;
        }

        internal static void Spoke(ResidentMobile body, Mobile visitor, DateTime now)
        {
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person != null && Recognizable(visitor) && !World.Loading && !World.Saving && !ResidentRegistry.Paused)
                Save(person, Prefix + "met/" + Key(visitor), "spoke", visitor.Serial, 1, now);
        }

        private static bool Present(ResidentMobile host, Mobile person, Party party)
        {
            return Recognizable(person) && Party.Get(person) == party && party.Contains(person) &&
                person.Region == host.Region && ActorRoutine.Perceives(host, person, 5) &&
                ActorRoutine.Perceives(person, host, 5);
        }

        internal static void Arrival(ResidentMobile host, Mobile traveler)
        {
            Party party = Party.Get(traveler);
            if (party == null || World.Saving || World.Loading || ResidentRegistry.Paused ||
                !Present(host, traveler, party))
                return;
            ResidentRecord record = ResidentRegistry.ActiveProfile(host);
            DateTime now = DateTime.UtcNow;
            if (record == null || !DailyLife.Started(record, now) || !ResidentTravel.CanTravel(host, record) ||
                ResidentTravel.Busy(host) || ResidentPortal.Waiting(host) || !Locality.Available(host) ||
                !RoadGraph.PublicFloor(host.Map, host.Location))
                return;

            foreach (PartyMemberInfo member in party.Members)
            {
                Mobile other = member.Mobile;
                if (other == traveler || !Present(host, other, party) ||
                    !ActorRoutine.Perceives(traveler, other, 10) || !ActorRoutine.Perceives(other, traveler, 10))
                    continue;
                Mobile first = (int)traveler.Serial < (int)other.Serial ? traveler : other;
                Mobile second = first == traveler ? other : traveler;
                string key = Prefix + "pair/" + Key(first) + "/" + Key(second);
                ExperienceRecord meeting = Find(record, key, now);
                if (meeting != null && meeting.SeenUtc > now.AddMinutes(-3).Ticks)
                    return;

                Locality.Charge(host);
                if (!Save(record, key, "together", first.Serial, second.Serial, now))
                    return;
                Note(host, traveler, "company");
                if (meeting != null && meeting.Subject == first.Serial && meeting.Value == second.Serial &&
                    Neighborhood.Welcome(host, first, second, now))
                    Note(host, traveler, "welcome");
                return;
            }
        }
    }
}
