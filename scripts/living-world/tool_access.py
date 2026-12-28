"""Mount only the reviewed H24/H36 route comparison on a disposable archive.

Read pinned data only. The old runner, stages, checkpoints and speculative
deferrals do not participate. The switch is private to the temporary script tree.
"""
import json
from pathlib import Path

pin = "08808fbd86c31a2d0e6756355931a281cbde82486c5da1392f0fcaeeaa815463"


def install(lab, meta, followup=False, component=False):
    source = lab.research / "Lab/gear-road.json"
    lab.require(source.resolve() == source and lab.sha(source) == pin, "Tool reference drift")
    changes = json.loads(source.read_text("utf-8-sig"))["changes"]
    trace = meta["choices"] = {"driver": lab.sha(Path(__file__)), "reference": pin, "policy": "access"}
    if followup:
        trace["policy"] = "access+inputs"
    # The current StreetBounds includes the portal review and time-limited floor membership.
    # Retain those checks rather than importing the older footprint.
    marker = "            internal bool Excludes(ResidentMobile body, Waypoint site, DateTime now)"
    changes["BankVisit"] = [(marker, """            internal bool Outside(ResidentMobile body, Waypoint site, DateTime now)
            {
                return Current(body, now) && site.Facet == m_Map &&
                    (site.Focus.X + site.Reach < m_Left || site.Focus.X - site.Reach > m_Right ||
                    site.Focus.Y + site.Reach < m_Top || site.Focus.Y - site.Reach > m_Bottom);
            }

""" + marker)]
    # Both arms retain current probes and boot with the same catalogue. No worker can enter this
    # branch without a completed local and public search. Keep the missing-tool test in native code.
    directory = lab.stage / lab.SCRIPT / "Custom/Shardfolk"
    for name in ("BuilderWork", "DailyLife", "ResidentTravel", "RoadGraph", "BankVisit"):
        dest = lab.safe(directory / (name + ".cs"))
        before = lab.sha(dest)
        text = dest.read_text("utf-8-sig")

        def replace(old, new):
            nonlocal text
            lab.require(text.count(old) == 1, "Tool comparison anchor in " + name)
            text = text.replace(old, new)

        for i, (original, amended) in enumerate(changes[name]):
            if name == "RoadGraph" and i == 0:
                continue  # archived preview profiling fields
            if name == "ResidentTravel" and i == 2:
                continue  # comment only
            if name == "BuilderWork":
                amended = amended.replace("new BankVisit.StreetBounds(body, Route);",
                                          "new BankVisit.StreetBounds(body, Route, now);")
                amended = amended.replace("streets.Outside(body, s)", "streets.Outside(body, s, now)")
                amended = amended.replace("Route.ToolPreview = true;", "")
            replace(original, amended)
        if name == "DailyLife":
            local = "                trip.LocalToolsChecked = completeSearch;"
            replace(local, local + '\n                Notice(body, "access-local", trip.Work + ":" + completeSearch);')
            gate = "if (trip.LocalToolsChecked && completeSearch && WorkGear.Missing(body, profile, trip.ToolSearch) != null)"
            replace(gate, """Notice(body, "access-public", trip.ToolSearch + ":" + trip.LocalToolsChecked +
                    ":" + completeSearch + ":" + body.Map.MapIndex + ":" + body.X + ":" + body.Y + ":" + body.Z);
                if (trip.LocalToolsChecked && completeSearch && LW.Town.DistantTools &&
                    WorkGear.Missing(body, profile, trip.ToolSearch) != null)""")
            if followup:
                counter_inputs(replace, component)
        lab.atomic(dest, text.encode())
        trace[name] = [before, lab.sha(dest)]


def counter_inputs(replace, component):
    """Keep a reached workshop counter for one decision, never an order or a price."""
    marker = "            internal bool DistantTool, LocalToolsChecked;"
    replace(marker, marker + """
            internal SettlementRecord PaidTool;
            internal bool ComparingInputs;""")
    marker = "                if (settled && work == WorkRoute.Need.Deliver && host != null && use == SiteUse.Shop)"
    enable = "LW.Town.Followup && " if component else ""
    replace(marker, """                if (""" + enable + """trip.DistantTool && settled && market && !off && !body.OnBreak &&
                    trip.ToolSearch == work && work == WorkRoute.Need.WorkshopSupply && use == SiteUse.Shop &&
                    host != null && profile.Transactions.Count > 0)
                {
                    SettlementRecord paid = profile.Transactions[profile.Transactions.Count - 1];
                    if (paid.Kind == "Practice" && paid.State == "Settled" && paid.Gold > 0 &&
                        paid.Quantity == 1 && paid.Counterparty == host.Serial)
                    {
                        WorkshopOrders.Order next = WorkshopOrders.Select(body, profile);
                        if (next != null && next.Tool != null && next.Tool.Serial == paid.Item && next.Short > 0)
                            trip.PaidTool = paid;
                    }
                }
""" + marker)
    marker = """            trip.Walking = false;
            if (trip.DistantTool)
                return ReturnFromToolShop(body, profile, trip, now);"""
    replace(marker, """            if (trip.PaidTool != null)
            {
                trip.Target = site;
                trip.Walking = true;
                Notice(body, "tool-inputs", "pending");
                return true;
            }
""" + marker)
    marker = """            trip.ToolSearch = WorkRoute.Need.None;
            trip.DistantTool = false;"""
    replace(marker, """            trip.PaidTool = null;
            trip.ComparingInputs = false;
            trip.Target = null;
            trip.Walking = false;
""" + marker)
    marker = """            if (market && VisitMarket(body, profile, trip, now))
                return true;"""
    replace(marker, marker + """
            if (trip.ComparingInputs && trip.Appointment == null)
                return ReturnFromToolShop(body, profile, trip, now);""")
    marker = """            if (trip.Choice == 0 && trip.Scan == null && trip.Target == null &&
                WorkRoute.OrdinaryFirst"""
    replace(marker, """            if (trip.Choice == 0 && trip.Scan == null && (trip.Target == null || trip.PaidTool != null) &&
                WorkRoute.OrdinaryFirst""")
    marker = """            if (work == WorkRoute.Need.WorkshopSupply && profile.Trade == "Tailoring" &&
                (!sourcing || trip.Materials == SupplySearch.Gather))"""
    replace(marker, """            if (trip.PaidTool != null)
            {
                SettlementRecord paid = trip.PaidTool;
                trip.PaidTool = null;
                WorkshopOrders.Order order = sourcing ? WorkshopOrders.Select(body, profile) : null;
                if (!market || trip.Choice >= 2 || trip.Materials != SupplySearch.Shops ||
                    trip.Work != WorkRoute.Need.WorkshopSupply || work != trip.Work ||
                    order == null || order.Short <= 0 || order.Tool == null || order.Tool.Serial != paid.Item ||
                    profile.Transactions.Count == 0 || profile.Transactions[profile.Transactions.Count - 1] != paid ||
                    trip.Target == null || trip.Target != trip.Last || trip.Target.Entity == null ||
                    trip.Target.Entity.Serial != paid.Counterparty || trip.Target.Entity.Location != trip.Target.Focus ||
                    !TownTrade.AtCounter(body, profile, trip.Target))
                    return ReturnFromToolShop(body, profile, trip, now);
                // Continue through Matches, CompareCounter and actual checkout.
                trip.ComparingInputs = true;
                Notice(body, "tool-inputs", "compare");
            }
""" + marker)
