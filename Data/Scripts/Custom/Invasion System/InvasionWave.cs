using System;
using System.Collections.Generic;
using Server.Items;
using Server.Custom.Confictura.Shardfolk;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura
{
    // The control stones predate event ownership. A display name cannot identify
    // which spawners or waypoints belong to a particular staff action.
    public sealed class InvasionWave : Item, ISpawner
    {
        private static readonly List<InvasionWave> Active = new List<InvasionWave>();
        private static readonly Dictionary<Spawner, InvasionSite> Sites = new Dictionary<Spawner, InvasionSite>();
        private string m_City;
        private List<Item> m_Pieces = new List<Item>();

        private List<Mobile> m_Help = new List<Mobile>();

        // Reinforcements do not fill any of the regular respawn slots.
        bool ISpawner.UnlinkOnTaming { get { return true; } }
        int ISpawner.HomeRange { get { return 0; } }
        Point3D ISpawner.HomeLocation { get { return Point3D.Zero; } }

        void ISpawner.Remove(ISpawnable member)
        {
            m_Help.Remove(member as Mobile);
        }

        private static bool FreeCreature(BaseCreature creature)
        {
            return creature != null && !creature.Deleted && !creature.Player && creature.Account == null &&
                creature.NetState == null && !creature.Controlled && !creature.Summoned && !creature.IsStabled &&
                creature.ControlMaster == null && creature.SummonMaster == null;
        }

        private void PruneHelp()
        {
            for (int i = m_Help.Count - 1; i >= 0; --i)
            {
                Mobile m = m_Help[i];
                if (FreeCreature(m as BaseCreature) && m.Spawner == this)
                    continue;
                if (m != null && m.Spawner == this)
                    m.Spawner = null;
                m_Help.RemoveAt(i);
            }
        }

        internal static InvasionWave Owner(BaseCreature member, out InvasionSite site)
        {
            site = null;
            Spawner controller = member.Spawner as Spawner;
            if (controller == null || !Sites.TryGetValue(controller, out site) || site == null ||
                controller.Deleted || !controller.HasSpawn(member))
                return null;
            InvasionWave wave = Find(site.Key);
            return wave != null && wave.m_Pieces.Contains(controller) ? wave : null;
        }

        internal void Defeated(InvasionSite site)
        {
            if (Deleted || site == null || Find(site.Key) != this)
                return;
            Delete();
            World.Broadcast(33, true, "The invasion of " + site.RegionName + " on " + site.Facet.Name +
                " has been beaten back!");
        }

        // Preserve each ability's cap, trigger and center. An occupied or illegal tile
        // cannot be replaced with the target's own coordinates on search failure.
        internal static void Reinforce(BaseCreature caller, Mobile target, bool nearCaller, Func<BaseCreature> create)
        {
            Map map = caller.Map;
            if (caller.Deleted || !caller.Alive || !WorldActors.Playable(map) || target == null ||
                target == caller || target.Deleted || !target.Alive || target.Map != map ||
                !caller.CanBeHarmful(target, false))
                return;

            InvasionSite site;
            InvasionWave wave = Owner(caller, out site);
            Spawner controller = caller.Spawner as Spawner;
            if (controller != null && Sites.ContainsKey(controller) && wave == null)
                return;

            Point3D center = nearCaller ? caller.Location : target.Location;
            int start = Utility.Random(9);
            for (int i = 0; i < 9; ++i)
            {
                int index = (start + i) % 9;
                int x = center.X + index % 3 - 1;
                int y = center.Y + index / 3 - 1;
                if (x < 0 || y < 0 || x >= map.Width || y >= map.Height)
                    continue;

                Point3D p = new Point3D(x, y, center.Z);
                if (!Allowed(site, map, p, center))
                {
                    p = new Point3D(x, y, map.GetAverageZ(x, y));
                    if (p.Z == center.Z || !Allowed(site, map, p, center))
                        continue;
                }

                BaseCreature help = create();
                bool placed = false;
                try
                {
                    help.Team = caller.Team;
                    if (wave != null)
                    {
                        wave.m_Help.Add(help);
                        help.Spawner = wave;
                    }
                    help.MoveToWorld(p, map);
                    if (help.Deleted || help.Map != map || help.Location != p || (wave != null && wave.Deleted) ||
                        target.Deleted || !target.Alive || target.Map != map || !help.CanBeHarmful(target, false))
                        return;
                    help.Combatant = target;
                    placed = true;
                }
                finally
                {
                    if (!placed && FreeCreature(help) && help.Spawner == wave)
                        help.Delete();
                }
                return;
            }
        }

        private static bool Allowed(InvasionSite site, Map map, Point3D tile, Point3D center)
        {
            Point3D eye = center;
            Point3D destination = tile;
            eye.Z += 14;
            destination.Z += 14;
            if (Math.Abs(tile.Z - center.Z) > 4 || !map.LineOfSight(eye, destination))
                return false;
            if (site != null)
                return map == site.Facet && site.Free(tile);
            return map.CanSpawnMobile(tile) && RoadGraph.Standing(map, tile) && !RoadGraph.Occupied(map, tile, null);
        }

        internal static bool Authorized(NetState state, Mobile opener)
        {
            return state != null && opener != null && !opener.Deleted && state.Mobile == opener &&
                opener.NetState == state && opener.AccessLevel >= AccessLevel.Administrator;
        }

        internal InvasionWave(string city)
            : base(0x1F14)
        {
            m_City = city;
            Movable = false;
            Visible = false;
            Name = "city invasion " + city;
            Active.Add(this);
        }

        public InvasionWave(Serial serial)
            : base(serial)
        {
        }

        internal Spawner CreateSpawner(int amount, int minDelay, int maxDelay, int team, int range, string spawn)
        {
            Spawner piece = new Spawner(amount, minDelay, maxDelay, team, range, spawn);
            m_Pieces.Add(piece);
            return piece;
        }

        internal WayPoint CreateWayPoint()
        {
            WayPoint point = new WayPoint();
            m_Pieces.Add(point);
            return point;
        }

        internal static InvasionWave Find(string city)
        {
            foreach (InvasionWave wave in Active)
                if (!wave.Deleted && wave.m_City == city)
                    return wave;
            return null;
        }

        internal static bool Running(string city)
        {
            return Find(city) != null;
        }

        internal void Bind(Spawner spawner, InvasionSite site)
        {
            Sites[spawner] = site;
        }

        // Native spawners choose their own location. A settlement controller must always
        // have a legal street position, including timer refills and after a world load.
        internal static bool Placement(Spawner spawner, out Point3D? spot)
        {
            spot = null;
            InvasionSite site;
            if (!Sites.TryGetValue(spawner, out site))
                return true;
            if (site != null && spawner.Map == site.Facet)
                foreach (InvasionSite.Lane lane in site.Lanes)
                    if (spawner.Location == lane.Center)
                        return lane.Next(out spot);
            return false;
        }

        internal static void Forget(Spawner spawner)
        {
            Sites.Remove(spawner);
        }

        internal static bool Stop(string city)
        {
            bool stopped = false;
            foreach (InvasionWave wave in Active.ToArray())
            {
                if (wave.Deleted || wave.m_City != city)
                    continue;

                wave.Delete();
                stopped = true;
            }
            return stopped;
        }

        public override void OnDelete()
        {
            Active.Remove(this);
            PruneHelp();
            foreach (Mobile m in m_Help.ToArray())
            {
                if (m.Spawner == this && FreeCreature(m as BaseCreature))
                    m.Delete();
            }
            PruneHelp();
            foreach (Item piece in m_Pieces)
                if (piece is Spawner)
                    Forget((Spawner)piece);
            // Stop controllers before removing routes. Custody of the spawned
            // actors and items is checked by the original Spawner lifecycle.
            foreach (Type type in new Type[] { typeof(Spawner), typeof(WayPoint) })
            {
                foreach (Item piece in m_Pieces)
                {
                    if (piece != null && !piece.Deleted && piece.GetType() == type &&
                        piece.Parent == null && !piece.IsLockedDown && !piece.IsSecure)
                        piece.Delete();
                }
            }
            base.OnDelete();
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)1); // version
            writer.Write(m_City);
            writer.Write(m_Pieces, true);
            List<Mobile> active = new List<Mobile>();
            foreach (Mobile m in m_Help)
                if (FreeCreature(m as BaseCreature) && m.Spawner == this)
                    active.Add(m);
            writer.Write(active, false);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            m_City = reader.ReadString();
            m_Pieces = reader.ReadStrongItemList();
            if (version >= 1)
                m_Help = reader.ReadStrongMobileList();
            if (Deleted || String.IsNullOrEmpty(m_City))
                return;
            Active.Add(this);
            if (m_City.StartsWith("Settlement/", StringComparison.Ordinal))
            {
                InvasionSite site = null;
                foreach (InvasionSite candidate in InvasionSite.All)
                    if (candidate != null && candidate.Key == m_City)
                        site = candidate;
                foreach (Item piece in m_Pieces)
                    if (piece is Spawner)
                        Bind((Spawner)piece, site);
                foreach (Mobile m in m_Help)
                    if (FreeCreature(m as BaseCreature) && m.Spawner == null)
                        m.Spawner = this;
            }
        }
    }
}
