using System;
using System.Collections.Generic;

namespace Server.Custom.Confictura.Shardfolk
{
    // At most one survey slice and one admission per ordinary pulse. A pause
    // cancels the batch. Permanent homes are the progress record across reloads.
    internal sealed class SettlementBatch
    {
        internal delegate string Admission(Map map, Point3D place, string occupation, string request);
        internal static event Action<SettlementPlan.Town, string, Point3D> Observed;
        private readonly SettlementPlan m_Plan;
        private readonly int m_Total;
        private readonly Dictionary<SettlementPlan.Town, bool> m_Full = new Dictionary<SettlementPlan.Town, bool>();
        private SettlementSearch m_Survey;
        private readonly StreetSurvey m_Local;
        private int m_Added, m_Scanned;
        private string m_State = "Surveying";
        internal string Status
        {
            get { return String.Format("{0}. Added {1}, unavailable districts {2}.", m_State, m_Added, m_Full.Count); }
        }

        internal SettlementBatch(SettlementPlan plan, int target)
        {
            m_Plan = plan;
            m_Total = target;
        }

        internal SettlementBatch(SettlementPlan plan, int target, StreetSurvey local) : this(plan, target)
        {
            m_Local = local;
        }

        private bool Here(List<ResidentRecord> people, int limit, Admission admit)
        {
            if (!m_Local.Authorized)
            {
                m_State = "Local survey stopped. Check staff access and location";
                return true;
            }
            if (m_Plan.Missing(SettlementPlan.Counts(people), limit, m_Total) == 0)
            {
                m_State = "Target or cap reached";
                return true;
            }
            Point3D place;
            string job;
            if (!m_Local.Advance(people, m_Plan.Excluded, out place, out job))
                return false;
            job = m_Plan.Opening(people, m_Local.Facet, place, job, null);
            if (job == null)
            {
                m_State = "No more local openings";
                return true;
            }
            string key = "local-" + Guid.NewGuid().ToString("N").Substring(0, 24);
            int before = people.Count;
            string result = admit(m_Local.Facet, place, job, key);
            if (people.Count != before + 1 || people[before].Request != key || ResidentRegistry.Reason != null)
            {
                m_State = "Local admission stopped. " + result;
                return true;
            }
            ++m_Added;
            return false;
        }

        private void Report(string result, Point3D point)
        {
            Action<SettlementPlan.Town, string, Point3D> observer = Observed;
            if (observer != null)
                observer(m_Survey.Town, result, point);
        }

        internal bool Step(List<ResidentRecord> people, int limit, Admission admit)
        {
            if (m_Local != null)
                return Here(people, limit, admit);
            if (m_Survey == null)
            {
                int[] counts = SettlementPlan.Counts(people);
                if (m_Plan.Missing(counts, limit, m_Total) == 0)
                {
                    m_State = "Target or cap reached";
                    return true;
                }
                if (m_Scanned < m_Plan.Towns.Count + m_Plan.Sites.Count)
                {
                    int i = m_Scanned++;
                    SettlementPlan.Town area = i < m_Plan.Towns.Count ?
                        m_Plan.Towns[i] : m_Plan.Sites[i - m_Plan.Towns.Count];
                    area.Survey();
                    return false;
                }
                SettlementPlan.Town town = m_Plan.Choose(people, counts, m_Full, m_Total);
                if (town == null)
                {
                    m_State = "No further verified openings";
                    return true;
                }
                // The selection at the actual home below remains authoritative.
                Map map = Map.Maps[town.Facet];
                string wanted = null;
                if (town.Site == null && ResidentSpawn.InBounds(map, town.Center))
                {
                    string local = Locality.At(map, town.Center).Profession(people, map, town.Center, m_Plan.Excluded);
                    wanted = m_Plan.Opening(people, map, town.Center, local, town);
                }
                m_Survey = new SettlementSearch(town, wanted);
                return false;
            }

            Point3D home;
            string job;
            if (!m_Survey.Advance(people, m_Plan.Excluded, out home, out job))
                return false;
            job = m_Plan.Opening(people, m_Survey.Facet, home, job, m_Survey.Town);
            if (job == null)
            {
                m_Full.Add(m_Survey.Town, true);
                Report("unavailable", Point3D.Zero);
            }
            else
            {
                int[] counts = SettlementPlan.Counts(people);
                if (m_Plan.Missing(counts, limit, m_Total) == 0)
                {
                    m_State = "Target or cap reached";
                    return true;
                }
                if (m_Survey.Town == m_Plan.Choose(people, counts, m_Full, m_Total))
                {
                    int before = people.Count;
                    string key = "town-" + Guid.NewGuid().ToString("N").Substring(0, 24);
                    string message = admit(m_Survey.Facet, home, job, key);
                    if (people.Count != before + 1 || people[before].Request != key || ResidentRegistry.Reason != null)
                    {
                        m_State = "Admission stopped. " + message;
                        Report("stopped", Point3D.Zero);
                        return true;
                    }
                    ++m_Added;
                    Report(people[before].Job, home);
                }
            }
            m_Survey = null;
            return false;
        }
    }
}
