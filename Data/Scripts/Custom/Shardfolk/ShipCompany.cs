using System;
using System.Collections.Generic;
using System.IO;
using Server.Mobiles;
using Server.Multis;

namespace Server.Custom.Confictura.Shardfolk
{
    // Saved in the paired XML only. Old worlds have no roster. Never adopt
    // nearby independent crew, even when another vessel is within range.
    public sealed class VoyageRecord
    {
        public int Version, Hull, Step;
        public long NextUtc;
        public List<int> Crew = new List<int>();
    }

    internal sealed class ShipCompany
    {
        private static readonly Dictionary<PirateShip_Boat, ShipCompany> Companies =
            new Dictionary<PirateShip_Boat, ShipCompany>();
        private static readonly Dictionary<PirateCrewInvader, ShipCompany> Owners =
            new Dictionary<PirateCrewInvader, ShipCompany>();

        private readonly PirateShip_Boat m_Boat;
        private readonly List<PirateCrewInvader> m_Crew = new List<PirateCrewInvader>();
        private int m_Step = -1;
        private DateTime m_Next;
        private Timer m_Timer;

        private ShipCompany(PirateShip_Boat boat)
        {
            m_Boat = boat;
            Companies.Add(boat, this);
        }

        private static ShipCompany Find(PirateShip_Boat boat)
        {
            ShipCompany company;
            if (!Companies.TryGetValue(boat, out company))
                company = new ShipCompany(boat);

            return company;
        }

        internal static void Enlist(PirateShip_Boat boat, PirateCrewInvader member)
        {
            if (boat == null || boat.Deleted || member == null || member.Deleted || Owners.ContainsKey(member))
                return;

            ShipCompany owner = Find(boat);
            if (owner.m_Step >= 0)
                return;
            owner.m_Crew.Add(member);
            Owners.Add(member, owner);
        }

        internal static void Release(PirateCrewInvader member)
        {
            ShipCompany company;
            if (Owners.TryGetValue(member, out company))
            {
                Owners.Remove(member);
                company.m_Crew.Remove(member);
            }
        }

        internal static void Release(PirateShip_Boat boat)
        {
            ShipCompany company;
            if (!Companies.TryGetValue(boat, out company))
                return;
            if (company.m_Timer != null)
                company.m_Timer.Stop();
            foreach (PirateCrewInvader member in company.m_Crew)
                Owners.Remove(member);
            company.m_Crew.Clear();
            Companies.Remove(boat);
        }

        internal static void Depart(PirateShip_Boat boat)
        {
            if (boat == null || boat.Deleted)
                return;
            ShipCompany owner = Find(boat);
            if (owner.m_Step >= 0)
                return;
            owner.m_Step = 0;
            owner.Schedule(DateTime.UtcNow + TimeSpan.FromSeconds(1));
        }

        private void Schedule(DateTime deadline)
        {
            m_Next = deadline;
            TimeSpan wait = deadline - DateTime.UtcNow;
            m_Timer = Timer.DelayCall(wait > TimeSpan.Zero ? wait : TimeSpan.Zero, Sink);
        }

        private void Sink()
        {
            ShipCompany current;
            if (m_Boat.Deleted || !Companies.TryGetValue(m_Boat, out current) || current != this)
                return;
            if (m_Step == 4 && m_Boat.Map != null && m_Boat.Map != Map.Internal)
            {
                // Death runs callbacks, including Release, so use a stable copy.
                foreach (PirateCrewInvader member in m_Crew.ToArray())
                {
                    ShipCompany owner;
                    if (Owners.TryGetValue(member, out owner) && owner == this && !member.Deleted &&
                        member.Alive && member.Map == m_Boat.Map && member.InRange(m_Boat, 16) &&
                        !member.Controlled && !member.Summoned && member.ControlMaster == null && member.SummonMaster == null)
                        member.Kill();
                }
            }
            if (m_Boat.Deleted)
                return;

            if (m_Step >= 15)
            {
                m_Boat.Delete();
                return;
            }

            int drop = m_Step < 5 ? 1 : 3;
            m_Boat.Location = new Point3D(m_Boat.X, m_Boat.Y, m_Boat.Z - drop);
            if (m_Boat.TillerMan != null && m_Step < 5)
                m_Boat.TillerMan.Say(1007168 + m_Step);
            ++m_Step;
            if (!m_Boat.Deleted)
                Schedule(DateTime.UtcNow + TimeSpan.FromSeconds(4));
        }

        internal static List<VoyageRecord> Capture()
        {
            List<VoyageRecord> result = new List<VoyageRecord>();
            foreach (ShipCompany company in Companies.Values)
            {
                if (company.m_Boat.Deleted)
                    continue;
                VoyageRecord voyage = new VoyageRecord();
                voyage.Hull = company.m_Boat.Serial;
                voyage.Step = company.m_Step;
                voyage.NextUtc = company.m_Next.Ticks;
                foreach (PirateCrewInvader member in company.m_Crew)
                    if (!member.Deleted)
                        voyage.Crew.Add(member.Serial);
                result.Add(voyage);
            }
            return result;
        }

        internal static void Restore(List<VoyageRecord> records)
        {
            if (records == null)
                return;
            foreach (VoyageRecord record in records)
            {
                PirateShip_Boat boat = World.FindItem(record.Hull) as PirateShip_Boat;
                if (record.Version != 0 || boat == null || boat.Deleted || Companies.ContainsKey(boat) ||
                    record.Step < -1 || record.Step > 15 || (record.Step < 0) != (record.NextUtc == 0) ||
                    record.NextUtc < 0 || record.NextUtc > DateTime.MaxValue.Ticks)
                    throw new InvalidDataException("Invalid invasion ship ownership.");

                ShipCompany company = Find(boat);
                foreach (int serial in record.Crew)
                {
                    PirateCrewInvader member = World.FindMobile(serial) as PirateCrewInvader;
                    if (member == null || member.Deleted || Owners.ContainsKey(member))
                        throw new InvalidDataException("Invalid invasion crew ownership.");
                    Enlist(boat, member);
                }
                company.m_Step = record.Step;
                company.m_Next = new DateTime(record.NextUtc, DateTimeKind.Utc);
            }
            foreach (ShipCompany company in Companies.Values)
                if (company.m_Step >= 0)
                    company.Schedule(company.m_Next);
        }
    }
}
