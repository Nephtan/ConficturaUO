"""One conditional selector in a disposable copy. Native commerce, crafting and timers stay in charge."""
from pathlib import Path


def install(lab, meta):
    proof = meta["workFirst"] = dict(driver=lab.sha(Path(__file__)))
    lab.install(meta, "WorkFirst")
    proof["logic"] = meta["probes"]["WorkFirst"]

    def edit(name, *pairs):
        directory = "" if name == "LWIronInputs" else "Custom/Shardfolk"
        file = lab.safe(lab.stage / lab.SCRIPT / directory / (name + ".cs"))
        source = lab.sha(file)
        content = file.read_text("utf-8-sig")
        for anchor, replacement in pairs:
            lab.require(content.count(anchor) == 1, "Work choice anchor " + name + " " + anchor[:70])
            content = content.replace(anchor, replacement)
        lab.atomic(file, content.encode())
        proof[name] = [source, lab.sha(file)]

    # Move only an idle smith's otherwise empty offer check. Keep ongoing commitments,
    # hunger, banking, deliveries, opening protection and the original 15-second interval.
    edit("DailyLife",
         ("            if (market && VisitMarket(body, profile, trip, now))",
          """            bool compareWork = market && CompareAtWork(body, profile, trip);
            if (market && !compareWork && VisitMarket(body, profile, trip, now))"""),
         ("            // Reuse a station only after actual progress and a fresh decision.",
          """            if (compareWork && BeforeDestination(body, profile, trip, now, work))
                return true;
            // Reuse a station only after actual progress and a fresh decision."""))

    # CompareParcel is the public notice path, including the final in-person recheck.
    # VendorItem (player stalls), personal retail and the iron factor retain their rules.
    edit("WorkshopOrders",
         ("int price, List<BaseVendor> buyers)\n        {\n            Order order = Select(body, person);",
          """int price, List<BaseVendor> buyers, bool compare = false, BaseVendor counter = null, double remaining = 1)
        {
            Order order = Select(body, person);
            compare = compare && WorkFirst && product == typeof(IronIngot) && order != null &&
                order.Tools == Smith && order.Material == product &&
                (body.ToolBatch == null || body.ToolBatch.Inventory != null);
            if (compare && !BatchRoom(body, person, units))
                return null;"""),
         ("""            if (order == null || order.Short <= 0)
                return null;
            return BestBatch(body, person, order, buyers, product, units, price, true);""",
          """            if (order == null || (!compare && order.Short <= 0))
                return null;
            return BestBatch(body, person, order, buyers, product, units, price, true,
                null, null, compare, counter, remaining);"""),
         ("Order plan = ForParcel(body, person, product, units, price, buyers);",
          "Order plan = ForParcel(body, person, product, units, price, buyers, true, shop, remaining);"),
         ("SettlementRecord paid = null, WorkLot inventory = null)",
          """SettlementRecord paid = null, WorkLot inventory = null, bool compare = false,
            BaseVendor counter = null, double remaining = 1)"""),
         ("            Remainder prior = null;", """            Remainder prior = null;
            // Rebuild a paid order only from the intact receipt and the stock actually held.
            bool combine = compare || (WorkFirst && paid != null && paid.Kind == "Listing" &&
                input == typeof(IronIngot) && basic.Tools == Smith);"""),
         ("                    extra >= basic.Recipe.Resources.GetAt(0).Amount ||",
          "                    (!combine && extra >= basic.Recipe.Resources.GetAt(0).Amount) ||"),
         ("            // A whole public supply lot can leave useful stock.",
          """            double local = 0;
            GenericBuyInfo shelf = compare && counter != null && extra > 0 ? Line(counter, basic) : null;
            // A whole public supply lot can leave useful stock."""),
         ("units > available || units <= extra || (whole && !surplus && units != available)",
          """units > available + (combine ? extra : 0) ||
                    (!compare && units <= extra) || (whole && !surplus && units != available)"""),
         ("                double profit = Math.Min(1.0, chance) * bid - cost - heldValue - wear;",
          """                double expected = Math.Min(1.0, chance) * bid;
                if (compare)
                {
                    if (Unsold(body, person, recipe.ItemType))
                        continue;
                    local = Math.Max(local, LocalGain(body, basic, recipe.ItemType, units, extra, shelf,
                        spendable, expected, wear));
                    if (units <= extra)
                        continue;
                }
                int draw = combine ? Math.Max(0, units - available) : extra;
                int basis = extra == 0 ? 0 : (heldValue / extra) * draw;
                double profit = expected - cost - basis - wear;"""),
         ("            return best;\n        }\n\n        // A whole, unmixed training batch",
          """            return compare && gain * remaining <= local ? null : best;
        }

        // A whole, unmixed training batch"""))

    # A failed batch can leave unassigned basis beside enough owned iron to finish a
    # different recipe. Only actual consumption of that paid stack transfers its basis.
    edit("LWIronInputs",
         ("if (extra < 1 || extra >= units)", "if (extra < 1 || (!WorkFirst && extra >= units))"),
         ("if (total != used || paid < 1 || lot == null", "if (total != used || (!WorkFirst && paid < 1) || lot == null"),
         ("                lot.Cost = 0;", """                if (paid == 0)
                    return 0;
                lot.Cost = 0;"""))
    meta["probes"]["IronInputs"] = proof["LWIronInputs"][-1]


def controls(lab, meta, files, inputs):
    """Inject a single qualified failure after the native roll, only in the named sterile control."""
    import shutil
    install(lab, meta)
    files.append(lab.stage / lab.SCRIPT / "LWWorkFirst.cs")
    cases = ["PriorZero", "FirstZero", "PriorTwo", "FirstTwo", "PriorThree", "FirstThree",
             "FirstReverse", "FirstLost", "FirstAbsent", "FirstStop", "FirstFailure"]
    meta["workFirst"]["enabled"] = {case: case.startswith("First") for case in cases}
    inputs["WorkFirstChecks"] = (lab.here / "WorkFirstChecks.cs.txt").read_bytes()
    code = b"\n".join(('    public static class ' + case +
        ' { public static void Rules() { BasketCases.WorkChoice("' + case + '"); } }').encode() for case in cases)
    anchor = b"    // Cases"
    lab.require(inputs["WorkFirstChecks"].count(anchor) == 1, "Missing comparison cases")
    inputs["WorkFirstChecks"] = inputs["WorkFirstChecks"].replace(anchor, code)
    wait = b"if(CraftWork.Busy(body))WaitCraft(body);"
    lab.require(inputs["RouteCases"].count(wait) == 1, "Unknown craft wait")
    inputs["RouteCases"] = inputs["RouteCases"].replace(wait,
        b"if(CraftWork.Busy(body)){body.Frozen=stopWork; WaitCraft(body); body.Frozen=false;}")
    source = Path(lab.SCRIPT) / "Trades/Core/CraftItem.cs"
    dst = lab.safe(lab.stage / source)
    dst.parent.mkdir(parents=True, exist_ok=True)
    lab.require(not dst.exists(), "Other craft overlay active")
    shutil.copyfile(lab.root / source, dst)
    files[files.index(lab.root / source)] = dst
    line = "if (CheckSkills(from, typeRes, craftSystem, ref ignored, ref allRequiredSkills))"
    raw = dst.read_text("utf-8-sig")
    lab.require(raw.count(line) == 1, "Unknown skill result")
    lab.atomic(dst, raw.replace(line, line[:-1] + " && !ConficturaLab.BasketCases.FailWork(from, this))").encode())
    meta["workFirst"]["fixtureOnly"] = [lab.sha(lab.root / source), lab.sha(dst)]
    return cases
