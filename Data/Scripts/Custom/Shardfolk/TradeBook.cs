using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

namespace Server.Custom.Confictura.Shardfolk
{
    internal enum Deal
    {
        Grant, Purchase, Sale, Listing, Deed, Practice, Deposit, Withdrawal, Meal, Spoils, Expedition, Training, Recovery
    }

    // Owned by the world thread. A receipt is identified by its resident and a non-repeating sequence.
    // The grant remains first even after retirement. Older completed sequences fold into per-kind totals.
    internal sealed partial class TradeBook
    {
        private readonly ResidentState m_State;
        private readonly TradeTerms m_Terms;
        private readonly Dictionary<int, long> m_Archived = new Dictionary<int, long>();
        private readonly Dictionary<string, SettlementRecord> m_Totals = new Dictionary<string, SettlementRecord>();
        private readonly List<SettlementRecord> m_Budget = new List<SettlementRecord>();
        internal const int StarterTarget = 1000;
        private const int PerPerson = 64;
        private const int PerWorld = 8192;
        private const long Hour = TimeSpan.TicksPerHour;
        private const long Retention = 2 * Hour;
        // Gross at risk in a rolling game day, inside the existing workshop limit.
        internal const int TrainingLimit = 60;
        internal bool Busy { get; private set; }

        private static bool Valid(SettlementRecord row)
        {
            Deal deal;
            return row != null && Enum.TryParse(row.Kind, out deal) && Enum.IsDefined(typeof(Deal), deal) &&
                deal.ToString() == row.Kind && row.Gold > 0 && row.Quantity > 0 && row.Tax >= 0 &&
                row.Tax <= row.Gold && (deal == Deal.Listing || row.Tax == 0) &&
                row.CreatedUtc > 0 && row.CreatedUtc <= DateTime.MaxValue.Ticks &&
                (row.Hunt == null || (row.State != "Total" && (deal == Deal.Spoils || deal == Deal.Sale) &&
                    (row.Hunt.Known || (deal == Deal.Sale &&
                        row.Hunt.Version == 1 && row.Hunt.Spawner == 0))));
        }

        private static string Ticket(ResidentRecord person, long number)
        {
            return person.Id + "/" + number.ToString(CultureInfo.InvariantCulture);
        }

        internal TradeBook(ResidentState state, TradeTerms terms)
        {
            m_State = state;
            m_Terms = terms;
            Dictionary<int, ResidentRecord> people = new Dictionary<int, ResidentRecord>();
            foreach (ResidentRecord person in state.People)
            {
                WorkLots.Validate(person);
                people.Add(person.Serial, person);
                person.Supplement = null;
                m_Archived.Add(person.Serial, 0);
            }

            int active = 0;
            Dictionary<string, bool> grants = new Dictionary<string, bool>();
            foreach (SettlementRecord total in state.Ledger)
            {
                if (total != null && total.State == "Budget")
                {
                    if (!Budget(total) || (total.Kind == "Grant" && grants.ContainsKey(total.Id)))
                        throw new InvalidDataException("Invalid anonymous allocation.");
                    if (total.Kind == "Grant")
                        grants.Add(total.Id, true);
                    else
                        ++active;
                    m_Budget.Add(total);
                    continue;
                }
                ResidentRecord person;
                if (total != null && total.State == "Supplement")
                {
                    if (!Valid(total) || total.Kind != "Grant" || total.Quantity != 1 || total.Item != 0 ||
                        !DistrictKey(total.BookedAt) || !people.TryGetValue(total.Counterparty, out person) ||
                        total.Id != person.Id + "/Supplement" || person.Supplement != null ||
                        person.Transactions == null || person.Transactions.Count == 0 ||
                        person.Transactions[0] == null || total.CreatedUtc < person.Transactions[0].CreatedUtc ||
                        total.Gold >= StarterTarget || total.Gold + person.Transactions[0].Gold != StarterTarget)
                        throw new InvalidDataException("Invalid supplementary grant.");
                    person.Supplement = total;
                    continue;
                }
                if (!Valid(total) || total.Kind == "Grant" || total.State != "Total" ||
                    !people.TryGetValue(total.Counterparty, out person) || total.Id != person.Id + "/" + total.Kind)
                    throw new InvalidDataException("Invalid archived commerce balance.");

                m_Totals.Add(total.Id, total);
                m_Archived[person.Serial] = checked(m_Archived[person.Serial] + total.Quantity);
            }

            foreach (ResidentRecord person in state.People)
            {
                List<SettlementRecord> entries = person.Transactions;
                long old = m_Archived[person.Serial];
                if (entries == null || entries.Count > PerPerson + 1 || (old != 0 && entries.Count == 0))
                    throw new InvalidDataException("Missing commerce history.");

                long previous = 0;
                for (int i = 0; i < entries.Count; ++i)
                {
                    SettlementRecord row = entries[i];
                    if (!Valid(row) || (row.BookedAt != null && !DistrictKey(row.BookedAt)) ||
                        row.Gold > Int32.MaxValue || row.State != "Settled" ||
                        row.Id != Ticket(person, i == 0 ? 1 : old + i + 1) || row.CreatedUtc < previous ||
                        (i == 0) != (row.Kind == "Grant") || (i == 0 && (row.Gold > 60000 || row.Quantity != 1)))
                        throw new InvalidDataException("Invalid commerce receipt.");
                    previous = row.CreatedUtc;
                    if (i > 0)
                        ++active;
                }
            }
            if (active > PerWorld)
                throw new InvalidDataException("Excess commerce history.");
        }

        // No body, receipt, item or profile key survives a full removal. Lifetime
        // grants still count. Retain rolling charges until their original expiry.
        private static string District(ResidentRecord person)
        {
            return person.MapIndex.ToString(CultureInfo.InvariantCulture) + "/" +
                (person.Territory == null ? "-" : "+" + person.Territory);
        }

        private static bool DistrictKey(string key)
        {
            return !String.IsNullOrEmpty(key) && key.Length >= 3 && key[0] >= '0' && key[0] <= '6' &&
                key[1] == '/' && (key[2] == '+' || (key.Length == 3 && key[2] == '-'));
        }

        // Preserve the district of each lifetime grant and rolling charge across moves.
        internal static void BeforeMove(ResidentRecord person, Map land, string town)
        {
            if (person.MapIndex == land.MapIndex && person.Territory == town)
                return;
            string key = District(person);
            foreach (SettlementRecord row in person.Transactions)
                if (row.BookedAt == null)
                    row.BookedAt = key;
        }

        private static bool Budget(SettlementRecord row)
        {
            return Valid(row) && row.State == "Budget" && row.Gold <= 100000000 && row.Item == 0 &&
                row.Tax == 0 && row.Quantity == 1 && DistrictKey(row.Id) && row.BookedAt == null &&
                !Interior(row.Kind) && (row.Kind == "Expedition" ?
                    ((Serial)row.Counterparty).IsItem : row.Counterparty == 0);
        }

        private static void RetainGrant(Dictionary<string, SettlementRecord> grants, string district, SettlementRecord row)
        {
            SettlementRecord grant;
            if (!grants.TryGetValue(district, out grant))
            {
                grant = new SettlementRecord { State = "Budget", Id = district, Kind = "Grant", Quantity = 1 };
                grants.Add(district, grant);
            }
            grant.Gold = checked(grant.Gold + row.Gold);
            grant.CreatedUtc = Math.Max(grant.CreatedUtc, row.CreatedUtc);
        }

        internal static List<SettlementRecord> AfterRemoval(ResidentState state, TradeTerms terms,
            Dictionary<int, ResidentRecord> removing, long now)
        {
            List<SettlementRecord> ledger = new List<SettlementRecord>();
            Dictionary<string, SettlementRecord> grants = new Dictionary<string, SettlementRecord>();
            List<ResidentRecord> keep = new List<ResidentRecord>();
            foreach (SettlementRecord row in state.Ledger)
            {
                if (row.State == "Budget")
                {
                    if (row.Kind == "Grant")
                        grants.Add(row.Id, row.Snapshot());
                    else if (row.CreatedUtc > now - Retention)
                        ledger.Add(row);
                }
                else if (!removing.ContainsKey(row.Counterparty))
                    ledger.Add(row);
            }
            foreach (ResidentRecord person in state.People)
            {
                if (!removing.ContainsKey(person.Serial))
                {
                    keep.Add(person);
                    continue;
                }

                if (person.Supplement != null)
                {
                    if (!state.Ledger.Contains(person.Supplement) || person.Supplement.CreatedUtc > now)
                        throw new InvalidDataException("Check the supplementary grant before removal.");
                    RetainGrant(grants, person.Supplement.BookedAt, person.Supplement);
                }
                string current = District(person);
                foreach (SettlementRecord row in person.Transactions)
                {
                    string district = row.BookedAt ?? current;
                    if (row.State != "Settled" || row.CreatedUtc > now)
                        throw new InvalidDataException("Unsettled or future receipt.");
                    if (row.Kind == "Grant")
                    {
                        RetainGrant(grants, district, row);
                    }
                    else if (!Interior(row.Kind) && row.CreatedUtc > now - Retention)
                    {
                        ledger.Add(new SettlementRecord { State = "Budget", Id = district,
                            Kind = row.Kind, Gold = row.Gold, CreatedUtc = row.CreatedUtc, Quantity = 1,
                            Hunt = AnonymousOrigin(row, person),
                            Counterparty = row.Kind == "Expedition" ? row.Counterparty : 0 });
                    }
                }
            }
            ledger.AddRange(grants.Values);
            // Validate the resulting book before touching native ownership.
            new TradeBook(new ResidentState { People = keep, Ledger = ledger }, terms);
            return ledger;
        }

        private long Archived(ResidentRecord person)
        {
            long count;
            m_Archived.TryGetValue(person.Serial, out count);
            return count;
        }

        private static long RetainedAfter(long now)
        {
            return now - Retention;
        }

        // Destination checks may read the crafter's own settled history, never fold
        // it or reserve an allowance. Recovery does not refund gross training spend.
        internal static int TrainingLeft(ResidentRecord person, long now)
        {
            return Remaining(person, now, TrainingLimit, false);
        }

        internal static int WorkshopLeft(ResidentRecord person, long now)
        {
            return Remaining(person, now, ResidentEconomy.Terms.Practice, true);
        }

        private static int Remaining(ResidentRecord person, long now, int limit, bool workshop)
        {
            List<SettlementRecord> rows = person.Transactions;
            if (person.Job != "Crafter" || rows.Count == 0 || rows[rows.Count - 1].CreatedUtc > now)
                return 0;

            long cutoff = RetainedAfter(now);
            long left = limit;
            for (int i = rows.Count - 1; i > 0 && rows[i].CreatedUtc > cutoff; --i)
            {
                if (rows[i].Kind == "Training" || (workshop &&
                    (rows[i].Kind == "Practice" || rows[i].Kind == "Listing")))
                    left -= rows[i].Gold;
            }
            return (int)Math.Max(0L, left);
        }

        private void Fold(ResidentRecord person, long cutoff)
        {
            List<SettlementRecord> rows = person.Transactions;
            int n = 1;
            while (n < rows.Count && rows[n].CreatedUtc <= cutoff)
            {
                SettlementRecord row = rows[n++];
                string id = person.Id + "/" + row.Kind;
                SettlementRecord total;
                if (!m_Totals.TryGetValue(id, out total))
                {
                    total = new SettlementRecord { Id = id, Counterparty = person.Serial, Kind = row.Kind, State = "Total" };
                    m_Totals.Add(id, total);
                    m_State.Ledger.Add(total);
                }

                checked
                {
                    // One paid instrument per owner. Preserve the original serial
                    // after the detail rows expire, including when it has been used.
                    if (row.Kind == "Deed")
                        total.Item = row.Item;
                    ++total.Quantity;
                    total.Gold += row.Gold;
                    total.Tax += row.Tax;
                }
                total.CreatedUtc = row.CreatedUtc;
            }

            if (n > 1)
            {
                m_Archived[person.Serial] = Archived(person) + n - 1;
                rows.RemoveRange(1, n - 1);
            }
        }

        // A folded receipt replaces its detail. Transfers move the same coins and
        // listing tax is already part of the buyer's gross payment.
        private static readonly string[] Earnings = { "Sale", "Spoils", "Expedition" };
        private static readonly string[] Expenses = { "Purchase", "Listing", "Practice", "Meal", "Deed" };

        private decimal Sum(ResidentRecord person, string[] kinds)
        {
            decimal value = 0;
            if (Archived(person) != 0)
            {
                foreach (string kind in kinds)
                {
                    SettlementRecord total;
                    if (m_Totals.TryGetValue(person.Id + "/" + kind, out total))
                        value += total.Gold;
                }
            }
            foreach (SettlementRecord row in person.Transactions)
                if (row.State == "Settled" && Array.IndexOf(kinds, row.Kind) >= 0)
                    value += row.Gold;
            return value;
        }

        private static readonly string[] Training = { "Training" };
        private static readonly string[] Recovered = { "Recovery" };

        private static readonly string[] Tools = { "Sale", "Recovery" };

        internal long PersonalCostDue(ResidentRecord person, int cost)
        {
            return (long)Math.Max(0M, cost - Sum(person, Tools));
        }

        internal decimal NetEarned(ResidentRecord person)
        {
            // A sample sale can offset training costs, but can never fund a deed by itself.
            decimal loss = Math.Max(0M, Sum(person, Training) - Sum(person, Recovered));
            return Sum(person, Earnings) - Sum(person, Expenses) - loss;
        }

        internal static long Funded(ResidentRecord person)
        {
            return person.Transactions.Count == 0 ? 0 : person.Transactions[0].Gold +
                (person.Supplement == null ? 0 : person.Supplement.Gold);
        }

        internal int Due(ResidentRecord person)
        {
            int amount = m_Terms.Grant(person);
            if (person.Transactions.Count == 0)
                return amount;
            // Only this correction to the 1,000 policy authorizes a supplemental payment.
            if (person.Supplement != null || amount != StarterTarget)
                return 0;
            SettlementRecord original = person.Transactions[0];
            if (original.Kind != "Grant" || original.State != "Settled" || original.Id != Ticket(person, 1) ||
                original.Quantity != 1 || original.Gold <= 0 || original.Gold >= StarterTarget)
                return 0;
            return StarterTarget - (int)original.Gold;
        }

        internal string GrantTicket(ResidentRecord person)
        {
            return person.Transactions.Count == 0 ? Next(person) : person.Id + "/Supplement";
        }

        internal static int Reserve(ResidentRecord person)
        {
            return person.Transactions.Count == 0 ? Int32.MaxValue : (int)(Funded(person) / 4);
        }

        private static bool Interior(string kind)
        {
            return kind == "Deposit" || kind == "Withdrawal";
        }

        // Zero is unrelated to hunting. An untraceable payment counts against
        // every possible spawner only for the remainder of its rolling hour.
        private const int UnknownSpawner = -1;

        private static bool Hunter(ResidentRecord person)
        {
            return person.Job == "Adventurer" || person.Job == "Mage";
        }

        private static int SaleSpawner(ResidentRecord seller, int serial)
        {
            if (seller == null)
                return 0;
            WorkLot lot = seller.Lots.Find(l => l.Serial == serial && l.Source == "Spoils");
            if (lot != null && lot.Hunt != null && lot.Hunt.Known)
                return lot.Hunt.Spawner;
            return lot == null ? 0 : UnknownSpawner;
        }

        private static HuntOrigin SaleOrigin(ResidentRecord seller, int spawner)
        {
            // A current sale with no loot lot is ordinary. Older hunter sales
            // and untraceable legacy loot must stay distinguishable on reload.
            if (spawner > 0)
                return HuntOrigin.From(spawner);
            return spawner == 0 && Hunter(seller) ? new HuntOrigin { Version = 1 } : null;
        }

        private static int ChargedSpawner(SettlementRecord row, ResidentRecord person)
        {
            if (row.Kind == "Expedition")
                return ((Serial)row.Counterparty).IsItem ? row.Counterparty : UnknownSpawner;
            if (row.Hunt != null)
                return row.Hunt.Spawner;
            if (row.Kind == "Spoils" || (row.Kind == "Sale" && (person == null || Hunter(person))))
                return UnknownSpawner;
            return 0;
        }

        private static HuntOrigin AnonymousOrigin(SettlementRecord row, ResidentRecord person)
        {
            // Once the seller is gone we cannot tell an old gem sale from another
            // sale. Mark known ordinary sales explicitly before dropping identity.
            if (row.Kind == "Sale" && ChargedSpawner(row, person) == 0)
                return new HuntOrigin { Version = 1 };
            return row.Hunt == null ? null : row.Hunt.Snapshot();
        }

        // Check the same lifetime budgets before allocating an identity or a single item.
        // Only this preview may refer to an as-yet unregistered resident.
        internal bool CanFund(ResidentRecord prospect)
        {
            return prospect != null && prospect.Serial == 0 && prospect.Transactions.Count == 0 &&
                Allows(prospect, Deal.Grant, StarterTarget, DateTime.UtcNow.Ticks, 0, null, 0, true);
        }

        private bool Allows(ResidentRecord actor, Deal kind, int gold, long now, int spawner,
            ResidentRecord pairedSeller = null, int pairedTax = 0, bool preview = false)
        {
            if (Busy || !m_Terms.Enabled || actor == null || actor.Retired || gold <= 0 || now <= 0 ||
                (!preview && !m_State.People.Contains(actor)) || !Enum.IsDefined(typeof(Deal), kind))
                return false;
            bool grant = kind == Deal.Grant;
            if (grant ? gold != Due(actor) : actor.Transactions.Count == 0)
                return false;

            int active = 0;
            long world = 0, district = 0, player = 0, practice = 0, training = 0;
            long huntWorld = 0, huntDistrict = 0, huntSource = 0;
            string districtKey = District(actor);
            for (int i = m_Budget.Count - 1; i >= 0; --i)
            {
                SettlementRecord charge = m_Budget[i];
                if (charge.CreatedUtc > now)
                    return false;
                if (charge.Kind != "Grant" && charge.CreatedUtc <= now - Retention)
                {
                    m_State.Ledger.Remove(charge);
                    m_Budget.RemoveAt(i);
                    continue;
                }
                if (grant != (charge.Kind == "Grant"))
                    continue;
                if (!grant)
                {
                    ++active;
                    if (charge.CreatedUtc <= now - Hour)
                        continue;
                }
                world += charge.Gold;
                if (charge.Id == districtKey)
                    district += charge.Gold;
                int source = spawner == 0 ? 0 : ChargedSpawner(charge, null);
                if (source != 0)
                {
                    huntWorld += charge.Gold;
                    if (charge.Id == districtKey)
                        huntDistrict += charge.Gold;
                    if (source == spawner || source == UnknownSpawner || spawner == UnknownSpawner)
                        huntSource += charge.Gold;
                }
            }
            foreach (ResidentRecord person in m_State.People)
            {
                List<SettlementRecord> rows = person.Transactions;
                if (rows.Count == 0)
                    continue;
                if (rows[rows.Count - 1].CreatedUtc > now)
                    return false;

                bool sameHome = actor.MapIndex == person.MapIndex && actor.Territory == person.Territory;
                if (grant)
                {
                    if (person.Supplement != null)
                    {
                        if (person.Supplement.CreatedUtc > now)
                            return false;
                        if (person.Supplement.BookedAt == districtKey)
                            district += person.Supplement.Gold;
                    }
                    world += Funded(person);
                    if (rows[0].BookedAt == null ? sameHome : rows[0].BookedAt == districtKey)
                        district += rows[0].Gold;
                    continue;
                }

                Fold(person, RetainedAfter(now));
                active += rows.Count - 1;
                for (int i = 1; i < rows.Count; ++i)
                {
                    SettlementRecord row = rows[i];
                    if (person == actor && row.Kind == "Training")
                        training += row.Gold;
                    if (person == actor && (row.Kind == "Practice" || (row.Kind == "Listing" && actor.Job == "Crafter")))
                        practice += row.Gold;
                    if (row.CreatedUtc <= now - Hour || Interior(row.Kind))
                        continue;
                    world += row.Gold;
                    bool local = row.BookedAt == null ? sameHome : row.BookedAt == districtKey;
                    if (local)
                        district += row.Gold;
                    int source = spawner == 0 ? 0 : ChargedSpawner(row, person);
                    if (source != 0)
                    {
                        huntWorld += row.Gold;
                        if (local)
                            huntDistrict += row.Gold;
                        if (source == spawner || source == UnknownSpawner || spawner == UnknownSpawner)
                            huntSource += row.Gold;
                    }
                    if (person == actor && row.Kind == "Listing")
                        player += row.Gold;
                }
            }

            if (pairedSeller != null)
            {
                ++active;
                world += gold - pairedTax;
                if (District(pairedSeller) == districtKey)
                    district += gold - pairedTax;
            }

            if (!grant && (active >= PerWorld || actor.Transactions.Count > PerPerson))
                return false;
            if (kind == Deal.Deposit || kind == Deal.Withdrawal)
                return true;
            return world + gold <= m_Terms.Limit(grant, false) && district + gold <= m_Terms.Limit(grant, true) &&
                (spawner == 0 || m_Terms.WithinHuntBudget(huntSource + gold, huntDistrict + gold, huntWorld + gold)) &&
                (kind != Deal.Listing || player + gold <= m_Terms.Hourly) &&
                (kind != Deal.Training || (actor.Job == "Crafter" && training + gold <= TrainingLimit)) &&
                ((kind != Deal.Training && kind != Deal.Practice && (kind != Deal.Listing || actor.Job != "Crafter")) ||
                    practice + training + gold <= m_Terms.Practice);
        }

        internal string Next(ResidentRecord actor)
        {
            return Ticket(actor, Archived(actor) + actor.Transactions.Count + 1);
        }

        // Effects must return false only after leaving the original goods and payment intact.
        // An exception leaves Pending in place, closing both trade and saving until recovery.
        internal bool Apply(ResidentRecord actor, string id, Deal kind, int host, int item, int quantity,
            int gold, int tax, long now, Func<bool> effect, int spawner = 0)
        {
            if (kind != Deal.Spoils && spawner != 0)
                return false;
            if (kind == Deal.Expedition)
                spawner = host;
            if ((kind == Deal.Spoils || kind == Deal.Expedition) && !((Serial)spawner).IsItem)
                return false;
            if (kind == Deal.Sale)
                spawner = SaleSpawner(actor, item);
            bool supplement = actor != null && kind == Deal.Grant && actor.Transactions.Count != 0;
            if (effect == null || actor == null || Busy || id != (supplement ? GrantTicket(actor) : Next(actor)) ||
                (supplement && (host != 0 || item != 0)) || quantity <= 0 ||
                (kind == Deal.Grant && quantity != 1) || !Allows(actor, kind, gold, now, spawner))
                return false;

            SettlementRecord receipt = new SettlementRecord
            {
                Id = id, State = "Pending", Kind = kind.ToString(), Counterparty = host,
                Hunt = kind == Deal.Spoils ? HuntOrigin.From(spawner) :
                    kind == Deal.Sale ? SaleOrigin(actor, spawner) : null,
                Item = item, Quantity = quantity, Gold = gold, Tax = tax, CreatedUtc = now
            };
            if (!Valid(receipt))
                return false;

            Busy = true;
            // Keep the original grant, ordinary sequence numbers and folding boundary intact.
            if (supplement)
            {
                receipt.Counterparty = actor.Serial;
                receipt.BookedAt = District(actor);
                m_State.Ledger.Add(receipt);
            }
            else
                actor.Transactions.Add(receipt);
            bool success = effect();
            if (supplement)
            {
                if (success)
                {
                    receipt.State = "Supplement";
                    actor.Supplement = receipt;
                }
                else
                    m_State.Ledger.Remove(receipt);
            }
            else if (success)
                receipt.State = "Settled";
            else
                actor.Transactions.RemoveAt(actor.Transactions.Count - 1);
            Busy = false;
            return success;
        }
    }
}
