using System;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Engines.Craft;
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

            internal readonly Type Supply;
            internal readonly string Label;
            private Func<CraftSystem> m_Craft;
            private Type m_Product;
            private string m_Project;

            internal Interest(string name, Type supply, string label, Type[] hosts, params SkillName[] skills)
            {
                Name = name;
                Supply = supply;
                Label = label;
                Hosts = hosts;
                Skills = skills;
            }

            internal Interest For(Func<CraftSystem> craft, Type product, string project)
            {
                m_Craft = craft;
                m_Product = product;
                m_Project = project;
                return this;
            }

            internal int Requirement(out string advice)
            {
                // Only describe an ordinary, single-input recipe the current shard actually offers.
                if (m_Craft != null)
                {
                    CraftItem recipe = m_Craft().CraftItems.SearchFor(m_Product);
                    if (recipe != null && recipe.RequiredExpansion == Expansion.None && recipe.Recipe == null &&
                        !recipe.UseAllRes && recipe.Resources.Count == 1)
                    {
                        CraftRes input = recipe.Resources.GetAt(0);
                        if (input.ItemType == Supply && input.Amount > 0)
                        {
                            advice = "For " + m_Project + ", bring " + input.Amount + " " + Label + ".";
                            return input.Amount;
                        }
                    }
                }
                advice = "I'd take " + Label + " for " + Name + ".";
                return 0;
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
            new Interest("metalwork", typeof(IronIngot), "iron ingots",
                new Type[] { typeof(Blacksmith), typeof(Armorer), typeof(Weaponsmith) },
                SkillName.Blacksmith, SkillName.ArmsLore)
                .For(() => DefBlacksmithy.CraftSystem, typeof(Dagger), "a dagger"),
            new Interest("ore and metals", typeof(Pickaxe), "pickaxes",
                new Type[] { typeof(Miner), typeof(Blacksmith) }, SkillName.Mining),
            new Interest("woodwork", typeof(Board), "boards",
                new Type[] { typeof(Carpenter) }, SkillName.Carpentry, SkillName.Lumberjacking)
                .For(() => DefCarpentry.CraftSystem, typeof(Stool), "a stool"),
            new Interest("cloth and leather", typeof(Leather), "leather",
                new Type[] { typeof(Tailor) }, SkillName.Tailoring)
                .For(() => DefTailoring.CraftSystem, typeof(LeatherGloves), "gloves"),
            new Interest("tools", typeof(IronIngot), "iron ingots",
                new Type[] { typeof(Tinker) }, SkillName.Tinkering, SkillName.RemoveTrap, SkillName.Lockpicking)
                .For(() => DefTinkering.CraftSystem, typeof(Scissors), "scissors"),
            new Interest("cooking", typeof(Dough), "dough",
                new Type[] { typeof(Baker), typeof(Cook), typeof(Butcher) }, SkillName.Cooking, SkillName.Tasting)
                .For(() => DefCooking.CraftSystem, typeof(BreadLoaf), "a loaf"),
            new Interest("animal care", typeof(Bandage), "bandages",
                new Type[] { typeof(AnimalTrainer) }, SkillName.Taming, SkillName.Veterinary, SkillName.Herding),
            new Interest("seafaring", typeof(FishingPole), "fishing poles",
                new Type[] { typeof(Fisherman) }, SkillName.Seafaring),
            new Interest("healing", typeof(Bandage), "bandages",
                new Type[] { typeof(Healer) }, SkillName.Healing, SkillName.Anatomy),
            new Interest("alchemy", typeof(Bottle), "empty bottles",
                new Type[] { typeof(Alchemist) }, SkillName.Alchemy, SkillName.Poisoning),
            new Interest("penmanship", typeof(BlankScroll), "blank scrolls",
                new Type[] { typeof(Scribe) }, SkillName.Inscribe, SkillName.Cartography),
            new Interest("magic", typeof(BlackPearl), "black pearls",
                new Type[] { typeof(Mage), typeof(Scribe) }, SkillName.Magery, SkillName.Mysticism,
                SkillName.Necromancy, SkillName.Elementalism, SkillName.MagicResist, SkillName.Imbuing, SkillName.Meditation,
                SkillName.Druidism, SkillName.Spiritualism),
            new Interest("music", typeof(Lute), "lutes",
                new Type[] { typeof(Bard) }, SkillName.Musicianship, SkillName.Peacemaking,
                SkillName.Discordance, SkillName.Provocation),
            new Interest("bows and arrows", typeof(Board), "boards",
                new Type[] { typeof(Bowyer) }, SkillName.Bowcraft, SkillName.Marksmanship)
                .For(() => DefBowFletching.CraftSystem, typeof(Bow), "a bow"),
            new Interest("fieldcraft", typeof(Torch), "torches",
                new Type[] { typeof(RangerGuildmaster) }, SkillName.Tracking, SkillName.Camping,
                SkillName.Stealth, SkillName.Hiding, SkillName.Searching, SkillName.Forensics),
            new Interest("close combat", typeof(Bandage), "bandages",
                new Type[] { typeof(WarriorGuildmaster), typeof(Weaponsmith), typeof(Armorer) },
                SkillName.Swords, SkillName.Fencing, SkillName.Bludgeoning, SkillName.FistFighting, SkillName.Parry,
                SkillName.Tactics, SkillName.Knightship, SkillName.Bushido, SkillName.Ninjitsu, SkillName.Throwing),
            new Interest("the market", typeof(Torch), "torches",
                new Type[] { typeof(BaseVendor) }, SkillName.Mercantile, SkillName.Psychology)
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

        private static long Loose(Mobile visitor, Type kind)
        {
            Container pack = visitor.Backpack;
            long count = 0;
            // Do not open containers, look in a bank or touch the original or the double's gear.
            foreach (Item item in pack.Items)
                if (item.GetType() == kind && !item.Deleted && item.Parent == pack && item.Amount > 0 &&
                    item.Movable && item.Visible && visitor.CanSee(item) && !CloneThings.IsReplica(item))
                    count += item.Amount;
            return count;
        }

        private static int Shelf(CharacterClone body, Mobile visitor, Interest trade)
        {
            BaseVendor nearest = null;
            double distance = Double.MaxValue;
            int seen = 0;
            IPooledEnumerable nearby = body.GetMobilesInRange(4);
            try
            {
                foreach (Mobile host in nearby)
                {
                    if (++seen > 64)
                        break;
                    BaseVendor shop = host as BaseVendor;
                    long generation;
                    if (shop == null || !trade.Matches(shop) || !TownTrade.Regular(shop) || !shop.IsActiveSeller ||
                        !shop.AtCounter(visitor) || !CanMeet(body, shop, trade, out generation) ||
                        !ActorRoutine.Perceives(visitor, shop, 4) || !shop.CanSee(visitor) || !shop.InLOS(visitor) ||
                        !shop.CheckVendorAccess(visitor))
                        continue;
                    double here = body.GetDistanceToSqrt(shop);
                    if (here < distance || (here == distance && (int)shop.Serial < (int)nearest.Serial))
                    {
                        distance = here;
                        nearest = shop;
                    }
                }
            }
            finally
            {
                nearby.Free();
            }
            // Read one visible line on demand. Never trigger a restock, hold a price or reserve goods.
            GenericBuyInfo line = nearest == null ? null : TownTrade.Find(nearest, trade.Supply);
            return line == null ? 0 : line.Amount;
        }

        internal static string Supplies(CharacterClone body, Mobile visitor)
        {
            if (body.Paid && (body.ControlMaster != visitor || !body.InService))
                return "I discuss supplies with my hirer in private.";
            Interest trade = Best(body);
            if (trade == null)
                return "I'm still finding my trade.";

            string advice;
            int needed = trade.Requirement(out advice);
            if (body.Paid && visitor.Backpack != null && visitor.Backpack.Parent == visitor)
            {
                long held = Loose(visitor, trade.Supply);
                advice += " I count " + held + " loose in your pack.";
                if (held < needed)
                    advice += " Short by " + (needed - held) + ".";
            }
            int shelf = Shelf(body, visitor, trade);
            string market = shelf > 0 ? " I see " + shelf + " for sale here." : " I see none for sale.";
            return advice.Length + market.Length <= 103 ? advice + market : advice;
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
                return "I'm studying " + plan.m_Interest.Name + " here. Ask me 'What supplies do I need?'";
            if (!Day(body))
                return "It's quiet time for me. I'll be looking about again in daylight.";
            return Work(body);
        }

        private static bool CanMeet(CharacterClone body, Mobile host, Interest trade, out long generation)
        {
            generation = 0;
            if (host == null || host.Deleted || !host.Alive || host.Hidden || host.Warmode || host.Combatant != null ||
                host.Region != body.Region || !trade.Matches(host) || !ActorRoutine.Perceives(body, host, 7) ||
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
            return CanMeet(body, m_Host, m_Interest, out current) && current == m_HostGeneration;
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
                    if (!Within(home, host.Location) || !CanMeet(body, host, m_Interest, out generation))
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
                        if (body.Body.IsHuman && !body.Mounted)
                            body.Animate(32, 5, 1, true, false, 0);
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
