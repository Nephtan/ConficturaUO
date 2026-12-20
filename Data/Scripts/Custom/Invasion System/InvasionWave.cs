using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura
{
    // The control stones predate event ownership. A display name cannot identify
    // which spawners or waypoints belong to a particular staff action.
    public sealed class InvasionWave : Item
    {
        private static readonly List<InvasionWave> Active = new List<InvasionWave>();
        private static readonly Dictionary<Spawner, InvasionSite> Sites = new Dictionary<Spawner, InvasionSite>();
        private string m_City;
        private List<Item> m_Pieces = new List<Item>();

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
            writer.Write((int)0); // version
            writer.Write(m_City);
            writer.Write(m_Pieces, true);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            m_City = reader.ReadString();
            m_Pieces = reader.ReadStrongItemList();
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
            }
        }
    }
}
