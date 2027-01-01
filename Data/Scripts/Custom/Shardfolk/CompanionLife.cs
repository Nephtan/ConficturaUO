using System;
using System.Collections.Generic;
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

        private static readonly Interest Archery = new Interest("archery", typeof(Arrow), "arrows",
            new Type[] { typeof(ArcherGuildmaster), typeof(Bowyer), typeof(RangerGuildmaster) }, SkillName.Marksmanship);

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
                new Type[] { typeof(Bowyer) }, SkillName.Bowcraft)
                .For(() => DefBowFletching.CraftSystem, typeof(Bow), "a bow"),
            Archery,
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

        private static Type Ammunition(CharacterClone body)
        {
            BaseWeapon held = body.Weapon as BaseWeapon;
            if (held == null || held.Deleted || held.Parent != body)
                return null;
            if (held is BaseRanged)
                return ((BaseRanged)held).AmmoType;
            if (held is BaseWizardStaff)
                return ((BaseWizardStaff)held).AmmoType;
            if (held is BaseKilrathi)
                return ((BaseKilrathi)held).AmmoType;
            return null;
        }

        private static Interest Ranged(CharacterClone body)
        {
            Type ammo = Ammunition(body);
            if (ammo == typeof(Arrow))
                return Archery;
            string label = ammo == typeof(Bolt) ? "bolts" : ammo == typeof(HarpoonRope) ? "harpoon ropes" :
                ammo == typeof(ThrowingWeapon) ? "throwing weapons" : ammo == typeof(MageEye) ? "mage eyes" :
                ammo == typeof(Krystal) ? "krystals" : null;
            return new Interest("marksmanship", label == null ? null : ammo, label, Archery.Hosts, SkillName.Marksmanship);
        }

        private static bool MatchesBook(SpellbookType school, SkillName name)
        {
            switch (school)
            {
                case SpellbookType.Regular: return name == SkillName.Magery;
                case SpellbookType.Necromancer: return name == SkillName.Necromancy;
                case SpellbookType.Elementalism: return name == SkillName.Elementalism;
                case SpellbookType.Song: return name == SkillName.Musicianship;
                case SpellbookType.Samurai: return name == SkillName.Bushido;
                case SpellbookType.Ninja: return name == SkillName.Ninjitsu;
                case SpellbookType.Paladin:
                case SpellbookType.DeathKnight: return name == SkillName.Knightship;
                case SpellbookType.HolyMan: return name == SkillName.Spiritualism;
                case SpellbookType.Mystic: return name == SkillName.FistFighting;
            }
            return false;
        }

        private static Interest Best(CharacterClone body, out Interest second)
        {
            // A supporting skill by itself doesn't make a healer, caster, smith or fighter.
            BaseWeapon weapon = body.Weapon as BaseWeapon;
            bool armed = weapon != null && !weapon.Deleted && weapon.Parent == body;
            SkillName held = armed ? weapon.GetUsedSkill(body, true) : SkillName.FistFighting;
            Spellbook book = Spellbook.FindEquippedSpellbook(body);
            SpellbookType school = book == null || book.Deleted || book.Parent != body ?
                SpellbookType.Invalid : book.SpellbookType;
            Interest first = null;
            second = null;
            int best = 0, next = 0;
            foreach (Interest interest in Trades)
            {
                int score = 0;
                foreach (SkillName name in interest.Skills)
                {
                    if (name == SkillName.Anatomy || name == SkillName.MagicResist || name == SkillName.ArmsLore ||
                        name == SkillName.Meditation || name == SkillName.Tactics || name == SkillName.Parry)
                        continue;
                    int level = body.Skills[name].BaseFixedPoint;
                    if (level > 0 && ((armed && name == held) || MatchesBook(school, name)))
                        level += 100;
                    score = Math.Max(score, level);
                }
                if (score > best)
                {
                    next = best;
                    second = first;
                    best = score;
                    first = interest;
                }
                else if (score > next)
                {
                    next = score;
                    second = interest;
                }
            }
            if (second == Archery)
                second = Ranged(body);
            return first == Archery ? Ranged(body) : first;
        }

        private enum Activity { Rest, Walking, Visiting, Patrol, Drill, Study }

        private Activity m_Action;
        private Interest m_Interest;
        private Mobile m_Host;
        private long m_Generation, m_HostGeneration;
        private DateTime m_Next, m_Until, m_Revisit, m_ShowUntil;
        private Serial m_Last;
        private int m_Turn, m_Strides;
        private Direction m_Heading;
        private bool m_Sidestepped;

        internal static string Work(CharacterClone body)
        {
            Interest other;
            Interest focus = Best(body, out other);
            if (focus == null)
                return "I'm still finding my trade.";
            return other == null ? "I take a particular interest in " + focus.Name + "." :
                "My main interest is " + focus.Name + ". I also know a little about " + other.Name + ".";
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
            bool personal;
            return Supplies(body, visitor, out personal);
        }

        internal static string Supplies(CharacterClone body, Mobile visitor, out bool personal)
        {
            personal = false;
            Interest other;
            Interest trade = Best(body, out other);
            CompanionLife plan = body.Outing;
            if (plan != null && plan.m_Action == Activity.Visiting && plan.m_ShowUntil > DateTime.UtcNow &&
                plan.m_Interest != null && plan.AtHost(body) && body.InRange(plan.m_Host, 1) && Free(body))
                trade = plan.m_Interest;
            if (trade == null)
                return "I'm still finding my trade.";

            if (trade.Supply == null)
                return "Check what your ranged weapon takes before setting out.";
            string advice;
            int needed = trade.Requirement(out advice);
            if (CompanionParty.Guide(body) == visitor && visitor.Backpack != null && visitor.Backpack.Parent == visitor)
            {
                personal = true;
                long held = Loose(visitor, trade.Supply);
                advice += " I count " + held + " loose in your pack.";
                if (held < needed)
                    advice += " Short by " + (needed - held) + ".";
            }
            int shelf = Shelf(body, visitor, trade);
            string market = shelf > 0 ? " I see " + shelf + " for sale here." : " I can't confirm stock here.";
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
            if (plan == null || plan.m_ShowUntil <= now || !Free(body))
                return Work(body);
            Interest focus = plan.m_Interest;
            switch (plan.m_Action)
            {
                case Activity.Walking:
                    if (!plan.AtHost(body))
                        return Work(body);
                    return focus == null ? "I'm going to see who's about." :
                        "I'm heading over to learn a little more about " + focus.Name + ".";
                case Activity.Visiting:
                    if (!plan.AtHost(body) || !body.InRange(plan.m_Host, 1))
                        return Work(body);
                    return focus == null ? "I'm stopping here for the company." :
                        "I'm studying " + focus.Name + " here. Ask me 'What supplies do I need?'";
                case Activity.Patrol:
                    return "I'm keeping an eye on the paths nearby.";
                case Activity.Drill:
                    Type ammo = Ammunition(body);
                    if (ammo != null && focus.Skills[0] == SkillName.Marksmanship)
                        return BaseRanged.HasDoubleAmmo(body, ammo) ?
                            "I'm working on my aim without firing." : "I'm out of ammunition. Just practicing my stance.";
                    return "I'm practicing my footwork.";
                case Activity.Study:
                    if (focus.Skills[0] == SkillName.Healing && body.Cloth() == null)
                        return "I'm reviewing first aid. I've no bandages left.";
                    return "I'm going over what I know of " + focus.Name + ".";
                default:
                    return "I'm taking a moment to rest.";
            }
        }

        private static bool CanMeet(CharacterClone body, Mobile host, Interest trade, out long generation)
        {
            generation = 0;
            if (host == null || host.Deleted || !host.Alive || host.Hidden || host.Warmode || host.Combatant != null ||
                host.Region != body.Region || (trade != null && !trade.Matches(host)) || !ActorRoutine.Perceives(body, host, 7) ||
                !RoadGraph.PublicFloor(body.Map, host.Location))
                return false;
            Capability roles = WorldActors.Resolve(host, out generation);
            if (generation == 0 || (roles & (Capability.Summon | Capability.PlayerShop | Capability.Controlled |
                Capability.Contract | Capability.Clone | Capability.Familiar)) != 0)
                return false;
            return trade == null ? Waypoint.GatheringHost(host) || CivicWalk.Neighbor(host) :
                (roles & (Capability.Trade | Capability.Heal | Capability.Teacher)) != 0;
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

        private static bool LocalBase(CharacterClone body, Mobile original, out Point3D home)
        {
            home = original.LogoutLocation;
            Map map = body.Map;
            if (map != original.LogoutMap)
                return false;

            bool nearby = Within(home, body.Location);
            Point3D site = Point3D.Zero;
            if (!nearby && (!body.OpeningSite(out site) || Within(home, site) || !Within(site, body.Location)))
                return false;

            // Available already checked the original's offline slot and permitted region.
            if (Region.Find(home, map) != body.Region || !RoadGraph.PublicFloor(map, home))
                return false;
            if (nearby)
                return true;

            if (Region.Find(site, map) != body.Region || !RoadGraph.PublicFloor(map, site) ||
                !map.CanFit(site, 16, true, false) || !map.CanFit(body.Location, 16, true, false))
                return false;
            home = site;
            return true;
        }

        private bool Choose(CharacterClone body, Point3D home, DateTime now, Interest first, Interest second, bool company)
        {
            // Consider a secondary trade or a social stop during the same bounded scan.
            int seen = 0;
            double best = Double.MaxValue;
            IPooledEnumerable nearby = body.GetMobilesInRange(7);
            try
            {
                foreach (Mobile host in nearby)
                {
                    if (++seen > 64)
                        break;
                    if ((host.Serial == m_Last && now < m_Revisit) || !Within(home, host.Location))
                        continue;
                    bool gathering = Waypoint.GatheringHost(host) || CivicWalk.Neighbor(host);
                    Interest match = company && gathering ? null : first != null && first.Matches(host) ? first :
                        second != null && second.Matches(host) ? second : null;
                    if (match == null && !gathering)
                        continue;
                    long generation;
                    if (!CanMeet(body, host, match, out generation))
                        continue;
                    double score = body.GetDistanceToSqrt(host);
                    if (match == null ? !company : match != first)
                        score += 3;
                    if (score >= best)
                        continue;
                    best = score;
                    m_Interest = match;
                    m_Host = host;
                    m_HostGeneration = generation;
                }
            }
            finally
            {
                nearby.Free();
            }
            m_Sidestepped = false;
            m_Until = now.AddSeconds(35);
            return m_Host != null;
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

        private void Leave(DateTime now)
        {
            m_Last = m_Host.Serial;
            m_Revisit = now.AddSeconds(75);
            m_Host = null;
            m_HostGeneration = 0;
        }

        private bool Approach(CharacterClone body, Point3D home, DateTime now)
        {
            if (now < m_Until && AtHost(body) && Day(body))
            {
                Direction direction = body.GetDirectionTo(m_Host);
                if (body.InRange(m_Host, 1))
                {
                    body.Direction = direction;
                    m_Action = Activity.Visiting;
                    m_Next = now.AddSeconds(16 + (int)body.Serial % 8);
                    if (body.Body.IsHuman && !body.Mounted)
                        body.Animate(32, 5, 1, true, false, 0);
                    return true;
                }
                m_Action = Activity.Walking;
                if (Step(body, direction, home, now))
                    return true;
                if (!m_Sidestepped)
                {
                    m_Sidestepped = true;
                    int side = ((int)body.Serial & 1) == 0 ? 1 : 7;
                    if (Step(body, (Direction)(((int)direction + side) & 7), home, now))
                        return true;
                }
            }
            Leave(now);
            return false;
        }

        private void Quiet(CharacterClone body, Interest focus, DateTime now)
        {
            m_Strides = 0;
            m_Interest = focus;
            m_Action = Activity.Rest;
            m_Next = now.AddSeconds(15 + Utility.Random(15));
            if (focus == null)
                return;
            SkillName skill = focus.Skills[0];
            m_Action = skill == SkillName.Swords || skill == SkillName.Marksmanship ? Activity.Drill : Activity.Study;
            // A stance or a gesture only. No combat swing, cast, item use or skill check.
            if (body.Body.IsHuman && !body.Mounted)
                body.Animate(m_Action == Activity.Drill ? 31 : 5, 5, 1, true, false, 0);
        }

        private void Visit(CharacterClone body, Point3D home, bool local, DateTime now)
        {
            if (m_Action == Activity.Visiting)
                Leave(now);
            if (!local || !Day(body))
            {
                if (m_Host != null)
                    Leave(now);
                Interest other;
                Quiet(body, m_Turn++ % 3 == 1 ? Best(body, out other) : null, now);
                return;
            }
            if (m_Action == Activity.Patrol && m_Strides > 0)
            {
                --m_Strides;
                if (!Step(body, m_Heading, home, now))
                    Quiet(body, null, now);
                return;
            }

            if (m_Host != null && Approach(body, home, now))
                return;
            Interest second;
            Interest first = Best(body, out second);
            int turn = m_Turn++ % 5;
            if ((turn == 0 || turn == 2) && Choose(body, home, now, first, second, turn == 2))
            {
                if (!Approach(body, home, now))
                {
                    Quiet(body, m_Interest, now);
                    if (turn == 0)
                        ++m_Turn;
                }
                return;
            }
            if (turn == 0 || turn == 3)
            {
                m_Heading = body.InRange(home, 3) ? (Direction)Utility.Random(8) : body.GetDirectionTo(home);
                if (Step(body, m_Heading, home, now))
                {
                    m_Action = Activity.Patrol;
                    m_Strides = 1 + Utility.Random(3);
                    return;
                }
            }
            Quiet(body, turn == 4 ? null : turn == 2 && second != null ? second : first, now);
        }

        // A due double can find every planning slot already taken by the resident round.
        // Hold a share for its next ordinary AI turn. Never move, speak or revive AI from this queue.
        private static readonly LinkedList<CompanionLife> Waiting = new LinkedList<CompanionLife>();
        private static readonly List<CompanionLife> Held = new List<CompanionLife>();
        private LinkedListNode<CompanionLife> m_Ticket;
        private CharacterClone m_Body;
        private Region m_Area;
        private DateTime m_Expires;

        private void Withdraw()
        {
            if (m_Ticket == null)
                return;
            Held.Remove(this);
            Waiting.Remove(m_Ticket);
            m_Ticket = null;
            m_Body = null;
            m_Area = null;
        }

        private bool Current(DateTime now)
        {
            return m_Body != null && !m_Body.Deleted && m_Body.Outing == this &&
                m_Body.Region == m_Area && now <= m_Expires && WorldActors.Playable(m_Body.Map) &&
                m_Body.Map.GetSector(m_Body).Active;
        }

        private bool WaitingForTurn(CharacterClone body, DateTime now)
        {
            if (m_Ticket == null)
                return false;
            if (m_Body != body || !Current(now))
            {
                Withdraw();
                return false;
            }
            m_Expires = now.AddSeconds(2);
            return !Held.Contains(this);
        }

        private void WaitForSlot(CharacterClone body)
        {
            if (m_Ticket == null && DailyLife.CanWait(body))
            {
                m_Body = body;
                m_Area = body.Region;
                m_Expires = m_Next.AddSeconds(2);
                m_Ticket = Waiting.AddLast(this);
            }
        }

        // Just one reservation per neighborhood. Do not scan the world or the entire backlog.
        internal static void Reserve(int limit, DateTime now)
        {
            Held.Clear();
            if (limit == 0)
            {
                while (Waiting.First != null)
                    Waiting.First.Value.Withdraw();
                return;
            }
            LinkedListNode<CompanionLife> next = Waiting.First;
            for (int i = 0; i < 48 && next != null && Held.Count < limit; ++i)
            {
                CompanionLife plan = next.Value;
                next = next.Next;
                if (!plan.Current(now))
                {
                    plan.Withdraw();
                    continue;
                }
                if (now < plan.m_Next)
                    continue;
                CharacterClone body = plan.m_Body;
                if (!body.Available || !Free(body) || CompanionParty.HasSeat(body) || LocalTalk.Speaking(body, now))
                {
                    plan.Withdraw();
                    continue;
                }
                bool used = false;
                foreach (CompanionLife prior in Held)
                    if (prior.m_Area == plan.m_Area)
                        used = true;
                if (!used && DailyLife.HoldCivic(body, now))
                    Held.Add(plan);
            }
        }

        internal static bool Take(Mobile actor, DateTime now)
        {
            CharacterClone body = actor as CharacterClone;
            CompanionLife plan = body == null ? null : body.Outing;
            if (plan == null || plan.m_Body != body || !Held.Contains(plan) || !plan.Current(now))
                return false;
            plan.Withdraw();
            return true;
        }

        private static bool Free(CharacterClone body)
        {
            return !body.Warmode && body.Combatant == null && body.FocusMob == null && !body.Hidden && !body.Poisoned &&
                body.Aggressed.Count == 0 && body.Aggressors.Count == 0 && !body.BardPacified && !body.BardProvoked &&
                body.Target == null && body.Holding == null && body.Spell == null && !body.Paralyzed && !body.Frozen &&
                !body.DisallowAllMoves && !body.CantWalk && body.WalkRegion == null &&
                BandageContext.GetClockContext(body) == null && !TurnBasedCombatBridge.IsParticipant(body);
        }

        internal static bool Wander(CharacterClone body, BaseAI shell)
        {
            if (CompanionParty.HasSeat(body))
                return true;

            if (ResidentRegistry.Paused || World.Loading || World.Saving || !body.Available ||
                body.AIObject != shell || !Free(body))
            {
                body.Outing = null;
                return false;
            }

            DateTime now = DateTime.UtcNow;
            CompanionLife plan = body.Outing;
            if (plan != null && now < plan.m_Next)
                return true;

            Mobile original = body.Original;
            if (original == null || !WorldActors.Playable(body.Map) || !body.Map.GetSector(body).Active ||
                CompanionTalk.Identify(body) != LocalTalk.Voice.Double || !RoadGraph.PublicFloor(body.Map, body.Location) ||
                Locality.Interval(body) == 0)
                return false;

            Point3D home;
            bool local = LocalBase(body, original, out home);
            long generation;
            WorldActors.Resolve(body, out generation);
            if (plan == null || generation != plan.m_Generation)
            {
                body.Outing = plan = new CompanionLife();
                plan.m_Generation = generation;
            }
            if (LocalTalk.Speaking(body, now))
            {
                plan.Withdraw();
                plan.m_Next = now.AddSeconds(2);
                return true;
            }
            if (plan.WaitingForTurn(body, now))
                return true;
            plan.m_Next = now.AddSeconds(2);
            if (DailyLife.CivicSlot(body, now))
            {
                plan.Visit(body, home, local, now);
                plan.m_ShowUntil = plan.m_Next;
            }
            else
                plan.WaitForSlot(body);
            return true;
        }
    }
}
