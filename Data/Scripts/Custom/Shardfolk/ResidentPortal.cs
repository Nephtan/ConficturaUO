using System;
using System.Collections.Generic;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Regions;
using Server.Spells;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class ResidentPortal
    {
        internal sealed class Crossing
        {
            internal Item Portal;
            internal Map From, To;
            internal Point3D Entrance, Exit;
            internal TimeSpan Delay;
            internal bool Use, Combat;
        }

        private static readonly Dictionary<ResidentMobile, Crossing> Pending = new Dictionary<ResidentMobile, Crossing>();

        public static void Initialize()
        {
            WorldActors.Released += Release;
        }

        internal static void Release(Mobile actor)
        {
            ResidentMobile body = actor as ResidentMobile;
            if (body != null)
                Pending.Remove(body);
        }

        internal static bool Waiting(ResidentMobile body)
        {
            return Pending.ContainsKey(body);
        }

        internal static Crossing Describe(Item item)
        {
            if (item == null || item.Deleted || item.Parent != null || !WorldActors.Playable(item.Map))
                return null;

            Crossing trip = new Crossing();
            trip.Portal = item;
            trip.From = item.Map;
            trip.Entrance = item.Location;
            if (item.GetType() == typeof(Teleporter))
            {
                Teleporter gate = (Teleporter)item;
                if (!gate.Active)
                    return null;
                trip.To = gate.MapDest;
                trip.Exit = gate.PointDest;
                trip.Combat = gate.CombatCheck;
                trip.Delay = gate.Delay;
            }
            else if (item.GetType() == typeof(moongates))
            {
                moongates gate = (moongates)item;
                if (!gate.Active)
                    return null;
                trip.To = gate.MapDest;
                trip.Exit = gate.PointDest;
                trip.Combat = gate.CombatCheck;
                trip.Delay = gate.Delay;
            }
            else if (item is Moongate)
            {
                Moongate gate = (Moongate)item;
                if (gate.TravelEntrance != gate || !gate.Visible || gate.Name == "Mangar's Gate" ||
                    gate.ShowLodorWarning || !WorldActors.Playable(gate.TargetMap))
                    return null;
                trip.Use = true;
                trip.To = gate.TargetMap;
                trip.Exit = gate.Target;
                trip.Delay = Moongate.UseDelay;
            }
            else if (item.GetType() == typeof(DoorTeleporter))
            {
                DoorTeleporter gate = (DoorTeleporter)item;
                if (!gate.Active)
                    return null;
                trip.Use = true;
                trip.To = gate.MapDest;
                trip.Exit = gate.PointDest;
                trip.Combat = gate.CombatCheck;
                trip.Delay = gate.Delay;
            }
            else
                return null;

            if (trip.To == null || trip.To == Map.Internal)
                trip.To = trip.From;
            if (!WorldActors.Playable(trip.To) || trip.Exit == Point3D.Zero || trip.Delay < TimeSpan.Zero ||
                (trip.From == trip.To && trip.Exit == trip.Entrance))
                return null;
            return trip;
        }

        // Some saved entrances contain two copies. The first callback consumes
        // the step. Never permit a different handler, restriction or landing.
        internal static bool EquivalentStep(Item first, Item second)
        {
            if (first == null || second == null || first.GetType() != typeof(Teleporter) ||
                second.GetType() != typeof(Teleporter) || first.Map != second.Map || first.Location != second.Location)
                return false;

            Teleporter a = (Teleporter)first;
            Teleporter b = (Teleporter)second;
            return a.Active && b.Active && a.ItemID == b.ItemID && a.MapDest == b.MapDest &&
                a.PointDest == b.PointDest && a.Creatures == b.Creatures && a.CombatCheck == b.CombatCheck &&
                a.Delay == b.Delay && a.SourceEffect == b.SourceEffect && a.DestEffect == b.DestEffect &&
                a.SoundID == b.SoundID && a.Visible == b.Visible && !a.Deleted && !b.Deleted &&
                a.Parent == null && b.Parent == null;
        }

        private static bool Touches(Crossing trip, int z)
        {
            int gate = trip.Entrance.Z;
            return gate == z || (gate + trip.Portal.ItemData.Height > z && z + 15 > gate);
        }

        // Mobile.Move tests overlap at the new floor before OnMoveOver. On a
        // steep stair the traveler still stands on the previous floor here.
        internal static bool ValidHeight(Crossing trip, Point3D stand)
        {
            if (Math.Abs(stand.Z - trip.Entrance.Z) <= 16)
                return true;
            if (trip.Use || RoadGraph.Distance(stand, trip.Entrance) != 1)
                return false;

            int z;
            return Server.Movement.MovementImpl.CheckFoot(trip.From, stand,
                Utility.GetDirection(stand, trip.Entrance), out z) && Touches(trip, z);
        }

        // Use the same vertical overlap as Mobile.Move. LOS applies to a click.
        // A step may be valid on a stair even when the gate is above foot level.
        internal static bool Approach(Crossing trip, ResidentMobile body, Point3D stand)
        {
            if (trip == null || !RoadGraph.CanVisit(body, trip.From, stand) ||
                !RoadGraph.CanVisit(body, trip.From, trip.Entrance) || !RoadGraph.CanVisit(body, trip.To, trip.Exit))
                return false;
            if (trip.Use)
                return StandingSpots.Near(trip.From, stand, trip.Entrance, trip.Portal is Moongate ? 1 : 2);

            Point3D p = trip.Entrance;
            if (RoadGraph.Distance(stand, p) != 1 || !ValidHeight(trip, stand))
                return false;
            Direction direction = Utility.GetDirection(stand, p);
            RoadGraph.Link step = RoadGraph.For(trip.From).Probe(body, stand, direction, trip.Portal);
            return step != null && step.Door == null && step.End.X == p.X && step.End.Y == p.Y && Touches(trip, step.End.Z);
        }

        internal static bool Accessible(Map facet, Point3D point, ResidentMobile body)
        {
            if (!RoadGraph.PublicFloor(facet, point) || !RoadGraph.CanVisit(body, facet, point))
                return false;
            for (Region r = Region.Find(point, facet); r != null && r != body.Region; r = r.Parent)
                if (r is HouseRegion || !r.OnMoveInto(body, body.Direction, point, body.Location))
                    return false;
            return true;
        }

        private static bool Allowed(Crossing trip, ResidentMobile body, ResidentRecord record)
        {
            // A delayed crossing may fire before the next routine checks for a change of control.
            if (trip == null || World.Loading || World.Saving ||
                (!ResidentTravel.CanTravel(body, record) && !CompanionParty.PermitsPassage(body, trip) &&
                !HealingPlace.PermitsExit(body, record, trip)) ||
                !ResidentTravel.AllowedPassage(body, trip) ||
                ResidentRegistry.ActiveProfile(body) != record || body.Map != trip.From ||
                !body.InRange(trip.Entrance, trip.Use ? 2 : 1) || !ValidHeight(trip, body.Location) ||
                !trip.Portal.IsAccessibleTo(body) || (trip.Use && (!body.CanSee(trip.Portal) || !body.InLOS(trip.Portal))) ||
                (trip.Combat && SpellHelper.CheckCombat(body)))
                return false;

            if (trip.Portal is Moongate && (!CompanionParty.PermitsPassage(body, trip) ||
                !body.InRange(trip.Entrance, 1) || !SpellHelper.CheckTravel(body, TravelCheckType.GateFrom) ||
                !Worlds.RegionAllowedRecall(body.Map, body.Location, body.X, body.Y) ||
                !Worlds.RegionAllowedTeleport(trip.To, trip.Exit, trip.Exit.X, trip.Exit.Y) ||
                !SpellHelper.CheckTravel(body, trip.To, trip.Exit, TravelCheckType.GateTo) ||
                SpellHelper.CheckMulti(trip.Exit, trip.To)))
                return false;

            return trip.To.CanFit(trip.Exit, 16, true, true) &&
                Accessible(trip.From, trip.Entrance, body) && Accessible(trip.To, trip.Exit, body);
        }

        internal static void Enter(Item portal, ResidentMobile body)
        {
            if (body == null || Pending.ContainsKey(body))
                return;

            Crossing trip = Describe(portal);
            ResidentRecord record = ResidentRegistry.ActiveProfile(body);
            if (!Allowed(trip, body, record))
                return;

            if (trip.Delay == TimeSpan.Zero)
            {
                Transfer(trip, body);
                return;
            }

            long epoch = record.IntentEpoch;
            Point3D start = body.Location;
            Pending.Add(body, trip);
            Timer.DelayCall(trip.Delay, delegate
            {
                Crossing pending;
                if (!Pending.TryGetValue(body, out pending) || pending != trip)
                    return;
                Pending.Remove(body);
                Crossing current = Describe(portal);
                if (current != null && record.IntentEpoch == epoch && body.Location == start &&
                    current.From == trip.From && current.To == trip.To && current.Entrance == trip.Entrance &&
                    current.Exit == trip.Exit && current.Delay == trip.Delay && Allowed(current, body, record))
                    Transfer(current, body);
            });
        }

        private static void Transfer(Crossing trip, ResidentMobile body)
        {
            // Use the original travel action so effects, pet rules and region hooks remain authoritative.
            if (trip.Portal is Moongate)
                ((Moongate)trip.Portal).DelayCallback(body, 1);
            else if (trip.Use)
                ((DoorTeleporter)trip.Portal).DoTeleport(body);
            else if (trip.Portal is Teleporter)
                ((Teleporter)trip.Portal).DoTeleport(body);
            else
                ((moongates)trip.Portal).DoTeleport(body);
            ResidentTravel.Landed(body, trip);
        }
    }
}
