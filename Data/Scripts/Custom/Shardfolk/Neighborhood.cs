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
        private const int AnswerSeconds = 10;
        private const string Visit = "public-visit/";
        private const string Heard = "neighbor/";
        private const string Met = "met/";
        private const string Work = "public-errand";
        private const string EarlierStall = Work + "/stall/";

        internal static void ForgetResidents(List<ResidentRecord> people, Dictionary<int, ResidentRecord> removed)
        {
            Recent.RemoveAll(x => removed.ContainsKey(x.First.Serial) || removed.ContainsKey(x.Second.Serial));
            foreach (ResidentRecord person in people)
                person.Memories.RemoveAll(delegate(ExperienceRecord memory)
                {
                    ResidentRecord former;
                    return removed.TryGetValue(memory.Subject, out former) &&
                        (memory.Key == Heard + former.Id || memory.Key == Met + former.Id);
                });
        }

        internal static bool PublicFact(string key)
        {
            return key == Work || key.StartsWith(Visit, StringComparison.Ordinal) ||
                key.StartsWith(EarlierStall, StringComparison.Ordinal);
        }

        internal static bool PrivateNote(string key)
        {
            return key == Alms || key.StartsWith(Heard, StringComparison.Ordinal) || key.StartsWith(Met, StringComparison.Ordinal);
        }

        // Only a firsthand visit is public. Remember who supplied hearsay for
        // private recognition, but never present it as a visit of our own.
        private static void Remember(ResidentRecord person, string key, string fact, int subject, DateTime now, int minutes, int facet)
        {
            ExperienceRecord memory = new ExperienceRecord();
            memory.Key = key;
            memory.Fact = fact;
            memory.Subject = subject;
            memory.Value = facet;
            memory.SeenUtc = now.Ticks;
            memory.ExpiresUtc = now.AddMinutes(minutes).Ticks;
            Acquaintance.Store(person, memory);
        }

        internal const string Alms = "alms-request";

        private static bool MayAsk(ResidentMobile body, ResidentRecord person, Mobile host)
        {
            if (person == null || person.Job != "Socialite" || !ResidentEconomy.Terms.Enabled ||
                World.Saving || World.Loading || !ResidentTravel.CanTravel(body, person) ||
                ResidentTravel.Busy(body) || ResidentPortal.Waiting(body) || body.Squelched ||
                host == null || host.Deleted || host.Player || host.AccessLevel != AccessLevel.Player ||
                !host.Body.IsHuman || host.Combatant != null || host.Warmode || host.Hidden ||
                host.Aggressors.Count != 0 || host.Aggressed.Count != 0 || host.Backpack == null ||
                body.Backpack == null || host.Backpack.GetAmount(typeof(Server.Items.Gold)) < 10 ||
                TurnBasedCombatBridge.IsParticipant(host) || !ActorRoutine.Perceives(body, host, 2) ||
                !host.CanSee(body) || !host.InLOS(body))
                return false;

            Server.Mobiles.BaseVendor shop = host as Server.Mobiles.BaseVendor;
            Waypoint place = Waypoint.For(host);
            if (place == null || !DailyLife.Eligible(body, place) ||
                !((place.Purpose == SiteUse.Citizen && CivicWalk.Neighbor(host)) ||
                    ((place.Purpose == SiteUse.Shop || place.Purpose == SiteUse.Hangout) &&
                    TownTrade.Regular(shop) && shop.CheckVendorAccess(body))))
                return false;

            Server.Items.Gold sample = new Server.Items.Gold(14);
            try { return ResidentEconomy.CanCarry(body, sample); }
            finally { sample.Delete(); }
        }

        internal static bool AskForAlms(ResidentMobile body, ResidentRecord person, Mobile host, DateTime now)
        {
            if (person.Job != "Socialite" || !ActorRoutine.OwnsStep(body) ||
                ResidentRegistry.ActiveProfile(body) != person || Acquaintance.Find(person, Alms, now) != null ||
                !HasTime(person, now) || !FreeToGreet(body, now) || !MayAsk(body, person, host) ||
                body.NextSkillTime > TurnBasedCombatBridge.GetTime(body))
                return false;

            // An attempt, including refusal, uses the hour. No public fact or trade income.
            Remember(person, Alms, "Asked", host.Serial, now, 60, body.Map.MapIndex);
            if (Acquaintance.Find(person, Alms, now) == null ||
                !body.UseSkill(SkillName.Begging) || body.Target == null)
                return false;
            body.Target.Invoke(body, host);
            return true;
        }

        internal static bool FinishAlms(ResidentMobile body, Mobile host, long epoch)
        {
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (person == null || host == null)
                return false;
            ExperienceRecord attempt = Acquaintance.Find(person, Alms, DateTime.UtcNow);
            if (attempt == null || attempt.Subject != host.Serial || attempt.Fact != "Asked")
                return false;
            attempt.Fact = "Interrupted";
            if (person.IntentEpoch != epoch || !MayAsk(body, person, host) || attempt.Value != body.Map.MapIndex)
                return false;
            attempt.Fact = "Attempted";
            return true;
        }

        internal static void AlmsReceived(ResidentMobile body, int amount)
        {
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            ExperienceRecord attempt = person == null ? null : Acquaintance.Find(person, Alms, DateTime.UtcNow);
            if (attempt != null && attempt.Fact == "Attempted")
            {
                attempt.Fact = "Received";
                attempt.Value = amount;
            }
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
                case SiteUse.Fibre: return "a field of fibre crops";
                case SiteUse.Wheel: return "the spinning wheel";
                case SiteUse.Loom: return "the loom";
                case SiteUse.Mill: return "the sawmill";
                case SiteUse.Mountain: return "a seam of rock";
                case SiteUse.Hangout: return "a gathering spot";
                case SiteUse.PlayerShop: return "a local stall";
            }
            return null;
        }

        internal static bool FreeToGreet(ResidentMobile speaker, DateTime now)
        {
            return Available(speaker) &&
                !Recent.Exists(x => now < x.Quiet && (x.First == speaker || x.Second == speaker));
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

        // Neighbors can know each other even on a quiet shard. Speak checks
        // each human listener independently before delivering either line.
        private static bool CanConverse(ResidentMobile first, ResidentMobile second)
        {
            return Available(first) && Available(second) && first.Region == second.Region &&
                ActorRoutine.Perceives(first, second, 6) && ActorRoutine.Perceives(second, first, 6);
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

        internal static bool ReplyDue(ResidentMobile body, DateTime utc)
        {
            foreach (Exchange chat in Recent)
                if (chat.Second == body && !chat.Answered && utc >= chat.Open && utc <= chat.Until)
                    return true;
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
                case "Miner": return FieldWork.Logger(r) ? "I like to know who buys timber." : "I like to know where the nearest forge is.";
                case "Builder": return BuilderWork.Interest(r);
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
                        case "Carpentry": return "I'm partial to working with wood.";
                        default: return "I like learning how things are made.";
                    }
                default: return "I like to see who's about.";
            }
        }

        internal static bool Firsthand(int facet, ExperienceRecord stop, DateTime utc, out SiteUse use)
        {
            use = default(SiteUse);
            return stop != null && stop.Key == Visit + stop.Fact && stop.ExpiresUtc > utc.Ticks &&
                stop.SeenUtc <= utc.Ticks && stop.Value == facet && Enum.TryParse(stop.Fact, out use) &&
                use.ToString() == stop.Fact && Place(use) != null;
        }

        internal static void Outcome(ResidentRecord profile, Waypoint site, DateTime now, string report)
        {
            int subject = site.Entity == null ? 0 : (int)site.Entity.Serial;
            if (profile.Job == "Merchant" || profile.Job == "Socialite")
            {
                // Keep the last report for conversation. An earlier refusal
                // keeps its own expiry in the same bounded public history.
                ExperienceRecord prior = Acquaintance.Find(profile, Work, now);
                if (prior != null && prior.Subject != subject && prior.Fact == MerchantWork.Passed)
                    prior.Key = EarlierStall + prior.Subject;

                if (site.Purpose == SiteUse.PlayerShop)
                {
                    ExperienceRecord previous = Acquaintance.Find(profile, EarlierStall + subject, now);
                    if (previous != null)
                        profile.Memories.Remove(previous);
                }
            }
            Remember(profile, Work, report, subject, now, 12, site.Facet.MapIndex);
        }

        internal static bool LastOutcome(ResidentRecord profile, Waypoint site, string report, DateTime now)
        {
            if (site == null || site.Entity == null || site.Facet == null)
                return false;
            ExperienceRecord note = Acquaintance.Find(profile, Work, now);
            if (site.Purpose == SiteUse.PlayerShop && (note == null || note.Subject != site.Entity.Serial))
                note = Acquaintance.Find(profile, EarlierStall + site.Entity.Serial.Value, now);
            Mobile seller = site.Entity as Mobile;
            return note != null && note.Subject == site.Entity.Serial && note.Value == site.Facet.MapIndex &&
                note.Fact == report && (seller == null || seller.CreationTime.ToUniversalTime().Ticks <= note.SeenUtc);
        }

        internal static string LastVisit(Mobile actor, ResidentRecord profile, DateTime utc)
        {
            for (int i = profile.Memories.Count - 1; i >= 0; --i)
            {
                SiteUse place;
                ExperienceRecord stop = profile.Memories[i];
                if (stop.Key == Work && stop.Value == actor.Map.MapIndex && stop.SeenUtc <= utc.Ticks &&
                    stop.ExpiresUtc > utc.Ticks)
                    return ResidentMusic.Report(actor, profile, stop.Fact);
                if (Firsthand(actor.Map.MapIndex, stop, utc, out place))
                    return ReportVisit(profile, place, stop);
            }
            return null;
        }

        internal enum Manner { Reserved, Familiar, Curious, Practical }

        internal static Manner Disposition(ResidentRecord profile)
        {
            return (Manner)DailyLife.Trait(profile, 701, 4);
        }

        internal static int OpeningChance(ResidentRecord profile)
        {
            int chance;
            switch (Disposition(profile))
            {
                case Manner.Reserved: chance = 32; break;
                case Manner.Familiar: chance = 60; break;
                case Manner.Curious: chance = 82; break;
                default: chance = 53; break;
            }
            if (profile.Job == "Socialite")
                chance = Math.Min(96, chance + 24);
            return chance;
        }

        internal static bool Initiates(ResidentRecord profile)
        {
            return DailyLife.Trait(profile, unchecked(703 + (int)profile.IntentEpoch), 100) < OpeningChance(profile);
        }

        internal static int Preference(ResidentRecord self, ResidentRecord other, int distance, DateTime utc)
        {
            int score = 12 - distance;
            string key = Met + other.Id;
            bool met = self.Memories.Exists(m => m.Key == key && m.SeenUtc <= utc.Ticks && m.ExpiresUtc > utc.Ticks);
            switch (Disposition(self))
            {
                case Manner.Reserved: return score + (met ? 2 : 0);
                case Manner.Familiar: return score + (met ? 5 : 0);
                case Manner.Curious: return score + (met ? 0 : 5);
                default:
                    bool related = self.Job == other.Job || self.Job == "Merchant" || other.Job == "Merchant" ||
                        (self.Job == "Crafter" && (other.Job == "Miner" || other.Job == "Builder")) ||
                        (other.Job == "Crafter" && (self.Job == "Miner" || self.Job == "Builder")) ||
                        (self.Job == "Adventurer" && other.Job == "Mage") ||
                        (other.Job == "Adventurer" && self.Job == "Mage");
                    return score + (related ? 4 : 0);
            }
        }

        private static readonly string[] VisitReports =
        {
            "I stopped by {0}.", "I've been over to {0}.", "I had a little time to visit {0}.",
            "I took a look around {0}.", "I've been out to {0}.", "I made a stop at {0}."
        };

        internal static string ReportVisit(ResidentRecord profile, SiteUse use, ExperienceRecord stop)
        {
            string detail = Place(use);
            if (detail == null)
                return null;
            int seed = unchecked(719 + (int)use + (int)(stop.SeenUtc / TimeSpan.TicksPerSecond));
            if (use == SiteUse.Citizen)
            {
                switch (DailyLife.Trait(profile, seed, 3))
                {
                    case 0: return "I stopped by to see a neighbor.";
                    case 1: return "I went to visit a neighbor.";
                    default: return "I had a little time to visit a neighbor.";
                }
            }
            return String.Format(VisitReports[DailyLife.Trait(profile, seed, VisitReports.Length)], detail);
        }

        private static string News(ResidentMobile body, ResidentRecord profile, ResidentRecord listener, DateTime utc, Exchange chat)
        {
            for (int i = profile.Memories.Count - 1; i >= 0; --i)
            {
                ExperienceRecord stop = profile.Memories[i];
                SiteUse place;
                if (!Firsthand(body.Map.MapIndex, stop, utc, out place))
                    continue;
                if (listener.Memories.Exists(m => m.Key == Heard + profile.Id && m.Fact == stop.Fact &&
                    m.SeenUtc >= stop.SeenUtc && m.ExpiresUtc > utc.Ticks))
                    continue;
                if (Recent.Exists(x => x.Map == body.Map && body.InRange(x.Place, 16) && x.Topic == stop.Fact))
                    continue;
                // Selecting a listener must never teach them a fact. Check the
                // actual visit again at speaking time before recording it.
                if (chat != null)
                {
                    chat.Topic = stop.Fact;
                    Remember(listener, Heard + profile.Id, stop.Fact, body.Serial, utc, 5, stop.Value);
                }
                return ReportVisit(profile, place, stop);
            }
            string local = Locality.Here(body).Voice;
            if (local != null && !Repeated(body, local))
                return local;
            string interest = Interest(profile);
            return Repeated(body, interest) ? null : interest;
        }

        internal static bool Respond(ResidentMobile body, ResidentRecord profile, DateTime local)
        {
            DateTime utc = local.ToUniversalTime();
            foreach (Exchange chat in Recent)
            {
                if (chat.Second != body || chat.Answered || utc < chat.Open)
                    continue;
                chat.Answered = true;
                if (utc > chat.Until || !CanConverse(chat.First, body) || body.Map != chat.Map ||
                    profile.IntentEpoch != chat.SecondIntent)
                    return false;
                ResidentRecord other = ResidentRegistry.ActiveProfile(chat.First);
                if (other == null || chat.FirstIntent != other.IntentEpoch)
                    return false;
                Type request = ToolStock.Maker(other) ? ToolStock.WantedBy(body, profile, utc) : null;
                string need = request == null ? null : "I'm looking for " +
                    (request.Name.EndsWith("s", StringComparison.Ordinal) ? "" : "a ") +
                    System.Text.RegularExpressions.Regex.Replace(request.Name, "([a-z])([A-Z])", "$1 $2").ToLowerInvariant() + ".";
                if (need != null && !Repeated(body, need))
                    chat.Reply = need;
                else
                {
                    request = null;
                    chat.Reply = News(body, profile, other, utc, chat);
                }
                if (chat.Reply == null)
                    return false;
                Remember(profile, Met + other.Id, FieldWork.Occupation(other), chat.First.Serial, utc, 240, chat.Map.MapIndex);
                Speak(body, chat.First, chat.Reply);
                if (request != null)
                {
                    chat.First.WantedTool = request;
                    chat.First.WantedUntil = utc.AddMinutes(5);
                }
                return true;
            }
            return false;
        }

        internal static bool HasTime(ResidentRecord person, DateTime utc)
        {
            return person != null && person.Intent != "Rest" &&
                person.ResumeUtc >= utc.Ticks + TimeSpan.TicksPerSecond * AnswerSeconds;
        }

        internal static void Arrive(ResidentMobile body, ResidentRecord profile, Waypoint site, DateTime now, bool pauseToTalk = false)
        {
            string fact = Place(site.Purpose);
            if (fact == null)
                return;
            Remember(profile, Visit + site.Purpose, site.Purpose.ToString(),
                site.Entity == null ? 0 : (int)site.Entity.Serial, now, 12, site.Facet.MapIndex);
            if (Recent.Count >= 128 || (!pauseToTalk && !HasTime(profile, now)) || !Available(body) || !Initiates(profile))
                return;
            foreach (Exchange recent in Recent)
                if (now < recent.Quiet && (recent.First == body || recent.Second == body ||
                    (recent.Map == body.Map && body.InRange(recent.Place, 16))))
                    return;

            ResidentMobile friend = null;
            int best = Int32.MinValue;
            IPooledEnumerable neighbors = body.GetMobilesInRange(6);
            try
            {
                foreach (Mobile actor in neighbors)
                {
                    ResidentMobile other = actor as ResidentMobile;
                    if (other == null || other == body || !CanConverse(body, other))
                        continue;
                    ResidentRecord peer = ResidentRegistry.ActiveProfile(other);
                    int period;
                    if (!DailyLife.Started(peer, now) || !HasTime(peer, now) ||
                        DailyLife.Current(peer, out period) == DailyLife.Shift.Night ||
                        Recent.Exists(x => now < x.Quiet && (x.First == other || x.Second == other)) ||
                        Recent.Exists(x => (x.First == other && x.Second == body) || (x.First == body && x.Second == other)) ||
                        profile.Memories.Exists(x => x.Key == Met + peer.Id && x.SeenUtc > now.AddMinutes(-8).Ticks) ||
                        peer.Memories.Exists(x => x.Key == Met + profile.Id && x.SeenUtc > now.AddMinutes(-8).Ticks))
                        continue;
                    int score = Preference(profile, peer, (int)body.GetDistanceToSqrt(other), now);
                    if ((score > best || (score == best && (int)other.Serial < (int)friend.Serial)) &&
                        News(other, peer, profile, now, null) != null)
                    {
                        friend = other;
                        best = score;
                    }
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
            chat.Until = now.AddSeconds(AnswerSeconds);
            int interval = Math.Max(Locality.Interval(body), Locality.Interval(friend));
            chat.Quiet = now.AddSeconds(interval);
            chat.Forget = now.AddSeconds(Math.Max(480, interval));
            bool familiar = profile.Memories.Exists(m => m.Key == Met + listener.Id &&
                m.SeenUtc <= now.Ticks && m.ExpiresUtc > now.Ticks);
            chat.Opening = Greeting(body, profile, familiar, (int)friend.Serial);
            if (chat.Opening == null)
                return;
            if (pauseToTalk && profile.ResumeUtc < chat.Until.Ticks)
                profile.ResumeUtc = chat.Until.Ticks;
            Recent.Add(chat);
            Remember(profile, Met + listener.Id, FieldWork.Occupation(listener), friend.Serial, now, 240, chat.Map.MapIndex);
            Speak(body, friend, String.Format(chat.Opening, friend.Name));
        }
    }
}
