using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

namespace Server.Custom.Confictura.Shardfolk
{
    internal sealed class TradeTerms
    {
        private readonly Dictionary<string, int[]> m_Rules = new Dictionary<string, int[]>(StringComparer.Ordinal);
        internal bool Enabled { get { return m_Rules["Enabled"][0] == 1; } }
        internal int Practice { get { return m_Rules["Practice"][0]; } }
        internal int SongFee { get { return m_Rules["Minne"][0]; } }
        internal int Hourly { get { return m_Rules["Listings"][2]; } }

        internal TradeTerms(string[] lines, string[] jobs)
        {
            foreach (string row in lines)
            {
                string line = row.Trim();
                if (line.Length == 0 || line.StartsWith("#"))
                    continue;

                string[] fields = line.Split('|');
                string rule = fields[0];
                bool job = Array.IndexOf(jobs, rule) >= 0;
                int count = job || rule == "Trade" || rule == "Grants" ? 2 :
                    rule == "Enabled" || rule == "Practice" || rule == "Minne" ? 1 : rule == "Listings" || rule == "Hunts" ? 3 : 0;
                if (count == 0 || fields.Length != count + 1 || m_Rules.ContainsKey(rule))
                    throw new InvalidDataException("Unexpected commerce rule.");

                int[] amounts = new int[count];
                for (int i = 0; i < count; ++i)
                {
                    int max = job || rule == "Minne" ? 60000 : rule == "Enabled" ? 1 : rule == "Listings" && i == 0 ? 100 : 100000000;
                    if (!Int32.TryParse(fields[i + 1], NumberStyles.None, CultureInfo.InvariantCulture, out amounts[i]) ||
                        amounts[i] > max || (job && amounts[i] < 4))
                        throw new InvalidDataException("Invalid commerce allowance.");
                }

                if ((count == 2 && amounts[0] > amounts[1]) ||
                    (rule == "Hunts" && (amounts[0] > amounts[1] || amounts[1] > amounts[2])))
                    throw new InvalidDataException("Reversed commerce limits.");
                m_Rules.Add(rule, amounts);
            }

            // A pre-expedition configuration cannot mint off-screen rewards.
            if (!m_Rules.ContainsKey("Hunts"))
                m_Rules.Add("Hunts", new int[3]);
            if (!m_Rules.ContainsKey("Minne"))
                m_Rules.Add("Minne", new int[1]);
            if (m_Rules.Count != jobs.Length + 7)
                throw new InvalidDataException("Incomplete commerce rules.");
        }

        internal bool HuntsEnabled { get { return Enabled && m_Rules["Hunts"][0] > 0; } }

        internal bool WithinHuntBudget(long source, long district, long world)
        {
            int[] limits = m_Rules["Hunts"];
            return HuntsEnabled && source <= limits[0] && district <= limits[1] && world <= limits[2];
        }

        internal int Grant(ResidentRecord profile)
        {
            // Earlier awards stay in the ledger. Never fund an unassigned legacy role.
            if (profile.Job == "Builder")
                return 0;
            int[] band = m_Rules[profile.Job];
            return band[0] + DailyLife.Trait(profile, 37, band[1] - band[0] + 1);
        }

        internal int Limit(bool grant, bool local)
        {
            return m_Rules[grant ? "Grants" : "Trade"][local ? 0 : 1];
        }

        // A vendor quotes a whole listing. An unknown item's ceiling never multiplies by stack size.
        internal bool Acceptable(int price, int quantity, int unitAsk)
        {
            if (!Enabled || price <= 0 || quantity <= 0 || quantity > 60000 || unitAsk < 0)
                return false;

            int[] policy = m_Rules["Listings"];
            long ceiling = unitAsk == 0 ? policy[1] : (long)unitAsk * quantity * policy[0];
            return price <= ceiling && price <= Hourly;
        }
    }
}
