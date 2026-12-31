"""Count ordinary merchant decisions inside Wave. No extra scan, stock, quote or transfer."""
import collections

GROUPS = ("merchant", "socialite", "crafter", "other")
STEPS = ("plan", "address", "budget", "suitable", "counter", "cash", "buyer", "wanted", "carry",
         "margin", "ready", "found", "purchase", "playerShop", "direct", "npc")

# The sparse counters are bounded by four groups, sixteen predicates and the 400 new bodies.
# Values passed into Observe are the single original predicate result, even on short circuits.
COUNTERS = """
namespace Server.Custom.Confictura.Shardfolk
{
    internal static class StallWatch
    {
        private sealed class Sample
        {
            internal int Tests, Passed;
            internal Dictionary<int, byte> All = new Dictionary<int, byte>();
            internal Dictionary<int, byte> Yes = new Dictionary<int, byte>();
        }

        private static readonly Sample[,] Entries = new Sample[4, 16];

        internal static bool Observe(ResidentRecord resident, int stage, bool result)
        {
            int group = resident.Job == "Merchant" ? 0 : resident.Job == "Socialite" ? 1 :
                resident.Job == "Crafter" ? 2 : 3;
            Sample sample = Entries[group, stage];
            if (sample == null)
                Entries[group, stage] = sample = new Sample();
            ++sample.Tests;
            sample.All[resident.Serial] = 1;
            if (result)
            {
                ++sample.Passed;
                sample.Yes[resident.Serial] = 1;
            }
            return result;
        }

        internal static void Export(StringBuilder log)
        {
            for (int group = 0; group < Entries.GetLength(0); ++group)
                for (int stage = 0; stage < Entries.GetLength(1); ++stage)
                {
                    Sample sample = Entries[group, stage];
                    if (sample == null)
                        sample = new Sample();
                    log.AppendLine(String.Join("\\t", "stall", group, stage, sample.Tests, sample.All.Count,
                        sample.Passed, sample.Yes.Count));
                }
        }
    }
}
"""


def install(change, one, admission):
    def record(source):
        text = one(source, "                Core.LWExport();",
                   "                StallWatch.Export(Log);\n                Core.LWExport();")
        return text + admission + COUNTERS

    def monitor(text, step, term):
        return one(text, term, "StallWatch.Observe(person, %d, %s)" % (STEPS.index(step), term))

    def merchant(text):
        anchor = "!Suitable(body, person, site, shop) || !AtCounter(body, site)"
        text = one(text, anchor, "!StallWatch.Observe(person, 3, Suitable(body, person, site, shop)) || "
                   "!StallWatch.Observe(person, 4, AtCounter(body, site))")
        for key, term in (
            ("address", "Suitable(body, person, site, site.Entity as PlayerVendor)"),
            ("budget", "Limit(body, person) <= 0"),
            ("cash", "ceiling <= 0"), ("buyer", "buyers.Count == 0"),
            ("wanted", "Wanted(shop, offer, ceiling, person, tool)"),
            ("ready", "ResidentEconomy.ReadyAtStall(body, person, site)"),
            ("purchase", "order.Purchase(body, person, site) != StallOrder.Result.Sold"),
        ):
            if key in ("budget", "cash", "buyer", "purchase"):
                # Record the positive predicate, keeping the original branch on refusal.
                text = one(text, term, "!StallWatch.Observe(person, %d, !(%s))" % (STEPS.index(key), term))
            else:
                text = monitor(text, key, term)
        text = one(text, "!ResidentEconomy.CanCarry(body, item)",
                   "!StallWatch.Observe(person, 8, ResidentEconomy.CanCarry(body, item))")
        text = one(text, "                if (savings > score)",
                   "                StallWatch.Observe(person, 9, savings > 0);\n                if (savings > score)")
        return one(text, "if (offer == null)\n                return Passed;",
                   "if (!StallWatch.Observe(person, 11, offer != null))\n                return Passed;")

    change("LWWave.cs", record)
    root = "Custom/Shardfolk/"
    change(root+"WorkRoute.cs", lambda text: one(text, "                return Need.BrowseStalls;",
           "            {\n                StallWatch.Observe(person, 0, true);\n"
           "                return Need.BrowseStalls;\n            }"))
    change(root+"MerchantWork.cs", merchant)
    change(root+"StallOrder.cs", lambda text: one(text, "                return sold ? Result.Sold : refusal;",
           "                if (sold && worker != null)\n"
           "                    StallWatch.Observe(customer, 13, m_Seller is PlayerMobile && m_Seller.Player &&\n"
           "                        !(m_Seller is ResidentMobile));\n"
           "                return sold ? Result.Sold : refusal;"))
    change(root+"StreetOffers.cs", lambda text: one(text, "                    ResidentStats.Add(ResidentEvent.DirectSpent, price);",
           "                    StallWatch.Observe(customer, 14, seller is ResidentMobile);\n"
           "                    ResidentStats.Add(ResidentEvent.DirectSpent, price);"))
    change(root+"TownTrade.cs", lambda text: one(text, "                if (!furnishing && bought is BaseTool)",
           "                StallWatch.Observe(person, 15, true);\n                if (!furnishing && bought is BaseTool)"))


def read(trace, base, target):
    rows = [list(map(int, row[1:])) for row in trace if row[0] == "stall"]
    if base:
        assert not rows
        return {}
    assert len(rows) == len(GROUPS) * len(STEPS)
    out = collections.defaultdict(dict)
    for i, (group, stage, tests, actors, passed, yes) in enumerate(rows):
        assert divmod(i, len(STEPS)) == (group, stage)
        assert 0 <= yes <= actors <= min(tests, target) and yes <= passed <= tests
        assert (actors != 0) == (tests != 0) and (yes != 0) == (passed != 0)
        assert actors - yes <= tests - passed
        out[GROUPS[group]][STEPS[stage]] = [tests, actors, passed, yes]
    for paths in out.values():
        for a,b in (("address","budget"),("suitable","counter"),("counter","cash"),("wanted","carry"),
                    ("carry","margin"),("ready","found"),("found","purchase"),("purchase","playerShop")):
            assert paths[a][2:] == paths[b][:2], (a,b,paths[a],paths[b])
        assert paths["buyer"][0] <= paths["cash"][2]  # Personal or tool purchases need no bid.
        assert all(paths[k][:2] == paths[k][2:] for k in ("plan","npc"))
    return dict(out)


def controls():
    def series():
        return [["stall", g, s, 0, 0, 0, 0] for g in range(4) for s in range(16)]

    assert not read([], True, 0)
    sample = series()
    read(sample, False, 0)
    # One repeated attempt by a buyer. The other buyer fails suitability.
    for row in sample[:16]:
        row[3:] = [2,1,2,1]
    sample[1][3:5] = [3,2]
    sample[3][3:5] = [3,2]
    sample[11][5:] = [1,1]
    sample[12][3:] = [1,1,1,1]
    sample[13][3:] = [1,1,1,1]
    sample[14][5:] = [1,1]
    assert read(sample, False, 2)["merchant"]["address"] == [3,2,2,1]
    def refuse(case, base=False, target=2):
        try:
            read(case, base, target)
        except (AssertionError, ValueError):
            return
        raise AssertionError("False merchant count")

    refuse(sample[:-1])
    refuse(sample, True)
    refuse(sample, target=0)
    for j, changes in ((0,[2,1,1,1]),(1,[2,2,2,1]),(2,[1,1,0,0]),(5,[2,1,0,0]),
                       (8,[1,1,1,1]),(12,[1,1,0,0]),(13,[1,1,2,1]),(14,[0,0,1,0])):
        bad = [s[:] for s in sample]
        bad[j][3:] = changes
        refuse(bad)
    refuse(sample[1:] + sample[:1])
    return dict(rows=len(sample), exclusions=12)
