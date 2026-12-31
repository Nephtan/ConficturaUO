"""Compile local scripts. Explicit offline controls may run in the disposable build directory."""
import os
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import unquote
from xml.etree import ElementTree
import lab

community = '--community-compile' in sys.argv
level_items = sys.argv[1:] == ['--level-items']
outings = sys.argv[1:] == ["--outings"]
builds = sys.argv[1:] == ["--builds"]
if level_items or outings or builds:
    del sys.argv[1:]
carry = '--smith-carry' in sys.argv
return_tool = '--tool-return' in sys.argv
smith = '--smith-compile' in sys.argv or carry or return_tool
if smith:
    mode = '--tool-return' if return_tool else '--smith-carry' if carry else '--smith-compile'
    lab.require(sys.argv[1:] == [mode], 'Compile only, no run or other mode')
    del sys.argv[1:]
if community:
    lab.require(sys.argv[1:] == ['--community-compile'], 'Compile only, no run or other mode')
    sys.argv[1:] = ['Session', 'Town', 'Slots', 'WorkCost', '--chain', '--cycle', '--continuity',
                    '--journey', '--trade-audit', '--ore-banks', '--iron-ask', '--tool-access',
                    '--fixed-smelt', '--defer-sale', '--prepared-window', '--pilot-town']

rotation_faults = sys.argv[1:] == ["--rotation-faults"]
rotation_console = sys.argv[1:] == ["--rotation-console"]
rotation_exits = sys.argv[1:] == ["--rotation-exits"]
rotation_conversion = sys.argv[1:] == ["--rotation-conversion"]
rotation_close = sys.argv[1:] == ["--close-cases"]
if rotation_close:
    import check_close
if rotation_faults or rotation_console or rotation_exits or rotation_conversion:
    sys.argv[1:] = ["CheckRotation"]
lab.preflight()
suite = None
retreat_check = sys.argv[1:] == ['--retreat']
audit_timer = "--queue-audit" in sys.argv
with lab.exclusive():
    settings = lab.environment(lab.stage)
    base = lab.root / "Data/System/Source"
    project = ElementTree.parse(base / "Server.csproj")
    legacy = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
    for key in ("core", "scripts"):
        if key == "core":
            compiler = lab.MSBUILD.parent / "Roslyn/csc.exe"
            refs = [entry.attrib["Include"] + ".dll" for entry in project.findall(".//{*}Reference")]
            files = [base / unquote(entry.attrib["Include"]) for entry in project.findall(".//{*}Compile")]
            if rotation_close:
                check_close.core(lab, files, base)
            if sys.argv[1:] == ["Session", "Slots", "LoopTown"]:
                import loop_town
                target = lab.safe(lab.stage / "Main.cs")
                lab.atomic(target, loop_town.instrument((base / "Main.cs").read_bytes()))
                files[files.index(base / "Main.cs")] = target
            if sys.argv[1:] in (["VisitDisplay"], ["VisitCare"], ["VisitCommunity"], ["VisitExpedition"], ["VisitRecovery"]):
                import visit_display, visit_care
                recovery = sys.argv[1] == "VisitRecovery"
                expedition = recovery or sys.argv[1] == "VisitExpedition"
                mixed = sys.argv[1] == "VisitCommunity" or expedition
                care = sys.argv[1] == "VisitCare" or mixed
                tag = (visit_care.args if care else visit_display.args)[0]
                if mixed:
                    import visit_community
                    tag = visit_community.args[0]
                display_meta = dict(probes={}, edits={}, args=dict(label=tag, visit_care=care),
                                    dataTree=lab.git("rev-parse", "HEAD:Data"), coreInputs={})
                if mixed:
                    display_meta['args'] = dict(label=tag, visit_community=True)
                if expedition:
                    import visit_expedition
                    display_meta['args'] = dict(label=visit_expedition.args[0], visit_expedition=True)
                    if recovery:
                        import visit_recovery
                        display_meta['args'] = dict(label=visit_recovery.args[0], visit_recovery=True)
                for keyfile in ("Main.cs", "Network/MessagePump.cs", "Timer.cs") + (visit_care.files if care else ()):
                    target = lab.stage / "Data/System/Source" / keyfile
                    target.parent.mkdir(exist_ok=True, parents=True)
                    shutil.copyfile(base / keyfile, target)
                    files[files.index(base / keyfile)] = target
                visit_display.observe_core(lab, display_meta)
                for keyfile in display_meta["visitEdges"]["sites"]:
                    display_meta["coreInputs"][keyfile] = lab.sha(lab.stage / "Data/System/Source" / keyfile)
            if audit_timer:
                import queue_audit
                lab.require("CounterSale" in sys.argv or {"Town", "--ore-pair", "--tool-access", "--journey",
                            "--trade-audit", "--cycle", "--chain", "--continuity"} <= set(sys.argv),
                            "Expected native counter or mining comparison")
                target = lab.stage / "Data/System/Source/Timer.cs"
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(base / "Timer.cs", target)
                queue_audit.core(lab, {})
                lab.require(files.count(base / "Timer.cs") == 1, "Timer project entry")
                files[files.index(base / "Timer.cs")] = target
            args = ["/target:exe", "/platform:x86", "/out:Core.exe", "/define:TRACE"]
        else:
            compiler = legacy
            refs = [str(lab.stage / "Core.exe")]
            cfg = (lab.root / "Data/System/CFG/Assemblies.cfg").read_text("utf-8-sig")
            for name in cfg.splitlines():
                name = name.strip()
                if name.endswith(".dll"):
                    refs.append(str(lab.root / name) if (lab.root / name).is_file() else name)
            files = sorted((lab.root / lab.SCRIPT).rglob("*.cs"))
            if sys.argv[1:] in (["--hunt-cases", "lw360"], ["--hunt-cases-compile", "lw360"]):
                import components
                import hunt_cases
                checks = hunt_cases.prepare(lab, files, sys.argv[2])
                if sys.argv[1] == "--hunt-cases":
                    lab.require(not lab.git("status", "--porcelain"), "Commit prepared inputs first")
                    suite = checks
                del sys.argv[1:]
            if sys.argv[1:] == ['--loot-compile']:
                import loot_source
                loot_source.compile_inputs(lab, files)
                del sys.argv[1:]
            if retreat_check or sys.argv[1:] == ['--retreat-compile']:
                import retreat
                retreat.compile_inputs(lab, files)
                del sys.argv[1:]
            if smith:
                import smith_source
                smith_source.isolate(lab, files)
                if carry:
                    for name in ('Session', 'SmithCarry'):
                        lab.install(dict(probes={}), name)
                        files.append(lab.stage/lab.SCRIPT/('LW'+name+'.cs'))
                if return_tool:
                    import tool_return
                    study = dict(probes={})
                    lab.install(study, 'Session')
                    lab.install(study, 'ToolReturn')
                    tool_return.assemble(lab, study)
                    files.extend(lab.stage/lab.SCRIPT/('LW'+name+'.cs') for name in study['probes'])
            if len(sys.argv) > 1 and sys.argv[1] in ("--stock-before", "--stock-after"):
                import components
                lab.require(len(sys.argv) == 3, "Expected one receipt name")
                suite = components.catalog_rolls(lab, sys.argv[2], files, sys.argv[1] == "--stock-before")
                del sys.argv[1:]
            choices = ("--delivery", "--replacement", "--work-return", "--work-rest", "--cold-service",
                       "--mixed-return", "--mixed-work", "--local-demand", "--local-compat",
                       "--terms-before", "--terms-after", "--whole-debit", "--market-return", "--work-first",
                       "--seller-return", "--seller-expiry", "--stock-return")
            if len(sys.argv) > 1 and sys.argv[1] in choices + (
                    "--workshop", "--h28", "--work-options", "--work-trial", "--work-flow", "--dialogue",
                    "--ore-transition", "--iron-lots", "--iron-inputs", "--input-stalls", "--training-room", "--lesson-return",
                    "--tool-stock", "--tool-quotes", "--counter-supply", "--counter-use", "--tool-market", "--tool-choice",
                    "--tool-reorder", "--tool-label", "--dressing-return"):
                import components
                lab.require(len(sys.argv) == 3, "Expected one receipt name")
                suite = components.materialize(lab, sys.argv[2], files, sys.argv[1] == "--h28",
                                               sys.argv[1] in ("--work-options", "--work-trial", "--work-flow"),
                                               sys.argv[1] in ("--work-trial", "--work-flow"),
                                               sys.argv[1] == "--work-flow", sys.argv[1] == "--dialogue",
                                               sys.argv[1] == "--ore-transition", sys.argv[1] == "--iron-lots",
                                               sys.argv[1][2:] if sys.argv[1] in choices else
                                               "stalls" if sys.argv[1] == "--input-stalls" else sys.argv[1] == "--iron-inputs",
                                               training_room=sys.argv[1] if sys.argv[1] in ("--training-room", "--lesson-return") else False,
                                               tool_stock=sys.argv[1] == "--tool-stock",
                                               tool_quotes=sys.argv[1] == "--tool-quotes",
                                               tool_market=sys.argv[1] if sys.argv[1] in ("--tool-market", "--tool-choice", "--tool-reorder",
                                                                                        "--tool-label", "--dressing-return") else False,
                                               counter_supply=sys.argv[1] if sys.argv[1].startswith("--counter-") else False)
                del sys.argv[1:]
            if "--turns" in sys.argv:
                import turns
                sys.argv.remove("--turns")
                lab.require("Turns" in sys.argv, "Missing meter")
                folder = lab.stage / turns.base
                folder.mkdir(parents=True)
                for filename in turns.files:
                    shutil.copyfile(lab.root / turns.base / filename, folder / filename)
                turns.install(lab, {})
                files = [folder / f.name if f.parent == lab.root / turns.base and f.name in turns.files
                         else f for f in files]
            if "--chain" in sys.argv:
                import chain
                sys.argv.remove("--chain")
                root = lab.SCRIPT + "Custom/Shardfolk"
                shutil.copytree(lab.root / root, lab.stage / root)
                harvest = lab.SCRIPT + "Trades/Harvest"
                shutil.copytree(lab.root / harvest, lab.stage / harvest)
                if "--request-gate" in sys.argv:
                    import request_gate
                    sys.argv.remove("--request-gate")
                    bandage = Path(lab.SCRIPT) / "Items/Trades/Misc/Bandage.cs"
                    (lab.stage / bandage).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(lab.root / bandage, lab.stage / bandage)
                    request_gate.install(lab, {})
                    files = [lab.stage / bandage if f == lab.root / bandage else f for f in files]
                # Select the tool stock anchors without a town, actor, clock or run registration.
                meta = {"probes": {}}
                if community:
                    from check_community_paths import archive_residents
                    archive_residents(lab)
                    meta["toolTown"] = {"compileOnly": True}
                chain.install(lab, meta, "--cycle" in sys.argv)
                if "--continuity" in sys.argv or "--trade-audit" in sys.argv:
                    import market_window
                    if "--continuity" in sys.argv:
                        sys.argv.remove("--continuity")
                    market_window.install(lab, meta if community else {})
                if "--journey" in sys.argv or "--trade-audit" in sys.argv:
                    lab.require("Town" in sys.argv and "--cycle" in sys.argv, "Missing Town probes")
                    sys.argv.remove("Town")
                    lab.install(meta, "Town")
                    district = None
                    if "--district" in sys.argv:
                        pos = sys.argv.index("--district")
                        district = int(sys.argv[pos+1])
                        del sys.argv[pos:pos+2]
                    trace = "--field-trace" in sys.argv
                    service = "--service-origin" in sys.argv
                    if trace:
                        sys.argv.remove("--field-trace")
                    if service:
                        sys.argv.remove("--service-origin")
                    careers = "--careers" in sys.argv
                    if careers:
                        sys.argv.remove("--careers")
                        begging = Path(lab.SCRIPT) / "System/Skills/Begging.cs"
                        (lab.stage / begging).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(lab.root / begging, lab.stage / begging)
                        lab.require(files.count(lab.root / begging) == 1, "Begging source path")
                        files[files.index(lab.root / begging)] = lab.stage / begging
                    if "--journey" in sys.argv:
                        import journey
                        sys.argv.remove("--journey")
                        journey.install(lab, meta, district, trace, service, careers,
                                        "--ore-pair" in sys.argv or "--iron-ask" in sys.argv)
                    else:
                        lab.require("--tool-access" in sys.argv and not (trace or service or careers or district),
                                    "Trade-only witness requires the mining pair")
                    if "--trade-audit" in sys.argv:
                        import trade_audit
                        sys.argv.remove("--trade-audit")
                        for name in trade_audit.base:
                            source = Path(lab.SCRIPT) / "Mobiles" / (name + ".cs")
                            (lab.stage / source).parent.mkdir(parents=True, exist_ok=True)
                            shutil.copyfile(lab.root / source, lab.stage / source)
                            lab.require(files.count(lab.root / source) == 1, "Missing vendor script")
                            files[files.index(lab.root / source)] = lab.stage / source
                        refill = "--refill-pair" in sys.argv
                        if refill:
                            sys.argv.remove("--refill-pair")
                            lab.require("--tool-access" in sys.argv, "Missing matched access")
                        trade_audit.install(lab, meta, refill)
                    if "--ore-banks" in sys.argv:
                        import ore_banks
                        sys.argv.remove("--ore-banks")
                        ore_banks.install(lab, meta)
                        files.append(lab.stage / lab.SCRIPT / "LWOreBanks.cs")
                        if "--iron-ask" in sys.argv:
                            import iron_ask
                            sys.argv.remove("--iron-ask")
                            lab.require("--tool-access" in sys.argv and "--ore-pair" not in sys.argv, "Personal price only")
                            iron_ask.install(lab, meta)
                            files.append(lab.stage / lab.SCRIPT / "LWIronAsk.cs")
                            if "--pack-iron" in sys.argv:
                                import iron_lots
                                sys.argv.remove("--pack-iron")
                                iron_lots.install(lab, meta)
                            elif "--value-smelt" in sys.argv or "--fixed-smelt" in sys.argv:
                                import iron_inputs
                                sys.argv.remove("--value-smelt" if "--value-smelt" in sys.argv else "--fixed-smelt")
                                iron_inputs.install(lab, meta, recorded=True)
                                files.append(lab.stage / lab.SCRIPT / "LWIronInputs.cs")
                    files.append(lab.stage / lab.SCRIPT / "LWTown.cs")
                if "--pair-work" in sys.argv:
                    import work_trial
                    sys.argv.remove("--pair-work")
                    work_trial.install(lab, {"probes": {}})
                    files.append(lab.stage / lab.SCRIPT / "LWWorkTrial.cs")
                if "--tool-access" in sys.argv:
                    import tool_access
                    sys.argv.remove("--tool-access")
                    tool_access.install(lab, meta if community else {}, followup=community)
                    if "--defer-sale" in sys.argv:
                        import delivery
                        sys.argv.remove("--defer-sale")
                        delivery.install(lab, meta, recorded=True)
                        files.append(lab.stage / lab.SCRIPT / "LWDeferredSale.cs")
                        if "--prepared-window" in sys.argv:
                            import cold_gap
                            sys.argv.remove("--prepared-window")
                            cold_gap.install(lab, meta, files, bind=True)
                            if "--pilot-town" in sys.argv:
                                import work_first_town
                                sys.argv.remove("--pilot-town")
                                source = Path(lab.SCRIPT) / "Trades/Core/CraftItem.cs"
                                target = lab.stage / source
                                target.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copyfile(lab.root / source, target)
                                files[files.index(lab.root / source)] = target
                                work_first_town.materialize(lab, meta)
                                files.append(lab.stage / lab.SCRIPT / "LWWorkFirst.cs")
                    if "--ore-pair" in sys.argv:
                        import ore_outlet
                        sys.argv.remove("--ore-pair")
                        ore_outlet.install(lab, meta)
                        files.append(lab.stage / lab.SCRIPT / "LWMinerOutlet.cs")
                        if audit_timer:
                            sys.argv.remove("--queue-audit")
                            sys.argv.remove("Session")
                            lab.install(meta, "Session")
                            queue_audit.script(lab, meta, files=files)
                            files.extend(lab.stage / lab.SCRIPT / name for name in ("LWSession.cs", "LWQueueAudit.cs"))
                if "--cycle" in sys.argv:
                    sys.argv.remove("--cycle")
                if "WorkCost" in sys.argv:
                    import work_cost
                    work_cost.install(lab, meta if community else {})
                if "PersonalKit" in meta["flow"]:
                    if "Town" in sys.argv:
                        sys.argv.remove("Town")
                        lab.install(meta, "Town")
                        files.append(lab.stage / lab.SCRIPT / "LWTown.cs")
                    chain.kit_witness(lab, meta)
                files = [lab.stage / f.relative_to(lab.root) if
                         f.is_relative_to(lab.root / root) or f.is_relative_to(lab.root / harvest)
                         else f for f in files]
            if "CounterSale" in sys.argv:
                import counter_sale
                if audit_timer:
                    sys.argv.remove("--queue-audit")
                lab.require(set(sys.argv[1:]) == {"Session", "CounterSale", "Slots"}, "Unexpected sale overlays")
                sys.argv.remove("Slots")
                (lab.stage / lab.SCRIPT).mkdir(parents=True, exist_ok=True)
                lab.install({"probes": {}}, "Slots")
                for name in counter_sale.paths[:2]:
                    origin = Path(lab.SCRIPT) / name
                    target = lab.stage / origin
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(lab.root / origin, target)
                    files = [target if f == lab.root / origin else f for f in files]
                counter_sale.install(lab, {"probes": {}})
                files.append(lab.stage / lab.SCRIPT / "LWSlots.cs")
                if audit_timer:
                    sys.argv.remove("Session")
                    meta = {"probes": {}}
                    lab.install(meta, "Session")
                    queue_audit.script(lab, meta, intervals=True)
                    files.extend(lab.stage / lab.SCRIPT / name for name in ("LWSession.cs", "LWQueueAudit.cs"))
            if "PaidCarry" in sys.argv:
                import iron_inputs
                lab.require(sys.argv[1:] == ["Session", "PaidCarry"], "Unexpected paid carry combination")
                for name in ("CraftWork", "WorkLots", "WorkshopOrders"):
                    src = Path(lab.SCRIPT) / "Custom/Shardfolk" / (name + ".cs")
                    dst = lab.stage / src
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(lab.root / src, dst)
                    files[files.index(lab.root / src)] = dst
                iron_inputs.install(lab, {"probes": {}})
                files.append(lab.stage / lab.SCRIPT / "LWIronInputs.cs")
            if sys.argv[1:] in (["VisitDisplay"], ["VisitCare"], ["VisitCommunity"], ["VisitExpedition"], ["VisitRecovery"]):
                import visit_display
                meta = display_meta
                if mixed:
                    import smith_source
                    meta["smithCarry"] = smith_source.isolate(lab, files)
                names = visit_expedition.staged if expedition else ("Custom/Shardfolk/StreetTradeMenu.cs",)
                for name in (*names, "Custom/Shardfolk/StandingSpots.cs"):
                    src = Path(lab.SCRIPT) / name
                    dst = lab.stage / src
                    if dst in files:
                        continue
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(lab.root / src, dst)
                    files[files.index(lab.root / src)] = dst
                for name in ("Visit", "BankWitness", "Session"):
                    lab.install(meta, name)
                visit_display.install(lab, meta)
                files.extend(lab.stage / lab.SCRIPT / ("LW" + name + ".cs") for name in meta["probes"])
                del sys.argv[1:]
            if "VisitStreet" in sys.argv:
                import visit_street
                lab.require(set(sys.argv[1:]) == {"Session", "VisitStreet", "Visit", "BankWitness"},
                            "Sterile street fixture only")
                sys.argv.remove("VisitStreet")
                sys.argv.remove("Visit")
                meta = {"probes": {}}
                for filename in visit_street.paths:
                    source = Path(lab.SCRIPT) / filename
                    target = lab.stage / source
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(lab.root / source, target)
                    lab.require(files.count(lab.root / source) == 1, "Street source path")
                    files[files.index(lab.root / source)] = target
                lab.install(meta, "Visit")
                visit_street.install(lab, meta)
                files.extend(lab.stage / lab.SCRIPT / ("LW" + name + ".cs") for name in meta["probes"])
            if "VisitMarket" in sys.argv:
                import visit_market
                iron = "VisitIron" in sys.argv
                armor = "VisitArmor" in sys.argv
                tool = "VisitTool" in sys.argv
                choices = "VisitChoices" in sys.argv
                supplies = "VisitSupplies" in sys.argv
                if supplies:
                    lab.require(not (iron or armor or tool or choices), "Separate price entry")
                    sys.argv.remove("VisitSupplies")
                if choices:
                    lab.require(not (iron or armor or tool), "Separate Tinker visit")
                    sys.argv.remove("VisitChoices")
                deficit = "DeficitOnly" in sys.argv
                if deficit:
                    lab.require(iron and not armor and not tool, "Deficit-only visitor requires VisitIron")
                    sys.argv.remove("DeficitOnly")
                if tool:
                    sys.argv.remove("VisitTool")
                if armor:
                    sys.argv.remove("VisitArmor")
                if iron:
                    sys.argv.remove("VisitIron")
                lab.require(set(sys.argv[1:]) == {"Session", "VisitMarket", "Visit", "BankWitness"},
                            "Sterile market overlay only")
                sys.argv.remove("VisitMarket")
                sys.argv.remove("Visit")
                meta = {"probes": {}, "args": {"visit_armor": armor, "visit_tool": tool,
                                               "deficit_only": deficit, "visit_choices": choices,
                                               "visit_supplies": supplies}}
                extras = visit_market.bag_paths if iron or choices or supplies else visit_market.tool_paths if tool else ()
                for filename in visit_market.paths + extras:
                    source = Path(lab.SCRIPT) / filename
                    target = lab.stage / source
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(lab.root / source, target)
                    lab.require(files.count(lab.root / source) == 1, "Market source path")
                    files[files.index(lab.root / source)] = target
                lab.install(meta, "Visit")
                visit_market.install(lab, meta, iron)
                if iron:
                    files.append(lab.stage / lab.SCRIPT / "LWCatalogCases.cs")
                files.extend(lab.stage / lab.SCRIPT / name for name in ("LWVisit.cs", "LWVisitMarket.cs"))
            if "Terrain" in sys.argv:
                import terrain
                lab.require(set(sys.argv[1:]) == {"Session", "Terrain", "Slots"}, "Unexpected terrain overlays")
                target = lab.stage / terrain.original
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(lab.root / terrain.original, target)
                terrain.inject(lab, {})
                files = [target if f == lab.root / terrain.original else f for f in files]
            if rotation_console or rotation_exits or rotation_conversion:
                for relative, argument in (("Misc/Console.cs", "restart"), ("Misc/AutoRestart.cs", "true"),
                                           ("Commands/Gumps/AdminGump.cs", "restart"),
                                           ("Commands/ConvertPlayers.cs", "true")):
                    source = lab.root / lab.SCRIPT / "System" / relative
                    target = lab.safe(lab.stage / ("Intercept" + source.name))
                    code = source.read_text(encoding="utf-8-sig")
                    terminal = f"Core.Kill({argument});"
                    lab.require(code.count(terminal) == 1, "Termination site changed")
                    code = code.replace(terminal, f"CheckRotation.Exit({argument});")
                    lab.require(not any(action in code for action in ("Core.Kill", "Core.Process.Kill", "Process.Start")),
                                "Unintercepted termination in control")
                    target.write_bytes(code.encode("utf8"))
                    files[files.index(source)] = target
                    lab.require(source not in files, "Original exit handler also registered")
            if rotation_close:
                check_close.scripts(lab, files)
            for probe in ([] if rotation_close else sys.argv[1:]):
                lab.require(re.fullmatch("[A-Z][A-Za-z0-9]+", probe), "Unexpected probe name")
                dest = lab.stage / (probe + ".cs")
                prefix = b"#define CONSOLE_INTERCEPTED\n" if rotation_console or rotation_exits or rotation_conversion else b""
                dest.write_bytes(prefix + (lab.here / (probe + ".cs.txt")).read_bytes())
                files.append(dest)
            if community:
                lab.require(suite is None and len(files)==len(set(files)), "Ambiguous compile inputs")
                from check_community_paths import check_sources
                check_sources(lab, meta, files)
            if outings or builds:
                files.append(lab.here/("CheckOutings.cs.txt" if outings else "CheckBuilds.cs.txt"))
            args = ["/target:library", "/out:Scripts.dll", "/define:Framework_2_0"]
        lines = ["/nologo", "/unsafe", "/optimize+", "/warn:2"] + args
        lines.extend('/reference:"' + ref + '"' for ref in refs)
        lines.extend('"' + str(file) + '"' for file in files)
        response = lab.stage / (key + ".rsp")
        response.write_text("\n".join(lines) + "\n", "utf-8-sig")
        lab.command([str(compiler), "/noconfig", "@" + response.name], key + ".log", settings)
        print("Compiled", key, len(files), "inputs", flush=True)
    if rotation_close or sys.argv[1:] == ["CheckRotation"]:
        import check_rotation
        check_rotation.run(lab, legacy, settings, rotation_faults, rotation_console, rotation_exits, rotation_conversion, rotation_close)
    if outings or builds:
        extra = "Commerce" if builds else "Places"
        for config in ("Data/Shardfolk/Routines.cfg","Data/Shardfolk/"+extra+".cfg"):
            target = lab.safe(lab.stage/config)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(lab.root/config, target)
        for asset in ("Data/Files/tiledata.mul", "OrbServerSDK.dll", "UOArchitectInterface.dll"):
            src = lab.root/asset
            lab.require(lab.git("hash-object", asset) == lab.git("rev-parse", "HEAD:"+asset), "Control asset")
            shutil.copyfile(src, lab.safe(lab.stage/src.name))
        host = lab.safe(lab.stage/"Outings.cs")
        control = "Outings" if outings else "Builds"
        host.write_text("class Test { static void Main() { LW.Check" + control + ".Run(); } }")
        lab.command([str(legacy), "/nologo", "/target:exe", "/platform:x86", "/reference:Core.exe",
                     "/reference:Scripts.dll", "/out:Outings.exe", host.name], "outings-build.log", settings)
        lab.command([str(lab.stage/"Outings.exe")], "outings.log", settings)
        receipt = (lab.stage/"outings.log").read_text()
        lab.require(control + " passed" in receipt and not (lab.stage/"Saves").exists(), "Outing control")
        print(receipt.strip())
    if level_items:
        import check_level_items
        check_level_items.run(lab, legacy, settings)
    if retreat_check:
        import check_retreat
        check_retreat.run(lab, legacy, settings)
    if suite is not None:
        components.execute(lab, suite, legacy, settings)
    if "Terrain" in sys.argv:
        host = lab.safe(lab.stage / "Shape.cs")
        host.write_text("class Shape { static void Main() { LW.Terrain.Shape(); } }")
        lab.command([str(legacy), "/nologo", "/target:exe", "/platform:x86", "/reference:Core.exe",
                     "/reference:Scripts.dll", "/out:Shape.exe", host.name], "shape-build.log", settings)
        lab.command([str(lab.stage / "Shape.exe")], "shape.log", settings)
        print((lab.stage / "shape.log").read_text().strip())
