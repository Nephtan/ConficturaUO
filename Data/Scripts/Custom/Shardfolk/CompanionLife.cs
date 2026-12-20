using System;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Runs only at OmniAI's existing idle-walk decision. No second clock, inventory or experience.
    internal sealed class CompanionLife
    {
        private sealed class Interest
        {
            internal readonly string Name;
            internal readonly SkillName[] Skills;
            internal readonly Type[] Hosts;

            internal Interest(string name, Type[] hosts, params SkillName[] skills)
            {
                Name = name;
                Hosts = hosts;
                Skills = skills;
            }

            internal bool Matches(Mobile host)
            {
                foreach (Type type in Hosts)
                    if (type.IsInstanceOfType(host))
                        return true;
                return false;
            }
        }

        private static readonly Interest[] Trades = new Interest[]
        {
            new Interest("metalwork", new Type[] { typeof(Blacksmith), typeof(Armorer), typeof(Weaponsmith) },
                SkillName.Blacksmith, SkillName.ArmsLore),
            new Interest("ore and metals", new Type[] { typeof(Miner), typeof(Blacksmith) }, SkillName.Mining),
            new Interest("woodwork", new Type[] { typeof(Carpenter) }, SkillName.Carpentry, SkillName.Lumberjacking),
            new Interest("cloth and leather", new Type[] { typeof(Tailor) }, SkillName.Tailoring),
            new Interest("tools", new Type[] { typeof(Tinker) }, SkillName.Tinkering, SkillName.RemoveTrap, SkillName.Lockpicking),
            new Interest("cooking", new Type[] { typeof(Baker), typeof(Cook), typeof(Butcher) }, SkillName.Cooking, SkillName.Tasting),
            new Interest("animal care", new Type[] { typeof(AnimalTrainer) }, SkillName.Taming, SkillName.Veterinary, SkillName.Herding),
            new Interest("seafaring", new Type[] { typeof(Fisherman) }, SkillName.Seafaring),
            new Interest("healing", new Type[] { typeof(Healer) }, SkillName.Healing, SkillName.Anatomy),
            new Interest("alchemy", new Type[] { typeof(Alchemist) }, SkillName.Alchemy, SkillName.Poisoning),
            new Interest("penmanship", new Type[] { typeof(Scribe) }, SkillName.Inscribe, SkillName.Cartography),
            new Interest("magic", new Type[] { typeof(Mage), typeof(Scribe) }, SkillName.Magery, SkillName.Mysticism,
                SkillName.Necromancy, SkillName.Elementalism, SkillName.MagicResist, SkillName.Imbuing, SkillName.Meditation,
                SkillName.Druidism, SkillName.Spiritualism),
            new Interest("music", new Type[] { typeof(Bard) }, SkillName.Musicianship, SkillName.Peacemaking,
                SkillName.Discordance, SkillName.Provocation),
            new Interest("bows and arrows", new Type[] { typeof(Bowyer) }, SkillName.Bowcraft, SkillName.Marksmanship),
            new Interest("fieldcraft", new Type[] { typeof(RangerGuildmaster) }, SkillName.Tracking, SkillName.Camping,
                SkillName.Stealth, SkillName.Hiding, SkillName.Searching, SkillName.Forensics),
            new Interest("close combat", new Type[] { typeof(WarriorGuildmaster), typeof(Weaponsmith), typeof(Armorer) },
                SkillName.Swords, SkillName.Fencing, SkillName.Bludgeoning, SkillName.FistFighting, SkillName.Parry,
                SkillName.Tactics, SkillName.Knightship, SkillName.Bushido, SkillName.Ninjitsu, SkillName.Throwing),
            new Interest("the market", new Type[] { typeof(BaseVendor) }, SkillName.Mercantile, SkillName.Psychology)
        };

        private static Interest Best(CharacterClone body)
        {
            int best = 0;
            Interest selected = null;
            foreach (Interest interest in Trades)
                foreach (SkillName name in interest.Skills)
                {
                    int value = body.Skills[name].BaseFixedPoint;
                    if (value > best)
                    {
                        best = value;
                        selected = interest;
                    }
                }
            return selected;
        }

        private Interest m_Interest;
        private Mobile m_Host;
        private long m_Generation, m_HostGeneration;
        private DateTime m_Next, m_Until;
        private bool m_Watching, m_Return;

        internal static string Work(CharacterClone body)
        {
            Interest focus = Best(body);
            if (focus == null)
                return "I'm still finding my trade.";
            return (body.Paid ? "I'm on duty. My specialty is " : "I take a particular interest in ") + focus.Name + ".";
        }

        private static bool Day(CharacterClone body)
        {
            int hour, minute;
            Clock.GetTime(body.Map, body.X, body.Y, out hour, out minute);
            return hour >= 7 && hour < 20;
        }

        internal static string Today(CharacterClone body, DateTime now)
        {
            CompanionLife plan = body.Outing;
            if (plan != null && plan.m_Watching && plan.m_Next > now && plan.AtHost(body) && body.InRange(plan.m_Host, 1))
                return "I'm watching how they go about their work. My interest is " + plan.m_Interest.Name + ".";
            if (!Day(body))
                return "It's quiet time for me. I'll be looking about again in daylight.";
            return Work(body);
        }

        private bool CanMeet(CharacterClone body, Mobile host, out long generation)
        {
            generation = 0;
            if (host == null || host.Deleted || !host.Alive || host.Hidden || host.Warmode || host.Combatant != null ||
                host.Region != body.Region || !m_Interest.Matches(host) || !ActorRoutine.Perceives(body, host, 7) ||
                !RoadGraph.PublicFloor(body.Map, host.Location))
                return false;
            Capability roles = WorldActors.Resolve(host, out generation);
            return generation != 0 && (roles & (Capability.Trade | Capability.Heal | Capability.Teacher)) != 0 &&
                (roles & (Capability.Summon | Capability.PlayerShop | Capability.Controlled | Capability.Contract |
                    Capability.Clone | Capability.Familiar)) == 0;
        }

        private bool AtHost(CharacterClone body)
        {
            long current;
            return CanMeet(body, m_Host, out current) && current == m_HostGeneration;
        }

        private static bool Within(Point3D home, Point3D point)
        {
            return Math.Abs(point.X - home.X) <= 6 && Math.Abs(point.Y - home.Y) <= 6 && Math.Abs(point.Z - home.Z) <= 8;
        }

        private void Choose(CharacterClone body, Point3D home, DateTime now)
        {
            m_Interest = Best(body);
            if (m_Interest == null)
                return;
            double best = Double.MaxValue;
            int seen = 0;
            IPooledEnumerable nearby = body.GetMobilesInRange(7);
            try
            {
                foreach (Mobile host in nearby)
                {
                    if (++seen > 64)
                        break;
                    long generation;
                    if (!Within(home, host.Location) || !CanMeet(body, host, out generation))
                        continue;
                    double distance = body.GetDistanceToSqrt(host);
                    if (distance < best)
                    {
                        best = distance;
                        m_Host = host;
                        m_HostGeneration = generation;
                    }
                }
            }
            finally
            {
                nearby.Free();
            }
            m_Until = now.AddSeconds(35);
        }

        private static bool Step(CharacterClone body, Direction direction, Point3D home, DateTime now)
        {
            int x = body.X, y = body.Y, z;
            Server.Movement.Movement.Offset(direction, ref x, ref y);
            if (!Server.Movement.Movement.CheckMovement(body, direction, out z))
                return false;
            Point3D next = new Point3D(x, y, z);
            if (!Within(home, next) || Region.Find(next, body.Map) != body.Region || !body.InLOS(next) ||
                !StandingSpots.Available(body.Map, next, null, now))
                return false;
            body.Direction = direction;
            return body.Move(direction);
        }

        private bool Visit(CharacterClone body, Point3D home, DateTime now)
        {
            if (m_Watching)
            {
                m_Host = null;
                m_Watching = false;
                m_Return = true;
            }

            if (m_Host == null && !m_Return && Day(body))
                Choose(body, home, now);
            if (m_Host != null)
            {
                if (now < m_Until && AtHost(body) && Day(body))
                {
                    if (body.InRange(m_Host, 1))
                    {
                        body.Direction = body.GetDirectionTo(m_Host);
                        m_Watching = true;
                        m_Next = now.AddSeconds(16 + (int)body.Serial % 8);
                        return true;
                    }
                    if (Step(body, body.GetDirectionTo(m_Host), home, now))
                        return true;
                }
                m_Host = null;
                m_Return = true;
                m_Next = now.AddSeconds(4);
                return true;
            }

            if (body.Location != home)
            {
                m_Return = true;
                if (!Step(body, body.GetDirectionTo(home), home, now))
                    m_Next = now.AddSeconds(9);
                return true;
            }

            if (!m_Return && Day(body))
            {
                // No appropriate shop in sight. Take a short turn near the point of arrival.
                Step(body, (Direction)Utility.Random(8), home, now);
                m_Return = true;
                m_Next = now.AddSeconds(10);
            }
            else
            {
                m_Return = false;
                m_Next = now.AddSeconds(32 + (int)body.Serial % 23);
            }
            return true;
        }

        internal static bool Wander(CharacterClone body, BaseAI shell)
        {
            if (ResidentRegistry.Paused || World.Loading || World.Saving || body.Controlled || body.Paid ||
                body.AIObject != shell || body.ControlMaster != null || body.IsHired || body.Summoned ||
                body.Warmode || body.Combatant != null || body.FocusMob != null || body.Hidden || body.Poisoned ||
                body.Aggressed.Count != 0 || body.Aggressors.Count != 0 || body.BardPacified || body.BardProvoked ||
                body.Target != null || body.Holding != null || body.Spell != null || body.Paralyzed || body.Frozen ||
                body.DisallowAllMoves || body.CantWalk || body.WalkRegion != null || TurnBasedCombatBridge.IsParticipant(body))
                return false;

            DateTime now = DateTime.UtcNow;
            CompanionLife plan = body.Outing;
            if (plan != null && now < plan.m_Next)
                return true;

            Mobile original = body.Original;
            if (original == null || body.Map != original.LogoutMap || !Within(original.LogoutLocation, body.Location) ||
                !body.Map.GetSector(body).Active || CompanionTalk.Identify(body) != LocalTalk.Voice.Double)
                return false;
            Point3D home = original.LogoutLocation;
            if (Region.Find(home, body.Map) != body.Region || !RoadGraph.PublicFloor(body.Map, home) ||
                !RoadGraph.PublicFloor(body.Map, body.Location) || Locality.Interval(body) == 0)
                return false;
            long generation;
            WorldActors.Resolve(body, out generation);
            if (plan == null || generation != plan.m_Generation)
            {
                body.Outing = plan = new CompanionLife();
                plan.m_Generation = generation;
            }
            plan.m_Next = now.AddSeconds(2);
            if (DailyLife.CivicSlot(body, now) && !LocalTalk.Speaking(body, now))
                return plan.Visit(body, home, now);
            return true;
        }
    }
}
