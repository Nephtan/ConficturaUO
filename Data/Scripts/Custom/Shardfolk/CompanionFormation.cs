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

            Place place = Position(body);
            int count = 0, rank = 0;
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
                ++count;
                if (other.Serial.Value < body.Serial.Value && Position(other) == place)
                    ++rank;
            }
            if (!listed || count == 0 || count > 2)
                return false;

            int x = owner.X, y = owner.Y;
            Direction side = (Direction)(((int)owner.Direction + Slots[(int)place, rank]) & 7);
            Server.Movement.Movement.Offset(side, ref x, ref y);
            bool crowded = RoadGraph.Occupied(body.Map, body.Location, body);
            int score = Distance(body.X, body.Y, x, y);
            arrived = body.InRange(owner, 1) && !crowded;
            if ((score == 0 && arrived) || !ai.CheckMove())
                return true;

            // Never step onto the leader, a portal, another mobile or a reserved floor.
            // If the ideal spot is blocked, accept an adjacent position without circling.
            int best = crowded ? Int32.MaxValue : score;
            Direction chosen = Direction.North;
            bool found = false;
            DateTime now = DateTime.UtcNow;
            for (int n = 0; n < 8 && best > 0; ++n)
            {
                Direction direction = (Direction)n;
                int a = body.X, b = body.Y, z;
                Server.Movement.Movement.Offset(direction, ref a, ref b);
                int distance = Distance(a, b, x, y);
                if (distance >= best || (a == owner.X && b == owner.Y) ||
                    (arrived && (Math.Abs(a - owner.X) > 1 || Math.Abs(b - owner.Y) > 1)) ||
                    !Server.Movement.Movement.CheckMovement(body, direction, out z))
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
                return arrived || crowded;

            ai.DoMove(chosen, true);
            arrived = !body.Deleted && body.Map == owner.Map && body.InRange(owner, 1)
                && !RoadGraph.Occupied(body.Map, body.Location, body);
            return true;
        }
    }
}
