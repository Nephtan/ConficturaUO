"""Replay reviewed component families in separate empty processes, using worktree inputs."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

support = ("BasketCases WorkCases CraftCases ShelfCases ProvisionCases JourneyCases TaxCases "
           "RouteCases StallCases").split()
practice = ("TrainingLimit TrainingCounter TrainingCases TrainingColdBow AllowanceCases BudgetCases").split()
pin = "a1fdd5d01c1ce3c05852e0b2bfdbf95e111ad657c96c5ac8f151b198b2b7ab03"
expected = {"TrainingLimit": r"skill limit checks \d+", "TrainingCounter": r"counter-results\t18\t15\t70\t55\t0",
            "TrainingCases": r"study checks \d+", "TrainingColdBow": r"bow market passed \d+ checks, age ms \d+",
            "AllowanceCases": r"commerce-cases\t\d+", "BudgetCases": r"budget=16"}


def catalog_rolls(lab, label, files, control):
    from catalog_backout import CONTROL, TREE, ORDERED_TREE, FILES
    from io import BytesIO
    from zipfile import ZipFile
    lab.require(re.fullmatch("lw[0-9]{2,5}", label), "Component label")
    dest = lab.scratch / (label + ".json")
    lab.require(not dest.exists() and not dest.with_suffix(".json.gz").exists(), "Fresh receipt required")
    head = lab.git("rev-parse", "HEAD")
    source = CONTROL if control else head
    lab.require(not lab.git("diff", "--name-only", "HEAD", "--", "Data") and
                lab.git("rev-parse", "HEAD:Data") == ORDERED_TREE and lab.git("rev-parse", CONTROL+":Data") == TREE and
                lab.git("diff", "--name-only", CONTROL, head, "--", "Data").splitlines() == list(FILES),
                "Verify catalog source delta")
    manifest = {p.relative_to(lab.root).as_posix(): lab.sha(p) for p in files}
    lab.require(set(manifest) == {s for s in lab.git("ls-tree", "-r", "-z", "--name-only", head, "Data/Scripts").split("\0")
                                  if s.lower().endswith(".cs")}, "Different script inventory")
    packet = subprocess.check_output(["git", "archive", "--format=zip", source, *FILES], cwd=lab.root, timeout=30)
    with ZipFile(BytesIO(packet)) as archive:
        for key in FILES:
            path = lab.safe(lab.stage / key)
            path.parent.mkdir(exist_ok=True, parents=True)
            lab.atomic(path, archive.read(key))
            files[files.index(lab.root / key)] = path
            manifest[key] = lab.sha(path)
    probe = lab.safe(lab.stage / "CatalogRolls.cs")
    lab.atomic(probe, (lab.here / "CatalogRolls.cs.txt").read_bytes())
    files.append(probe)
    expected["CatalogRolls"] = "2048 catalog constructions"
    common = {k: v for k, v in manifest.items() if k not in FILES}
    return dict(label=label, started=lab.utc(), head=head, source=source, data=lab.git("rev-parse", source+":Data"),
                driver=lab.sha(Path(__file__)), compiler=lab.sha(lab.here / "lint.py"),
                sources=hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest(),
                common=hashlib.sha256(json.dumps(common, sort_keys=True).encode()).hexdigest(), scripts=len(manifest),
                delta={k: manifest[k] for k in FILES}, probe=lab.sha(probe), cases=["CatalogRolls"],
                attempts={}, success=False), dest


def terms_fixture(lab, meta, files, observed):
    import market_window
    fixture = lab.here / "TermsChecks.cs.txt"
    town = lab.here / "Town.cs.txt"
    body = fixture.read_text("utf-8-sig")
    source = town.read_text("utf-8-sig")
    begin = "        internal static void BatchStep("
    end = "        internal static void Compared("
    anchor = "        // Batch observers from Town."
    lab.require(body.count(anchor) == source.count(begin) == source.count(end) == 1, "Terms fixture anchors")
    # Use the actual event payloads. The direct caller has no StreetOffer or settlement.
    hooks = source[source.index(begin):source.index(end)].rstrip()
    path = lab.safe(lab.stage / lab.SCRIPT / "LWTown.cs")
    lab.require(not path.exists() and hooks.startswith(begin), "Terms fixture overlap")
    lab.atomic(path, body.replace(anchor, hooks).encode())
    files.append(path)
    meta["probes"]["Town"] = lab.sha(path)
    meta["termsFixture"] = dict(recorded=observed, source=lab.sha(fixture), payload=lab.sha(town),
                                initial=lab.sha(path))
    if observed:
        market_window.install(lab, meta)


def materialize(lab, label, files, h28=False, options=False, trial=False, schedule=False, dialogue=False, ore=False,
                packing=False, inputs_check=False, training_room=False, tool_stock=False, tool_quotes=False,
                counter_supply=False, tool_market=False):
    lab.require(re.fullmatch("lw[0-9]{2,5}", label), "Component label")
    dest = lab.scratch / (label + ".json")
    lab.require(not dest.exists() and not dest.with_suffix(".json.gz").exists(), "Fresh receipt required")
    source = lab.research / "Lab"
    names = [] if dialogue else support + practice
    inputs = {name: (source / (name + ".cs")).read_bytes() for name in names}
    if not dialogue:
        lab.require(hashlib.sha256(b"".join(inputs.values())).hexdigest() == pin, "Changed historical controls")
    manifest = {p.relative_to(lab.root).as_posix(): lab.sha(p) for p in files}
    meta = dict(label=label, started=lab.utc(), head=lab.git("rev-parse", "HEAD"), driver=lab.sha(Path(__file__)),
                compiler=lab.sha(lab.here / "lint.py"), controls=pin, data=lab.git("rev-parse", "HEAD:Data"),
                dirty=lab.git("diff", "--name-only", "HEAD", "--", "Data").splitlines(),
                sources=hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest(),
                stages={}, attempts={}, success=False)
    for key in (() if dialogue else ("Data/Files", "Data/Shardfolk")):
        origin = lab.root / key
        for p in origin.rglob("*"):
            if p.is_file() and (key == "Data/Files" or p.suffix == ".cfg"):
                out = lab.safe(lab.stage / p.relative_to(lab.root))
                lab.require(p == p.resolve() and not out.exists(), "Component data path")
                out.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(p, out)
                lab.require(lab.sha(p) == lab.sha(out), "Component data mismatch")
                meta["stages"][p.relative_to(lab.root).as_posix()] = lab.sha(out)
    for key in (() if dialogue else ("Data/Bounds.bin", "Data/System/CFG/body.cfg", "Data/System/XML/names.xml")):
        src = lab.root / key
        out = lab.safe(lab.stage / key)
        lab.require(src.is_file() and src == src.resolve() and not out.exists(), "Native fixture path")
        out.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src, out)
        lab.require(lab.sha(src) == lab.sha(out), "Native fixture mismatch")
        meta["stages"][key] = lab.sha(out)
    marker = lab.safe(lab.stage / "_local/scratch.json")
    marker.parent.mkdir(exist_ok=True)
    marker.write_text(json.dumps(dict(kind="fast", id=label, path=str(lab.stage))), encoding="utf8")
    if h28:
        # The original i=1 expectation remains testable with --workshop. Isolate
        # skill 70 in its own fresh process. Test the other three cases unchanged.
        text = inputs["TrainingCases"]
        needle = b"                maker.Skills.Bowcraft.Base=i==0?100:i==1?70:60;"
        lab.require(text.count(needle) == 1, "Training fixture drift")
        inputs["TrainingCases"] = text.replace(needle, b"                if (i == 1) continue;\n" + needle)
        inputs["H28"] = (lab.here / "H28.cs.txt").read_bytes()
        expected["H28"] = r"H28 Crossbow 35 remaining [0-6] output [01] skill [0-9]+"
    meta["cases"] = ["H28", "TrainingCases"] if h28 else practice
    if tool_stock or tool_quotes or counter_supply or tool_market:
        lab.require(not any((h28, options, trial, schedule, dialogue, ore, packing, inputs_check, training_room)),
                    "Separate stock controls")
        inputs["ToolStockCases"] = (lab.here / "ToolStockCases.cs.txt").read_bytes()
        meta["cases"] = ["ToolLevels", "ToolCustody", "ToolRefill", "ToolWork"]
        if tool_quotes:
            lab.require(not tool_stock, "Separate stock / value checks")
            inputs["ToolQuotes"] = (lab.here / "ToolQuotes.cs.txt").read_bytes()
            meta["cases"] = ["ToolQuotes"]
        if tool_market == "--tool-label":
            lab.require(label == "lw336" and not tool_stock and not tool_quotes and not counter_supply,
                        "Only isolated tool inspection")
            inputs["ToolInspection"] = (lab.here / "ToolInspection.cs.txt").read_bytes()
            meta["cases"] = ["ToolInspection"]
        elif tool_market:
            lab.require(not tool_stock and not tool_quotes and not counter_supply, "Separate customer checks")
            inputs["ToolMarket"] = (lab.here / "ToolMarket.cs.txt").read_bytes()
            meta["cases"] = ["ToolMarket"]
            if tool_market == "--dressing-return":
                lab.require(label == "lw341" and not meta["dirty"], "Single changed receipt after lw339")
                inputs["DressingReturn"] = (lab.here / "DressingReturn.cs.txt").read_bytes()
                meta["cases"] = ["DressingReturn"]
                path = Path(lab.SCRIPT) / "Custom/Shardfolk/TailorSurplus.cs"
                original, copy = lab.root / path, lab.safe(lab.stage / "TailorSurplus.cs")
                raw = original.read_text(encoding="utf8")
                test = "if (!IssuedPiece.Recorded(person, garment) && garment.GetType() == typeof(Bandana))\n"
                key = test + "                    return true;"
                lab.require(raw.count(key) == 1 and not copy.exists(), "Changed surplus gate")
                observe = "ConficturaLab.BasketCases.MedicalReady(material, output, bid);"
                copy.write_text(raw.replace(key, test + "                {\n                    " + observe +
                                            "\n                    return true;\n                }"), encoding="utf8", newline="\n")
                files[files.index(original)] = copy
                meta["stages"][copy.name] = lab.sha(copy)
            if tool_market == "--tool-choice":
                inputs["ToolChoice"] = (lab.here / "ToolChoice.cs.txt").read_bytes()
                meta["cases"] = ["ToolComparison", "ToolCustomer"]
            if tool_market == "--tool-reorder":
                lab.require(label == "lw334", "Single tool replenishment transition")
                inputs["ToolReorder"] = (lab.here / "ToolReorder.cs.txt").read_bytes()
                meta["cases"] = ["ToolReorder"]
        if counter_supply:
            import tool_access
            lab.require(not tool_stock and not tool_quotes, "Separate counter checks")
            root = Path(lab.SCRIPT) / "Custom/Shardfolk"
            folder = lab.stage / root
            folder.mkdir(parents=True)
            for name in ("BuilderWork", "DailyLife", "ResidentTravel", "RoadGraph", "BankVisit"):
                src = lab.root / root / (name + ".cs")
                dst = folder / src.name
                shutil.copyfile(src, dst)
                files[files.index(src)] = dst
            tool_access.install(lab, meta, followup=True, component=True)
            inputs["CounterSupplyCases"] = (lab.here / "CounterSupplyCases.cs.txt").read_bytes()
            meta["cases"] = ["CounterControl", "CounterCloth", "CounterEmpty", "CounterMoved",
                             "CounterBudget", "CounterInterrupted"]
            if counter_supply == "--counter-use":
                meta["cases"] = ["CounterUse", "CounterPeer"]
        meta["stockInputs"] = {k: v for k, v in manifest.items() if "/Custom/Shardfolk/" in k}
        for case in meta["cases"]:
            expected[case] = case + " checked"
    if training_room:
        lab.require(not any((h28, options, trial, schedule, dialogue, ore, packing, inputs_check)),
                    "Separate training decision controls")
        inputs["TrainingRoom"] = (lab.here / "TrainingRoom.cs.txt").read_bytes()
        meta["cases"] = ["TrainingHistory", "TrainingShop", "TrainingMaterials"]
        if training_room == "--lesson-return":
            inputs["LessonReturn"] = (lab.here / "LessonReturn.cs.txt").read_bytes()
            meta["cases"] = ["LessonRepeat", "LessonPaying"]
        meta["trainingRoom"] = {k: manifest[lab.SCRIPT + "Custom/Shardfolk/" + k + ".cs"]
                                for k in ("TradeBook", "WorkshopOrders", "GatheredCloth")}
        for case in meta["cases"]:
            expected[case] = case + " checked"
    if options:
        inputs["WorkOptions"] = (lab.here / "WorkOptions.cs.txt").read_bytes()
        expected["WorkOptions"] = r"Work options [0-9]+ cases, zero settlement changes"
        meta["cases"] = ["WorkOptions"]
    if trial:
        import work_trial
        folder = lab.stage / work_trial.root
        folder.mkdir(parents=True)
        for name in work_trial.targets:
            original = (lab.root / work_trial.root / name)
            shutil.copyfile(original, folder / name)
            files[files.index(original)] = folder / name
        meta["probes"] = {}
        work_trial.install(lab, meta)
        files.append(lab.stage / lab.SCRIPT / "LWWorkTrial.cs")
        inputs["WorkTrialCases"] = (lab.here / "WorkTrialCases.cs.txt").read_bytes()
        expected["WorkTrialCases"] = r"Recovery trial [0-9]+ checks, zero settlement changes"
        meta["cases"].append("WorkTrialCases")
        if schedule:
            import flow
            flow.install(lab, files, meta)
            inputs["FlowChecks"] = (lab.here / "FlowChecks.cs.txt").read_bytes()
            for case in flow.modes:
                expected[case] = r"Flow verified [0-9]+ native uses, zero settlement changes"
                meta["cases"].append(case)
    if ore or packing or inputs_check:
        import iron_ask
        import ore_banks
        import ore_outlet
        import tool_access
        lab.require(not any((h28, options, trial, schedule, dialogue)), "Separate mining cases")
        root = Path(lab.SCRIPT) / "Custom/Shardfolk"
        folder = lab.stage / root
        folder.mkdir(parents=True)
        extra = ("WorkshopOrders", "CraftWork") if inputs_check else ()
        for name in ("BuilderWork", "DailyLife", "ResidentTravel", "RoadGraph", "BankVisit", "Acquaintance",
                     "TownTrade", "StreetOffers", "WorkLots", "FieldWork", "WorkRoute", "MarketStop") + extra:
            src = lab.root / root / (name + ".cs")
            dst = folder / src.name
            shutil.copyfile(src, dst)
            files[files.index(src)] = dst
        meta["probes"] = {}
        tool_access.install(lab, meta)
        if ore:
            ore_outlet.install(lab, meta, component=True)
        iron_ask.install(lab, meta, component=True)
        ore_banks.install(lab, meta, files)
        files.append(lab.stage / lab.SCRIPT / "LWIronAsk.cs")
        files.append(lab.stage / lab.SCRIPT / "LWOreBanks.cs")
        inputs["WorkOptions"] = (lab.here / "WorkOptions.cs.txt").read_bytes()
    if inputs_check:
        import iron_inputs
        lab.require(not ore and not packing, "Separate workshop input comparison")
        terms = inputs_check in ("terms-before", "terms-after")
        if terms:
            terms_fixture(lab, meta, files, inputs_check == "terms-after")
        iron_inputs.install(lab, meta, recorded=inputs_check == "terms-after")
        files.append(lab.stage / lab.SCRIPT / "LWIronInputs.cs")
        fixture = (lab.here / "OreTransition.cs.txt").read_bytes()
        start = fixture.index(b"        private sealed class OreBook")
        end = fixture.index(b"        private static void CheckNote", start)
        tests = (lab.here / "InputChecks.cs.txt").read_bytes()
        if terms:
            # The comparison supplies a real recorder instead of the empty-process LW.Town stub.
            lab.require(tests.count(b"namespace LW") == 1 and b"namespace ConficturaLab" in tests, "Town stub")
            tests = tests[:tests.index(b"namespace LW")] + tests[tests.index(b"namespace ConficturaLab"):]
        lab.require(tests.count(b"        // Prepared price book.") == 1, "Unexpected workshop fixture")
        inputs["InputChecks"] = tests.replace(b"        // Prepared price book.", fixture[start:end])
        meta["cases"] = ["StockControl", "StockBeside", "ParcelControl", "ParcelBeside"]
        if terms:
            meta["cases"] = ["TermsChecks"]
            meta["paidUnit"] = {"TermsChecks": True}
        if inputs_check == "stalls":
            meta["cases"] = ["StallControl", "StallBeside", "CityBeside", "RebuildBeside"]
        demand_suites = ("local-demand", "local-compat", "whole-debit", "market-return", "work-first",
                         "seller-return", "seller-expiry", "stock-return")
        if inputs_check in ("delivery", "replacement", "work-return", "work-rest", "cold-service",
                            "mixed-return", "mixed-work") + demand_suites:
            import delivery
            delivery.install(lab, meta)
            files.append(lab.stage / lab.SCRIPT / "LWDeferredSale.cs")
            meta["cases"] = delivery.controls(lab, inputs, "mixed-return" if inputs_check == "local-compat" else inputs_check)
            if inputs_check == "cold-service" or inputs_check in demand_suites:
                import cold_gap
                cold_gap.install(lab, meta, files)
                inputs["ColdChecks"] = (lab.here / "ColdChecks.cs.txt").read_bytes()
                meta["cases"] = ["ColdImmediate", "ColdPrepared", "ColdBoundary"]
            if inputs_check in ("local-demand", "whole-debit"):
                inputs["DemandChecks"] = (lab.here / "DemandChecks.cs.txt").read_bytes()
                meta["cases"] = ["DemandControl", "DemandLocal", "DemandDistant", "DemandChanged",
                                 "DemandReverse", "DemandReprice", "DemandSpace", "DemandArchive", "ColdBoundary"]
            if inputs_check == "local-compat":
                meta["cases"] = ["StockBeside", "StallBeside", "CityBeside", "RebuildBeside",
                                 "ColdImmediate", "ColdPrepared", "WearMixedBuyer"]
            if inputs_check == "whole-debit":
                inputs["WholeChecks"] = (lab.here / "WholeChecks.cs.txt").read_bytes()
                meta["cases"] = ["EightOldFirst", "EightPaidFirst", "EightInterrupted", "DemandReverse"]
            if inputs_check == "market-return":
                inputs["MarketReturn"] = (lab.here / "MarketReturn.cs.txt").read_bytes()
                meta["cases"] = ["MarketKept", "MarketLost"]
            if inputs_check == "work-first":
                import work_first
                meta["cases"] = work_first.controls(lab, meta, files, inputs)
            if inputs_check == "stock-return":
                import work_first
                work_first.install(lab, meta)
                files.append(lab.stage / lab.SCRIPT / "LWWorkFirst.cs")
                inputs["StockReturn"] = (lab.here / "StockReturn.cs.txt").read_bytes()
                meta["cases"] = ["StockRetained", "StockOffer", "StockBuyer", "StockSmall", "StockClear"]
                meta["workFirst"]["enabled"] = {case: True for case in meta["cases"]}
                meta["stockReturn"] = {k: manifest[lab.SCRIPT + "Custom/Shardfolk/" + k + ".cs"]
                                       for k in ("WorkRoute", "FieldWork", "WorkGear", "TownTrade")}
            if inputs_check in ("seller-return", "seller-expiry"):
                import work_first
                work_first.install(lab, meta)
                files.append(lab.stage / lab.SCRIPT / "LWWorkFirst.cs")
                meta["cases"] = ["SellerPrior", "SellerPaid", "SellerRest", "SellerInterrupt", "SellerExpiry",
                                 "SellerWithdraw", "SellerEmpty", "SellerPlayer", "SellerTimber", "SellerShort"]
                if inputs_check == "seller-expiry":
                    meta["cases"] = ["SellerChangedBirth", "SellerExpiry"]
                meta["workFirst"]["enabled"] = {case: True for case in meta["cases"]}
                # Withhold only the new acknowledgement for the historical comparison.
                # No substitution in the inventory, decision, skill roll or payment path.
                street = lab.safe(folder / "StreetOffers.cs")
                text = street.read_bytes()
                signal = b"DailyLife.SoldStock(ask.Body, ask.Notice);"
                lab.require(text.count(signal) == 1, "Unexpected seller receipt")
                meta["sellerReturn"] = {"before": lab.sha(street)}
                lab.atomic(street, text.replace(signal, b"if (!ConficturaLab.BasketCases.PriorVisit) " + signal))
                meta["sellerReturn"]["after"] = lab.sha(street)
                text = (lab.here / "SellerChecks.cs.txt").read_bytes()
                stub = b"    // Seller cases"
                lab.require(text.count(stub) == 1, "Missing seller controls")
                inputs["SellerChecks"] = text.replace(stub, b"\n".join(
                    ('    public static class ' + c + ' { public static void Rules() { BasketCases.SellerTest("' +
                     c + '"); } }').encode() for c in meta["cases"]))
                meta["sellerReturn"]["inputs"] = {n: lab.sha(lab.root / root / (n + ".cs"))
                                                   for n in ("DailyLife", "StreetOffers", "MarketStop")}
                meta["sellerReturn"]["fixture"] = lab.sha(lab.here / "SellerChecks.cs.txt")
            if inputs_check in demand_suites:
                meta["paidUnit"] = {name: name != "DemandControl" for name in meta["cases"]}
        for case in meta["cases"]:
            expected[case] = case + r" verified"
    if packing or inputs_check in ("mixed-return", "mixed-work", "local-compat", "stock-return"):
        # A real v4 shop read resolves every script type, including the two non-framework references.
        for name in ("OrbServerSDK.dll", "UOArchitectInterface.dll"):
            src, dst = lab.root / name, lab.safe(lab.stage / name)
            lab.require(src.resolve() == src and not lab.git("diff", "--name-only", "HEAD", "--", name)
                        and lab.git("ls-files", "--", name) == name and not dst.exists(), "Component assembly")
            shutil.copyfile(src, dst)
            lab.require(lab.sha(src) == lab.sha(dst), "Assembly mismatch")
            meta["stages"][name] = lab.sha(dst)
    if packing:
        import iron_lots
        lab.require(not ore, "No inquiry comparison during packing")
        iron_lots.install(lab, meta, component=True)
        # Keep Drive and its six-second timer/release assertion. This distinct fixture interrupts
        # only after an actual completed swing has both spent a charge and delivered new ore.
        key = b"                Timer.Slice();"
        lab.require(inputs["WorkCases"].count(key) == 1, "Unknown harvest wait")
        inputs["WorkCases"] = inputs["WorkCases"].replace(key, key + b"\n                AfterPackingSlice(body);")
        inputs["IronLots"] = (lab.here / "IronLots.cs.txt").read_bytes()
        meta["cases"] = ["Pack" + scenario + mode for scenario in
                         ("Four", "Six", "Mixed", "Load", "Nine", "Room", "None", "Changed", "Carry",
                          "Remainder", "Between")
                         for mode in ("Control", "Loose")]
        for case in meta["cases"]:
            expected[case] = case + r" verified"
    if ore:
        files.append(lab.stage / lab.SCRIPT / "LWMinerOutlet.cs")
        inputs["OreTransition"] = (lab.here / "OreTransition.cs.txt").read_bytes()
        inputs["OreBankChecks"] = (lab.here / "OreBankChecks.cs.txt").read_bytes()
        meta["cases"] = ["OreControl", "OreNoLead", "OreRefusal", "OreOnce", "OreLoad", "OrePayout",
                         "OreHeavy", "OreFull", "OreChanged", "OreOccupied", "OreIngot",
                         "OreMid", "OreBirth", "OreNested", "OreDeposit", "OreBankChecks",
                         "OreRecall", "OreWithheld", "OreLess", "OreClosed", "OreExpired", "OreSplit", "OreLost",
                         "OreValueTwo", "OreValueThree", "OreValueCheap", "OreValueBid", "OreDemand",
                         "IronControl", "IronPersonal", "IronSmall", "IronBid", "IronCost", "IronPay",
                         "IronSeven", "IronJoined", "IronSplit", "IronLesson", "IronUnsold", "IronClosed",
                         "IronWindow"]
        for case in meta["cases"]:
            expected[case] = case + r" verified"
    if dialogue:
        lab.require(not any((h28, options, trial, schedule)), "Separate offline cases")
        pin_dialogue = "dc0a30d517cd498397f8365c55265c3c3b41c57b70da58955176af22708619ce"
        original = (source / "DialogueLogic.cs").read_bytes()
        lab.require(hashlib.sha256(original).hexdigest() == pin_dialogue, "Dialogue control drift")
        meta["controls"] = pin_dialogue
        inputs = dict(DialogueLogic=original, DialogueChecks=(lab.here / "DialogueChecks.cs.txt").read_bytes())
        expected.update(Topics=r"subjects=17 uniqueLines=34 checks=187",
                        Responses=r"Offline responses [1-9][0-9]+ checks, 27 events, 0 starts")
        meta["cases"] = ["Topics", "Responses"]
    for name, raw in inputs.items():
        f = lab.safe(lab.stage / (name + ".cs"))
        if name == "BasketCases":
            anchor = b'Path.GetFullPath("../../TestShard/Data/Files")'
            lab.require(raw.count(anchor) == 1, "Unexpected component data directory")
            raw = raw.replace(anchor, b'Path.GetFullPath("Data/Files")')
        lab.atomic(f, raw)
        files.append(f)
        meta["stages"][f.name] = lab.sha(f)
    return meta, dest


def execute(lab, info, compiler, env):
    meta, dest = info
    source = lab.safe(lab.stage / "Checks.cs")
    source.write_text('class Checks { static int Main(string[] a) { try { switch(a[0]) {' +
                      ''.join('case "' + n + '": ConficturaLab.' + n + '.Rules(); return 0;' for n in meta["cases"]) +
                      'default: return 2;} } catch (System.Exception e) { System.Console.WriteLine(e); return 1; } } }')
    try:
        lab.command([str(compiler), "/nologo", "/target:exe", "/platform:x86", "/reference:Core.exe",
                     "/reference:Scripts.dll", "/out:Checks.exe", source.name], "checks.log", env)
        meta["artifacts"] = {n: lab.sha(lab.safe(lab.stage / n)) for n in
                             ("Core.exe", "Scripts.dll", "Checks.exe", source.name)}
        for case in meta["cases"]:
            lab.space()
            lab.headroom()
            lab.require(not any((lab.stage / k).exists() for k in ("Saves", "_lab", "ConficturaServer.exe")),
                        "Not sterile")
            enabled, limited = meta.get("flow", {}).get("settings", {}).get(case, ("0", "0"))
            settings = dict(env, LW_RECOVER=enabled, LW_LIMIT=limited)
            if "ironInputs" in meta:
                settings.update(LW_ASK="1", LW_REMNANT="0" if case.endswith("Control") else "1", LW_PAID_UNIT="0")
            if "deferSale" in meta:
                settings.update(LW_REMNANT="1", LW_DEFER="0" if case.endswith("Control") else "1")
            if "paidUnit" in meta:
                settings.update(LW_DEFER="1", LW_PAID_UNIT=str(int(meta["paidUnit"][case])))
            if "workFirst" in meta:
                settings["LW_WORK_FIRST"] = str(int(meta["workFirst"]["enabled"][case]))
            if "ironLots" in meta:
                settings["LW_ASK"] = "1"
                settings["LW_LOTS"] = "1" if case.endswith("Loose") else "0"
            if "outlet" in meta:
                settings["LW_ASK"] = "1" if case.startswith("Iron") and case != "IronControl" else "0"
                settings["LW_OUTLET"] = "0" if case == "OreControl" else "1"
                settings["LW_REVISIT"] = "0" if case == "OreWithheld" else "1"
            p = subprocess.run([str(lab.stage / "Checks.exe"), case], cwd=lab.stage, env=settings,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=110,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            lines = [s.strip() for s in p.stdout.decode("utf8", "replace").splitlines() if s.strip()]
            passed = bool(p.returncode == 0 and lines and re.fullmatch(expected[case], lines[-1]))
            keep = 50 if "outlet" in meta or "ironLots" in meta or "ironInputs" in meta else 18
            if "termsFixture" in meta:
                keep = 90
            if "stockInputs" in meta:
                keep = 210 if case == "DressingReturn" else 100
            meta["attempts"][case] = dict(exit=p.returncode, accepted=passed, output=lines[-keep:])
            if case == "IronWindow" and passed:
                import work_window
                meta["windowReader"] = lab.sha(lab.here / "work_window.py")
                meta["windows"] = [work_window.profile(lab.safe(lab.stage / ("cut%d.xml" % n)), n)
                                   for n in (1, 2, 3)]
                work_window.controls(meta["windows"])
            print(case, passed, lines[-1:] if passed else lines[-5:], flush=True)
        meta["success"] = all(x["accepted"] for x in meta["attempts"].values())
    finally:
        meta["end"] = lab.utc()
        with dest.open("x", encoding="utf8") as out:
            json.dump(meta, out, indent=2)
    lab.require(meta["success"], "Historical check failed or receipt changed")
