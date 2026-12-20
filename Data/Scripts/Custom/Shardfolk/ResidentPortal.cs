using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;
using Server.Multis;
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

        private static void Release(Mobile actor)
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

        private static bool Accessible(Map facet, Point3D point, ResidentMobile body)
        {
            if (!WorldActors.Playable(facet) || point.X < 0 || point.Y < 0 ||
                point.X >= facet.Width || point.Y >= facet.Height || BaseHouse.FindHouseAt(point, facet, 16) != null)
                return false;
            for (Region r = Region.Find(point, facet); r != null && r != body.Region; r = r.Parent)
                if (r is HouseRegion || !r.OnMoveInto(body, body.Direction, point, body.Location))
                    return false;
            return true;
        }

        private static bool Allowed(Crossing trip, ResidentMobile body, ResidentRecord record)
        {
            if (trip == null || record == null || ResidentRegistry.Paused || World.Loading || World.Saving ||
                ResidentRegistry.ActiveProfile(body) != record || body.Map != trip.From || !body.Alive ||
                body.Frozen || body.Paralyzed || body.Spell != null || body.Target != null || body.Holding != null ||
                body.Combatant != null || body.Warmode || TurnBasedCombatBridge.IsParticipant(body) ||
                !body.InRange(trip.Entrance, trip.Use ? 2 : 1) || Math.Abs(body.Z - trip.Entrance.Z) > 16 ||
                !trip.Portal.IsAccessibleTo(body) || (trip.Use && (!body.CanSee(trip.Portal) || !body.InLOS(trip.Portal))) ||
                (trip.Combat && SpellHelper.CheckCombat(body)))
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
            if (trip.Use)
                ((DoorTeleporter)trip.Portal).DoTeleport(body);
            else if (trip.Portal is Teleporter)
                ((Teleporter)trip.Portal).DoTeleport(body);
            else
                ((moongates)trip.Portal).DoTeleport(body);
        }
    }
}
