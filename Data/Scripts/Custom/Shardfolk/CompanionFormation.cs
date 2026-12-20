using System;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Misc;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // The last few steps of a peaceful order to the owner. BaseAI still owns the
    // movement clock, distant path, combat, and every order directed at someone else.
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
                // CharacterClone calculates weapon and magic reach from the original.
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
            if (body == null || body.Deleted || !body.Alive || body.IsDeadPet || !body.Controlled ||
                body.ControlMaster != owner || body.Summoned || body.Map != owner.Map || body.Region != owner.Region ||
                body.Hidden || body.Combatant != null || body.Frozen || body.Paralyzed || body.Spell != null ||
                body.CantWalk || body.DisallowAllMoves || body.BardPacified || body.BardProvoked ||
                body.WalkRegion != null || body.TargetLocation != null || !body.InRange(owner, body.RangePerception) ||
                TurnBasedCombatBridge.IsParticipant(body))
                return false;

            if (body.ControlOrder != OrderType.Guard && body.ControlOrder != OrderType.Come &&
                !(body.ControlOrder == OrderType.Follow && body.ControlTarget == owner))
                return false;

            CharacterClone copy = body as CharacterClone;
            if (copy != null)
                return copy.InService && CloneOfflinePlayerCharacters.CloneOfflinePlayerCharacters.IsCurrent(copy);
            return HenchmanFunctions.IsHenchman(body) && HenchmanFunctions.Deployed(body);
        }

        private static int Goal(PlayerMobile owner, BaseCreature member, BaseCreature first, BaseCreature second)
        {
            Place place = Position(member);
            int rank = 0;
            if (first.Serial.Value < member.Serial.Value && Position(first) == place)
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

        private static byte[] Costs(int goal, int members)
        {
            byte[][] cache = members == 2 ? Pairs : Trios;
            if (cache[goal] != null)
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
                int taken = (1 << (state & 7)) | (1 << ((state >> 3) & 7));
                if (members == 3)
                    taken |= 1 << (state >> 6);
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
            int side, out int state)
        {
            state = 0;
            int a = Side(owner, body.X, body.Y);
            int b = Side(owner, first.X, first.Y);
            if (a < 0 || b < 0 || a == b)
                return null;

            state = a | (b << 3);
            int goal = side | (Goal(owner, first, body, second) << 3);
            if (second == null)
                return Costs(goal, 2);

            int c = Side(owner, second.X, second.Y);
            if (c < 0 || c == a || c == b)
                return null;

            state |= c << 6;
            goal |= Goal(owner, second, body, first) << 6;
            return Costs(goal, 3);
        }

        private static int Distance(int x, int y, int goalX, int goalY)
        {
            int dx = Math.Abs(goalX - x);
            int dy = Math.Abs(goalY - y);
            return 2 * Math.Max(dx, dy) + Math.Min(dx, dy);
        }

        internal static bool Approach(BaseAI ai, BaseCreature body, Mobile target, out bool arrived)
        {
            arrived = false;
            if (!(body is CharacterClone) && !HenchmanFunctions.IsHenchman(body))
                return false;

            PlayerMobile owner = target as PlayerMobile;
            if (owner == null || body.ControlMaster != owner || owner.Deleted || !owner.Alive || owner.Hidden ||
                owner.Combatant != null || owner.AllFollowers.Count < 2 || body.AIObject != ai ||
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
            if (!listed || first == null)
                return false;

            int x = owner.X, y = owner.Y;
            int side = Goal(owner, body, first, second);
            Server.Movement.Movement.Offset((Direction)side, ref x, ref y);
            bool crowded = RoadGraph.Occupied(body.Map, body.Location, body);
            arrived = body.InRange(owner, 1) && !crowded;
            if (!ai.CheckMove())
                return true;

            int state;
            byte[] costs = GroupCosts(owner, body, first, second, side, out state);
            int score = Distance(body.X, body.Y, x, y);
            if (costs != null && !crowded && costs[state] == 1)
                return true;

            // Before everyone is alongside, prefer closing the distance to the
            // leader. A blocked rear square must not cause a fallback onto a friend.
            int range = Math.Max(Math.Abs(body.X - owner.X), Math.Abs(body.Y - owner.Y));
            int best = crowded ? Int32.MaxValue : costs != null ? costs[state] : range * 16 + score;
            Direction chosen = Direction.North;
            bool found = false;
            DateTime now = DateTime.UtcNow;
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
                if (Region.Find(next, body.Map) != body.Region || !body.InLOS(next) ||
                    !StandingSpots.Available(body.Map, next, null, now))
                    continue;

                found = true;
                chosen = direction;
                best = distance;
            }
            if (!found)
            {
                if (arrived || crowded)
                    return true;

                // Leave ordinary obstacle routing to BaseAI unless the direct
                // step would put this follower on an occupied square.
                int stepX = body.X, stepY = body.Y;
                Server.Movement.Movement.Offset(body.GetDirectionTo(owner), ref stepX, ref stepY);
                return RoadGraph.Occupied(body.Map, new Point3D(stepX, stepY, body.Z), body);
            }

            ai.DoMove(chosen, true);
            arrived = !body.Deleted && body.Map == owner.Map && body.InRange(owner, 1)
                && !RoadGraph.Occupied(body.Map, body.Location, body);
            return true;
        }
    }
}
