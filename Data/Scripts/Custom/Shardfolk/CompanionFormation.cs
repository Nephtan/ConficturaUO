using System;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Items;
using Server.Misc;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Choose open steps during formation movement and an ordered approach.
    // BaseAI still owns each hire's movement clock, path and combat decisions.
    internal static class CompanionFormation
    {
        private enum Place
        {
            Front,
            Flank,
            Rear
        }

        // Relative to the leader facing north. At most two contracts and one paid double.
        private static readonly int[,] Slots =
        {
            { 7, 1, 0 },
            { 6, 2, 5 },
            { 4, 3, 5 }
        };

        private static Place Position(BaseCreature body)
        {
            CharacterClone copy = body as CharacterClone;
            if (copy != null)
            {
                // Use the actual snapshot's effective weapon and magic reach.
                if (copy.RangeFight == 10)
                    return Place.Flank;
                return copy.RangeFight > 1 ? Place.Rear : Place.Front;
            }
            if (body is HenchmanArcher || body.AI == AIType.AI_Archer)
                return Place.Flank;
            if (body is HenchmanWizard || body.AI == AIType.AI_Mage)
                return Place.Rear;
            return Place.Front;
        }

        private static bool Traveling(BaseCreature body, PlayerMobile owner)
        {
            if (body == null || body.Deleted || !body.Alive || body.IsDeadPet ||
                body.Summoned || body.Map != owner.Map || body.Region != owner.Region ||
                body.Hidden || body.Combatant != null || body.Frozen || body.Paralyzed || body.Spell != null ||
                body.CantWalk || body.DisallowAllMoves || body.BardPacified || body.BardProvoked ||
                body.WalkRegion != null || body.TargetLocation != null || !body.InRange(owner, body.RangePerception) ||
                TurnBasedCombatBridge.IsParticipant(body))
                return false;

            CharacterClone copy = body as CharacterClone;
            if (copy != null)
                return CompanionParty.Guide(copy) == owner;
            if (!body.Controlled || body.ControlMaster != owner ||
                (body.ControlOrder != OrderType.Guard && body.ControlOrder != OrderType.Come &&
                !(body.ControlOrder == OrderType.Follow && body.ControlTarget == owner)))
                return false;
            return HenchmanFunctions.IsHenchman(body) && HenchmanFunctions.Deployed(body);
        }

        private static int Goal(PlayerMobile owner, BaseCreature member, BaseCreature first, BaseCreature second)
        {
            Place place = Position(member);
            int rank = 0;
            if (first != null && first.Serial.Value < member.Serial.Value && Position(first) == place)
                ++rank;
            if (second != null && second.Serial.Value < member.Serial.Value && Position(second) == place)
                ++rank;
            return ((int)owner.Direction + Slots[(int)place, rank]) & 7;
        }

        // Each companion occupies one of eight squares around the leader. Pack each
        // square as three bits, with the current actor first. There are only 56
        // distinct pairs and 336 distinct trios. No world objects enter the cache.
        private static readonly byte[][] Pairs = new byte[64][];
        private static readonly byte[][] Trios = new byte[512][];

        // Keep one recent obstruction pattern per destination. Busy streets must
        // not build an unbounded cache or retain a reference to a former follower.
        private static readonly byte[][] BlockedPairs = new byte[64][];
        private static readonly byte[][] BlockedTrios = new byte[512][];
        private static readonly int[] PairMask = new int[64];
        private static readonly int[] TrioMask = new int[512];

        private static int Taken(int state, int members)
        {
            int taken = (1 << (state & 7)) | (1 << ((state >> 3) & 7));
            if (members == 3)
                taken |= 1 << (state >> 6);
            return taken;
        }

        private static byte[] Costs(int goal, int members)
        {
            return Costs(goal, members, 0);
        }

        private static byte[] Costs(int goal, int members, int blocked)
        {
            byte[][] cache = members == 2 ? Pairs : Trios;
            int[] masks = null;
            if (blocked != 0)
            {
                if ((Taken(goal, members) & blocked) != 0)
                    return null;
                cache = members == 2 ? BlockedPairs : BlockedTrios;
                masks = members == 2 ? PairMask : TrioMask;
            }
            if (cache[goal] != null && (masks == null || masks[goal] == blocked))
                return cache[goal];

            // Work backward from the assigned places. One legal step by any
            // member may improve the group, even when that member has to yield.
            byte[] cost = new byte[cache.Length];
            int[] queue = new int[cost.Length];
            int start = 0, end = 0;
            queue[end++] = goal;
            cost[goal] = 1;
            while (start < end)
            {
                int state = queue[start++];
                int taken = blocked | Taken(state, members);
                for (int shift = 0; shift < members * 3; shift += 3)
                {
                    int side = (state >> shift) & 7;
                    // Edge midpoints also connect diagonally to the next midpoint.
                    int reach = (side & 1) == 0 ? 2 : 1;
                    for (int delta = -reach; delta <= reach; ++delta)
                    {
                        int next = (side + delta) & 7;
                        if ((taken & (1 << next)) != 0)
                            continue;

                        int move = state + ((next - side) << shift);
                        if (cost[move] == 0)
                        {
                            cost[move] = (byte)(cost[state] + 1);
                            queue[end++] = move;
                        }
                    }
                }
            }
            if (masks != null)
                masks[goal] = blocked;
            cache[goal] = cost;
            return cost;
        }

        private static int Side(PlayerMobile owner, int x, int y)
        {
            if (Math.Abs(x - owner.X) > 1 || Math.Abs(y - owner.Y) > 1 || (x == owner.X && y == owner.Y))
                return -1;
            return (int)owner.GetDirectionTo(x, y) & 7;
        }

        private static byte[] GroupCosts(PlayerMobile owner, BaseCreature body, BaseCreature first, BaseCreature second,
            int side, DateTime now, out int state)
        {
            state = 0;
            if (first == null)
                return null;
            int a = Side(owner, body.X, body.Y);
            int b = Side(owner, first.X, first.Y);
            if (a < 0 || b < 0 || a == b)
                return null;

            state = a | (b << 3);
            int goal = side | (Goal(owner, first, body, second) << 3);
            int members = second == null ? 2 : 3;
            if (second != null)
            {
                int c = Side(owner, second.X, second.Y);
                if (c < 0 || c == a || c == b)
                    return null;
                state |= c << 6;
                goal |= Goal(owner, second, body, first) << 6;
            }
            if (state == goal)
                return Costs(goal, members);

            // Leave the group's own squares open for cooperative moves. Check the
            // actual recipient's terrain, line of sight and occupancy again on each step.
            int taken = Taken(state, members);
            int blocked = 0;
            for (int i = 0; i < 8; ++i)
            {
                if ((taken & (1 << i)) != 0)
                    continue;
                int x = owner.X, y = owner.Y;
                Server.Movement.Movement.Offset((Direction)i, ref x, ref y);
                bool open = false;
                foreach (Point3D p in StandingSpots.Levels(body.Map, x, y, owner.Z))
                {
                    if (Region.Find(p, body.Map) == body.Region && StandingSpots.Available(body.Map, p, null, now))
                    {
                        open = true;
                        break;
                    }
                }
                if (!open)
                    blocked |= 1 << i;
            }

            byte[] route = Costs(goal, members, blocked);
            // When a destination itself is taken, allow only legal moves that
            // improve normal spacing until the obstruction goes away.
            return route != null && route[state] != 0 ? route : Costs(goal, members);
        }

        private static int Distance(int x, int y, int goalX, int goalY)
        {
            int dx = Math.Abs(goalX - x);
            int dy = Math.Abs(goalY - y);
            return 2 * Math.Max(dx, dy) + Math.Min(dx, dy);
        }

        private static bool Clear(BaseCreature body, Point3D next, DateTime now)
        {
            return Region.Find(next, body.Map) == body.Region && body.InLOS(next) &&
                StandingSpots.Available(body.Map, next, null, now);
        }

        // Preserve native pursuit unless the next step would overwrite another
        // combatant's position. BaseAI pays for at most one step on its own clock.
        internal static bool Divert(BaseCreature body, ref Direction heading, out bool hold)
        {
            hold = false;
            if (body.Combatant == null ||
                body.Party == null || body.WalkRegion != null || body.Map == null ||
                !CompanionParty.Closing(body))
                return false;

            Mobile foe = body.Combatant;
            int x = body.X, y = body.Y, z;
            Server.Movement.Movement.Offset(heading, ref x, ref y);
            if (!body.CheckMovement(heading, out z) || !RoadGraph.Occupied(body.Map, new Point3D(x, y, z), body))
                return false;

            hold = true;
            int before = RoadGraph.Distance(body.Location, foe.Location);
            int intended = Math.Max(Math.Abs(x - foe.X), Math.Abs(y - foe.Y));
            if (intended >= before || before <= 1 || !ActorRoutine.OwnsClock(body))
                return true;

            DateTime now = DateTime.UtcNow;
            int best = Int32.MaxValue;
            Direction chosen = heading;
            for (int i = 0; i < 8; ++i)
            {
                Direction step = (Direction)i;
                x = body.X;
                y = body.Y;
                Server.Movement.Movement.Offset(step, ref x, ref y);
                int next = Math.Max(Math.Abs(x - foe.X), Math.Abs(y - foe.Y));
                int score = Distance(x, y, foe.X, foe.Y);
                if (next == 0 || next >= before || score >= best || !body.CheckMovement(step, out z))
                    continue;

                Point3D point = new Point3D(x, y, z);
                if (!Clear(body, point, now) || !StandingSpots.Near(body.Map, point, foe.Location, next))
                    continue;

                best = score;
                chosen = step | (heading & Direction.Running);
                hold = false;
            }
            if (hold && before <= 3 && FindSpace(body, foe, body.X, body.Y, now, out chosen))
            {
                chosen |= heading & Direction.Running;
                hold = false;
            }
            if (!hold)
                heading = chosen;
            return true;
        }

        private struct Step
        {
            public Point3D Point;
            public Direction First;
        }

        // Search only the last three tiles around a leader or foe. A detour may need
        // a sideways step first. Keep one reachable floor per column and perform
        // only the first move, then reconsider on the next ordinary AI tick.
        private static bool FindSpace(Mobile body, Mobile anchor, int goalX, int goalY, DateTime now, out Direction chosen)
        {
            chosen = Direction.North;
            ResidentMobile resident = body as ResidentMobile;
            RoadGraph road = resident == null ? null : RoadGraph.For(body.Map);
            if (!body.InRange(anchor, 3) || (resident != null && road == null))
                return false;

            Step[] queue = new Step[49];
            queue[0].Point = body.Location;
            int head = 0, tail = 1;
            ulong seen = 1UL << ((body.X - anchor.X + 3) + 7 * (body.Y - anchor.Y + 3));
            while (head < tail)
            {
                int end = tail;
                int best = Int32.MaxValue;
                while (head < end)
                {
                    bool initial = head == 0;
                    Step from = queue[head++];
                    for (int n = 0; n < 8; ++n)
                    {
                        Direction dir = (Direction)n;
                        int x = from.Point.X, y = from.Point.Y, z;
                        Server.Movement.Movement.Offset(dir, ref x, ref y);
                        int dx = x - anchor.X, dy = y - anchor.Y;
                        int range = Math.Max(Math.Abs(dx), Math.Abs(dy));
                        if (range == 0 || range > 3 || (best != Int32.MaxValue && range > 1))
                            continue;
                        ulong bit = 1UL << ((dx + 3) + 7 * (dy + 3));
                        if ((seen & bit) != 0)
                            continue;
                        Point3D next;
                        if (resident != null)
                        {
                            RoadGraph.Link edge = road.Probe(resident, from.Point, dir, null);
                            if (edge == null || edge.Door != null ||
                                !StandingSpots.Available(body.Map, edge.End, resident, now) ||
                                !StandingSpots.Near(body.Map, edge.End, anchor.Location, 3))
                                continue;
                            next = edge.End;
                        }
                        else
                        {
                            if (!Server.Movement.Movement.CheckMovement(body, body.Map, from.Point, dir, out z))
                                continue;
                            next = new Point3D(x, y, z);
                            if (!Clear((BaseCreature)body, next, now))
                                continue;
                        }
                        seen |= bit;
                        Direction first = initial ? dir : from.First;
                        if (range == 1)
                        {
                            int score = Distance(x, y, goalX, goalY);
                            if (score < best)
                            {
                                best = score;
                                chosen = first;
                            }
                        }
                        else
                            queue[tail++] = new Step { Point = next, First = first };
                    }
                }
                if (best != Int32.MaxValue)
                    return true;
            }
            return false;
        }

        internal static bool Flank(ResidentMobile body, Mobile foe)
        {
            Direction heading;
            if (!FindSpace(body, foe, body.X, body.Y, DateTime.UtcNow, out heading))
                return false;
            Map map = body.Map;
            RoadGraph.Link step = RoadGraph.For(map).Probe(body, body.Location, heading, null);
            if (step == null || step.Door != null || !StandingSpots.Available(map, step.End, body, DateTime.UtcNow))
                return false;
            body.Direction = heading;
            return body.Move(heading) && body.Map == map && body.Location == step.End;
        }

        // Measure progress around the ring. Straight-line distance cannot guide
        // a companion around the owner after an about-face.
        private static int Score(Mobile owner, int x, int y, int side, int radius)
        {
            int dx = x - owner.X, dy = y - owner.Y;
            int range = Math.Max(Math.Abs(dx), Math.Abs(dy));
            if (range == 0 || range > 3)
                return Int32.MaxValue;
            int perimeter = range * 8;
            int index = dy == -range ? (dx + perimeter) % perimeter :
                dx == range ? range * 2 + dy :
                dy == range ? range * 4 - dx : range * 6 - dy;
            int difference = Math.Abs(index - side * range);
            return Math.Abs(range - radius) * 16 + Math.Min(difference, perimeter - difference);
        }

        private static RoadGraph.Link ObsidianStep(RoadGraph road, ResidentMobile body, Mobile owner,
            Direction heading, int x, int y, DateTime now)
        {
            Map map = body.Map;
            if (x < 0 || y < 0 || x >= map.Width || y >= map.Height)
                return null;

            foreach (Item item in map.GetSector(x, y).Items)
            {
                if (item.X != x || item.Y != y || item.Deleted || item.GetType() != typeof(ApproachObsidian) ||
                    item.Parent != null || item.Map != map || item.BlocksFit || item.Movable)
                    continue;

                if (!CompanionParty.CanFollowThroughObsidian(body, owner))
                    return null;
                RoadGraph.Link step = road.Probe(body, body.Location, heading, item);
                if (step != null && step.Door == null && step.End == item.Location &&
                    map.CanFit(step.End, 16, true, false) && StandingSpots.Free(map, step.End, body, now))
                    return step;
            }
            return null;
        }

        private static int RallyScore(Mobile owner, int x, int y, int side, int radius, Mobile avoid)
        {
            int range = Math.Max(Math.Abs(x - owner.X), Math.Abs(y - owner.Y));
            if (avoid == null || range == 0)
                return Score(owner, x, y, side, radius);

            // Outside the formation, reward closing on the leader. Inside
            // melee range, increasing clearance takes priority over position.
            int position = range <= 3 ? Score(owner, x, y, side, radius) :
                range * 16 + Math.Min(Math.Abs(x - owner.X), Math.Abs(y - owner.Y));
            int danger = Math.Max(Math.Abs(x - avoid.X), Math.Abs(y - avoid.Y));
            return position + Math.Max(0, 4 - danger) * 512;
        }

        // The resident scheduler owns the clock. Evaluate one step on the real
        // floor, checking again after a hire, a player or another resident moves.
        internal static bool TakePlace(ResidentMobile body, Mobile owner, int side, int radius, Mobile avoid,
            Point3D? landing)
        {
            Map map = body.Map;
            RoadGraph road = RoadGraph.For(map);
            if (road == null || body.CantWalk || body.Mount != null || body.Spell != null ||
                body.Target != null || body.Holding != null || body.Frozen || body.Paralyzed ||
                !RoadGraph.PublicFloor(map, body.Location))
                return false;

            int best = (landing == body.Location || RoadGraph.Occupied(map, body.Location, body)) ?
                Int32.MaxValue : RallyScore(owner, body.X, body.Y, side, radius, avoid);
            if (best == 0)
                return false;

            DateTime now = DateTime.UtcNow;
            RoadGraph.Link chosen = null;
            for (int i = 0; i < 8; ++i)
            {
                Direction heading = (Direction)i;
                int a = body.X, b = body.Y;
                Server.Movement.Movement.Offset(heading, ref a, ref b);
                if (avoid != null && Math.Max(Math.Abs(a - avoid.X), Math.Abs(b - avoid.Y)) <
                    Math.Min(4, RoadGraph.Distance(body.Location, avoid.Location) + 1))
                    continue;
                int score = RallyScore(owner, a, b, side, radius, avoid);
                if (score >= best)
                    continue;
                RoadGraph.Link step = road.Probe(body, body.Location, heading, null);
                if (step == null && avoid == null)
                    step = ObsidianStep(road, body, owner, heading, a, b, now);
                else if (step != null && !StandingSpots.Available(map, step.End, body, now))
                    continue;
                if (step == null || step.Door != null || landing == step.End ||
                    !StandingSpots.Near(map, step.End, owner.Location, avoid == null ? 3 : 18))
                    continue;

                chosen = step;
                best = score;
            }
            if (chosen == null)
                return false;

            body.Direction = chosen.Heading;
            return body.Move(chosen.Heading) && body.Map == map && body.Location == chosen.End;
        }

        internal static bool Approach(BaseAI ai, BaseCreature body, Mobile target, out bool arrived)
        {
            arrived = false;
            if (!(body is CharacterClone) && !HenchmanFunctions.IsHenchman(body))
                return false;

            PlayerMobile owner = target as PlayerMobile;
            if (owner == null || owner.Deleted || !owner.Alive || owner.Hidden ||
                owner.Combatant != null || body.AIObject != ai ||
                !body.InRange(owner, 3) || World.Loading || World.Saving || ResidentRegistry.Paused ||
                MyServerSettings.FriendsAvoidHeels() || !ResidentRegistry.IsHumanOnline(owner) ||
                TurnBasedCombatBridge.IsParticipant(owner) || !Traveling(body, owner) || !body.InLOS(owner) ||
                !RoadGraph.PublicFloor(body.Map, body.Location) || !RoadGraph.PublicFloor(owner.Map, owner.Location))
                return false;

            BaseCreature first = null, second = null;
            bool listed = false;
            foreach (Mobile mobile in owner.AllFollowers)
            {
                BaseCreature other = mobile as BaseCreature;
                if (other == body)
                {
                    listed = true;
                    continue;
                }
                if (!Traveling(other, owner))
                    continue;
                if (first == null)
                    first = other;
                else if (second == null)
                    second = other;
                else
                    return false;
            }
            // Only the leader guides party doubles. A guide check can synchronously
            // disconnect the leader and withdraw companions from this very roster.
            Server.Engines.PartySystem.Party party = Server.Engines.PartySystem.Party.Get(owner);
            if (party != null && party.Leader == owner)
            {
                int count = party.Count;
                for (int i = 0; i < count && party.Count == count; ++i)
                {
                    CharacterClone other = party[i].Mobile as CharacterClone;
                    if (other == null)
                        continue;
                    if (other == body)
                        listed = true;
                    else if (Traveling(other, owner))
                    {
                        if (first == null)
                            first = other;
                        else if (second == null)
                            second = other;
                        else
                            return false;
                    }
                }
                if (party.Count != count)
                    return true; // Skip this step, including the native follow fallback.
            }
            if (!listed || (first == null && !body.IsOfflineDouble && !CompanionParty.NearbyResident(owner)))
                return false;

            int x = owner.X, y = owner.Y;
            int side = Goal(owner, body, first, second);
            Server.Movement.Movement.Offset((Direction)side, ref x, ref y);
            bool crowded = RoadGraph.Occupied(body.Map, body.Location, body);
            arrived = body.InRange(owner, 1) && !crowded;
            if (!ai.CheckMove())
                return true;

            DateTime now = DateTime.UtcNow;
            Direction chosen;
            if (!body.InRange(owner, 1))
            {
                if (FindSpace(body, owner, x, y, now, out chosen))
                    ai.StepInFormation(chosen);
                arrived = !body.Deleted && body.Map == owner.Map && body.InRange(owner, 1)
                    && !RoadGraph.Occupied(body.Map, body.Location, body);
                return true;
            }

            int state;
            byte[] costs = GroupCosts(owner, body, first, second, side, now, out state);
            int score = Distance(body.X, body.Y, x, y);
            if (costs != null && !crowded && costs[state] == 1)
                return true;

            // Before everyone is alongside, prefer closing the distance to the
            // leader. A blocked rear square must not cause a fallback onto a friend.
            int range = Math.Max(Math.Abs(body.X - owner.X), Math.Abs(body.Y - owner.Y));
            int best = crowded ? Int32.MaxValue : costs != null ? costs[state] : range * 16 + score;
            chosen = Direction.North;
            bool found = false;
            for (int n = 0; n < 8; ++n)
            {
                Direction direction = (Direction)n;
                int a = body.X, b = body.Y, z;
                Server.Movement.Movement.Offset(direction, ref a, ref b);
                int nextRange = Math.Max(Math.Abs(a - owner.X), Math.Abs(b - owner.Y));
                if (nextRange == 0 || (arrived && nextRange > 1))
                    continue;

                int distance;
                if (costs != null && nextRange == 1)
                    distance = costs[(state & ~7) | Side(owner, a, b)];
                else
                    distance = nextRange * 16 + Distance(a, b, x, y);
                if (distance == 0 || distance >= best || !Server.Movement.Movement.CheckMovement(body, direction, out z))
                    continue;

                Point3D next = new Point3D(a, b, z);
                if (!Clear(body, next, now))
                    continue;

                found = true;
                chosen = direction;
                best = distance;
            }
            if (!found)
                return true;

            ai.StepInFormation(chosen);
            arrived = !body.Deleted && body.Map == owner.Map && body.InRange(owner, 1)
                && !RoadGraph.Occupied(body.Map, body.Location, body);
            return true;
        }
    }
}
