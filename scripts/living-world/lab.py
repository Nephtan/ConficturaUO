"""Single-process local lab. Run with -B, from the dedicated LivingWorld checkout.
Only reduced, non-identifying observations go to the receipt. No live input path."""
import argparse
import ast
from contextlib import contextmanager, nullcontext
import ctypes as c
from datetime import datetime, timezone
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from urllib.parse import unquote
from xml.etree import ElementTree as ET
import zipfile
import settings

root = Path.cwd().resolve()
here = Path(__file__).resolve().parent
scratch = root / "output/lw"
research = Path(r"D:\ConficturaUOTestTools\Research\Shardfolk")
frozen = research / "Recovery/Worlds/dec13"
fixture_pin = "776c6ca5baccce38fb50d85c4c3543b164efb67a339be3223695d7b31e47d87e"
ref = "d08944ac2e3d2f0b1bafed9b5de2268011b17077"
control = "4a549cf5dc08db817eb39f424c0ec8e9baabe149"
MSBUILD = Path(r"C:\Program Files\Microsoft Visual Studio\2022\Community\MSBuild\Current\Bin\MSBuild.exe")
pwsh = r"C:\Program Files\PowerShell\7\pwsh.exe"
SCRIPT = "Data/Scripts/"
SELL_PACKET = ("Data/System/Source/BaseVendor.cs", "Data/System/Source/Network/Packets.cs")
SALE_CUSTODY = ("Data/System/Source/Network/PacketHandlers.cs", SCRIPT + "Mobiles/Base/BaseVendor.cs")
PACK_CUSTODY = (SCRIPT + "Mobiles/Base/BaseVendor.cs",)
SALE_CHOICES = (SCRIPT + "Custom/Inventory/VendorBagSale.cs",) + PACK_CUSTODY
TOOL_QUOTES = PACK_CUSTODY + (SCRIPT + "Mobiles/Base/GenericSell.cs",)
TOOL_CONDITION = (SCRIPT + "Mobiles/Base/GenericBuy.cs", SCRIPT + "Mobiles/Base/GenericSell.cs")
GOODS_QUOTES = TOOL_QUOTES + (SCRIPT + "Mobiles/Base/ShopShortages.cs",)
ROLE_STOCK = TOOL_QUOTES + (SCRIPT + "Mobiles/Base/ShopCatalog.cs", SCRIPT + "Mobiles/Base/StoreSalesList.cs")
ROLE_BIDS = (SCRIPT + "Mobiles/Base/StoreSalesList.cs",)
SERVICE_STOCK = (SCRIPT + "Mobiles/Base/BaseVendor.cs", SCRIPT + "Mobiles/Base/ShopShortages.cs")
SURPLUS = (SCRIPT + "Mobiles/Base/ShopShortages.cs", SCRIPT + "Mobiles/Civilized/Vendors/Blacksmith.cs")
BUY_LIMITS = tuple(SCRIPT + path + ".cs" for path in (
    "Custom/Inventory/VendorBagSale", "Mobiles/Base/BaseVendor", "Mobiles/Base/GenericSell",
    "Mobiles/Base/ShopCatalog", "Mobiles/Base/ShopShortages", "Mobiles/Base/StoreSalesList",
    "Mobiles/Civilized/Vendors/Blacksmith"))
IRON_SCRIPTS = tuple(SCRIPT + path + ".cs" for path in (
    "Custom/Inventory/VendorBagSale", "Custom/Shardfolk/TownTrade", "Mobiles/Base/BaseVendor",
    "Mobiles/Base/GenericSell", "Mobiles/Base/ShopShortages", "Mobiles/Civilized/Vendors/Blacksmith"))
register = "scripts/Generate-TurnBasedCombatCompatibility.ps1"
inventory = "docs/codebase-audit/outputs/cross-tree-runtime-inventory.csv"
port = 39274
MiB = 2**20
GiB = 2**30
pins = {
    "stage": ("4a8206a867cb2d1ed2790e72139d6f70d6546576446743654e7b23c30f1b6004",
              ("environment", "isolate", "available", "truth")),
    "server": ("c108580aee09a6896ddf08a07aa05e1923fba71772e7bc9c153ff5fcd931f212",
               ("sockets", "audit")),
    "host_comparison": ("722d26f196fcc99ff6eff6ff779111078f3c57649c5a97c41253d17dfb509986",
                        ("topology", "affinity", "set_local")),
    "rig_watch": ("0e5e31f9a0700063c06a6bb2f6e1174e05913e4788d7b763dd6be2600252e5ad",
                  ("memory",))
}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def awake_ms():
    # Supplementary evidence only. Never discount elapsed time in a stop condition.
    clock = c.c_ulonglong()
    return clock.value // 10000 if c.windll.kernel32.QueryUnbiasedInterruptTime(c.byref(clock)) else None


def cuts_only(text):
    # Never copy the remainder of a message (connection summary, name or address).
    known = ("network flush", "network pause", "wait for previous disk write", "save start broadcast",
             "save strategy acquire", "save directory setup", "save strategy run", "world-save event hooks",
             "disk write notification", "safety queues", "decay processing", "save complete broadcast",
             "network resume")
    phases = []
    for line in text.splitlines():
        # The service FileLogger normally prepends a second local date (Main.cs, DateFormat).
        match = re.match(r"^(?:\[[^\]\r\n]{1,50}\]: )?\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}\] "
                         r"World\.Save (.+)", line)
        if not match:
            continue
        value = match[1]
        detail = re.match(r"phase: (.+?) took (\d+[.,]\d\d)s \(elapsed=(\d+[.,]\d\d)s,", value)
        if detail and detail[1] in known:
            phases.append(list(detail.groups()))
        elif value.startswith("start ("):
            phases.append(["start"])
        elif value.startswith("disk write complete ("):
            phases.append(["written"])
        elif value.startswith("complete in "):
            phases.append(["complete"])
        elif value.startswith("failed."):
            phases.append(["failed"])
    return phases


def safe(path):
    require(path.is_relative_to(stage) and path.resolve() == path, "Outside assigned scratch")
    return path


def atomic(path, data):
    safe(path).write_bytes(data)


def helpers():
    # Reuse just these pinned functions without importing or executing the earlier lab.
    for name, (pin, names) in pins.items():
        path = research / "Lab" / (name + ".py")
        require(sha(path) == pin, "Historical helper changed")
        nodes = [n for n in ast.parse(path.read_text("utf-8-sig")).body
                 if isinstance(n, ast.FunctionDef) and n.name in names]
        require(len(nodes) == len(names), "Missing helper")
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), globals())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=root, timeout=120).decode("utf-8").strip()


def space():
    require(shutil.disk_usage(research).free > 102*GiB and shutil.disk_usage(root).free > 4*GiB,
            "Reserve reached")


def preflight():
    require(root == Path(r"C:\Users\nepht\.codex\worktrees\4c7b\ConficturaUO-main")
            and here == root / "scripts/living-world" and scratch.resolve() == scratch
            and git("branch", "--show-current") == "LivingWorld", "Wrong worktree")
    require(git("merge-base", ref, "HEAD") == ref, "Wrong base")
    space()
    helpers()
    headroom()
    scratch.mkdir(exist_ok=True, parents=True)
    require(bool(git("check-ignore", "output/lw")), "Scratch must be ignored")


def usage(paths):
    return sum(p.stat().st_size for path in paths for p in path.rglob("*")
               if p.is_file() and not p.is_symlink())


@contextmanager
def exclusive(full=False):
    global stage
    with (scratch / "guard").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        require(not list(scratch.glob("run-*")) and not list(root.glob("lwtmp*")),
                "Unreconciled LivingWorld stage")
        available(port)
        runs = [p for p in (research / "Runs").iterdir() if p.name != "Clients"]
        require(sum((p / "ConficturaServer.exe").exists() for p in runs) < 2, "Stage limit")
        other = usage(runs + [scratch])
        require(other + 1600*MiB < (6 if full else 4)*GiB, "Scratch reserve")
        with tempfile.TemporaryDirectory(dir=scratch, prefix="run-") as home:
            stage = Path(home)
            require(stage.resolve() == stage and stage.parent == scratch, "Stage root")
            yield other


def verify_pair(previous=False):
    require(not previous or not native_control, "No sidecar in native control")
    if native_control:
        require(not (stage / "ShardfolkState").exists(), "Unexpected sidecar in native control")
        files = {p.relative_to(stage).as_posix(): sha(safe(p))
                 for p in (stage / "Saves").rglob("*") if p.is_file()}
        import check_backup_package
        require(len(files) == 20 and files.keys() == set(check_backup_package.NATIVE), "Native file set")
        return dict(files=len(files), manifest=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest())
    folder = stage / "ShardfolkState"
    key, expected = (folder / ("PREVIOUS" if previous else "HEAD")).read_text("utf-8-sig").split()
    require(re.fullmatch("[0-9]{16}-[0-9a-f]{32}", key) and not (folder / "pending").exists(),
            "Generation key")
    bundle = safe(folder / key)
    manifest = safe(bundle / "manifest.sha256")
    require(sha(manifest) == expected.lower(), "Generation manifest")
    rows = manifest.read_text("utf-8-sig").splitlines()
    files = set()
    for row in rows:
        digest, relative = row.split("  ")
        require((relative.startswith("Saves/") or relative == "profiles.xml")
                and sha(safe(bundle / relative)) == digest.lower(), "Generation digest")
        if relative.startswith("Saves/") and not previous:
            require(sha(safe(stage / relative)) == digest.lower(), "Native copy differs")
        files.add(relative)
    require(len(files) == len(rows) == 21 and "profiles.xml" in files and "Saves/Accounts/accounts.xml" in files,
            "Pair incomplete")
    return dict(sequence=int(key[:16]), files=len(files), manifest=expected)


def command(args, log, env):
    output = safe(stage / log)
    with output.open("wb") as stream:
        run = subprocess.run(args, cwd=stage, env=env, stdout=stream, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, timeout=240, creationflags=subprocess.CREATE_NO_WINDOW)
    if run.returncode:
        print(output.read_text(errors="replace")[-1500:])
        raise RuntimeError("Build or registry failure " + log)


TEST_POLICY = "M4-95"


def observe_growth(meta):
    """Keep exact historical overlay inputs. Only the disposable stage gets the current policy."""
    meta["testPolicy"] = TEST_POLICY
    if "UmbraGuard" not in meta["probes"] or "firstStep" in meta:
        return
    path = safe(stage / SCRIPT / "LWUmbraGuard.cs")
    require(sha(path) == meta["probes"]["UmbraGuard"], "Unbound growth observer")
    text = path.read_text("utf-8-sig")
    start = text.index("            for (int field = 0; field < (poll ? 5 : 2); ++field)")
    end = text.index("            if (fault == \"-\" && (stopped || invalid",start)
    # The host reconstructs both strides from the same raw counts. Always check integrity.
    atomic(path,(text[:start]+text[end:]).encode())
    meta["probes"]["UmbraGuard"] = sha(path)


PAIRED_VISITS = {"lw458": "seller", "lw463": "night", "lw464": "council", "lw469": "street", "lw471": "terms",
                 "lw472": "terms"}


def paired_visit(args):
    return args.probe == "Voices" and args.label in PAIRED_VISITS


def speech_driver(args):
    if args.label == "lw475":
        import free_visit
        return free_visit
    if args.label == "lw472":
        import stair_visit
        return stair_visit
    if args.label == "lw471":
        import counter_terms
        return counter_terms
    if args.label == "lw470":
        import watch_patrol
        return watch_patrol
    if args.label == "lw469":
        import watch_street
        return watch_street
    if args.label == "lw466":
        import road_company
        return road_company
    if args.label == "lw465":
        import quiet_service
        return quiet_service
    if args.label == "lw464":
        import council_visit
        return council_visit
    if args.label == "lw463":
        import night_return
        return night_return
    if args.label == "lw458":
        import seller_return
        return seller_return
    if args.label == "lw455":
        import bow_visit
        return bow_visit
    if args.label == "lw451":
        import staff_menus
        return staff_menus
    if args.label == "lw450":
        import sanctuary
        return sanctuary
    if args.label == "lw448":
        import road_aid
        return road_aid
    if args.label == "lw446":
        import return_visit
        return return_visit
    if args.label == "lw438":
        import voice_visit as historic
        return historic
    import voice_offer
    return voice_offer


def prepare(meta, args, predecessor=None):
    global native_control
    require(args.world!="frozen" or args.probe=="Wave" or predecessor is not None,
            "Use the current world for normal sessions. Raw controls require a defined comparison.")
    head = git("rev-parse", "HEAD")
    source = git("rev-parse", args.source + "^{commit}")
    native_control = source == control
    require(not native_control or (args.probe in ("NativeMarket", "Scale", "EstateBridge", "QuestBridge", "Wave") and not args.overlay), "Main control only")
    require((native_control or git("merge-base", ref, source) == ref) and git("merge-base", source, head) == source,
            "Source outside authorized ancestry")
    package = safe(stage / "input.zip")
    require(not git("diff", "--name-only", "HEAD", "--", settings.document, settings.reader, settings.marker),
            "Unreviewed settings changes")
    inputs = [settings.document]
    if args.color_audit != "omitted":
        inputs.append(settings.marker)
    git("archive", "--format=zip", "-0", "-o", str(package), source, "Data", register, inventory, "*.dll", "Spawns",
        *inputs)
    with zipfile.ZipFile(package) as archive:
        for name in archive.namelist():
            require(not Path(name).anchor and ".." not in Path(name).parts and
                    not set(name.lower().split("/")).intersection({"saves", "logs", "backups", "accounts.xml"}),
                    "Not a clean source archive")
        archive.extractall(stage)
    package.unlink()
    delta = {}
    changes = set(filter(None, git("diff", "--name-only", "HEAD", "--", "Data").splitlines()))
    changes.update(git("ls-files", "--others", "--exclude-standard", "--", "Data").splitlines())
    if args.source == "HEAD":
        require(changes == set(args.overlay), "Declare each Data edit explicitly with --overlay")
        for name in sorted(changes):
            require(((name.startswith(SCRIPT) and name.endswith((".cs", ".csproj"))) or
                     (args.probe == "MarkerFit" and name == "Data/System/Source/Map.cs") or
                     (close_candidate(args) and name.startswith("Data/System/Source/")) or
                     (args.probe == "PageImage" and name.startswith("Data/System/Source/Persistence/")) or
                     (args.probe == "CatalogCases" and tuple(args.overlay) in (SELL_PACKET, SALE_CUSTODY)))
                    and (root / name).resolve() == root / name, "Unreviewed candidate path")
            dest = safe(stage / name)
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(root / name, dest)
            delta[name] = sha(dest)
    else:
        require(not args.overlay, "Historical source with edits")
    require(git("rev-parse", "HEAD") == head, "Source changed")
    meta.update(head=head, source=source, dataTree=git("rev-parse", source + ":Data"),
                edits=delta, truth=truth(stage))
    settings.install(sys.modules[__name__], meta)
    logs = stage / SCRIPT / "System/Misc/Logs.cs"
    atomic(logs, logs.read_bytes().replace(b"\r\n", b"\n"))
    meta["changes"] = isolate(stage, port)
    env = environment(stage)
    import machine
    logical = machine.profile(sys.modules[__name__], args, meta)
    if getattr(args, "visit_display", False):
        import visit_display
        visit_display.observe_core(sys.modules[__name__], meta)
    if args.probe == "Reservations" and args.label == "lw299":
        import native_reservation
        native_reservation.core(sys.modules[__name__], meta)
    if args.queue_audit:
        import queue_audit
        queue_audit.core(sys.modules[__name__], meta)
    if "timerDelay" in meta:
        import timer_delay
        timer_delay.core(sys.modules[__name__], meta)
    if "workBoundary" in meta:
        import work_boundary
        work_boundary.core(sys.modules[__name__], meta)
    if args.probe == "Wave" and args.world != "checkpoint":
        import client_load
        client_load.core(sys.modules[__name__], meta)
    if args.probe in ("LoopTown", "SaveTown", "SavePhase"):
        import loop_town
        loop_town.core(sys.modules[__name__], meta)
        if args.probe in ("SaveTown", "SavePhase"):
            save_town = save_series_probe(args.probe)
            save_town.core(sys.modules[__name__], meta)
    meta.update(logical=logical, port=port, probes={})
    env.update(LW_ROOT=str(stage), LW_PORT=str(port), LW_MASK=str(sum(1 << i for i in logical)),
               LW_SECONDS=str(args.seconds), POWERSHELL_TELEMETRY_OPTOUT="1")
    if args.probe == "PageImage":
        import page_image
        page_image.bind(sys.modules[__name__], meta)
    released = args.probe in ("Onward","Voices","GraveBridge") or (args.probe == "EstateBridge" and args.label=="lw436" and not native_control)
    released |= args.probe == "Wave" and args.world == "checkpoint"
    rights = args.probe == "Legacy" and args.label == "lw456"
    released |= rights
    if released:
        import onward
        onward.program(sys.modules[__name__], args, meta)
    else:
        machine.build(sys.modules[__name__], args, meta, env)
    print("Selected Release" if released else "Built Release", args.arch, args.cpu, source[:10], "with", len(delta), "edits", flush=True)
    install(meta, "Session")
    settings.observe(sys.modules[__name__], meta)
    if args.drain:
        install(meta, "Drain")
    env["LW_LOCKED"] = str(int(args.slots or args.probe in ("KitBridge", "ContractSave", "StableReturn", "EstateBridge", "QuestBridge", "RaceBodies", "GhostRoad", "GraveBridge", "DoubleStock", "MarkerFit")))
    measure = (args.probe in ("PageImage", "KitBridge", "CatalogPair", "IronSave", "PaidCarry", "ToolCarry", "ToolReturn", "SmithCarry", "CounterOrders", "Openings", "Supplies", "StableReturn", "PlotRace", "Resale", "ReturnWalk", "RaceBodies", "GhostRoad", "GraveBridge", "DoubleStock", "MarkerFit", "PairRestore", "WriteEdge")
               or args.visit_supplies or viewer_once(args) or getattr(args, "visit_hire", False)
               or (args.probe in ("EstateBridge", "QuestBridge") and not native_control)
               or args.trade_audit or "nativeGate" in meta)
    if args.probe in ("CatalogCases", "CatalogPair", "VendorCensus") or args.trade_audit:
        shop_code = safe(stage / SCRIPT / "Mobiles/Base/ShopCatalog.cs")
        if shop_code.is_file() and "role == typeof(Armorer)" in shop_code.read_text("utf-8-sig"):
            meta["armorerCatalog"] = sha(shop_code)
            if args.trade_audit and "role == typeof(Tinker)" in shop_code.read_text("utf-8-sig"):
                meta["tinkerCatalog"] = meta["armorerCatalog"]
    measure |= rights or paired_visit(args)
    env["LW_WRITER"] = str(int(measure))
    if measure:
        meta["manualWriter"] = 1
    if args.slots:
        install(meta, "Slots")
    if native_control:
        session = safe(stage / SCRIPT / "LWSession.cs")
        atomic(session, b"#define NATIVE_CONTROL\n" + session.read_bytes())
        meta["probes"]["Session"] = sha(session)
    if args.probe == "Recovery":
        import recovery
        recovery.install(root / "docs/living-world/study", stage, args.arm, meta, sha)
        env["LW_ARM"] = args.arm
    elif args.probe == "Contracts":
        import contracts
        contracts.install(sys.modules[__name__], meta)
    elif args.probe in ("ContractSave", "StableReturn"):
        import contracts
        contracts.install(sys.modules[__name__], meta, helpers_only=True)
        if args.probe == "ContractSave":
            install(meta, args.probe)
    elif args.probe == "IronSave":
        install(meta, "CatalogCases")
        install(meta, "RoleSave")
        env["LW_IRON_SAVE"] = "1"
    elif args.probe in ("PilotCases", "OrderCases", "ServiceCases", "CounterOrders"):
        install(meta, "PriceCases")
        install(meta, args.probe)
        env["LW_PILOT"] = "1"
    elif args.probe == "Reservations":
        import reservation_fixture
        install(meta, "Town")
        if "nativeGate" in meta:
            native_reservation.install(sys.modules[__name__], meta, env)
        else:
            reservation_fixture.install(sys.modules[__name__], meta, env)
    elif args.probe == "PageImage":
        page_image.install(sys.modules[__name__], meta)
    elif args.probe:
        install(meta, args.probe)
        if rights:
            import legacy_rights
            install(meta, "BuilderRights")
        if args.probe == "Onward":
            onward.install(sys.modules[__name__],meta,env)
    if args.probe == "CatalogCases":
        install(meta, "SaleChoices")
        vendor = safe(stage / PACK_CUSTODY[0])
        code = vendor.read_bytes()
        site = b"                    from.Send(new VendorSellList(this, table));"
        require(code.count(site) == 1, "Classic sale site")
        atomic(vendor, code.replace(site, b"                    LW.CatalogCases.Preview(this, from, table);\n" + site))
        meta["saleChoices"] = [hashlib.sha256(code).hexdigest(), sha(vendor)]
        meta["alternatePrices"] = b"LimitSaleList(table, from);" in code
    if (args.probe in ("SmithCarry", "ToolReturn", "LootTown", "StableReturn", "PlotRace") or
            getattr(args, "visit_community", False) or getattr(args, "visit_plots", False) or party_visit(args)):
        import smith_source
        meta["smithCarry"] = smith_source.isolate(sys.modules[__name__])
    if args.probe == "StableReturn":
        import stable_return
        stable_return.install(sys.modules[__name__], meta)
    if args.probe == "PlotRace":
        import plot_race
        plot_race.install(sys.modules[__name__], meta)
    if args.probe == "Resale":
        import resale
        resale.install(sys.modules[__name__], meta)
    if args.probe == "ReturnWalk":
        import return_walk
        return_walk.install(sys.modules[__name__], meta)
    if args.probe == "RaceBodies":
        import race_bodies
        race_bodies.install(sys.modules[__name__], meta)
    if args.probe == "GraveBridge":
        import grave_bridge
        grave_bridge.install(sys.modules[__name__], meta)
    if args.probe == "GhostRoad":
        import ghost_road
        ghost_road.install(sys.modules[__name__], meta)
    if args.probe == "DoubleStock":
        import double_stock
        double_stock.install(sys.modules[__name__], meta)
    if args.probe == "MarkerFit":
        import marker_fit
        marker_fit.install(sys.modules[__name__], meta)
    if args.probe == "PairRestore":
        import pair_restore
        pair_restore.install(sys.modules[__name__], meta)
    if args.probe == "WriteEdge":
        import write_edge
        write_edge.install(sys.modules[__name__], meta)
    if args.probe == "KitBridge":
        import kit_bridge
        kit_bridge.install(sys.modules[__name__], meta)
    if args.probe == "EstateBridge":
        import estate_bridge
        if args.label=="lw436":
            import estate_release
            estate_release.install(sys.modules[__name__], meta)
        else:
            estate_bridge.install(sys.modules[__name__], meta)
        if args.label == "lw377":
            import original_estate
            original_estate.instrument(sys.modules[__name__], meta)
    if args.probe == "QuestBridge":
        import quest_bridge
        quest_bridge.install(sys.modules[__name__], meta)
    if args.probe == "ToolReturn":
        import tool_return
        meta["returnInputs"] = tool_return.assemble(sys.modules[__name__], meta)
    if args.probe == "RetreatTown":
        import retreat_trial
        retreat_trial.install(sys.modules[__name__], meta)
    if args.probe == "RoleStudy":
        import role_study
        role_study.install(sys.modules[__name__], meta)
    if args.probe == "LootTown":
        import loot_trial
        loot_trial.install(sys.modules[__name__], meta)
    if args.probe == "PaidCarry":
        import iron_inputs
        iron_inputs.install(sys.modules[__name__], meta)
        require(meta["ironInputs"]["logic"] == iron_inputs.INPUT_LOGIC, "Paid carry input drift")
        env.update(LW_REMNANT="1", LW_PAID_UNIT="1")
    if args.probe == "CatalogPair":
        import catalog_pair
        catalog_pair.install(sys.modules[__name__], meta, env)
    if args.probe == "Terrain":
        import terrain
        terrain.inject(sys.modules[__name__], meta)
    if args.probe == "CounterSale":
        import counter_sale
        counter_sale.install(sys.modules[__name__], meta)
        if args.queue_audit:
            import queue_audit
            queue_audit.script(sys.modules[__name__], meta, intervals=True)
    if args.probe == "Wave" and args.world == "checkpoint":
        import qualify
        qualify.install(sys.modules[__name__], meta, env)
    elif args.probe == "Wave":
        client_load.install(sys.modules[__name__], meta)
    if args.probe in ("SaveTown", "SavePhase"):
        save_town.install(sys.modules[__name__], meta)
    if args.probe == "Cadence":
        import cadence
        cadence.install(sys.modules[__name__], meta)
    if args.probe == "Town":
        env["LW_PEOPLE"] = str(args.people)
        env["LW_CYCLE"] = str(int(args.cycle))
        env["LW_ROSTER"] = args.roster or "original"
        if args.request_gate:
            import request_gate
            request_gate.install(sys.modules[__name__], meta)
            env["LW_CARE"] = "0"
        if args.chain:
            import chain
            chain.install(sys.modules[__name__], meta, args.cycle)
        if args.continuity or args.trade_audit:
            import market_window
            market_window.install(sys.modules[__name__], meta)
        if args.journey:
            import journey
            journey.install(sys.modules[__name__], meta, args.district, args.field_trace, args.service_origin,
                            args.careers, args.ore_pair or args.iron_ask or "firstStep" in meta)
        if args.trade_audit:
            import trade_audit
            trade_audit.install(sys.modules[__name__], meta, args.refill_pair)
        if args.ore_banks:
            import ore_banks
            ore_banks.install(sys.modules[__name__], meta)
        if args.iron_ask:
            import iron_ask
            iron_ask.install(sys.modules[__name__], meta)
            env["LW_ASK"] = "1" if args.return_window or args.pack_iron or args.value_smelt or args.defer_sale or args.paid_unit or "umbra" in meta else "0"
            if args.pack_iron:
                import iron_lots
                iron_lots.install(sys.modules[__name__], meta)
                env["LW_LOTS"] = "0"
            if args.value_smelt or args.fixed_smelt:
                import iron_inputs
                iron_inputs.install(sys.modules[__name__], meta, recorded=True)
                env["LW_REMNANT"] = "1" if args.fixed_smelt else "0"
                env["LW_PAID_UNIT"] = "1" if args.fixed_paid_unit else "0"
                if args.paid_unit or args.fixed_paid_unit:
                    require(meta["ironInputs"]["logic"] == iron_inputs.INPUT_LOGIC, "Changed paid input candidate")
        if args.tool_access:
            import tool_access
            followup = False
            if "toolTown" in meta:
                import tool_town
                followup = tool_town.workshop(meta)
            tool_access.install(sys.modules[__name__], meta, followup=followup)
            if args.defer_sale or args.prepared_window or args.paid_unit or "umbra" in meta:
                import delivery
                delivery.install(sys.modules[__name__], meta, recorded=True)
                env["LW_DEFER"] = "1" if args.prepared_window or args.paid_unit or "umbra" in meta else "0"
            if args.prepared_window or "umbra" in meta:
                import cold_gap
                cold_gap.install(sys.modules[__name__], meta, None, bind=True)
                env["LW_RETURN_CUT"] = "0"
                if args.work_first:
                    if "toolTown" in meta:
                        import tool_town
                        tool_town.priced_work(sys.modules[__name__], meta, env)
                    elif "livelihood" in meta:
                        import umbra_life
                        umbra_life.priced_work(sys.modules[__name__], meta, env)
                    else:
                        import work_first_town
                        work_first_town.install(sys.modules[__name__], meta, env)
            env["LW_ACCESS"] = "1" if args.refill_pair or args.follow_miner or args.ore_pair else "0"
            if args.ore_pair:
                import ore_outlet
                ore_outlet.install(sys.modules[__name__], meta)
                env.pop("LW_REVISIT", None)
                env["LW_OUTLET"] = "1" if args.revisit_pair else "0"
                if args.revisit_pair:
                    env["LW_REVISIT"] = "0"
                if args.queue_audit:
                    import queue_audit
                    queue_audit.script(sys.modules[__name__], meta)
            if args.refill_pair:
                env["LW_REFILL"] = "0"
        elif args.pair_work and not args.request_gate:
            import work_trial
            work_trial.install(sys.modules[__name__], meta)
            env["LW_RECOVER"] = "0"
    if args.probe == "Scale":
        import capacity
        capacity.configure(sys.modules[__name__], args, meta)
        if args.claim_audit:
            import claim_audit
            claim_audit.install(sys.modules[__name__], meta)
        if args.queue_audit:
            import queue_audit
            queue_audit.script(sys.modules[__name__], meta)
        if args.color_audit:
            import color_audit
            color_audit.install(sys.modules[__name__], meta)
        env.update(LW_PEOPLE=str(args.people), LW_LAYOUT=args.layout, LW_LADDER=str(int(args.ladder)))
        if args.turns:
            import turns
            install(meta, "Turns")
            turns.install(sys.modules[__name__], meta)
            env.update(LW_TURNS="1", LW_SHARE="1")
    if args.checkout:
        import work_cost
        install(meta, "WorkCost")
        work_cost.install(sys.modules[__name__], meta)
    if args.custody:
        install(meta, "Custody")
        if native_control:
            path = safe(stage / SCRIPT / "LWCustody.cs")
            atomic(path, b"#define NATIVE_CONTROL\n" + path.read_bytes())
            meta["probes"]["Custody"] = sha(path)
        meta["custodyDriver"] = sha(here / "custody.py")
    env["LW_ORIGINS"] = str(int(args.origins))
    if args.origins:
        meta["originDriver"] = sha(here / "origins.py")
    env.update(LW_LINKS=str(int(args.links)), LW_TWICE=str(int(args.twice)))
    if args.links:
        install(meta, "Links")
        meta["boundaryDriver"] = sha(here / "boundaries.py")
    env["LW_GARDENS"] = str(int(args.prepare_gardens))
    env["LW_STERILE"] = str(int(args.world == "empty"))
    env["LW_SKILL_LOCKS"] = str(int(args.skill_locks))
    env["LW_SECTORS"] = str(int(args.sectors))
    if args.passage:
        env["LW_PASSAGE"] = args.passage
    if args.probe == "Reserve":
        import check_reserve
        meta["geometry"] = {rel: sha(safe(stage / "Data" / rel)) for rel in check_reserve.paths}
        require(meta["geometry"] == check_reserve.expected()[0], "Geometry input drift")
    if args.probe in ("Visit", "Voices"):
        import viewer
        viewer.prepare(sys.modules[__name__], meta, env)
        if args.probe == "Voices":
            voice_visit = speech_driver(args)
            voice_visit.prepare(sys.modules[__name__], meta, env)
    if args.probe in ("Progression", "Visit", "Census") and not linked_visit(args):
        require(args.world == "empty", "No property records outside a synthetic fixture")
        install(meta, "BankWitness")
        mobile = safe(stage / SCRIPT / "Mobiles/Base/PlayerMobile.cs")
        body = mobile.read_bytes()
        for kind, added in ((b"Added", b"true"), (b"Removed", b"false")):
            call = b"base.OnItem" + kind + b"(item);"
            require(body.count(call) == 1, "Bank observer placement")
            body = body.replace(call, call + b"\n            LW.BankWitness.Change(this, item, " + added + b");")
        atomic(mobile, body)
        meta["probes"]["bankSite"] = sha(mobile)
    if args.probe == "Census":
        target = safe(stage / SCRIPT / "System/Misc/Statistics.cs")
        body = target.read_bytes()
        for line, before in ((b"Stopwatch watch = Stopwatch.StartNew();", b"true"), (b"watch.Stop();", b"false")):
            require(body.count(line) == 1, "Stats observation site")
            body = body.replace(line, line + b"\n            LW.Census.Report(" + before + b");")
        atomic(target, body)
        meta["probes"]["collector"] = sha(target)
    if args.probe in ("Progression", "Practice"):
        install(meta, "GainWitness")
        path = safe(stage / SCRIPT / "System/Skills/SkillCheck.cs")
        body = path.read_bytes()
        for kind in ("Str", "Dex", "Int"):
            for delay in ("m_StatGainDelay", "m_PetStatGainDelay"):
                lhs = "(from.Last" + kind + "Gain + " + delay + ") >= "
                site = (lhs + "DateTime.Now)").encode()
                require(body.count(site) == 1, "Stat timing observation site")
                body = body.replace(site, (lhs + "LW.GainWitness.Mark(DateTime.Now, " + delay + ", from, stat))").encode())
        atomic(path, body)
        meta["probes"]["gainSite"] = sha(path)
    if args.probe == "Progression":
        path = safe(stage / SCRIPT / "Custom/Shardfolk/ResidentMobile.cs")
        body = path.read_bytes()
        for line, starting in ((b"m_Incarnation = incarnation;", b"true"), (b"Player = false;", b"false")):
            require(body.count(line) == 1, "Birth observer placement")
            body = body.replace(line, line + b"\n            LW.Progression.Identity(this, " + starting + b");")
        atomic(path, body)
        meta["probes"]["birthSite"] = sha(path)
    if "firstStep" in meta:
        import population_trial
        population_trial.install(sys.modules[__name__], meta, env)
    elif "umbra" in meta:
        import umbra
        umbra.install(sys.modules[__name__], meta, env)
    if "PersonalKit" in meta.get("flow", {}):
        chain.kit_witness(sys.modules[__name__], meta)
    if args.probe == "Supplies":
        import supply_terms
        supply_terms.install(sys.modules[__name__], meta)
    observe_growth(meta)
    import register as compatibility
    if hasattr(args, "check_free_inputs"):
        require(args.label == "lw475" and args.probe == "Voices" and args.world == "empty", "Wrong preflight")
        voice_visit.compile_only(sys.modules[__name__], meta, env, compatibility.proof(sys.modules[__name__]))
        return
    compatibility.install(sys.modules[__name__], args, meta, env)
    if rights:
        legacy_rights.register(sys.modules[__name__], meta)
    if args.probe == "PageImage":
        require(meta["registryProof"]["inputs"] == page_image.REGISTRY, "Changed save-image scripts")
    if getattr(args, "visit_watch", False):
        require(meta["registryProof"]["inputs"] == "8052c09c6ce68cbd939a9b87e855943f19c2cd69846c1f1db6cb22f08f8e1fb2",
                "Different observer inputs")
    if args.probe == "RetreatTown":
        require(meta["registryProof"]["inputs"] == retreat_trial.REGISTRY, "Changed retreat sources")
    if args.probe == "RoleStudy":
        require(meta["registryProof"]["inputs"] == role_study.REGISTRY, "Changed hostile role sources")
    if args.probe == "LootTown":
        require(meta["registryProof"]["inputs"] == loot_trial.REGISTRY, "Changed loot sources")
    if args.probe == "StableReturn":
        require(meta["registryProof"]["inputs"] == stable_return.REGISTRY, "Changed stable sources")
    if args.probe == "PlotRace":
        require(meta["registryProof"]["inputs"] == plot_race.REGISTRY, "Changed plot sources")
    if args.probe == "Resale":
        require(meta["registryProof"]["inputs"] == resale.REGISTRY, "Changed resale sources")
    if args.probe == "ReturnWalk":
        require(meta["registryProof"]["inputs"] == return_walk.REGISTRY, "Changed return_walk sources")
    if args.probe == "RaceBodies":
        require(meta["registryProof"]["inputs"] == race_bodies.INPUT, "Changed race inputs")
    if args.probe == "GraveBridge":
        require(meta["registryProof"]["inputs"] == grave_bridge.PINS[meta["dataTree"]], "Upgrade inputs")
    if args.probe == "GhostRoad":
        require(meta["registryProof"]["inputs"] == ghost_road.INPUT, "Changed recovery inputs")
    if args.probe == "DoubleStock":
        require(meta["registryProof"]["inputs"] == double_stock.registration(args.label).REGISTRY, "Changed double_stock sources")
    if args.probe == "MarkerFit":
        require(meta["registryProof"]["inputs"] == marker_fit.REGISTRY, "Changed marker fit sources")
    if args.probe == "PairRestore":
        require(meta["registryProof"]["inputs"] == pair_restore.REGISTRY, "Changed pair_restore sources")
    if args.probe == "WriteEdge":
        require(meta["registryProof"]["inputs"] == write_edge.REGISTRY, "Changed write boundary sources")
    if args.probe == "EstateBridge":
        if args.label=="lw436":
            inputs = estate_release.REGISTRIES[source]
        else:
            inputs = original_estate.REGISTRY if args.label == "lw377" else estate_bridge.REGISTRIES[source]
        require(meta["registryProof"]["inputs"] == inputs, "Changed estate sources")
    if args.probe == "QuestBridge":
        require(meta["registryProof"]["inputs"] == quest_bridge.REGISTRIES[source], "Changed encounter sources")
    if getattr(args, "visit_plots", False):
        import home_plots
        require(meta["registryProof"]["inputs"] == home_plots.REGISTRY, "Changed plot sources")
    if getattr(args, "visit_hire", False):
        import visit_hire
        require(meta["registryProof"]["inputs"] == visit_hire.REGISTRY, "Changed hire inputs")
    if getattr(args, "visit_music", False):
        import visit_music
        require(meta["registryProof"]["inputs"] == visit_music.REGISTRY, "Changed music inputs")
    if getattr(args, "visit_doubles", False):
        import visit_doubles
        require(meta["registryProof"]["inputs"] == visit_doubles.driver(args.label).REGISTRY, "Changed double visit inputs")
    if getattr(args, "visit_aid", False):
        import visit_aid
        visit_aid.pin(meta)
    if getattr(args, "visit_saves", False):
        import visit_saves
        require(meta["registryProof"]["inputs"] == visit_saves.driver(args.label).REGISTRY, "Changed staff-save inputs")
    if getattr(args, "visit_desk", False):
        import visit_desk
        require(meta["registryProof"]["inputs"] == visit_desk.REGISTRY, "Changed desk inputs")
    if getattr(args, "visit_stations", False):
        import visit_stations
        require(meta["registryProof"]["inputs"] == visit_stations.REGISTRY, "Changed stations inputs")
    if args.probe == "Voices":
        require(meta["registryProof"]["inputs"] == voice_visit.REGISTRY, "Changed speech visit inputs")
        if args.label == "lw475":
            voice_visit.arm(sys.modules[__name__], meta, env)
    if "nativeGate" in meta:
        native_reservation.compiler_check(sys.modules[__name__], meta, env)
    if predecessor is not None:
        from matched import Parent
        require(args.world == "frozen" and args.catalog_order == "tools" and
                isinstance(predecessor, Parent) and predecessor.pair["sequence"] == 1, "Tool parent only")
        predecessor.copy_into_empty(sys.modules[__name__])
        meta.update(restored=predecessor.pair, matchedFiles=len(predecessor.hashes))
    elif args.world == "frozen":
        import world_fixture
        meta["input"] = world_fixture.stage(sys.modules[__name__],meta,args.label)
    elif args.world == "legacy":
        import legacy_seed
        env["LW_OLD_HOMES"] = "1"
        meta["input"] = legacy_seed.prepare(sys.modules[__name__])
        if rights:
            legacy_rights.load(sys.modules[__name__], meta)
        if args.probe == "Openings":
            import opening_trial
            meta["input"]["oldBodies"] = opening_trial.image(sys.modules[__name__], 0, 4)
    return env


def save_series_probe(name):
    if name == "SavePhase":
        import save_phase
        return save_phase
    require(name == "SaveTown", "Unknown save observer")
    import save_town
    return save_town


def install(meta, name):
    src = here / (name + ".cs.txt")
    dest = safe(stage / SCRIPT / ("LW" + name + ".cs"))
    require(not dest.exists() and src.resolve() == src, "Probe name")
    shutil.copyfile(src, dest)
    meta["probes"][name] = sha(dest)


def headroom():
    values = memory()
    require(min(values[1], values[3]) >= 2*GiB, "Low host memory or commit")
    return values


fields = ("kind ms cpu word accounts clients mobiles items bodies residents healthy saves working private virtual "
          "handles queue processorTicks gc2 gameTicks loops incoming peak carry breakCount gc0 gc1 managed threads").split()


def sustained_growth(records, field, name, long_window):
    # Preserve five successive samples and check the old 15-second cadence as well.
    for stride in ((1, 3) if long_window else (1,)):
        if len(records) < 1 + stride * 4:
            continue
        window = records[-1-stride*4::stride]
        require(not all(a[field] < b[field] for a, b in zip(window, window[1:])), "Growth of " + name)


def samples(folder, meta, event, observer=None, final=False):
    if meta["args"]["probe"] == "Reservations" or "firstStep" in meta:
        return observer.sample(sys.modules[__name__], folder, meta, final)
    return pressure(meta, event, folder, final=final)


def party_visit(args):
    return getattr(args, "visit_expedition", False) or getattr(args, "visit_recovery", False)


def close_candidate(args):
    if args.label != "lw415" or args.probe != "Visit" or not getattr(args, "visit_saves", False):
        return False
    import visit_close
    return list(visit_close.INPUTS) == args.overlay


def staff_client(label, index):
    if label == "lw415":
        return index == 1
    return index in ((1, 2, 3) if label in ("lw392", "lw396") else (1, 2))


def linked_visit(args):
    return args.label == "lw432" and args.probe == "Visit" and getattr(args, "visit_aid", None) == "linked"


def viewer_once(args):
    return any(getattr(args, k, False) for k in ("visit_tailor", "visit_display", "visit_plots", "visit_music", "visit_doubles", "visit_aid", "visit_stations", "visit_saves", "visit_desk"))


def pressure(meta, event, folder, stamped=None, *, evidence=None, final=False):
    file = folder / "counts.tsv"
    rows = []
    dual_cadence = meta["args"]["probe"] in ("Reservations", "Cadence", "Districts", "Terrain", "CounterSale", "RoleStudy", "RetreatTown", "LootTown", "StableReturn", "PlotRace", "Resale", "ReturnWalk", "RaceBodies", "GhostRoad", "GraveBridge", "DoubleStock", "MarkerFit", "PairRestore", "WriteEdge", "EstateBridge", "QuestBridge",
                                          "VendorCensus", "CatalogPair", "Openings", "Supplies", "ToolCarry", "ToolReturn", "SmithCarry") or any(
        meta["args"].get(k) for k in ("ladder", "continuity", "request_gate", "visit_supplies", "visit_tailor",
                                    "visit_display", "visit_plots", "visit_hire", "visit_music", "visit_doubles", "visit_aid", "visit_stations", "visit_saves", "visit_desk", "visit_watch"))
    first = "firstStep" in meta
    passive = meta.get("testPolicy") == TEST_POLICY
    require(first == (evidence is not None) and (not first or
            meta["args"]["probe"] == "Town" and event.get("firstStep") == (TEST_POLICY if passive else "M4-67")) and
            (stamped is not None) == (first or meta["args"]["probe"] == "Reservations"),
            "Unexpected pressure source")
    if first:
        import step_publication
        require(evidence["index"] == event["index"] and evidence["save"] == event["save"] and
                (evidence.get("firstStep")==TEST_POLICY) == passive and
                evidence["closedCounts"] == stamped[0] and
                evidence["queues"] == [list(map(int,line.split("\t"))) for line in stamped[1]], "Wrong first-step peer")
        steps = step_publication.prefixes(evidence,final)
        event["stepStates"] = steps
    dual_cadence |= first
    if stamped is not None or file.exists():
        wave = meta["args"]["probe"] == "Wave"
        voices = meta["args"]["probe"] == "Voices"
        paired = voices and meta["args"]["label"] in PAIRED_VISITS
        linked = meta["args"].get("visit_aid") == "linked"
        fair = linked or meta["args"].get("visit_aid") == "fair"
        if fair or meta["args"].get("slots") or meta["args"]["probe"] in ("KitBridge","ContractSave","StableReturn","EstateBridge", "QuestBridge", "RaceBodies", "GhostRoad", "GraveBridge", "DoubleStock", "MarkerFit"):
            count = int(safe(folder / "locked.tsv").read_text())
            carried = wave and meta["args"]["world"] == "checkpoint"
            if wave:
                require(count == (2123 if carried else 1490), "Unexpected visitor control roster")
            if fair:
                require(count == (2123 if linked else 871), "Expected the synthetic market population")
            if meta["args"]["probe"] == "KitBridge":
                require(count == 1, "Unexpected upgrade slot count")
            if meta["args"]["probe"] == "ContractSave":
                require(count == 12, "Unexpected companion slot count")
            if meta["args"]["probe"] == "StableReturn":
                require(count == 5, "Unexpected pending contract count")
            if meta["args"]["probe"] == "RaceBodies":
                require(count == 175, "Expected the synthetic race cohort")
            if meta["args"]["probe"] in ("GhostRoad","GraveBridge"):
                require(count == 2, "Unexpected recovery slot count")
            if meta["args"]["probe"] in ("EstateBridge", "QuestBridge", "DoubleStock", "MarkerFit"):
                require(count == 2, "Unexpected estate slot count")
            if meta["args"]["probe"] == "SaveTown" and meta["args"]["label"] in ("lw427","lw428","lw430","lw431"):
                expected = 2123 if meta["args"]["label"] in ("lw428","lw430","lw431") else 1490
                require(count == expected, "Expected exactly the locked cohort")
            elif meta["args"]["probe"]=="Onward":
                require(count==2123 and meta["args"]["world"]=="continuing","Missing existing locked cohort")
            elif carried:
                require(count == 2123 and meta["args"]["label"] == "lw454", "Incorrect checkpoint cohort")
            elif linked:
                require(meta["args"]["label"] == "lw432" and count == 2123, "Incorrect connected population")
            else:
                require(0 < count <= 1500, "Slot population bounds")
            require(count == meta.setdefault("locked", count), "Slot population drift")
            event["locked"] = count
        for line in (stamped[0] if stamped is not None else file.read_text("utf-8-sig").splitlines()):
            row = line.split("\t")
            require(len(row) == len(fields) and row[0] in ("started", "pulse", "end", "saved") and
                    row[10] == ("absent" if native_control else "True") and
                    all(x.isdecimal() for i, x in enumerate(row) if i not in (0, 10)),
                    "Invalid numeric observation")
            record = {k: v if k in ("kind", "healthy") else int(v) for k, v in zip(fields, row)}
            rows.append(record)
            event["rows"] = rows
            visiting = int(meta["args"]["probe"] == "Visit")
            shopper = paired and meta["args"]["label"] in ("lw471", "lw472")
            three_seats = wave or paired or (voices and meta["args"]["label"] == "lw470")
            # During a login wave each of three known seats can have one login and one game socket.
            client_limit = (2 * int(event["index"] == 1) if shopper else
                            6 * int(event["index"] in (0, 1)) if paired else
                            6 * int(event["index"] == 0) if wave or voices else
                            visiting * int(staff_client(meta["args"]["label"], event["index"])
                                           if meta["args"].get("visit_saves") else event["index"] < 2))
            require((meta["addressLimit"] is None or record["virtual"] + 256*MiB < meta["addressLimit"]) and
                    record["clients"] <= client_limit and
                    record["accounts"] == event.get("locked", 0) + (1 if shopper else 3 if three_seats else 4 if voices else visiting) + int(
                        meta["args"].get("visit_aid") not in ("resident", "quiet", "bid", "clinic", "fair", "linked") and any(
                            meta["args"].get(k) for k in ("visit_hire", "visit_doubles", "visit_aid"))),
                    "Headroom or connection stop")
            require(record["carry"] == 0, "Unfinished timer batch")
            if len(rows) > 1 and record["kind"] == "pulse":
                require(record["ms"] - rows[-2]["ms"] <= 20000, "Sample gap")
            if not passive:  # Historical replay only.
                for key in ("queue", "handles"):
                    sustained_growth(rows, key, key, dual_cadence)
    queues = folder / "queues.tsv"
    if stamped is not None or queues.exists():
        lines = stamped[1] if stamped is not None else queues.read_text().splitlines()
        counters = [list(map(int, x.split("\t"))) for x in lines]
        event["queues"] = counters
        every = (stamped is not None or "umbra" in meta or meta["args"]["probe"] in ("Openings", "Supplies", "ToolCarry", "ToolReturn", "SmithCarry", "RoleStudy", "RetreatTown", "LootTown", "StableReturn", "PlotRace", "Resale", "ReturnWalk", "RaceBodies", "GhostRoad", "GraveBridge", "DoubleStock", "MarkerFit", "PairRestore", "WriteEdge", "EstateBridge", "QuestBridge")
                 or meta["args"].get("visit_supplies") or meta["args"].get("visit_tailor")
                 or meta["args"].get("visit_display") or meta["args"].get("visit_plots")
                 or meta["args"].get("visit_hire") or meta["args"].get("visit_music") or meta["args"].get("visit_stations")
                 or meta["args"].get("visit_doubles") or meta["args"].get("visit_aid")
                 or meta["args"].get("visit_saves") or meta["args"].get("visit_desk") or meta["args"].get("visit_watch"))
        windows = (counters[:end] for end in range(1, len(counters)+1)) if every else (counters,)
        if first:
            require(len(steps) == len(counters), "Missing step witness")
        for window in (() if passive else windows):
            for i, key in enumerate(("waiting", "routes", "reserved"), 1):
                if first and key == "reserved" and steps[len(window)-1] == "PENDING":
                    # The independent raw-claim replay already required this rise, both other
                    # series clear, both vetoes closed and no earlier observation interval.
                    continue
                sustained_growth(window, i, key, dual_cadence)
    if passive and final:
        import umbra
        event["rawGrowth"] = list(umbra.alarms({"rows":rows, "queues":event.get("queues",[])}))
    return rows


def town_observations(event, folder, data=None, ticks=None):
    people = folder / "people.tsv"
    if data is not None or people.exists():
        if data is None:
            data = people.read_text().splitlines()
        skill_line = r"\d+\topening-skills\t\d+\t(opening|end)\t1\t\d+\t\d+"
        owner_id = r"(?:[0-9]|1[0-9]|2[0-4])" if event.get("mixedTown") else "[0-3]"
        if event.get("workshops") is True:
            require(event.get("toolTown") == "Britain" and event.get("openingSkills") is True,
                    "Unexpected workshop skill scope")
            skill_line += r"\t\d+"  # The carpenter roster also records Carpentry at both cuts.
        require(all(re.fullmatch(r"[0-9]+\t(admission|state|bill|lot|act|notice|market|queues|flush|held|shop|retail|route|reason|cash|shelf|made|direct|recipe|input|use|merge|combine|field|deplete|swing|lease|price|bid|skills|asset|listing|contact|stamp|custody|purpose|wear|primary|batch|batchstep|refresh|opportunity|care|window|gate|consider|journey|battle|turntime|sight|fieldtrace|surveyjoin|sightjoin|career|spot|walk|leg|position|debit|opened|counter|vein|ironorder)"
                                 r"(\t[a-zA-Z0-9_+./: -]*)+", row) or
                    (event.get("observer", {}).get("active") and
                     re.fullmatch(r"\d+\towner\t\d+\tlw-" + owner_id + r"\t\d+\tTrue", row)) or
                    (event.get("openingSkills") and re.fullmatch(skill_line, row)) or
                    re.fullmatch(r"\d+\tkit-open\t\d+\tlw-(?:[0-9]|1[0-9]|2[0-4])(?:\t\d+){5}", row) or
                    re.fullmatch(r"[0-9]+\task-mode\t(opening|end)\t(True|False)", row) or
                    re.fullmatch(r"[0-9]+\tpacking-mode\t(opening|end)\t(True|False)", row) or
                    re.fullmatch(r"[0-9]+\t(remnant|paid)-mode\t(opening|end)\t(True|False)", row) or
                    re.fullmatch(r"[0-9]+\tterms-mode\t(opening|end)\t2", row) or
                    (event.get("work_first") is True and
                     re.fullmatch(r"[0-9]+\twork-first\t(opening|end)\tTrue\t9", row)) or
                    (event.get("batchSurplus") == 10 and
                     re.fullmatch(r"[0-9]+\tshop-veto(?:\t[0-9]+){3}\t(tool|material)", row)) or
                    re.fullmatch(r"[0-9]+\tbatchterms(?:\t[0-9]+){3}\t[A-Za-z0-9_]+(?:\t[0-9]+){6}", row) or
                    re.fullmatch(r"[0-9]+\tdefer-mode\t(opening|end)\t(True|False)", row) or
                    re.fullmatch(r"[0-9]+\tgap-mode\t(opening|end)(?:\t[0-9]+){2}", row) or
                    re.fullmatch(r"[0-9]+\tdefer-match\t[0-9]+\t(opening|end)\t[0-9]+\t(True|False)", row) or
                    re.fullmatch(r"[0-9]+\tdefer-note\t[0-9]+\t(opening|end)\twork/(expired-offer|last-use)(?:\t[0-9]+){5}", row) or
                    re.fullmatch(r"[0-9]+\tpacking(?:\t[0-9]+){5}", row) or
                    re.fullmatch(r"[0-9]+\task-note\t[0-9]+\t(opening|end)(?:\t[0-9]+){4}", row) or
                    re.fullmatch(r"[0-9]+\tiron-ask(?:\t[0-9]+){10}", row) or
                    re.fullmatch(r"[0-9]+\tore-policy\t(opening|end)\t1:[01]", row) or
                    re.fullmatch(r"[0-9]+\tore-note\t[0-9]+\t(opening|end)\t"
                                 r"(unsold-iron\t(?:[0-9]+\t){4}[0-9]+|"
                                 r"ore-retailer\t(?:[0-9]+\t){4}[0-9]+:[0-9]+:-?[0-9]+(?::[0-9]+){3}(?::[0-9]+:[0-9]+)?)",
                                 row) for row in data), "Unexpected observation")
        event["town"] = data
    slices = folder / "slices.tsv"
    if ticks is not None:
        event["ticks"] = [int(x) for x in ticks]
    elif slices.exists():
        event["ticks"] = [int(x) for x in slices.read_text().splitlines()]


def interim(event, folder):
    file = folder / "dispatch.tsv"
    if file.exists():
        records = safe(file).read_text().splitlines()
        body = [r for r in records if re.fullmatch(r"\d+\t[a-zA-Z-]+(?:\t[-a-zA-Z0-9_]+){47}", r)]
        if records and re.fullmatch(r"summary\t18\t\d+\t\d+\t\d+", records[-1]):
            body.append(records[-1])
        event["dispatch"] = body
        event["badDispatch"] = len(records)-len(body)
    file = folder / "drain.tsv"
    if file.exists():
        records = safe(file).read_text().splitlines()
        event["drain"] = [r for r in records if re.fullmatch(
            r"\d+\t(?:pulse(?:\t\d+){5}|type\t[a-zA-Z0-9_]+(?:\x60\d+)?\t\d+)", r)]
        event["badDrain"] = len(records)-len(event["drain"])


def shutdown_marks(raw):
    # Main.FileLogger recreates the service log per boot. Keep counts only.
    opening = b"Exiting..."
    close = b"\tevent=disabled\tgroup=-\tmobile=-\tdetail=server shutdown"
    _,_,tail = raw.partition(opening)
    after = tail.partition(close)[2]
    return dict(exiting=raw.count(opening), shutdown=tail.count(close),
                done=bool(after and re.search(rb"(?:\n|\]: )done\r?\n\Z",after)))


def diagnostics():
    catalog_error = safe(stage / "_lw/catalog-error.txt")
    if catalog_error.is_file():
        message = catalog_error.read_text("utf-8-sig")
        if re.fullmatch(r"[0-9]{1,6} [A-Za-z0-9 -]{1,70}", message):
            print("Catalog control failed", message)
    for path in (stage / "console.txt", stage / "Data/Logs/Console.log"):
        if path.exists():
            body = path.read_text(errors="replace")
            for line in body.splitlines():
                if re.search(r"\berror CS[0-9]{4}\b|\bCS[0-9]{4}: Line \d+:|LW(Session|Recovery|Town)\.cs\(", line, re.I):
                    print(line[:350])
            print("Exception classes", sorted(set(re.findall(r"\b[A-Za-z.]{1,90}Exception\b", body)))[:12],
                  "markers", {k: body.count(k) for k in ("Scripts:", "Listening:", "Exiting", "ERROR", "Failed")})
            for method in re.findall(r"^\s+at ((?:LW|Server)\.[A-Za-z0-9.<>_]+)\(", body, re.M)[:8]:
                print(method)


def launch(meta, args, env, index, write):
    folder = safe(stage / "_lw")
    folder.mkdir()
    settings.marker_start(sys.modules[__name__], meta, index)
    if args.origins:
        import origins
        origins.snapshot(sys.modules[__name__], folder)
    seconds = 6 if args.probe in ("Town", "Reservations") and index == 0 else args.seconds
    shopper = paired_visit(args) and args.label in ("lw471", "lw472")
    if (viewer_once(args) or shopper) and index == 0:
        seconds = 8
    if "nativeGate" in meta and index == 3:
        seconds = 6
    automatic = ((linked_visit(args) or args.probe == "Cadence") and index == 1) or (args.probe in ("SaveTown", "SavePhase", "Wave") and index == 0)
    if args.probe in ("SaveTown", "SavePhase", "Wave"):
        count = 3 if args.probe == "SaveTown" and args.label == "lw431" else 2
        require(index in range(count) and write == (index == 0), "Unexpected save series boot")
        if not automatic:
            seconds = 8
    if paired_visit(args) and index == 2:
        require(not write, "Paired visit cold end")
        seconds = 8
    if args.probe == "Cadence" and not automatic:
        seconds = 8
    if (args.probe in ("Visit", "CounterSale", "ToolReturn") and index == 2) or (args.probe == "Leases" and index == 1):
        seconds = 8
    if args.request_gate and write and index:
        seconds = 300 if len(meta["workPair"]["arms"][-1]["indices"]) == 1 else 180
    if args.cycle and not write:
        seconds = 8
    if args.probe == "Scale" and index == 0:
        seconds = 90 + 3*args.people
    if args.probe == "LootTown":
        require(index in (0, 1) and write == (index == 0), "Unexpected loot boot")
        seconds = args.seconds if write else 8
    if args.probe == "StableReturn":
        import stable_return
        require(index in range(4) and write == (index < 3), "Unexpected contract boot")
        seconds = stable_return.SECONDS[index]
    if args.probe == "PlotRace":
        import plot_race
        require(index in range(3) and write == (index < 2), "Unexpected plot boot")
        seconds = plot_race.SECONDS[index]
    if args.probe == "Resale":
        import resale
        require(index in range(3) and write == (index < 2), "Unexpected resale boot")
        seconds = resale.SECONDS[index]
    if args.probe == "ReturnWalk":
        import return_walk
        require(index in range(3) and write == (index < 2), "Unexpected return_walk boot")
        seconds = return_walk.SECONDS[index]
    if args.probe == "DoubleStock":
        import double_stock
        require(index in range(3) and write == (index < 2), "Unexpected double_stock boot")
        seconds = double_stock.SECONDS[index]
    if args.probe == "MarkerFit":
        import marker_fit
        require(index in (0,1) and write == (index == 0), "Unexpected marker fit boot")
    if args.probe == "PairRestore":
        import pair_restore
        require((index in range(4) or index in pair_restore.FAULTS) and write == (index < 2), "Unexpected pair_restore boot")
        seconds = pair_restore.SECONDS[index] if index < 4 else 8
    if args.probe == "WriteEdge":
        import write_edge
        require(index in (0, 1, 2, 90, 91) and write == (index < 2) and seconds == 8,
                "Unexpected fault sequence")
    if args.probe == "GraveBridge":
        import grave_bridge
        require(index in range(3) and write==(index<2) and (meta["source"]==grave_bridge.OLD)==(index==0),
                "Unexpected recovery boot")
    if args.probe == "KitBridge":
        import kit_bridge
        require(index in range(4) and write == (index < 3) and
                (meta["source"] == kit_bridge.OLD) == (index == 0), "Unexpected upgrade boot")
    if args.probe in ("EstateBridge", "QuestBridge"):
        import estate_bridge
        allow = 6 if args.probe=="EstateBridge" and args.label=="lw436" else 5
        require(index in range(allow) and write == (index < 3) and native_control == (index in (0, 4)),
                "Unexpected estate boot")
    if getattr(args, "visit_plots", False):
        import home_plots
        require(index in range(3) and write == (index < 2), "Unexpected site review boot")
        seconds = home_plots.SECONDS[index]
    if getattr(args, "visit_community", False):
        import visit_community
        require(index in range(4) and write == (index < 3), "Unexpected community boot")
        seconds = visit_community.seconds[index]
    if party_visit(args):
        import visit_expedition
        require(index in range(3) and write == (index < 2), "Unexpected expedition boot")
        seconds = visit_expedition.seconds[index]
    if getattr(args, "visit_saves", False):
        if close_candidate(args):
            require(index in range(3) and write == (index < 2), "Unexpected staff closure boot")
        elif args.label in ("lw392", "lw396"):
            require(index in range(9) and write == (index < 8), "Unexpected paired-save boot")
        else:
            require(index in range(5) and write == (index < 3), "Unexpected staff-save boot")
        seconds = args.seconds if staff_client(args.label, index) else 8
    env.update(LW_SAVE="1" if write and not automatic else "0", LW_INDEX=str(index), LW_SECONDS=str(seconds))
    import machine
    arch = ("x64" if args.arch == "x86" else "x86") if args.other_reader and index % 2 else args.arch
    machine.select(sys.modules[__name__], meta, arch)
    env["LW_ARCH"] = arch
    require(meta.get("testPolicy") == TEST_POLICY, "Unknown local test policy")
    event = dict(index=index, start=utc(), testPolicy=TEST_POLICY, forceCompile=True, save=write, audited=0, host=[headroom()],
                 arch=arch, exe=meta["exe"], addressLimit=meta["addressLimit"])
    observer = None
    if "nativeGate" in meta:
        import native_reservation
        observer = native_reservation.NativeReader(event, env, write)
    elif args.probe == "Reservations":
        import reservation_fixture
        require(index in (0, 1, 2) and write == (index == 0), "Unexpected reservation boot")
        observer = reservation_fixture.Publications(event, env)
    if "tinkerCatalog" in meta:
        event["batchSurplus"] = 10
    if "firstStep" in meta:
        import population_trial
        observer = population_trial.pin(meta, event, env, seconds)
    elif "umbra" in meta:
        import umbra
        umbra.pin(meta, event, env, seconds)
    if args.turns:
        event.update(observe=env["LW_TURNS"] == "1", share=env["LW_SHARE"] == "1")
    if args.pair_work:
        from work_pair import policy
        flag = policy(vars(args))
        if args.fixed_smelt or args.value_smelt:
            from work_pair import paid_arm
            fixed_paid = getattr(args, "fixed_paid_unit", False)
            paid = fixed_paid or (flag == "paid_unit" and paid_arm(meta, index, write, seconds))
            require(env.get("LW_PAID_UNIT") == str(int(paid)), "Paid unit mode drift")
            if fixed_paid:
                require(flag == "prepared" and env.get("LW_ACCESS") == "1" and
                        seconds == (6 if index == 0 else 480 if write else 8),
                        "Different local demand return")
            event["paid_unit"] = paid
            if getattr(args, "work_first", False):
                require(fixed_paid and env.get("LW_WORK_FIRST") == "1" and env.get("LW_REMNANT") == "1"
                        and env.get("LW_DEFER") == "1", "Work selector mode drift")
                event["work_first"] = True
            if "termsHeld" in meta["ironInputs"]:
                event["termsHeld"] = meta["ironInputs"]["termsHeld"]
        if args.return_window:
            from work_pair import return_arm
            event["ask"] = env["LW_ASK"] == "1"
            event[flag] = return_arm(meta, flag, index, write, seconds)
            require(event["ask"] and flag == ("prepared" if args.prepared_window else "elapsed"),
                    "Different candidate in return window")
            if args.prepared_window:
                event.update(defer=env["LW_DEFER"] == "1", gapCut=int(env["LW_RETURN_CUT"]))
                expected = meta["boots"][2]["book"]["saved"] if event["prepared"] else 0
                require(event["defer"] and event["gapCut"] == expected, "Unexpected economic cutoff")
            if args.fixed_smelt:
                event["remnant"] = env["LW_REMNANT"] == "1"
                require(event["remnant"], "Workshop input choice changed before return")
        else:
            event[flag] = env["LW_" + flag.upper()] == "1"
            if flag == "paid_unit":
                require(all(env.get("LW_" + mode) == "1" for mode in ("ASK", "DEFER", "REMNANT", "ACCESS"))
                        and "LW_RETURN_CUT" not in env, "Different local demand candidate")
                event.update(ask=True, remnant=True, defer=True)
            if args.defer_sale:
                event.update(ask=env["LW_ASK"] == "1", remnant=env["LW_REMNANT"] == "1")
                require(event["ask"] and event["remnant"] and flag == "defer", "Different occupational candidate")
            if args.pack_iron or args.value_smelt:
                event["ask"] = env["LW_ASK"] == "1"
                require(event["ask"] and flag == ("lots" if args.pack_iron else "remnant"),
                        "The iron comparison requires the same ask on both paths")
        if args.revisit_pair:
            require(flag == "revisit" and env["LW_OUTLET"] == "1", "First visit policy changed")
            event["outlet"] = True
        event["workSeconds"] = seconds
    if args.tool_access:
        event["access"] = env["LW_ACCESS"] == "1"
    console = stage / "Data/Logs/Console.log"
    meta["boots"].append(event)
    client = None
    if args.probe in ("Visit","Voices"):
        import viewer
        if (staff_client(args.label, index) if getattr(args, "visit_saves", False) else
                index < 2 and (not (viewer_once(args) or shopper) or index == 1)):
            client = viewer.Client(sys.modules[__name__], event)
    available(port)
    action = "client visit" if client else "save" if write else "read"
    if linked_visit(args) and automatic:
        action = "connected save"
    elif automatic:
        action = ("directed timer callbacks" if args.probe in ("SaveTown","SavePhase","Wave") and
                  args.label != "lw431" else "wait for configured timer")
    print("Starting", args.world, index, action, flush=True)
    start = time.monotonic()
    awake = awake_ms()
    watch = []
    with safe(stage / "console.txt").open("wb") as log:
        original = affinity()
        try:
            set_local(sum(1 << i for i in meta["logical"]))
            flags = ["-service", "-nocache"] + (["-profile"] if args.profile else [])
            gate = "nativeGate" in meta and observer.owner
            spawn = observer.spawn if gate else subprocess.Popen
            proc = spawn([str(stage / "ConficturaServer.exe"), *flags],
                         cwd=stage, env=env, stdin=subprocess.DEVNULL, stdout=log,
                         stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        finally:
            set_local(original)
        seats = None
        try:
            if args.probe == "Wave" and automatic:
                import peer_visit
                seats = peer_visit.Wave(sys.modules[__name__], proc, folder, dict(env), event)
            if gate:
                observer.start(sys.modules[__name__], folder, meta)
            check = 0
            ready = None
            extended = args.probe in ("Wave","Onward") or linked_visit(args) or (args.probe == "SaveTown" and args.label in ("lw430","lw431"))
            if extended:
                import wide_world
                event["commitSamples"] = []
                next_memory = 0
            while proc.poll() is None:
                now = time.monotonic()
                require(ready is not None or now - start < 150, "No initial service response")
                if seats:
                    seats.observe()
                if client:
                    client.observe()
                if extended and now >= next_memory:
                    footprint = wide_world.sample(proc)
                    if footprint is not None:
                        event["commitSamples"].append(footprint)
                    next_memory = now + (1.0 if args.label == "lw431" else 0.5)
                if now >= check:
                    space()
                    event["host"].append(headroom())
                    rows = samples(folder, meta, event, observer)
                    elapsed = awake_ms()
                    watch.append([round(1000*(now-start)), elapsed-awake if None not in (elapsed, awake) else None,
                                  rows[-1]["ms"] if rows else None])
                    if rows:
                        if not ready:
                            ready = now
                            event["startupSeconds"] = round(now-start, 3)
                        require(now - ready < rows[-1]["ms"]/1000 + 20, "No service pulse")
                        if rows[-1]["kind"] not in ("end", "saved"):
                            audit(proc.pid, port, True)
                            event["audited"] += 1
                            if client and not client.process:
                                client.start(env, meta)
                                if args.probe == "Voices" and not shopper:
                                    voice_visit = speech_driver(args)
                                    seats = voice_visit.Hearing(sys.modules[__name__], proc, folder, env, event)
                        else:
                            audit(proc.pid, port, False)
                    else:
                        audit(proc.pid, port, False)
                    check = now + (3 if ready else 0.8)
                time.sleep(0.1)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(15)
                event["forced"] = True
            event.update(exit=proc.returncode, end=utc())
            if args.probe == "Wave":
                import client_load
                if seats:
                    seats.finish()
                client_load.retain(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "Openings":
                import opening_trial
                opening_trial.collect(sys.modules[__name__], folder, event)
            if args.probe == "Supplies":
                import supply_terms
                supply_terms.collect(sys.modules[__name__], folder, event)
            if args.probe == "ToolReturn":
                import tool_return
                tool_return.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "PlotRace":
                plot_race.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "Resale":
                resale.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "ReturnWalk":
                return_walk.collect(sys.modules[__name__], event, folder)
            if args.probe == "KitBridge":
                kit_bridge.collect(sys.modules[__name__], event, folder)
            if args.probe in ("SaveTown", "SavePhase"):
                save_town = save_series_probe(args.probe)
                if args.probe == "SaveTown" and args.label in ("lw427","lw428","lw430","lw431"):
                    import crowd
                    crowd.collect(sys.modules[__name__], event, folder)
                    if args.label in ("lw430","lw431"):
                        import wide_world
                        wide_world.collect(sys.modules[__name__], event, folder)
                    if args.label == "lw431":
                        import sustained
                        sustained.collect(sys.modules[__name__], event, folder)
                else:
                    save_town.collect(sys.modules[__name__], event, folder)
            if args.probe == "LoopTown":
                import loop_town
                loop_town.collect(sys.modules[__name__], event, folder)
            if args.probe == "StreetMemory":
                path = safe(folder / "streets.tsv")
                if path.is_file() and 0 < path.stat().st_size < 4096:
                    raw = path.read_text("utf-8-sig")
                    if raw.endswith("\n") and all(re.fullmatch(
                            r"(?:scan|path|weak|turn|done|closed|failed)(?:\t[-A-Za-z0-9_]{1,32}){1,12}", line)
                            for line in raw.splitlines()):
                        event["streets"] = raw.splitlines()
            if args.probe == "KitTown":
                path = safe(folder / "kits.tsv")
                if path.is_file() and 0 < path.stat().st_size < MiB:
                    raw = path.read_text("utf-8-sig")
                    event["kits"] = [line for line in raw.splitlines() if re.fullmatch(
                        r"(?:person|item|metal|equipped|spent|start|finish|failed)(?:\t[-A-Za-z0-9_]{0,60}){1,16}", line)]
                    if not raw.endswith("\n") or event["kits"] != raw.splitlines():
                        event["badKits"] = True
            if args.probe == "RaceBodies":
                import race_bodies
                race_bodies.collect(sys.modules[__name__], event, folder)
            if args.probe == "GhostRoad":
                import ghost_road
                ghost_road.collect(sys.modules[__name__], event, folder)
            if args.probe == "GraveBridge":
                import grave_bridge
                grave_bridge.collect(sys.modules[__name__], event, folder)
            if args.probe == "DoubleStock":
                double_stock.collect(sys.modules[__name__], event, folder, args.label)
            if args.probe == "MarkerFit":
                marker_fit.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "PairRestore":
                pair_restore.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "WriteEdge":
                write_edge.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "EstateBridge":
                estate_bridge.collect(sys.modules[__name__], event, folder)
                if args.label in ("lw377","lw436"):
                    import original_estate
                    original_estate.retain(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "QuestBridge":
                estate_bridge.collect(sys.modules[__name__], event, folder, quest=True)
                event["watchMs"] = watch
            if args.probe == "RetreatTown":
                import retreat_trial
                retreat_trial.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "RoleStudy":
                import role_study
                role_study.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "LootTown":
                import loot_trial
                loot_trial.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if args.probe == "StableReturn":
                stable_return.collect(sys.modules[__name__], event, folder)
                event["watchMs"] = watch
            if "umbra" in meta or "firstStep" in meta:
                import umbra
                umbra.retain(sys.modules[__name__], event, folder)
                if "firstStep" in meta:
                    observer.collect(sys.modules[__name__], folder)
                event["watchMs"] = watch
                event["cuts"] = cuts_only(console.read_text("utf-8-sig", errors="replace")) if console.exists() else []
            if gate:
                observer.collect(folder)
                native_reservation.collect_cut(event, folder)
            if event.get("forced") or args.probe in ("Terrain", "CounterSale", "Reservations"):
                event["watchMs"] = watch
                event["cuts"] = cuts_only(console.read_text("utf-8-sig", errors="replace")) if console.exists() else []
            if args.probe == "Terrain":
                import terrain
                terrain.collect(sys.modules[__name__], event, folder)
            if args.probe == "CounterSale":
                import counter_sale
                counter_sale.collect(sys.modules[__name__], event, folder)
                if args.queue_audit:
                    import queue_audit
                    queue_audit.collect(sys.modules[__name__], event, folder, intervals=True)
            if client:
                client.finish()
            if args.probe == "Voices":
                voice_visit = speech_driver(args)
                if seats:
                    seats.finish()
                voice_visit.collect(sys.modules[__name__], event, folder)
            if args.probe == "Visit":
                if party_visit(args):
                    import visit_expedition
                    visit_expedition.collect(sys.modules[__name__], event, folder, getattr(args, "visit_recovery", False))
                if getattr(args, "visit_community", False):
                    visit_community.collect(sys.modules[__name__], event, folder)
                if getattr(args, "visit_plots", False):
                    home_plots.collect(sys.modules[__name__], event, folder)
                if getattr(args, "visit_hire", False):
                    import visit_hire
                    visit_hire.collect(sys.modules[__name__], event, folder)
                if getattr(args, "visit_music", False):
                    import visit_music
                    visit_music.collect(sys.modules[__name__], event, folder)
                if getattr(args, "visit_doubles", False):
                    import visit_doubles
                    visit_doubles.collect(sys.modules[__name__], event, folder)
                if getattr(args, "visit_aid", False):
                    import visit_aid
                    visit_aid.collect(sys.modules[__name__], event, folder)
                if getattr(args, "visit_stations", False):
                    import visit_stations
                    visit_stations.collect(sys.modules[__name__], event, folder)
                if getattr(args, "visit_saves", False):
                    import visit_saves
                    if close_candidate(args):
                        import visit_close
                        visit_close.collect(sys.modules[__name__], event, folder)
                    else:
                        visit_saves.collect(sys.modules[__name__], event, folder)
                if getattr(args, "visit_desk", False):
                    import visit_desk
                    visit_desk.collect(sys.modules[__name__], event, folder)
                viewer.collect(sys.modules[__name__], event)
                if viewer_once(args) or getattr(args, "visit_hire", False) or getattr(args, "visit_watch", False):
                    import umbra
                    umbra.retain(sys.modules[__name__], event, folder)
                    event["watchMs"] = watch
            if args.probe == "Cadence":
                import cadence
                cadence.collect(sys.modules[__name__], event, folder)
            if args.probe == "Contracts":
                import contracts
                contracts.collect(sys.modules[__name__], event, folder)
            if args.probe == "ContractSave":
                import contracts
                contracts.cold(sys.modules[__name__], event, folder)
            if args.probe == "Leases" and (folder / "leases.tsv").exists():
                data = safe(folder / "leases.tsv").read_text("utf-8-sig").splitlines()
                require(0 < len(data) < 3000 and all(re.fullmatch(
                    r"(?:edge|frame|control|mark)(?:\t[-a-zA-Z0-9]+)+", s) for s in data), "Lease rows")
                event["leases"] = data
            if args.probe == "Passing" and (folder / "passing.tsv").exists():
                data = safe(folder / "passing.tsv").read_text("utf-8-sig").splitlines()
                require(0 < len(data) < 1500 and all(re.fullmatch(
                    r"(?:route|native|act|read|control)(?:\t[-a-zA-Z0-9]+)+", s) for s in data), "Passing rows")
                event["passing"] = data
            if args.probe == "Dispatch" or args.drain:
                interim(event, folder)
            if args.probe == "Town":
                town_observations(event, folder)
                if "workBoundary" in meta:
                    import work_boundary
                    try:
                        work_boundary.receipt(event, safe(folder / "work-boundary.tsv"))
                    except (OSError, UnicodeError, RuntimeError):
                        event["damagedBoundary"] = True
                if "timerDelay" in meta:
                    import timer_delay
                    timer_delay.collect(sys.modules[__name__], event, folder)
                if args.queue_audit:
                    import queue_audit
                    queue_audit.collect(sys.modules[__name__], event, folder)
                    clocks = {int(v[3]) for v in (s.split("\t") for s in event.get("town", [])) if v[1] == "flush"}
                    if clocks:
                        require(len(clocks) == 1, "Town clock drift")
                        event["timerHz"] = clocks.pop()
            if args.probe == "Scale":
                import capacity
                capacity.collect(sys.modules[__name__], event, folder)
                if args.claim_audit:
                    import claim_audit
                    claim_audit.collect(sys.modules[__name__], event, folder)
                if args.queue_audit:
                    import queue_audit
                    queue_audit.collect(sys.modules[__name__], event, folder)
                if args.color_audit:
                    import color_audit
                    color_audit.collect(sys.modules[__name__], event, folder)
                if args.turns:
                    import turns
                    turns.collect(sys.modules[__name__], event, folder)
            if args.checkout and (folder / "checkout.tsv").exists():
                data = (folder / "checkout.tsv").read_text().splitlines()
                require(all(re.fullmatch(r"(pulse|buy)(\t[a-zA-Z0-9_-]+)+", r) for r in data), "Cost record")
                event["checkout"] = data
            if args.probe == "Recovery" and (folder / "recovery.tsv").exists():
                event["observations"] = (folder / "recovery.tsv").read_text().splitlines()
            if args.probe == "SmithCarry" and (folder / "smith-carry.tsv").is_file():
                import smith_source
                smith_source.retain(sys.modules[__name__], event, folder)
            if args.probe == "SmithCarry" and (folder / "smith-refusal.txt").is_file():
                note = safe(folder / "smith-refusal.txt").read_text("utf-8-sig")
                if re.fullmatch(r"[a-zA-Z ]{1,50}", note):
                    event["smithRefusal"] = note
    available(port)
    if console.exists():
        # Main.FileLogger uses FileMode.Create for each service boot.
        part = console.read_bytes()
        if args.probe in ("Onward", "Voices"):
            event["shutdownMarks"] = shutdown_marks(part)
        # Only phase names and numbers. Never retain connection summaries or messages.
        event["stalls"] = re.findall(r"STALL: ([a-zA-Z.]+) took ([0-9.,]+)s \(saving=(True|False)",
                                    part.decode("utf8", errors="replace"))
        event["strategies"] = re.findall(r"Core: Using (standard|dual|parallel|dynamic) save strategy",
                                        part.decode("utf8", errors="replace"))
    if (folder / "environment.tsv").exists():
        observed = (folder / "environment.tsv").read_text().split("\t")
        require(len(observed) == 7 and all(x.isdecimal() for x in observed[:6])
                and observed[6] == ("absent" if native_control else "True"), "Environment record")
        event["environment"] = observed
        print("Core/CLR/affinity/endpoints/accounts/clients/registry", observed, flush=True)
    rows = samples(folder, meta, event, observer, True)
    event["rows"] = rows
    if "timerDelay" in meta:
        import timer_delay
        edge = "workBoundary" in meta and event["workSeconds"] == 480
        event["timingProof"] = timer_delay.verify(event, True, before_dequeue=edge)
    if "workBoundary" in meta:
        import work_boundary
        event["workProof"] = work_boundary.verify(event)
    if gate:
        observer.confirm(folder)
        write = event["save"]
    require((folder / "runtime.tsv").is_file(), "Runtime did not reach startup")
    settings.collect(sys.modules[__name__], meta, event, folder)
    if getattr(args, "visit_saves", False):
        import visit_saves
        visit_saves.driver(args.label).seal(sys.modules[__name__], event, index)
    elif getattr(args, "visit_watch", False):
        import watch_britain
        watch_britain.seal(sys.modules[__name__], event, folder)
    elif linked_visit(args):
        import visit_linked
        visit_linked.seal(sys.modules[__name__], event, index)
    elif args.probe == "Visit":
        viewer.seal(sys.modules[__name__], event, index, tailor=getattr(args, "visit_tailor", False),
                    display=getattr(args, "visit_display", False) or getattr(args, "visit_music", False) or getattr(args, "visit_stations", False),
                    doubles=getattr(args, "visit_doubles", False) or bool(getattr(args, "visit_aid", False)),
                    care=getattr(args, "visit_care", False),
                    community=getattr(args, "visit_community", False), plots=getattr(args, "visit_plots", False))
    machine.verify(sys.modules[__name__], event, meta)
    if args.probe == "WriteEdge" and index == 1:
        write_edge.rejected(sys.modules[__name__], meta, folder)
        return
    if args.probe == "Voices":
        voice_visit.seal(sys.modules[__name__], meta, event)
    elif client and not getattr(args, "visit_saves", False):
        require(event["client"]["established"] and any(r.startswith("login\t") for r in event.get("visit", []))
                and any(r.startswith("disconnect\t") for r in event["visit"]) and rows[-1]["clients"] == 0,
                "Incomplete normal visit")
    if args.probe == "Scale":
        capacity.check(sys.modules[__name__], args, event)
        if args.turns:
            turns.check(sys.modules[__name__], event)
    if args.checkout:
        totals = [r.split("\t") for r in event["checkout"] if r.startswith("pulse\t")]
        require(len(totals) == len(rows) and all(x[3] == "0" for x in totals) and
                sum(int(x[4]) + 1 for x in totals) == len(event["checkout"]), "Incomplete cost data")
    if args.probe == "NativeMarket":
        data = (folder / "public.tsv").read_text().splitlines()
        require(all(re.fullmatch(r"(open|close)\t(shop|stock|end)(\t[A-Za-z0-9_-]+)+", line) for line in data),
                "Only typed shop and stock evidence")
        for moment in ("open", "close"):
            block = [line.split("\t") for line in data if line.startswith(moment + "\t")]
            require(len(block) > 1 and block[-1][1] == "end" and int(block[-1][2]) == len(block)-1,
                    "Incomplete public census")
        event["market"] = data
        gaps = list(map(int, (folder / "gaps.tsv").read_text().splitlines()))
        require(len(gaps) > 2 and min(gaps) >= 0, "No server gaps")
        event["frequency"], event["ticks"] = gaps[0], gaps[1:]
    if args.profile:
        timers = []
        unknown = 0
        for line in (folder / "timers.tsv").read_text().splitlines():
            name, count, peak, total = line.split("\t")
            if not re.fullmatch(r"(?:Delay(?:StateCall|CallTimer)\[)?(?:Server|LW)\.[\w.+<>\x60\[\]]+", name):
                unknown += 1
                name = "unclassified"
            timers.append([name, int(count), int(peak), int(total)])
        event["timers"] = sorted(timers, key=lambda row: -row[2])
        event["unknownTimers"] = unknown
    if args.prepare_gardens:
        size, ticks = map(int, (folder / "gardens.tsv").read_text().split("\t"))
        event["preparation"] = dict(ilBytes=size, ticks=ticks)
    if args.probe == "SmithCarry":
        import smith_source
        smith_source.capture(sys.modules[__name__], meta, event, folder, write)
    if args.probe == "ToolCarry":
        import matched
        data = safe(folder / "tool-carry.tsv").read_text("utf-8-sig").splitlines()
        require([s.split("\t")[0] for s in data] == ["started", "end"] + (["saved"] if write else []) and
                all(re.fullmatch(r"(?:started|end|saved)(?:\t[0-9]{1,19}){43}", s) for s in data), "Tool cuts")
        event["toolCarry"] = data
        first = meta["boots"][0]["toolCarry"][0].split("\t")[1:]
        require(all(line.split("\t")[1:] == first for line in data), "Tool custody changed")
        observed = list(map(int, first))
        require(len(set(observed[:5] + [observed[7], observed[11], observed[27], observed[35]])) == 9 and
                observed[5:7] == [1010, 990] and observed[9:11] == [10, 10] and observed[12] == 51 and
                observed[8] <= observed[13] <= observed[14] <= observed[15] and observed[16:19] == [20, 5, 0] and
                observed[19] == observed[7] and observed[20:22] == [4, 4] and observed[23:27] == [0, 4, 0, 0] and
                observed[28:30] == [1, 2] and observed[31:35] == [8, 10, 31, 0xB61] and
                observed[36:38] == [1, 2] and observed[39:43] == [4, 6, 33, 0xB61], "Incomplete tool custody")
        files = {str(path): digest for path, digest in matched.stage_files(sys.modules[__name__]).items()}
        require(files and files == meta.setdefault("retainedFiles", files), "Native pair changed")
    if args.probe == "PaidCarry":
        data = safe(folder / "paid-carry.tsv").read_text("utf-8-sig").splitlines()
        require(len(data) == (9 if write else 6) and all(re.fullmatch(
            r"(?:started|end|saved)\t(?:loss|spent|interruption)(?:\t[0-9]{1,19}){16}\t-2\t(?:True|False)\tTrue\tTrue",
            line) for line in data), "Incomplete residual cost cut")
        event["paidCarry"] = data
        first = [line.partition("\t")[2] for line in meta["boots"][0]["paidCarry"][:3]]
        require(all(line.partition("\t")[2] == first[i % 3] for i, line in enumerate(data)),
                "Paid stock differs across cuts")
    if args.probe == "IronSave":
        data = safe(folder / "iron-save.tsv").read_text("utf-8-sig").splitlines()
        require(len(data) == (2 if index == 2 else 3) and all(re.fullmatch(
            r"(?:started|end|saved)(?:\t[0-9]+){15}", line) for line in data), "Iron save evidence")
        event["ironSave"] = data
        roles = safe(folder / "role-save.tsv").read_text("utf-8-sig").splitlines()
        require(len(roles) == (2 if index == 2 else 3) and all(re.fullmatch(
            r"(?:started|end|saved)(?:\t[0-9]{1,19}){13}\t[A-F0-9]{64}", line) for line in roles), "Role save evidence")
        event["roleSave"] = roles
        if index == 0:
            legacy = safe(folder / "legacy-role.tsv").read_text("utf-8-sig").strip()
            require(bool(re.fullmatch(r"[0-9]+\t[0-9]+\t[0-9]+\t[A-F0-9]{64}", legacy)), "Role import evidence")
            event["legacyRole"] = legacy
        before = meta["boots"][0]["roleSave"][0].partition("\t")[2]
        require(all(line.partition("\t")[2] == before for line in roles), "Saved role terms or goods changed")
        balance = safe(folder / "order-save.tsv").read_text("utf-8-sig").splitlines()
        require(len(balance) == len(roles) and all(re.fullmatch(
            r"(?:started|end|saved)\t0\t1\t2\t2\t[A-F0-9]{64}", line) for line in balance), "Order balances")
        event["orderSave"] = balance
        if index == 0:
            mixed = safe(folder / "tool-mix.tsv").read_text("utf-8-sig").strip()
            limits = safe(folder / "tool-limits.tsv").read_text("utf-8-sig").strip()
            require(re.fullmatch(r"(?:[0-9]{1,10}\t){3}2\t4\t0\t0\t1\t3\t2", mixed) and
                    limits in ("3\t5", "4\t5"), "Tool mix and invalid save limits")
            event.update(toolMix=mixed, toolLimits=limits)
        first = meta["boots"][0]["orderSave"][0].partition("\t")[2]
        require(all(line.partition("\t")[2] == first for line in balance), "Changed saved purchase limits")
    if args.probe == "PriceCases":
        import price_cases
        event["tools"] = price_cases.collect(safe(folder / "tools.tsv"))
    if args.probe == "PilotCases":
        import pilot_cases
        event["goods"] = pilot_cases.collect(safe(folder / "goods.tsv"))
        bids = safe(folder / "bids.tsv").read_text("utf-8-sig").splitlines()
        require(len(bids) == 6 and all(re.fullmatch(r"[0-9]+\t[A-Za-z]+(?:\t[0-9]{1,10}){12}", row)
                                        for row in bids), "Common buyer receipts")
        event["bids"] = bids
    if args.probe == "OrderCases":
        import order_cases
        event["orders"] = order_cases.collect(safe(folder / "orders.tsv"))
    if args.probe == "ServiceCases":
        import service_cases
        event["service"] = service_cases.collect(safe(folder / "service.tsv"))
    if args.probe == "CounterOrders":
        import counter_orders
        event["supplier"] = counter_orders.collect(safe(folder / "supplier.tsv"), index)
    if args.probe == "CatalogCases":
        data = safe(folder / "catalog.tsv").read_text("utf-8-sig").splitlines()
        require(len(data) == 16 and all(re.fullmatch(
            r"(?:legacy|checks|round)\t(?:Blacksmith|IronWorker|Miner|Weaponsmith|Armorer)(?:\t[0-9]+){2,5}", x)
            for x in data[:-1]) and re.fullmatch(r"done\t[0-9]+\t35", data[-1]), "Catalog case evidence")
        event["catalog"] = data
        order = safe(folder / "catalog-order.tsv").read_text("utf-8-sig").splitlines()
        require(len(order) == 8 and all(re.fullmatch(
            r"(?:Blacksmith|IronWorker|Miner|Weaponsmith|Armorer)\tSB[A-Za-z]+\t(?:Pickaxe|Tongs|WoodenKiteShield)"
            r"(?:\t[0-9]+){8}", row) for row in order), "Ordered legacy shelf evidence")
        event["catalogOrder"] = order
        refill = safe(folder / "refill.tsv").read_text("utf-8-sig").split("\t")
        require(len(refill) == 8 and all(re.fullmatch(r"[0-9]+", n) for n in refill), "Refill controls")
        event["refill"] = list(map(int, refill))
        event["packet"] = safe(folder / "sell-packet.tsv").read_text("utf-8-sig").splitlines()
        require(event["packet"] == ["9\t9\t3\t2\t2\t2"], "Classic sale quantities")
        order = safe(folder / "iron-order.tsv").read_text("utf-8-sig").splitlines()
        names = "control legacy bounded competing retail selected due checks".split()
        require([line.split("\t", 1)[0] for line in order] == names and
                order[1] == "legacy\t10\t16" and all(re.fullmatch(
                    r"[a-z]+(?:\t[0-9]+){1,6}", line) for line in order), "Iron order evidence")
        event["ironOrder"] = order
        room = safe(folder / "payout.tsv").read_text("utf-8-sig").splitlines()
        require(len(room) == 4 and all(re.fullmatch(r"[0-3](?:\t[0-9]+){6}", line) for line in room),
                "Payout evidence")
        event["payout"] = room
        nested = safe(folder / "nested.tsv").read_text("utf-8-sig").splitlines()
        require(len(nested) == 7 and all(re.fullmatch(r"[0-6](?:\t[0-9]+){8}", line) for line in nested),
                "Nested payout evidence")
        event["nested"] = nested
        reply = safe(folder / "reply.tsv").read_text("utf-8-sig").splitlines()
        require(reply == ["2\t1\t1\t1\t1"], "Selected items changed")
        event["reply"] = reply
        choices = safe(folder / "choices.tsv").read_text("utf-8-sig").splitlines()
        require(len(choices) == 4 and all(re.fullmatch(r"[0-3](?:\t[0-9]{1,10}){15}", row)
                                          for row in choices), "Physical pick selections")
        event["choices"] = choices
    if args.probe == "Gardens":
        data = (folder / "plots.tsv").read_text().splitlines()
        require(len(data) == 4 and all(re.fullmatch(r"-?\d+(\t\d+){3}\t[A-F0-9]{64}", row)
                                       for row in data), "Plot evidence")
        event["plantings"] = [dict(seed=int(seed), count=int(count), next=int(after),
                                   ticks=int(ticks), digest=digest)
                              for seed, count, after, ticks, digest in (row.split("\t") for row in data)]
        if index:
            require(event["plantings"][0]["digest"] == meta["boots"][0]["plantings"][-1]["digest"],
                    "Crop mismatch after load")
    if args.probe == "Bags":
        data = (folder / "bags.tsv").read_text().splitlines()
        require(len(data) == 192 and all(re.fullmatch(r"(\d+\t){4}-?\d+\t(True|False)\t[a-zA-Z]+(\t-?\d+){5}", row)
                                         for row in data), "Bag evidence")
        event["bags"] = data
    if args.probe == "Legacy":
        import legacy_seed
        legacy_seed.observe(sys.modules[__name__], folder, event)
        if args.label == "lw456":
            import legacy_rights
            legacy_rights.observe(sys.modules[__name__], folder, event)
    if args.probe == "Progression":
        data = safe(folder / "progression.tsv").read_text("utf-8-sig").splitlines()
        require(50 <= len(data) <= 4400 and all(re.fullmatch(
            r"(?:matrix|attempt|gain|lesson|scroll|record|skills|admit|rejected|rate|birth|edge)(?:\t[-a-zA-Z0-9;,]+)+", s)
            for s in data), "Progression evidence")
        event["progression"] = data
    if args.probe == "Practice":
        data = safe(folder / "practice.tsv").read_text("utf-8-sig").splitlines()
        require(5 <= len(data) <= 200 and all(re.fullmatch(
            r"(?:attempt|body|use|check|stable)(?:\t[-a-zA-Z0-9]+)+", s) for s in data), "Practice evidence")
        event["practice"] = data
    if args.probe == "Census":
        data = safe(folder / "census.tsv").read_text("utf-8-sig").splitlines()
        require(1 <= len(data) <= 150 and all(re.fullmatch(
            r"(?:begin|done|person|sample)(?:\t[-a-zA-Z0-9]+)+", s) for s in data), "Census evidence")
        event["census"] = data
    if args.probe in ("Progression", "Visit", "Census") and not linked_visit(args):
        data = safe(folder / "property.tsv").read_text("utf-8-sig").splitlines()
        require(1 <= len(data) <= 10000 and all(re.fullmatch(
            r"(?:bank|child|add|remove)(?:\t[-a-zA-Z0-9_.]+)+", s) for s in data), "Property evidence")
        event["property"] = data
    if args.probe == "Passing":
        require(event.get("passing") and event["passing"][-1].split("\t")[2] ==
                ("saved" if write else "end"), "Incomplete passage observation")
    if args.probe == "Leases":
        require(event.get("leases") and event["leases"][-1].split("\t")[2] ==
                ("saved" if write else "end"), "Incomplete lease observation")
    if args.probe == "Regeneration":
        data = safe(folder / "regeneration.tsv").read_text("utf-8-sig").splitlines()
        require(55 < len(data) < 500 and all(re.fullmatch(
            r"(?:rate|state|resume|when|done)(?:\t[-a-zA-Z0-9]+)+", s) for s in data) and
            data[-1] == "done\t5\t5", "Regeneration evidence")
        event["regeneration"] = data
    if args.probe == "Reserve":
        data = safe(folder / "reserve.tsv").read_text("utf-8-sig").splitlines()
        require(7104 < len(data) < 8000 and all(re.fullmatch(
            r"(?:region|area|test|plot|footprint|cost)(?:\t[-a-zA-Z0-9 ']+)+", x) for x in data),
            "Sterile geography evidence")
        event["reserve"] = data
    if args.probe == "VendorCensus":
        import vendor_census
        vendor_census.collect(event, safe(folder / "vendors.tsv"))
    if args.probe == "CatalogPair":
        import catalog_pair
        catalog_pair.collect(sys.modules[__name__], event, folder)
    if args.probe == "Districts":
        data = safe(folder / "districts.tsv").read_text("utf-8-sig").splitlines()
        require(0 < len(data) <= 205 and all(re.fullmatch(
            r"\d+\t(?:start|survey|walk|skip|end)(?:\t[-a-zA-Z0-9]+)+", x) for x in data),
            "District observations")
        event["districts"] = data
        require(len(data) == 205 and data[-1].startswith("34\tend\tTrue\t4\t"), "Incomplete district survey")
    if args.probe == "Terrain":
        data = event["terrain"]
        require(len(data) == 6511 and not event["terrainRejected"] and
                data[-1].startswith("end\t35\t0\t"), "Incomplete terrain survey")
    if args.probe == "CounterSale":
        from market_window import manual_cut
        require(event["counter"] and not event["badCounter"] and manual_cut(event) and
                all(str(key)+"\tcut\tend\t"+str(index) in event["counter"] for key in (63821, 64983)),
                "Unconfirmed counter cut")
        if args.queue_audit:
            import check_queue_audit
            require(__debug__, "Timer checks need assertions")
            check_queue_audit.reconstruct(event, True)
    if args.probe == "Dressings":
        data = (folder / "dressings.tsv").read_text().splitlines()
        require(len(data) == 6 and all(re.fullmatch(r"[0-5]\t(?:Enhanced)?Bandage(?:\t\d+){9}(?:\t(?:True|False)){2}",
                                                    row) for row in data), "Dressing evidence")
        event["dressings"] = data
    if args.probe == "Town":
        expected = 0 if event.get("mixedTown") and index == 0 else args.people
        require(event.get("town") and event["town"][-1].endswith("\tTrue") and
                rows[-1]["residents"] == rows[-1]["bodies"] == expected, "Unfinished census")
        flushes = [r.split("\t") for r in event["town"] if r.split("\t")[1] == "flush"]
        require(sum(int(r[4]) for r in flushes) == len(event["ticks"]) and
                all(r[2] == "0" for r in flushes), "Dropped measurements")
        if args.queue_audit:
            import check_queue_audit
            require(__debug__ and event.get("timerHz"), "Missing Town dispatch clock")
            check_queue_audit.reconstruct(event, True)
    if args.probe == "Recovery":
        require(event.get("observations") and event["observations"][-1].startswith("summary\t"),
                "Missing independent injury census")
    if args.drain:
        require(not event.get("badDrain") and event.get("drain"), "Incomplete queue observation")
    if args.probe == "Dispatch":
        observations = event.get("dispatch", [])
        require(not event.get("badDispatch") and observations and
                re.fullmatch(r"summary\t18\t\d+\t0\t\d+", observations[-1]),
                "Controller trace missing or dropped")
    if args.probe == "Books":
        observed = (folder / "books.tsv").read_text().splitlines()
        require(observed and all(re.fullmatch(r"(open|later|snapshot)(\t-?\d+){3}(\t(True|False)){3}(\t-?\d+){5}",
                                              row) for row in observed), "Catalogue evidence format")
        event["books"] = observed
    marker = "rejected" if gate and observer.invalid else "done"
    require((folder / marker).exists() and (folder / marker).read_text() == "shutdown"
            and event["audited"] and rows[0]["kind"] == "started"
            and rows[-1]["kind"] == ("saved" if write and not automatic else "end"),
            "Incomplete boot or listener evidence")
    if args.probe == "Town":
        from market_window import manual_cut
        require(manual_cut(event), "Unreconciled Town save or rotation")
    if automatic:
        require(write and not (folder / "save.tsv").exists(), "Unexpected manual cut")
        if args.probe in ("SaveTown", "SavePhase"):
            save_town.archive(sys.modules[__name__], meta, event)
        elif args.probe == "Wave":
            event["pair"] = verify_pair()
            if not native_control:
                event["previous"] = verify_pair(True)
        elif linked_visit(args):
            event.update(pair=verify_pair(), previous=verify_pair(True))
        else:
            cadence.archive(sys.modules[__name__], meta, event)
    elif write:
        pause, drain, freq = map(int, (folder / "save.tsv").read_text().split())
        event.update(pauseMs=round(1000*pause/freq, 4), drainMs=round(1000*drain/freq, 4), pair=verify_pair())
        if meta.get("manualWriter"):
            from check_machine import published
            report = safe(folder / "writer.tsv").read_text("utf-8-sig")
            require(not args.twice and re.fullmatch(r"[0-9]{1,19}(?:\t[0-9]{1,19}){3}", report),
                    "Missing writer observation")
            event["publication"] = dict(zip(("sequence", "people", "captureUs", "writerUs"),
                                            map(int, report.split("\t"))))
            require(published(event), "Writer sequence or clock mismatch")
        if args.twice:
            pause, drain, freq = map(int, (folder / "second.tsv").read_text().split())
            require(event["pair"]["sequence"] == 2 and len(event["strategies"]) == 2, "Second save not confirmed")
            event.update(secondPause=round(1000*pause/freq, 4), secondDrain=round(1000*drain/freq, 4))
    if args.ore_banks:
        import ore_banks
        ore_banks.witness(sys.modules[__name__], event)
        if args.revisit_pair:
            from work_pair import visit_mode
            require(visit_mode(event, True), "Changed personal visit arm")
        if args.iron_ask:
            from iron_ask import observed
            require(observed(event, True), "Personal ask mode changed or incomplete")
        if args.pack_iron:
            import iron_lots
            require(iron_lots.observed(event, True), "Changed packing mode or invalid decision witness")
        if args.value_smelt or args.fixed_smelt:
            import iron_inputs
            require(iron_inputs.observed(event, True), "Changed or incomplete workshop input mode")
        if args.defer_sale or args.prepared_window or args.paid_unit or "umbra" in meta:
            import delivery
            require(delivery.observed(event, True), "Changed work choice or incomplete delivery evidence")
        if args.prepared_window or "umbra" in meta:
            import cold_gap
            require(cold_gap.observed(event, True), "Incomplete preparation or inventory witness")
            if args.work_first:
                import work_first_town
                require(work_first_town.observed(event, True), "Unwitnessed work selector")
        from work_window import capture, records_tickets
        if (records_tickets(vars(args)) or "umbra" in meta) and write:
            if event.get("mixedTown"):
                from mixed_town import capture
            capture(sys.modules[__name__], event)
    if "firstStep" in meta and write:
        from mixed_town import capture
        capture(sys.modules[__name__], event)
    if args.links:
        import boundaries
        headroom()
        boundaries.compare_links(sys.modules[__name__], folder, event)
        if index:
            event["expiry"] = boundaries.expiry(sys.modules[__name__], safe(stage / "_lw0"), folder)
            print("Pre/post-write membership", event["expiry"], flush=True)
    if args.origins:
        import custody
        headroom()
        check = custody.compare(sys.modules[__name__], folder, folder, True)
        event["origins"] = check
        require(all(check["after"][k] == rows[0][k] for k in ("mobiles", "items")),
                "Early custody capture mismatch")
        print("Indexed and started", index, dict(check["counts"]), flush=True)
    if args.custody and index:
        import custody
        headroom()
        old = safe(stage / ("_lw" + str(index-1)))
        audit_result = custody.compare(sys.modules[__name__], old, folder)
        event["custody"] = audit_result
        for mark, observation in (("before", meta["boots"][index-1]["rows"][-1]), ("after", rows[0])):
            require(all(audit_result[mark][k] == observation[k] for k in ("mobiles", "items")),
                    "Mismatched custody capture")
        print("Custody boundary", index, dict(audit_result["counts"]),
              dict(audit_result["protectedChanges"]), flush=True)
    if args.probe == "ToolReturn":
        tool_return.verify(event, meta["boots"][index-1] if index else None)
    if args.probe == "RetreatTown":
        retreat_trial.verify(meta)
    if args.probe == "RoleStudy":
        role_study.verify(sys.modules[__name__], meta)
    if args.probe == "LootTown":
        loot_trial.verify_closed(sys.modules[__name__], meta)
    if args.probe == "StableReturn":
        stable_return.verify_closed(sys.modules[__name__], meta)
    if args.probe == "PlotRace":
        plot_race.verify_closed(sys.modules[__name__], meta)
    if args.probe == "Resale":
        resale.verify_closed(sys.modules[__name__], meta)
    if args.probe == "ReturnWalk":
        return_walk.verify_closed(sys.modules[__name__], meta)
    if args.probe == "StreetMemory":
        streets = event.get("streets", [])
        require([k.split("\t")[0] for k in streets] ==
                ["scan", "path", "path", "path", "weak", "scan", "turn", "scan", "scan", "scan", "scan", "done", "closed"]
                and [int(k.split("\t")[-1]) for k in streets if k.startswith("scan\t")] == [7, 4, 4, 4, 6, 7]
                and len({k.split("\t")[-2] for k in streets if k.startswith("scan\t")}) == 1
                and event.get("locked") == 1486 and not write
                and all(r["bodies"] == r["residents"] == 1 for r in rows), "Street memory or roster mismatch")
    if args.probe == "KitTown":
        import matched
        kits = event.get("kits", [])
        image = event["kitImage"] = {p.as_posix(): h for p, h in matched.stage_files(sys.modules[__name__]).items()}
        require(not event.get("badKits") and len(kits) < 900 and not any(k.startswith("failed") for k in kits) and
                all(r["bodies"] == r["residents"] == 11 for r in rows) and
                all(sum(k.startswith("person\t"+phase+"\t") for k in kits) == 11
                    for phase in (("opened","final","saved") if write else ("opened","final"))) and
                len(image) == (43 if index == 0 else 66) and
                (write or image == meta["boots"][index - 1]["kitImage"]), "Incomplete kit observation")
    if args.probe == "RaceBodies":
        race_bodies.close(sys.modules[__name__], meta)
    if args.probe == "GhostRoad":
        ghost_road.close(sys.modules[__name__], meta)
    if args.probe == "DoubleStock":
        double_stock.verify_closed(sys.modules[__name__], meta)
    if args.probe == "MarkerFit":
        marker_fit.verify_closed(sys.modules[__name__], meta)
    if args.probe == "PairRestore":
        pair_restore.verify_closed(sys.modules[__name__], meta)
    if args.probe == "WriteEdge":
        write_edge.verify_closed(sys.modules[__name__], meta)
    folder.rename(safe(stage / ("_lw" + str(index))))
    print("Closed", index, rows[-1]["mobiles"], rows[-1]["items"], "pause ms", event.get("pauseMs"), flush=True)


def continuation_room(used):
    # The same closed-generation checks apply before opening either matched continuation.
    preflight()
    available(port)
    require(used + usage([stage]) + 600*MiB < 4*GiB, "Insufficient continuation space")


def follow_production(meta):
    from check_cycle import follow_miner
    decision = meta["miningCut"] = follow_miner(meta)
    print("Mining checkpoint", decision, flush=True)
    return decision["continue"]


def main():
    if sys.argv[1:] in (["lw324", "--kuldara"], ["lw325", "--britain"], ["lw333", "--workshops"],
                       ["lw347", "--community"]):
        import tool_town, umbra
        return umbra.run(sys.modules[__name__], tool_town, timing=True, bounded=True, sale=True,
                         native=True, community=sys.argv[1])
    if sys.argv[1:] == ["lw300", "--umbra"]:
        import umbra
        return umbra.run(sys.modules[__name__])
    if sys.argv[1:] == ["lw305", "--livelihood"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life)
    if sys.argv[1:] == ["lw306", "--timer-delay"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, timing=True)
    if sys.argv[1:] == ["lw307", "--repeat-demand"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, bounded=True)
    if sys.argv[1:] == ["lw311", "--seller-turn"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, bounded=True, sale=True)
    if sys.argv[1:] == ["lw312", "--native-renewal"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, bounded=True, sale=True, native=True)
    if sys.argv[1:] == ["lw314", "--training-renewal"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, timing=True, bounded=True, sale=True, native=True)
    if sys.argv[1:] == ["lw317", "--market-cycle"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, timing=True, bounded=True, sale=True, native=True,
                         cycle=True)
    if sys.argv[1:] == ["lw318", "--rolling-custody"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, timing=True, bounded=True, sale=True, native=True,
                         cycle="lw318")
    if sys.argv[1:] == ["lw319", "--cold-ledger"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, timing=True, bounded=True, sale=True, native=True,
                         cycle="lw319")
    if sys.argv[1:] == ["lw320", "--independent-miner"]:
        import umbra, umbra_life
        return umbra.run(sys.modules[__name__], umbra_life, timing=True, bounded=True, sale=True, native=True,
                         cycle="lw320")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", type=str)
    parser.add_argument("--world", choices=("empty", "frozen", "legacy", "continuing", "checkpoint"), default="empty")
    parser.add_argument("--arch", choices=["x86", "x64"], default="x86")
    parser.add_argument("--cpu", choices=["six", "dual", "host"], default="six")
    parser.add_argument("--other-reader", action="store_true")
    registry = parser.add_mutually_exclusive_group()
    registry.add_argument("--keep-register", action="store_true")
    registry.add_argument("--reuse-register")
    parser.add_argument("--custody", action="store_true")
    parser.add_argument("--origins", action="store_true")
    parser.add_argument("--links", action="store_true")
    parser.add_argument("--twice", action="store_true")
    parser.add_argument("--slots", action="store_true")
    parser.add_argument("--ladder", action="store_true")
    parser.add_argument("--claim-audit", action="store_true")
    parser.add_argument("--queue-audit", action="store_true")
    parser.add_argument("--color-audit", choices=["tracked", "omitted"])
    import turns
    parser.add_argument("--compare", choices=list(turns.orders))
    parser.add_argument("--turns", action="store_true")
    parser.add_argument("--drain", action="store_true")
    parser.add_argument("--sectors", action="store_true")
    parser.add_argument("--cold", action="store_true")
    parser.add_argument("--seconds", type=int, default=8)
    parser.add_argument("--source", default="HEAD")
    parser.add_argument("--overlay", action="append", default=[])
    parser.add_argument("--visit-report", action="store_true")
    parser.add_argument("--catalog-order", choices=["forward", "reverse", "backout", "tools"])
    parser.add_argument("--visit-practice", action="store_true")
    parser.add_argument("--visit-party", action="store_true")
    parser.add_argument("--visit-company", action="store_true")
    parser.add_argument("--visit-market", action="store_true")
    parser.add_argument("--visit-iron", action="store_true")
    parser.add_argument("--visit-armor", action="store_true")
    parser.add_argument("--visit-tool", action="store_true")
    parser.add_argument("--visit-choices", action="store_true")
    parser.add_argument("--visit-supplies", action="store_true")
    parser.add_argument("--visit-tailor", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-display", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-plots", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-hire", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-music", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-doubles", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-aid", type=str, default=argparse.SUPPRESS)
    parser.add_argument("--visit-watch", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-stations", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-desk", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-saves", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-care", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-community", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-expedition", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-recovery", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--visit-street", action="store_true")
    parser.add_argument("--single-lot", action="store_true")
    parser.add_argument("--deficit-only", action="store_true")
    parser.add_argument("--passage", choices=("ordinary", "changed", "cancel", "lost", "ring", "tired", "reload", "baker"))
    parser.add_argument("--probe", choices=["Voices","Onward","Wave", "Recovery", "Books", "Town", "Gardens", "NativeMarket", "Scale",
                                             "Bags", "Dressings", "KitTown", "KitBridge", "StreetMemory", "LoopTown", "SaveTown", "SavePhase", "PageImage", "Dispatch", "Reserve", "Legacy", "Progression", "Openings",
                                             "Regeneration", "Visit", "Census", "Leases", "Passing", "Practice", "Reservations",
                                             "Cadence", "Contracts", "ContractSave", "StableReturn", "Districts", "Terrain", "CounterSale",
                                             "VendorCensus", "CatalogCases", "CatalogPair", "IronSave", "PaidCarry", "ToolCarry", "ToolReturn", "SmithCarry",
                                             "PriceCases", "PilotCases", "OrderCases", "ServiceCases", "CounterOrders", "Supplies", "RoleStudy", "RetreatTown", "LootTown", "PlotRace", "Resale", "ReturnWalk", "RaceBodies", "GhostRoad", "GraveBridge", "DoubleStock", "MarkerFit", "PairRestore", "WriteEdge", "EstateBridge", "QuestBridge"])
    parser.add_argument("--layout", choices=["paused", "distributed", "town", "control"])
    parser.add_argument("--people", type=int, default=0)
    parser.add_argument("--roster", choices=["timber", "mixed"])
    parser.add_argument("--pair-work", choices=["forward", "reverse"])
    parser.add_argument("--tool-access", action="store_true")
    parser.add_argument("--refill-pair", action="store_true")
    parser.add_argument("--ore-pair", action="store_true", help="Compare one post-expiry outing from the same generation")
    parser.add_argument("--ore-banks", action="store_true", help="Preserve shared ore in the disposable mining pair")
    parser.add_argument("--revisit-pair", action="store_true", help="Compare acting on one personally paid visit")
    parser.add_argument("--iron-ask", action="store_true", help="Matched personal iron ask from the same admission")
    parser.add_argument("--pack-iron", action="store_true", help="Compare miner packing with the same personal ask")
    parser.add_argument("--value-smelt", action="store_true", help="Compare whole iron purchases beside owned smelt")
    parser.add_argument("--fixed-smelt", action="store_true", help="Keep the workshop choice fixed on both paths")
    parser.add_argument("--defer-sale", action="store_true", help="Compare work choices after a shared work period")
    parser.add_argument("--paid-unit", action="store_true", help="Compare an expensed iron unit from a fresh G1")
    parser.add_argument("--fixed-paid-unit", action="store_true",
                        help="Keep the expensed iron unit check fixed through both paths from G3")
    parser.add_argument("--work-first", action="store_true", help="Reviewed selector on the registered four-person pilot")
    parser.add_argument("--return-window", action="store_true", help="Immediate vs genuine elapsed cold continuation")
    parser.add_argument("--prepared-window", action="store_true", help="Use one prepared economic return instead of a real wait")
    parser.add_argument("--request-gate", action="store_true")
    parser.add_argument("--skill-locks", action="store_true")
    parser.add_argument("--common", type=int, default=0)
    parser.add_argument("--continuity", action="store_true")
    parser.add_argument("--journey", action="store_true")
    parser.add_argument("--trade-audit", action="store_true")
    parser.add_argument("--follow-miner", action="store_true", help="One further 2 x 480s block only on incomplete productive mining")
    parser.add_argument("--district", type=int, help="One-based town row in the archived settlement table")
    parser.add_argument("--field-trace", action="store_true")
    parser.add_argument("--service-origin", action="store_true")
    parser.add_argument("--careers", action="store_true")
    parser.add_argument("--periods", type=int, default=1)
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--prepare-gardens", action="store_true")
    parser.add_argument("--chain", action="store_true")
    parser.add_argument("--cycle", action="store_true")
    parser.add_argument("--checkout", action="store_true")
    parser.add_argument("--arm", choices=["native", "disabled", "recording"], default="native")
    parser.add_argument("--workers-free", nargs=3, metavar=("UTC_DAY","NEURONS_USED","SETUP_CALLS"),
                        default=argparse.SUPPRESS, help="Verified Workers Free dashboard values for lw475 only")
    parser.add_argument("--check-free-inputs", action="store_true", default=argparse.SUPPRESS,
                        help="Compile the isolated dialogue fixture without a provider or launch")
    args = parser.parse_args()
    if hasattr(args, "check_free_inputs"):
        import free_visit as preflight_driver
        require(__debug__ and sys.argv[1:] == preflight_driver.ARGS + ["--check-free-inputs"], "Preflight only")
        preflight()
        with exclusive():
            return prepare(dict(args=vars(args)), args)
    free_visit = args.label == "lw475"
    require(hasattr(args, "workers_free") == free_visit and
            (not free_visit or (args.probe == "Voices" and args.world == "empty")), "Free visit scope")
    if free_visit:
        del args.workers_free  # The visit reads the review form directly. Keep it out of the public receipt.
    if args.world == "checkpoint":
        import qualify
        return qualify.run(sys.modules[__name__], args)
    if args.probe == "Onward" or args.world == "continuing":
        import world_session
        return world_session.run(sys.modules[__name__], args)
    require(args.compare in (None, "replay") or args.turns, "Scheduling comparison requires meter")
    require(not args.turns or (args.slots and args.ladder and args.people > 0 and
                               args.layout in ("town", "distributed") and args.source == "HEAD" and
                               not args.other_reader and not args.custody), "Turn meter bounds")
    require(not args.compare or (args.slots and args.ladder and args.layout in ("town", "distributed") and
                                 args.people > 0 and not args.custody and not args.other_reader and
                                 args.source == "HEAD" and args.periods <= 4), "Sibling trial bounds")
    require(not args.ladder or (args.probe == "Scale" and args.seconds >= 70), "Insufficient ladder window")
    require(not args.claim_audit or (args.ladder and args.seconds == 75 and args.people in (0, 1, 10) and
                                    args.slots and args.source == "HEAD" and args.layout in ("town", "distributed")
                                    and args.arch == "x86" and args.cpu == "dual" and not args.compare
                                    and not args.custody and not args.overlay and args.periods == 1),
            "Small-scale lease diagnostic only")
    measured_miner = args.ore_pair and args.follow_miner and args.common == 2
    require(not args.queue_audit or ((args.claim_audit or args.probe == "CounterSale" or measured_miner) and
                                    not args.color_audit and not args.profile and not args.turns and
                                    not args.other_reader and not args.drain),
            "Isolated timer diagnostic only")
    require(not args.color_audit or (args.claim_audit and args.layout == "distributed" and args.people == 0 and
                                    not args.turns and not args.other_reader and not args.drain),
            "Isolated no-resident color migration diagnostic only")
    require(not args.sectors or args.probe == "Dispatch", "Sterile sector controls only")
    require(not args.skill_locks or args.probe == "Progression", "Sterile lock controls only")
    require(not args.visit_report or args.probe == "Visit", "Sterile player report only")
    require(not args.visit_practice or (args.probe == "Visit" and not args.visit_report),
            "Sterile Blacksmith training only")
    require(not args.visit_party or (args.probe == "Visit" and not args.visit_report and not args.visit_practice),
            "One sterile party observer only")
    require(not args.visit_company or args.visit_party, "Company requires the sterile party fixture")
    require(not args.single_lot or args.visit_iron, "Single remaining stack needs the sterile iron visitor")
    require(not args.deficit_only or (args.visit_iron and not args.single_lot),
            "Deficit-only counter requires its own sterile iron visit")
    # The spoken music check uses the 300 s contact limit with the single-login sequence.
    markets = sum((args.visit_market, args.visit_iron, args.visit_armor, args.visit_tool, args.visit_street,
                   args.visit_choices, args.visit_supplies, getattr(args, "visit_tailor", False),
                   getattr(args, "visit_display", False), getattr(args, "visit_plots", False)))
    if getattr(args, "visit_desk", False):
        import visit_desk
        visit_desk.lock(sys.modules[__name__])
    elif getattr(args, "visit_watch", False):
        import watch_britain
        watch_britain.lock(sys.modules[__name__])
    elif getattr(args, "visit_saves", False):
        import visit_saves
        visit_saves.driver(args.label).lock(sys.modules[__name__])
    elif getattr(args, "visit_hire", False):
        import visit_hire
        visit_hire.lock(sys.modules[__name__])
    elif getattr(args, "visit_music", False):
        import visit_music
        visit_music.lock(sys.modules[__name__])
    elif getattr(args, "visit_doubles", False):
        import visit_doubles
        visit_doubles.lock(sys.modules[__name__])
    elif hasattr(args, "visit_aid"):
        import visit_aid
        visit_aid.lock(sys.modules[__name__])
    elif getattr(args, "visit_stations", False):
        import visit_stations
        visit_stations.lock(sys.modules[__name__])
    elif getattr(args, "visit_plots", False):
        import home_plots
        home_plots.lock(sys.modules[__name__])
    elif getattr(args, "visit_recovery", False):
        import visit_recovery
        require(__debug__ and sys.argv[1:] == visit_recovery.args and getattr(args, "visit_display", False),
                "Only the registered partner encounter")
    elif getattr(args, "visit_expedition", False):
        import visit_expedition
        require(__debug__ and sys.argv[1:] == visit_expedition.args and getattr(args, "visit_display", False),
                "Only the registered expedition")
    elif getattr(args, "visit_community", False):
        import visit_community
        require(__debug__ and sys.argv[1:] == visit_community.args and getattr(args, "visit_display", False),
                "Only the registered single community visit")
    elif getattr(args, "visit_care", False):
        import visit_care
        require(__debug__ and sys.argv[1:] == visit_care.args and getattr(args, "visit_display", False),
                "Only the registered sterile medical visit")
    elif getattr(args, "visit_display", False):
        require(__debug__ and sys.argv[1:] == ["lw338", "--world", "empty", "--probe", "Visit", "--cold",
                "--seconds", "480", "--cpu", "six", "--arch", "x86", "--visit-display"],
                "One sterile tinker and one ordinary visitor only")
    if getattr(args, "visit_tailor", False):
        require(__debug__ and sys.argv[1:] == ["lw308", "--world", "empty", "--probe", "Visit", "--cold",
                "--seconds", "480", "--cpu", "six", "--arch", "x86", "--visit-tailor"],
                "One sterile saved Tailor visit only")
    if args.visit_supplies:
        require(__debug__ and sys.argv[1:] == ["lw304", "--world", "empty", "--probe", "Visit", "--cold",
                "--seconds", "480", "--cpu", "six", "--arch", "x86", "--visit-supplies"],
                "Directed two-login price check only")
    require(not markets or
            (args.probe == "Visit" and markets == 1 and not args.visit_party and
             not args.visit_report and not args.visit_practice and not args.profile),
            "Dedicated sterile ClassicUO market only")
    require((args.probe == "Passing") == bool(args.passage), "A single passage control is required")
    require(not args.drain or (args.probe in ("Dispatch", "Scale", "Town") and not args.compare and
                               not args.pair_work), "Single-stage queue sampling only")
    require(not args.twice or args.links, "Two-write comparison bounds")
    require(not args.links or (args.origins and args.slots and args.source == "HEAD" and args.people <= 10),
            "Custody study only")
    require(args.reuse_register is None or re.fullmatch("[a-z][a-z0-9]{1,7}", args.reuse_register),
            "Compatibility source label")
    require(not args.origins or (args.custody and args.periods == 1), "Index timing bounds")
    require(not args.roster or (args.cycle and args.people == 4), "Rotation requires one working group")
    require(not args.careers or (args.field_trace and args.district == 14 and not args.service_origin and
                                 args.roster in ("timber", "mixed")), "Fixed Britain rotation only")
    require(not args.revisit_pair or (args.ore_banks and measured_miner and args.queue_audit and args.pair_work),
            "Personal visits require a matched guarded mining life")
    require(not args.fixed_paid_unit or (args.prepared_window and not args.paid_unit),
            "Fixed paid unit requires the guarded G3 return only")
    require(not args.work_first or (args.fixed_paid_unit and args.label == "lw294"
                                    and args.follow_miner and args.world == "frozen" and args.people == 4
                                    and args.cold and args.trade_audit and args.continuity and args.journey
                                    and args.source == "HEAD" and not args.overlay and not args.roster),
            "Only the fixed four-person work-first enrollments")
    require(not args.prepared_window or (args.return_window and args.fixed_smelt and not args.defer_sale and
                                       args.keep_register and args.arch == "x86" and args.cpu == "dual" and
                                       args.periods == 2 and args.seconds == 480 and __debug__),
            "Prepared deadlines require the fixed fresh two-period mining window")
    require(not args.return_window or (args.iron_ask and args.pair_work == "forward" and args.common == 2 and
                                       args.arm == "native" and not args.reuse_register and __debug__),
            "Only the same guarded generation can return after a real work window")
    require(not args.pack_iron or (args.iron_ask and not args.return_window and args.arm == "native"
                                   and not args.reuse_register and __debug__),
            "Compare only packing from a fresh guarded admission")
    require(not args.value_smelt or (args.iron_ask and not args.return_window and not args.pack_iron and
                                     args.arm == "native" and not args.reuse_register and __debug__),
            "Compare only workshop remnants from a fresh guarded admission")
    require(not args.defer_sale or (args.fixed_smelt and args.iron_ask and not args.return_window and
                                    args.pair_work == "forward" and args.common == 1 and args.arm == "native" and
                                    args.keep_register and not args.reuse_register and __debug__),
            "One occupational comparison from a common first work period only")
    require(not args.paid_unit or (args.fixed_smelt and args.iron_ask and not args.return_window and
                                   not args.defer_sale and args.pair_work == "forward" and args.common == 0 and
                                   args.arm == "native" and args.keep_register and not args.reuse_register and __debug__),
            "One fresh G1 paid unit comparison only")
    require(not args.fixed_smelt or ((args.return_window or args.defer_sale or args.paid_unit) and
                                     not args.value_smelt and not args.pack_iron),
            "A fixed workshop candidate requires a guarded return, occupational or local demand comparison")
    require(not args.iron_ask or (args.ore_banks and args.follow_miner and args.pair_work and
                                 args.common == (2 if args.return_window else 1 if args.defer_sale else 0) and
                                 args.tool_access and args.journey and not args.ore_pair and not args.revisit_pair and
                                 not args.refill_pair and not args.request_gate and not args.queue_audit),
            "Only one comparison may use the personal ask in an ordinary mining pair")
    require(not args.ore_banks or (args.follow_miner and args.tool_access and args.journey and not args.refill_pair and
                                   (args.revisit_pair or args.iron_ask or
                                    (not args.pair_work and not args.common and not args.ore_pair))
                                   and __debug__), "Shared ore continuity requires a guarded Umbra mining life")
    require(not args.ore_pair or (args.probe == "Town" and args.world == "frozen" and args.cold and
                                  args.continuity and args.journey and args.tool_access and args.trade_audit and
                                  args.keep_register and args.pair_work and args.common == (2 if args.follow_miner else 1) and
                                  not args.refill_pair and not args.request_gate and args.district is None and
                                  not args.profile and not args.drain and __debug__),
            "One matched Umbra ore outing only")
    require(not args.continuity or (args.cycle and args.slots and args.checkout and args.people == 4 and
                                   args.cpu == "dual" and args.arch == "x86" and (not args.roster or args.careers) and
                                   (not args.pair_work or args.ore_pair or args.iron_ask) and not args.overlay and args.source == "HEAD" and
                                   (args.periods, args.seconds) in ((2, 480), (4, 240))),
            "Cumulative Town periods only until all automatic generations are reconciled")
    require(not args.journey or (args.continuity and args.periods == 2 and args.seconds == 480),
            "Journey requires two ordinary configured work periods")
    # A short shared work period witnesses the mining failure before either H36 branch.
    mining_pair = (args.tool_access and args.trade_audit and args.pair_work and args.common == 1 and
                   args.periods == 2 and args.seconds == 240 and args.keep_register and not args.roster and
                   not args.field_trace and not args.drain and not args.queue_audit and __debug__)
    require(not args.refill_pair or mining_pair, "One matched iron refill from the witnessed mining prefix only")
    require(not args.trade_audit or mining_pair or (args.journey and not args.roster and not args.service_origin),
            "Ordinary four-person trade witness only")
    require(not args.follow_miner or (args.trade_audit and args.probe == "Town" and args.district is None and
                                      args.keep_register and not args.field_trace and not args.profile and
                                      not args.drain and args.world == "frozen" and
                                      args.cold and args.periods == 2 and args.seconds == 480 and __debug__),
            "Mining continuation requires the ordinary configured Umbra cohort")
    require(args.district is None or (args.journey and 1 <= args.district <= 34),
            "An alternate district requires the ordinary journey cohort and a registered town")
    require(not args.field_trace or (args.journey and args.district is not None),
            "Field observations need the ordinary district journey")
    require(not args.service_origin or (args.field_trace and args.district == 7),
            "Only the first surveyed Lodoria address")
    require(not args.tool_access or args.follow_miner or args.ore_pair or
            (args.pair_work and args.arch == "x86" and args.cpu == "dual" and
             (not args.common or mining_pair) and not args.continuity),
            "Tool radius comparison bounds")
    require(not args.request_gate or (args.pair_work and args.arch == "x86" and args.cpu == "dual" and
                                     not args.tool_access and not args.common and not args.roster and
                                     not args.continuity and args.seconds == 300 and args.periods == 2),
            "Request comparison bounds")
    require(not args.common or args.pair_work, "A common prefix requires a matched work trial")
    require(not args.pair_work or (args.cycle and args.slots and args.checkout and args.people == 4 and
                                   not args.compare and not args.overlay and args.source == "HEAD" and
                                  (0 <= args.common < args.periods or
                                   ((args.ore_pair or args.return_window) and args.follow_miner and
                                    args.common == args.periods == 2))),
            "Work comparison bounds")
    require(not args.cycle or (args.chain and args.probe == "Town" and args.people in (4, 10) and
                               args.cold and not args.other_reader and not args.profile),
            "Local group or full ten-resident supply observation only")
    require(not args.slots or (args.world == "frozen" and
                               ((args.probe in ("StreetMemory", "LoopTown") and not args.cold) or
                                (args.cold and (args.probe in ("Scale", "Districts", "Terrain", "CounterSale", "Wave", "SaveTown", "SavePhase", "PageImage",
                                                              "VendorCensus", "CatalogPair") or args.cycle)))),
            "Only synthetic locked roster in frozen scale, geography and supply studies")
    require(not args.custody or (args.world == "frozen" and args.cold and args.periods <= 2 and
                                 args.probe in ("Scale", "NativeMarket")), "Custody census bounds")
    require(not args.other_reader or (args.world == "frozen" and args.cold and args.periods == 2 and
                                      args.probe in ("Scale", "Town")), "Round trip only")
    require(not args.checkout or (args.probe in ("Scale", "Town") and args.people > 0
                                   and not args.profile and (not args.chain or args.cycle)), "Checkout diagnostic bounds")
    require(not args.chain or (args.probe == "Town" and 0 < args.people <= 25),
            "Use flow hooks only for a small synthetic town")
    if args.profile:
        require(args.probe == "Town" and args.people <= 10, "Only bounded diagnostic profiles")
    require(not args.prepare_gardens or (args.profile and args.people == 0), "Unpopulated profile only")
    if args.probe == "Recovery":
        require(args.world == "empty" and not args.cold and args.seconds == 22, "Sterile recovery limits")
    else:
        require(args.arm == "native", "Unused observer mode")
    if args.probe == "Dispatch":
        require(args.world == "empty" and not args.cold and args.seconds == 28 and not args.overlay and
                args.source == "HEAD", "Sterile controller limits")
    if args.probe == "Reserve":
        require(args.world == "empty" and not args.cold and args.seconds == 8 and not args.overlay and
                args.source == "HEAD", "Sterile housing limits")
    if args.probe == "Contracts":
        require(args.world == "empty" and not args.cold and args.seconds == 12 and not args.overlay and
                args.source == "HEAD" and args.arch == "x86" and args.cpu == "six" and not args.slots and
                not args.profile and not args.other_reader, "Sterile contract limits")
    if args.probe == "ContractSave":
        require(args.world == "empty" and args.cold and args.periods == 2 and args.seconds == 18 and
                args.source == "HEAD" and args.arch == "x86" and args.cpu == "six" and not args.slots and
                not args.people and not args.overlay and not args.profile and not args.other_reader,
                "Sterile companion continuity limits")
    if args.probe == "Reservations":
        import reservation_fixture
        import native_reservation
        require(__debug__ and ((sys.argv[1:] == reservation_fixture.COMMAND and args.source == "HEAD") or
                (sys.argv[1:] == native_reservation.COMMAND and args.source == native_reservation.SOURCE))
                and args.world == "empty" and
                args.arch == "x86" and args.cpu == "six" and
                git("rev-parse", "HEAD:Data") == reservation_fixture.TREE and not git("status", "--porcelain"),
                "Only the registered sterile reservation pair")
    if args.probe == "Leases":
        require(args.world == "empty" and args.cold and args.seconds == 32 and args.cpu == "six" and
                args.arch == "x86" and args.source == "HEAD" and not args.overlay and not args.slots,
                "Sterile standing spot limits")
    if args.probe == "Passing":
        require(args.world == "empty" and args.cold == (args.passage in ("reload", "baker")) and args.seconds == 18 and
                args.cpu == "six" and args.arch == "x86" and args.source == "HEAD" and not args.overlay and
                not args.slots, "Sterile passing limits")
    if args.probe == "Regeneration":
        require(args.world == "empty" and not args.cold and args.seconds == 8 and args.cpu == "six" and
                args.arch == "x86" and args.source == "HEAD", "Sterile regeneration limits")
    if args.probe == "SmithCarry":
        require(__debug__ and sys.argv[1:] == ["lw346", "--world", "empty", "--probe", "SmithCarry",
                "--cold", "--seconds", "8"] and git("rev-parse", "HEAD:Data") == "3712450c70331c921a398b2d011ec381239a9465"
                and not git("status", "--porcelain") and
                not (root/"docs/living-world/evidence/lw346.json.gz").exists(), "Only the audited sterile smith save")
    if args.probe == "ToolCarry":
        require(__debug__ and sys.argv[1:] == ["lw323", "--world", "empty", "--probe", "ToolCarry",
                "--cold", "--seconds", "8"] and git("rev-parse", "HEAD:Data") == "0d28f3b2c747e919a4facf8b558b2a77a74ad907"
                and not git("status", "--porcelain"), "Only the registered sterile tinker save")
    if args.probe == "Practice":
        require(args.world == "empty" and args.cold and args.seconds == 10 and args.cpu == "six" and
                args.arch == "x86" and args.source == "HEAD" and not args.slots and not args.overlay and
                not args.profile, "Sterile practice limits")
    if args.probe == "Visit":
        require(args.world == ("frozen" if linked_visit(args) else "empty") and
                args.cold == (not getattr(args, "visit_watch", False)) and
                args.seconds == (480 if args.visit_party or markets else 300) and
                args.cpu == "six" and
                args.arch == ("x64" if linked_visit(args) else "x86") and args.source == "HEAD" and
                (not args.overlay or close_candidate(args)) and
                not args.people and args.periods == 1 and not args.slots, "Sterile player visit only")
    if args.probe == "Census":
        require(args.world == "empty" and args.cold and args.seconds == 8 and args.cpu == "six" and
                args.arch == "x86" and args.source == "HEAD" and not args.people and not args.slots and
                args.overlay in ([], [SCRIPT + "System/Misc/Statistics.cs"]), "Sterile census only")
    if args.probe == "Progression":
        trial = [SCRIPT + "Custom/Shardfolk/ResidentMobile.cs", SCRIPT + "System/Misc/CharacterCreation.cs"]
        require(args.world == "empty" and args.cold and args.seconds == 8 and args.periods == 2 and
                sorted(args.overlay) in ([], trial) and not args.people and args.source == "HEAD" and args.cpu == "six" and
                args.arch == "x86", "Sterile progression limits")
    require((args.probe in ("Legacy", "Openings")) == (args.world == "legacy"), "Only synthetic Builder use allowed")
    if args.probe == "Openings":
        require(__debug__ and sys.argv[1:] == ["lw301", "--world", "legacy", "--probe", "Openings",
                "--cold", "--seconds", "8", "--periods", "3"], "One isolated opening upgrade only")
    if args.probe == "Supplies":
        require(__debug__ and sys.argv[1:] == ["lw302", "--world", "empty", "--probe", "Supplies",
                "--cold", "--seconds", "8", "--periods", "2"], "Targeted supply checkout only")
    if args.probe == "Legacy" and args.label == "lw456":
        import legacy_rights
        legacy_rights.lock(sys.modules[__name__])
    elif args.probe == "Legacy":
        require(args.cold and args.seconds == 8 and args.periods == 2 and not args.overlay and
                args.people == 0 and args.source == "HEAD" and args.cpu == "six" and args.arch == "x86",
                "Legacy Builder limits")
    if args.probe == "Books":
        require(args.world == "frozen" and args.cold and args.seconds == 8, "Frozen catalogue bounds")
    if args.probe == "Gardens":
        require(args.world == "empty" and args.cold and args.seconds == 8, "Sterile crop bounds")
    if args.probe == "Bags":
        require(args.world == "empty" and args.cold and args.seconds == 8 and args.periods in (1, 2)
                and args.people == 0, "Sterile bag bounds")
    if args.probe == "KitBridge":
        import kit_bridge
        kit_bridge.lock(sys.modules[__name__], args)
    if args.probe == "Voices":
        voice_visit = speech_driver(args)
        voice_visit.lock(sys.modules[__name__])
    if args.probe == "Wave":
        import client_load
        client_load.lock(sys.modules[__name__], args)
    if args.probe in ("SaveTown", "SavePhase"):
        save_town = save_series_probe(args.probe)
        save_town.lock(sys.modules[__name__], args)
    if args.probe == "LoopTown":
        import loop_town
        loop_town.lock(sys.modules[__name__], args)
    if args.probe == "StreetMemory":
        require(args.world == "frozen" and args.slots and not args.cold and args.cpu == "six" and
                args.arch == "x86" and args.source == "HEAD" and not (args.people or args.profile or
                args.overlay or args.twice or args.queue_audit), "Read-only frozen street study")
    if args.probe == "KitTown":
        require(args.world == "empty" and args.cold and args.cpu == "six" and args.arch == "x86" and
                args.source == "HEAD" and args.seconds == 8 and args.periods == 2 and
                not (args.people or args.slots or args.profile or args.twice or args.queue_audit), "Sterile kit bounds")
    if args.probe == "Dressings":
        require(args.world == "empty" and args.cold and args.seconds == 8 and args.periods == 2
                and args.people == 0, "Sterile dressing bounds")
    if args.probe in ("Districts", "Terrain"):
        require(args.world == "frozen" and args.cold and args.seconds == 240 and not args.overlay and
                args.source == "HEAD" and args.arch == "x86" and args.cpu == "dual" and args.slots and
                not args.people and not args.profile and args.periods == 1, "Empty district survey bounds")
    require(bool(args.catalog_order) == (args.probe == "CatalogPair"), "Catalog arm order only for paired census")
    if args.catalog_order in ("backout", "tools"):
        require(not args.keep_register and not args.reuse_register,
                "Backout requires dedicated source-matched registers")
    if args.probe in ("VendorCensus", "CatalogPair"):
        require(args.world == "frozen" and args.cold and args.seconds == 8 and not args.overlay and
                args.source == "HEAD" and args.arch == "x86" and args.cpu == "dual" and args.slots and
                not args.people and not args.profile and not args.compare and not args.color_audit and
                args.periods == 1 and not args.other_reader, "Zero resident vendor inventory only")
    if args.probe in ("PriceCases", "PilotCases", "OrderCases", "ServiceCases"):
        overlays = {"PriceCases": ((), TOOL_QUOTES, TOOL_CONDITION),
                    "PilotCases": ((), GOODS_QUOTES, ROLE_STOCK, ROLE_BIDS), "OrderCases": ((), BUY_LIMITS),
                    "ServiceCases": ((), SERVICE_STOCK)}
        require(args.world == "empty" and args.seconds == 12 and args.cpu == "six" and args.arch == "x86"
                and args.periods == 1 and args.source == "HEAD" and args.keep_register and __debug__
                and tuple(args.overlay) in overlays[args.probe]
                and not any((args.cold, args.slots, args.people, args.profile, args.compare,
                             args.color_audit, args.reuse_register, args.other_reader, args.queue_audit, args.layout)),
                "Sterile tool exchange only")
    if args.probe == "CatalogCases":
        require(args.world == "empty" and not args.cold and args.seconds == 8 and
                args.source == "HEAD" and args.arch == "x86" and args.cpu == "six" and not args.slots and
                not args.people and not args.profile and not args.color_audit and args.periods == 1 and
                not args.other_reader and (not args.overlay or tuple(args.overlay) in
                                           (SELL_PACKET, SALE_CUSTODY, PACK_CUSTODY, IRON_SCRIPTS, SALE_CHOICES)),
                "Sterile shop catalog cases only")
    if args.probe == "NativeMarket":
        require(args.world == "frozen" and args.cold and 30 <= args.seconds <= 240, "Baseline bounds")
    require((args.probe == "Scale") == bool(args.layout), "Layout only applies to Scale")
    if args.probe == "Scale":
        import capacity
        require(args.world == "frozen" and args.cold and args.people in capacity.populations and
                1 <= args.periods <= 12 and 30 <= args.seconds <= 14400, "Scale bounds")
    elif args.probe == "Town":
        require(args.world == "frozen" and args.cold and args.people in (0, 1, 4, 10) and
                1 <= args.periods <= 4 and (15 <= args.seconds <= 240 or args.continuity or args.request_gate),
                "Town bounds")
    elif args.probe == "CounterOrders":
        require(args.world == "empty" and args.cold and args.people == args.periods == 1 and args.seconds == 45
                and args.source == "HEAD" and args.arch == "x86" and args.cpu == "six" and args.keep_register
                and not any((args.slots, args.profile, args.color_audit, args.other_reader, args.compare,
                             args.queue_audit, args.reuse_register, args.layout))
                and tuple(args.overlay) in ((), SURPLUS) and __debug__, "One sterile supplier only")
    elif args.probe == "CounterSale":
        require(args.world == "frozen" and args.cold and args.seconds == 480 and args.periods == 2 and
                args.source == "HEAD" and not args.overlay and args.arch == "x86" and args.cpu == "dual" and
                args.slots and not args.people and not args.profile, "Fixed native counter comparison only")
    elif args.probe == "Cadence":
        require(args.world == "empty" and args.cold and args.seconds == 675 and args.periods == 2 and
                args.cpu == "six" and args.arch == "x86" and args.source == "HEAD" and not args.overlay and
                args.people == 0, "Sterile automatic save bounds")
    elif args.probe == "PaidCarry":
        require(args.world == "empty" and args.cold and args.periods == 1 and args.seconds == 8 and
                args.source == "HEAD" and args.arch == "x86" and args.cpu == "six" and args.keep_register and
                not any((args.people, args.slots, args.layout, args.twice, args.profile, args.color_audit,
                         args.other_reader, args.overlay, args.drain)), "Sterile paid inventory only")
    elif args.probe == "ToolReturn":
        require(__debug__ and sys.argv[1:] == ["lw348", "--world", "empty", "--probe", "ToolReturn",
                "--cold", "--periods", "2", "--seconds", "32"] and
                git("rev-parse", "HEAD:Data") == "3712450c70331c921a398b2d011ec381239a9465" and
                not git("status", "--porcelain") and
                not (root/"docs/living-world/evidence/lw348.json.gz").exists(), "Only the registered tool return")
    elif args.probe == "RetreatTown":
        import retreat_trial
        retreat_trial.lock(sys.modules[__name__])
    elif args.probe == "RoleStudy":
        import role_study
        role_study.lock(sys.modules[__name__])
    elif args.probe == "LootTown":
        import loot_trial
        loot_trial.lock(sys.modules[__name__])
    elif args.probe == "StableReturn":
        import stable_return
        stable_return.lock(sys.modules[__name__])
    elif args.probe == "PlotRace":
        import plot_race
        plot_race.lock(sys.modules[__name__])
    elif args.probe == "Resale":
        import resale
        resale.lock(sys.modules[__name__])
    elif args.probe == "ReturnWalk":
        import return_walk
        return_walk.lock(sys.modules[__name__])
    elif args.probe == "RaceBodies":
        import race_bodies
        race_bodies.lock(sys.modules[__name__])
    elif args.probe == "GhostRoad":
        import ghost_road
        ghost_road.lock(sys.modules[__name__])
    elif args.probe == "GraveBridge":
        import grave_bridge
        grave_bridge.lock(sys.modules[__name__])
    elif args.probe == "DoubleStock":
        import double_stock
        double_stock.lock(sys.modules[__name__])
    elif args.probe == "MarkerFit":
        import marker_fit
        marker_fit.lock(sys.modules[__name__])
    elif args.probe == "PairRestore":
        import pair_restore
        pair_restore.lock(sys.modules[__name__])
    elif args.probe == "WriteEdge":
        import write_edge
        write_edge.lock(sys.modules[__name__])
    elif args.probe == "EstateBridge":
        import estate_bridge
        if args.label=="lw436":
            import estate_release
            estate_release.lock(sys.modules[__name__])
        elif args.label == "lw377":
            import original_estate
            original_estate.lock(sys.modules[__name__])
        else:
            estate_bridge.lock(sys.modules[__name__])
    elif args.probe == "QuestBridge":
        import quest_bridge
        quest_bridge.lock(sys.modules[__name__])
    elif args.probe == "IronSave":
        require(args.world == "empty" and args.cold and args.periods == 2 and args.seconds == 8 and
                args.source == "HEAD" and args.arch == "x86" and args.cpu == "six" and not args.slots and
                not args.people and not args.profile and not args.color_audit and not args.other_reader and
                (not args.overlay or tuple(args.overlay) == IRON_SCRIPTS), "Sterile iron saves only")
    elif args.probe == "PageImage":
        import page_image
        page_image.lock(sys.modules[__name__])
    elif paired_visit(args):
        require(not args.people and args.cold and args.periods == 2, "Paired visit sequence only")
    elif args.probe not in ("Bags", "Dressings", "KitTown", "Legacy", "Progression", "ContractSave", "Openings", "Supplies"):
        require(args.people == 0 and args.periods == 1, "Unused population parameters")
    require(re.fullmatch("[a-z][a-z0-9]{1,7}", args.label) and 4 <= args.seconds <= 43200 and
            re.fullmatch("HEAD|[0-9a-f]{8,40}", args.source), "Bad study bounds")
    preflight()
    out = scratch / (args.label + ".json")
    require(not out.exists() and not out.with_suffix(".json.gz").exists(), "New run ID required")
    meta = dict(args=vars(args), helperPins=pins, runner=sha(Path(__file__)), start=utc(),
                boots=[], success=False)
    with exclusive(full=args.probe == "Wave") as used, (
            voice_visit.slot(sys.modules[__name__]) if free_visit else nullcontext()):
        meta["otherMiB"] = round(used/MiB, 1)
        if ((args.probe == "Legacy" and args.label == "lw456") or
                args.probe in ("Wave", "Voices", "PageImage", "SmithCarry", "KitTown", "KitBridge", "StreetMemory", "LoopTown", "SaveTown", "SavePhase", "ToolReturn", "RoleStudy", "RetreatTown", "LootTown", "PlotRace", "Resale", "ReturnWalk", "RaceBodies", "GhostRoad", "GraveBridge", "DoubleStock", "MarkerFit", "PairRestore", "WriteEdge", "EstateBridge", "QuestBridge") or
                getattr(args, "visit_hire", False) or getattr(args, "visit_music", False) or getattr(args, "visit_stations", False) or
                getattr(args, "visit_doubles", False) or getattr(args, "visit_aid", False) or
                getattr(args, "visit_saves", False) or getattr(args, "visit_watch", False) or getattr(args, "visit_desk", False) or
                getattr(args, "visit_community", False) or getattr(args, "visit_plots", False) or party_visit(args)):
            import check_lab_listener
            meta["listenerPreflight"] = check_lab_listener.check(sys.modules[__name__])
        try:
            if args.probe == "Wave":
                client_load.series(sys.modules[__name__], args, meta, used)
            elif args.probe == "PageImage":
                page_image.series(sys.modules[__name__], args, meta, used)
            elif args.probe in ("SaveTown", "SavePhase"):
                save_town.series(sys.modules[__name__], args, meta, used)
            elif args.probe == "LoopTown":
                loop_town.series(sys.modules[__name__], args, meta, used)
            elif args.probe == "GraveBridge":
                grave_bridge.series(sys.modules[__name__], args, meta, used)
            elif args.probe == "KitBridge":
                kit_bridge.series(sys.modules[__name__], args, meta, used)
            elif args.probe == "EstateBridge":
                if args.label=="lw436":
                    driver = estate_release
                else:
                    driver = original_estate if args.label == "lw377" else estate_bridge
                driver.series(sys.modules[__name__], args, meta, used)
            elif args.probe == "QuestBridge":
                quest_bridge.series(sys.modules[__name__], args, meta, used)
            elif args.catalog_order == "tools":
                import catalog_tools
                catalog_tools.compare(sys.modules[__name__], args, meta, used)
            else:
                env = prepare(meta, args)
                if args.work_first:
                    import work_first_town
                    work_first_town.lock(sys.modules[__name__], meta)
                meta["stageMiB"] = round(usage([stage])/MiB, 1)
                require(used + (meta["stageMiB"]+600)*MiB < 4*GiB, "Insufficient save room")
                if args.probe == "Visit":
                    import viewer
                    viewer.series(sys.modules[__name__], args, meta, env)
                else:
                    launch(meta, args, env, 0, args.cold)
            if args.probe == "Wave":
                require(meta.get("waveClosed"), "Incomplete player campaign")
            elif args.probe == "PageImage":
                page_image.retain(sys.modules[__name__], meta, out)
            elif args.probe in ("SaveTown", "SavePhase"):
                require(meta.get("saveSeriesClosed"), "Incomplete save series")
            elif args.probe == "LoopTown":
                require(meta.get("loopClosed"), "Incomplete loop comparison")
            elif args.probe in ("KitBridge", "GraveBridge", "EstateBridge", "QuestBridge"):
                require(meta.get("bridgeClosed"), "Incomplete recovery")
            elif "nativeGate" in meta:
                import native_reservation
                native_reservation.compare(sys.modules[__name__], args, meta, env, used)
            elif args.probe == "Reservations":
                import reservation_fixture
                reservation_fixture.compare(sys.modules[__name__], args, meta, env, used)
            elif args.probe == "Openings":
                import opening_trial
                opening_trial.finish(sys.modules[__name__], args, meta, env, used)
            elif args.probe == "PairRestore":
                import pair_restore
                pair_restore.finish(sys.modules[__name__], args, meta, env, used)
            elif args.probe == "WriteEdge":
                import write_edge
                write_edge.finish(sys.modules[__name__], args, meta, env, used)
            elif args.probe == "Supplies":
                import supply_terms
                supply_terms.finish(sys.modules[__name__], args, meta, env, used)
            elif args.compare:
                import matched
                matched.compare(sys.modules[__name__], args, meta, env)
            elif args.probe == "CatalogPair":
                if args.catalog_order != "tools":
                    import catalog_pair
                    catalog_pair.compare(sys.modules[__name__], args, meta, env)
            elif args.pair_work:
                import work_pair
                work_pair.compare(sys.modules[__name__], args, meta, env, used)
            elif args.cold and args.probe != "Visit":
                final_read = args.periods + int(args.cycle)
                index = 1
                if args.follow_miner:
                    from check_cycle import mining_generation
                    from check_trade_audit import imports, roles, rows
                    mining_generation(meta, meta["boots"][0])
                    _, debits = imports(rows(meta["boots"][0]), 1, roles(meta))
                    require(not any(x["unplaced"] for x in debits), "Unassigned mining shop debit")
                while index <= final_read:
                    parent = meta["boots"][-1]["pair"]
                    require(verify_pair() == parent, "Child source drift")
                    if paired_visit(args):
                        require(voice_visit.image(sys.modules[__name__]) == meta["boots"][-1][PAIRED_VISITS[args.label]+"Image"],
                                "Visit predecessor changed")
                    if args.probe == "StableReturn":
                        stable_return.before_read(sys.modules[__name__], meta)
                    if args.probe == "PlotRace":
                        plot_race.before_read(sys.modules[__name__], meta)
                    if args.probe == "Resale":
                        resale.before_read(sys.modules[__name__], meta)
                    if args.probe == "ReturnWalk":
                        return_walk.before_read(sys.modules[__name__], meta)
                    if args.probe == "KitTown":
                        import matched
                        image = {p.as_posix(): h for p, h in matched.stage_files(sys.modules[__name__]).items()}
                        require(image == meta["boots"][-1]["kitImage"], "Changed kit predecessor")
                        meta["boots"][-1]["rechecked"] = True
                    if args.probe == "RaceBodies":
                        require(meta["boots"][-1]["formImage"] == race_bodies.inventory(sys.modules[__name__]),
                                "Changed race predecessor")
                    if args.probe == "GhostRoad":
                        require(meta["boots"][-1]["roadImage"] == ghost_road.inventory(sys.modules[__name__]),
                                "Changed recovery predecessor")
                    if args.probe == "DoubleStock":
                        double_stock.before_read(sys.modules[__name__], meta)
                    if args.probe == "MarkerFit":
                        marker_fit.before_read(sys.modules[__name__], meta)
                    launch(meta, args, env, index, index < final_read)
                    if index == final_read:
                        require(verify_pair() == parent, "Unexpected child writes")
                        if args.probe == "IronSave":
                            prior = verify_pair(previous=True)
                            require(prior == meta["boots"][0]["pair"], "Changed earlier iron save")
                            meta["boots"][index]["previous"] = prior
                        if args.follow_miner:
                            meta["boots"][-1]["previous"] = verify_pair(previous=True)
                            require(meta["boots"][-1]["previous"] == meta["boots"][-3]["pair"],
                                    "Changed previous mining generation")
                    elif args.follow_miner:
                        event = meta["boots"][-1]
                        event["previous"] = verify_pair(previous=True)
                        mining_generation(meta, event)
                        if index == args.periods and follow_production(meta):
                            continuation_room(used)
                            final_read += args.periods
                    index += 1
            if paired_visit(args):
                meta[PAIRED_VISITS[args.label]] = voice_visit.summary(meta)
            if close_candidate(args):
                import visit_close
                visit_close.retain(sys.modules[__name__], meta, out)
            if args.probe == "MarkerFit":
                marker_fit.retain_image(sys.modules[__name__], meta, out)
            if args.probe == "CatalogCases" and tuple(args.overlay) in (SELL_PACKET, SALE_CUSTODY):
                # Only an unmodified native build. Test scripts are compiled separately in the disposable copy.
                exe = safe(stage / "ConficturaServer.exe")
                image = out.with_suffix(".exe")
                require(meta["hostProfile"]["selector"] == "native" and not args.queue_audit and
                        len(meta["boots"]) == 1 and meta["boots"][0]["packet"] and
                        sha(exe) == meta["exe"] and image.resolve() == image, "Unverified server image")
                with image.open("xb") as stream:
                    stream.write(exe.read_bytes())
                require(sha(image) == meta["exe"], "Server image drift")
            meta["endMiB"] = round(usage([stage])/MiB, 1)
            meta["success"] = True
        except Exception as reason:
            diagnostics()
            meta["failure"] = type(reason).__name__
            if isinstance(reason, RuntimeError) and re.fullmatch(r"[a-zA-Z -]{1,80}", str(reason)):
                meta["stop"] = str(reason)
            raise
        finally:
            meta["end"] = utc()
            with out.open("x", encoding="utf8") as receipt:
                json.dump(meta, receipt, indent=2)
                receipt.write("\n")
    require(not stage.exists(), "Stage remains")
    available(port)
    print("Released stage and port", args.label, flush=True)


if __name__ == "__main__":
    main()
