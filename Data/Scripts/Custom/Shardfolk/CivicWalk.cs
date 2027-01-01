using System;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // Kept on the actor's existing queue entry. No new controller or timer.
    internal sealed class CivicWalk
    {
        private Mobile m_Host;
        private long m_Binding;
        private DateTime m_Next, m_Until;
        private bool m_Return;

        internal static bool Neighbor(Mobile actor)
        {
            Citizens citizen = actor as Citizens;
            return citizen != null && !(citizen is DragonRider) && !(citizen is Humanoid) &&
                !(citizen is HouseVisitor) && !(citizen is Warriors) && citizen.Body.IsHuman &&
                citizen.AI == AIType.AI_Citizen && citizen.AIObject == null;
        }

        internal static bool Eligible(BaseCreature npc)
        {
            if (npc == null || npc.CantWalk || npc.DisallowAllMoves || npc.Warmode || npc.Hidden ||
                npc.Mounted || npc.IsDeadBondedPet || npc.Aggressors.Count != 0 || npc.Aggressed.Count != 0 ||
                npc.WalkRegion != null || npc.RangeHome <= 0 || npc.Home == Point3D.Zero ||
                !WorldActors.Playable(npc.Map) || Region.Find(npc.Home, npc.Map) != npc.Region ||
                !RoadGraph.PublicFloor(npc.Map, npc.Location) || !RoadGraph.PublicFloor(npc.Map, npc.Home))
                return false;

            // Named quest actors, posed patrons and tradespeople keep their own
            // movement, even if a saved instance has a nonzero home radius.
            return npc.GetType() == typeof(Courier) ||
                (npc.GetType() == typeof(Citizens) && ((Citizens)npc).CitizenService == 0);
        }

        private static bool Within(BaseCreature actor, Point3D point)
        {
            int limit = Math.Min(actor.RangeHome, actor is Courier ? 2 : 5);
            int dx = point.X - actor.Home.X;
            int dy = point.Y - actor.Home.Y;
            return Math.Abs(point.Z - actor.Home.Z) <= 8 && Math.Abs(dx) <= limit && Math.Abs(dy) <= limit &&
                dx * dx + dy * dy <= limit * limit;
        }

        private static bool CanMeet(BaseCreature actor, Mobile host, out long binding)
        {
            binding = 0;
            if (host == null || host == actor || host.Deleted || host.Region != actor.Region ||
                host.Hidden || host.Warmode || host.Combatant != null || !host.Alive ||
                !ActorRoutine.Perceives(actor, host, 7) || !RoadGraph.PublicFloor(actor.Map, host.Location))
                return false;

            Capability roles = WorldActors.Resolve(host, out binding);
            if (binding == 0 || (roles & (Capability.Contract | Capability.Controlled | Capability.Summon |
                Capability.Clone | Capability.Familiar | Capability.PlayerShop)) != 0)
                return false;
            return Neighbor(host) || Waypoint.GatheringHost(host) || (roles & Capability.Trade) != 0;
        }

        private void Choose(BaseCreature actor, DateTime utc)
        {
            m_Host = null;
            m_Next = utc.AddSeconds(55 + (int)actor.Serial % 31);
            int hour, minute;
            Clock.GetTime(actor.Map, actor.X, actor.Y, out hour, out minute);
            if (hour < 7 || hour >= 21)
                return;

            int seen = 0;
            double best = Double.MaxValue;
            IPooledEnumerable near = actor.GetMobilesInRange(7);
            try
            {
                foreach (Mobile candidate in near)
                {
                    if (++seen > 64)
                        break;
                    long binding;
                    if (!CanMeet(actor, candidate, out binding))
                        continue;
                    double distance = actor.GetDistanceToSqrt(candidate);
                    if (distance <= 1 || distance >= best ||
                        candidate.GetDistanceToSqrt(actor.Home) > Math.Min(actor.RangeHome, actor is Courier ? 2 : 5) + 1)
                        continue;
                    m_Host = candidate;
                    m_Binding = binding;
                    best = distance;
                }
            }
            finally
            {
                near.Free();
            }
            m_Until = utc.AddSeconds(42);
        }

        private static bool Approach(BaseCreature actor, Point3D target, DateTime utc)
        {
            Direction heading = actor.GetDirectionTo(target);
            int x = actor.X, y = actor.Y, z;
            Server.Movement.Movement.Offset(heading, ref x, ref y);
            if (!Server.Movement.Movement.CheckMovement(actor, heading, out z))
                return false;
            Point3D next = new Point3D(x, y, z);
            if (!Within(actor, next) || Region.Find(next, actor.Map) != actor.Region ||
                !StandingSpots.Available(actor.Map, next, null, utc) || !actor.InLOS(next) ||
                !actor.Map.LineOfSight(new Point3D(x, y, z + 14),
                    new Point3D(actor.Home.X, actor.Home.Y, actor.Home.Z + 14)))
                return false;
            actor.Direction = heading;
            return actor.Move(heading);
        }

        internal bool Step(BaseCreature actor, DateTime utc)
        {
            if (utc < m_Next || !Within(actor, actor.Location) || !DailyLife.CivicSlot(actor, utc))
                return false;
            if (m_Host == null && !m_Return)
                Choose(actor, utc);
            if (m_Host != null)
            {
                long current;
                if (utc < m_Until && CanMeet(actor, m_Host, out current) && current == m_Binding)
                {
                    if (actor.InRange(m_Host, 1))
                    {
                        actor.Direction = actor.GetDirectionTo(m_Host);
                        m_Return = true;
                        m_Host = null;
                        m_Next = utc.AddSeconds(12 + (int)actor.Serial % 9);
                        return true;
                    }
                    if (Approach(actor, m_Host.Location, utc))
                    {
                        m_Next = utc;
                        return true;
                    }
                }
                m_Host = null;
                m_Return = true;
                m_Next = utc.AddSeconds(5);
                return false;
            }
            if (!m_Return)
                return false;
            if (actor.Location == actor.Home)
            {
                m_Return = false;
                m_Next = utc.AddSeconds(60 + (int)actor.Serial % 43);
                return false;
            }
            if (Approach(actor, actor.Home, utc))
                return true;
            m_Next = utc.AddSeconds(10);
            return false;
        }
    }
}
