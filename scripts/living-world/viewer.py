"""Owned, local-only ClassicUO client for one disposable ordinary player. No UI driver."""
import ctypes
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time

engine_pin = "c60a90f337a1553be058f60a300446d3250e07cb7a111f6034c10a74e743b8f9"
assets_pin = "d8c05b0d14713842f5be01fc37d752f1b52a241fa394a07b993a3e91f12d4656"


def inspect(lab, path, base):
    lab.require(path.is_relative_to(base) and path.resolve() == path, "Unexpected viewer location")
    return path


def prepare(lab, meta, env):
    lab.require(not ctypes.windll.shell32.IsUserAnAdmin(), "Do not elevate the test viewer")
    if meta["args"].get("visit_watch"):
        import watch_britain
        watch_britain.install(lab, meta)
    if meta["args"].get("visit_hire"):
        import visit_hire
        visit_hire.install(lab, meta)
    if meta["args"].get("visit_doubles"):
        import visit_doubles
        visit_doubles.install(lab, meta)
    if meta["args"].get("visit_aid"):
        import visit_aid
        visit_aid.install(lab, meta)
    if meta["args"].get("visit_desk"):
        import visit_desk
        visit_desk.install(lab, meta)
    if meta["args"].get("visit_saves"):
        import visit_saves
        visit_saves.driver(meta["args"]["label"]).install(lab, meta)
    if meta["args"].get("visit_music"):
        import visit_music
        visit_music.install(lab, meta)
    if meta["args"].get("visit_stations"):
        import visit_stations
        visit_stations.install(lab, meta)
    if meta["args"].get("visit_plots"):
        import home_plots
        home_plots.install(lab, meta)
    if meta["args"].get("visit_display"):
        import visit_display
        visit_display.install(lab, meta)
    if meta["args"].get("visit_street"):
        import visit_street
        visit_street.install(lab, meta)
        env.update(LW_REMNANT="1", LW_PAID_UNIT="1", LW_ASK="1")
    if any(meta["args"].get(key) for key in ("visit_market", "visit_iron", "visit_armor", "visit_tool",
                                            "visit_choices", "visit_supplies", "visit_tailor")):
        import visit_market
        visit_market.install(lab, meta, meta["args"].get("visit_iron", False))
        if meta["args"].get("visit_supplies"):
            import visit_supplies
            visit_supplies.writer(lab, meta)
        if meta["args"].get("visit_tailor"):
            import visit_tailor
            visit_tailor.install(lab, meta)
    if meta["args"].get("visit_party"):
        env["LW_COMPANY"] = "1" if meta["args"].get("visit_company") else "0"
        lab.install(meta, "VisitParty")
        visit = lab.safe(lab.stage / lab.SCRIPT / "LWVisit.cs")
        body = visit.read_bytes()
        hook = b"            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
        lab.require(body.count(hook) == 1, "Visit party entry")
        lab.atomic(visit, body.replace(hook, b"            VisitParty.Start(Account[0]);\n" + hook))
        meta["probes"]["Visit"] = lab.sha(visit)
        party = lab.safe(lab.stage / lab.SCRIPT / "Custom/Shardfolk/CompanionParty.cs")
        body = party.read_bytes()
        hook = b"string reason = Refusal(leader, body, owner, group, false);"
        lab.require(body.count(hook) == 1, "Native invitation site")
        body = body.replace(hook, hook + b"\n            LW.VisitParty.Attempt(leader, body, owner, reason == null);")
        if meta["args"].get("visit_company"):
            threshold = b"Math.Max(ResidentDefense.Martial(resident), resident.Skills.Magery.Value) < 40"
            lab.require(body.count(threshold) == 1, "Native recruitment test")
            body = body.replace(threshold, b"LW.VisitParty.Below(body, answering, " + threshold + b")")
            for instruction, mark in (
                    (b"delegate { seat.Decide(true); });", b'LW.VisitParty.Mark(body, "offered");'),
                    (b"Party.Answer(m_Body, m_Leader, true);", b'LW.VisitParty.Mark(m_Body, "answered");'),
                    (b'm_Owner.SendMessage("{0} - {1}", m_Body.Name, refusal);',
                     b'LW.VisitParty.Mark(m_Body, "declining");')):
                lab.require(body.count(instruction) == 1, "Native party clock site")
                body = body.replace(instruction, instruction + b"\n                " + mark)
        lab.atomic(party, body)
        meta["probes"]["offerSite"] = lab.sha(party)
        origin = lab.safe(lab.stage / lab.SCRIPT / "Mobiles/Civilized/ShardGreeter.cs")
        body = origin.read_bytes()
        for line, witness in ((b"mobile.SendGump(new GypsyTarotGump(m_Mobile, 0));", b"LW.VisitParty.Seated(mobile);"),
                              (b"m.MoveToWorld(loc, map);", b"LW.VisitParty.Arrival(m, page);")):
            lab.require(body.count(line) == 1, "Greeter entry site")
            body = body.replace(line, line + b"\n            " + witness)
        lab.atomic(origin, body)
        meta["probes"]["originSite"] = lab.sha(origin)
    if meta["args"].get("visit_practice"):
        lab.install(meta, "VisitPractice")
        lab.install(meta, "GainWitness")
        visit = lab.safe(lab.stage / lab.SCRIPT / "LWVisit.cs")
        lab.atomic(visit, b"#define CLIENT_PRACTICE\n" + visit.read_bytes())
        meta["probes"]["Visit"] = lab.sha(visit)
        target = lab.safe(lab.stage / lab.SCRIPT / "Items/Construction/Addons/TrainingDummies.cs")
        body = target.read_bytes().replace(b"\r\n", b"\n")
        start = b"BaseWeapon weapon = from.Weapon as BaseWeapon;"
        end = b"else\n                Use(from, weapon);\n        }"
        lab.require(body.count(start) == body.count(end) == 1, "Practice interaction site")
        body = body.replace(start, start + b"\n            LW.VisitPractice.Enter(this, from, weapon);")
        body = body.replace(end, end[:-1] + b"    LW.VisitPractice.Leave(this, from, weapon);\n        }")
        lab.atomic(target, body)
        meta["probes"]["practiceSite"] = lab.sha(target)
        use = lab.safe(lab.stage / lab.SCRIPT / "Custom/XMLSpawner/XmlAttach/XmlAttach.cs")
        body = use.read_bytes()
        gate = b"TurnBasedCombatBridge.GetTime(from) >= from.NextActionTime"
        after = b"from.NextActionTime = TurnBasedCombatBridge.GetTime(from) + TimeSpan.FromSeconds(0.5);"
        lab.require(body.count(gate) == body.count(after) == 1, "Practice clock site")
        body = body.replace(gate, b"LW.VisitPractice.Time(TurnBasedCombatBridge.GetTime(from), true) >= from.NextActionTime")
        body = body.replace(after, b"from.NextActionTime = LW.VisitPractice.Time(TurnBasedCombatBridge.GetTime(from), false)"
                            b" + TimeSpan.FromSeconds(0.5);\n                LW.VisitPractice.Completed(state, from);")
        lab.atomic(use, body)
        meta["probes"]["useSite"] = lab.sha(use)
    if meta["args"]["visit_report"]:
        target = lab.safe(lab.stage / lab.SCRIPT / "System/Misc/Statistics.cs")
        body = target.read_bytes()
        for line, witness in ((b"Stopwatch watch = Stopwatch.StartNew();", b'LW.Visit.Report("begin", 0);'),
                              (b"watch.Stop();", b'LW.Visit.Report("done", 0);'),
                              (b"m_Origin = origin;", b'LW.Visit.Report("open", origin);'),
                              (b"Mobile from = sender.Mobile;", b'LW.Visit.Report("close", m_Origin);')):
            lab.require(body.count(line) == 1, "Statistics visit site")
            body = body.replace(line, line + b"\n            " + witness)
        lab.atomic(target, body)
        meta["probes"]["reportSite"] = lab.sha(target)
    base = lab.research / "Evidence/00"
    source = lab.research.parents[1] / "clients/player"
    dest = lab.scratch / "viewer"
    entries = []
    for name, pin in (("player-client", engine_pin), ("client-assets", assets_pin)):
        path = inspect(lab, base / (name + ".json"), base)
        lab.require(lab.sha(path) == pin, "Historical client manifest drift")
        entries.append(json.loads(path.read_bytes()))
    engine, assets = entries
    files = engine["files"]
    lab.require(len(files) == 270 and len(assets["copied"]) == 282 and
                engine["role"] == "player" and not engine["plugins"] and not engine["originalProfilesCopied"] and
                not any(env.get("SF_NAME_" + role) for role in ("player", "owner", "player2")),
                "Only an empty test client may be prepared")
    inspect(lab, dest, lab.scratch).mkdir(exist_ok=True)
    for rel, digest in files.items():
        target = inspect(lab, dest / rel, dest)
        if not target.exists():
            src = inspect(lab, source / rel, source)
            lab.require(lab.sha(src) == digest, "Client input drift")
            target.parent.mkdir(exist_ok=True, parents=True)
            with src.open("rb") as incoming, target.open("xb") as out:
                shutil.copyfileobj(incoming, out)
    check_engine(lab, files)
    for name, entry in assets["comparison"].items():
        lab.require(entry["authoritative"] == assets["copied"][name] ==
                    lab.sha(lab.safe(lab.stage / "Data/Files" / name)), "Map or client data drift")
    env.update(LW_LOCKED="1", SF_NAME_player="lw-" + secrets.token_hex(8), LW_VISIT_SECRET=secrets.token_hex(12))
    meta["viewer"] = dict(engine=engine_pin, files=len(files), assets=assets_pin, count=len(assets["copied"]),
                          authoritative=len(assets["comparison"]), exe=files["ClassicUO.exe"],
                          driver=lab.sha(Path(__file__)), settings=lab.sha(lab.here / "VisitorSettings.ps1"),
                          plugins=0, originalProfiles=0,
                          access="GameMaster" if meta["args"].get("visit_watch") else
                          "Administrator" if any(meta["args"].get(k) for k in
                            ("visit_plots", "visit_saves", "visit_desk")) else "Player")


def check_engine(lab, files):
    dest = lab.scratch / "viewer"
    for rel, digest in files.items():
        p = inspect(lab, dest / rel, dest)
        lab.require(p.is_file() and p.stat().st_nlink == 1 and lab.sha(p) == digest, "Client file changed")
    for p in dest.rglob("*"):
        inspect(lab, p, dest)
        if p.is_file() and (p.suffix.lower() in (".exe", ".dll", ".config", ".asi") or
                            not p.is_relative_to(dest / "Data")):
            lab.require(p.relative_to(dest).as_posix() in files, "Unreviewed client file")


def allow(lab, row):
    lab.require(len(row) == 4 and row[0] == "TCP" and row[1].startswith("127.0.0.1:") and
                row[2] == "127.0.0.1:" + str(lab.port), "Unexpected test client endpoint")
    return row[3] == "ESTABLISHED"


class Client:
    def __init__(self, lab, event):
        self.lab = lab
        self.event = event
        self.process = None
        self.clip = None
        self.resources = []
        self.folder = lab.safe(lab.stage / "visitor")
        self.settings = self.folder / "settings.json"
        self.evidence = event["client"] = dict(audits=0, established=0, started=False)
        self.next = 0

    def hold(self):
        # Allow shared reads only. Keep maps out of the per-run copy and deny changes by the viewer.
        lab = self.lab
        assets = lab.research / "Runs/Clients/Files"
        pin = lab.research / "Evidence/00/client-assets.json"
        lab.require(lab.sha(pin) == assets_pin, "Asset manifest changed")
        expected = json.loads(pin.read_bytes())["copied"]
        paths = {p.relative_to(assets).as_posix(): inspect(lab, p, assets)
                 for p in assets.rglob("*") if p.is_file()}
        lab.require(paths.keys() == expected.keys(), "Unexpected asset inventory")
        create = ctypes.windll.kernel32.CreateFileW
        create.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
        create.restype = w.HANDLE
        for name, path in paths.items():
            handle = create(str(path), 0x80000000, 1, None, 3, 0x80, None)
            lab.require(handle not in (None, w.HANDLE(-1).value), "Shared asset not read only")
            self.resources.append(handle)
            lab.require(lab.sha(path) == expected[name], "Shared asset changed")
        self.evidence["held"] = len(self.resources)
        return assets

    def start(self, env, meta):
        lab = self.lab
        engine = lab.scratch / "viewer"
        binary = engine / "ClassicUO.exe"
        lab.require(not self.process and self.event["audited"] and not ctypes.windll.shell32.IsUserAnAdmin(),
                    "No authenticated supervisor")
        manifest = lab.research / "Evidence/00/player-client.json"
        lab.require(lab.sha(manifest) == engine_pin, "Engine manifest changed")
        check_engine(lab, json.loads(manifest.read_bytes())["files"])
        assets = self.hold()
        self.folder.mkdir(exist_ok=True)
        config = lab.safe(self.settings)
        lab.require(not config.exists(), "Unexpected retained login")
        profile = self.folder / "Data/Profiles"
        profile.mkdir(parents=True, exist_ok=True)
        helper = lab.here / "VisitorSettings.ps1"
        lab.require(meta["viewer"]["settings"] == lab.sha(helper), "Client settings helper changed")
        shell = os.path.join(os.environ["SystemRoot"], "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        local = lab.environment(self.folder)
        encode = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-File", str(helper)], cwd=engine,
                                env=dict(local, LW_VISIT_SECRET=env["LW_VISIT_SECRET"]),
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=20,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        lab.require(encode.returncode == 0 and 0 < len(encode.stdout) < 500, "Private test settings failed")
        data = dict(username=env["SF_NAME_player"], password=encode.stdout.decode("ascii").strip(),
                    ip="127.0.0.1", port=lab.port, ignore_relay_ip=True, ultimaonlinedirectory=str(assets),
                    profilespath=str(profile), clientversion="7.0.15.1", lang="IVL", lastservernum=1,
                    last_server_name="Confictura: Legend & Adventure", fps=45, screen_scale=1,
                    window_position={"X": 20, "Y": 26}, window_size={"X": 960, "Y": 760},
                    is_win_maximized=False, saveaccount=False, autologin=True, reconnect=False,
                    reconnect_time=1, login_music=False, login_music_volume=0, fixed_time_step=True,
                    run_mouse_in_separate_thread=True, force_driver=0, use_verdata=False, maps_layouts=None,
                    encryption=0, plugins=[], files_override=None)
        with config.open("x") as out:
            json.dump(data, out)
        self.process = subprocess.Popen([str(binary), "-ip", "127.0.0.1", "-port", str(lab.port), "-settings",
                                         str(config), "-skiploginscreen"], cwd=engine, env=local,
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
        self.evidence.update(started=True, opened=lab.utc())
        if meta['args'].get('visit_expedition') or meta['args'].get('visit_recovery'):
            from visit_expedition import GameClip
            self.clip = GameClip(self, meta)
        print("Disposable ClassicUO started", self.event["index"], flush=True)

    def observe(self):
        if not self.process or time.monotonic() < self.next:
            return
        code = self.process.poll()
        if self.clip:
            self.clip.observe(code)
        if code is None:
            rows = self.lab.sockets(self.process.pid)
            established = sum(allow(self.lab, row) for row in rows)
            self.evidence["audits"] += 1
            if established:
                if not self.evidence["established"]:
                    print("Client loopback verified", flush=True)
                self.evidence["established"] += 1
        else:
            self.lab.require(code == 0 and self.evidence["established"], "Test client exited before connection")
        self.next = time.monotonic() + 1

    def finish(self):
        try:
            if self.clip:
                self.clip.stop()
            if self.process:
                if self.process.poll() is None:
                    self.process.terminate()
                    self.process.wait(15)
                    self.evidence["watchdog"] = True
                self.evidence.update(exit=self.process.returncode, closed=self.lab.utc())
            if self.settings.exists():
                self.lab.safe(self.settings).unlink()
        finally:
            for handle in self.resources:
                self.lab.require(ctypes.windll.kernel32.CloseHandle(w.HANDLE(handle)), "Client release")
            self.resources.clear()


def collect(lab, event):
    for name, allowed, count in (("visit", "started|connect|login|disconnect|logout|pulse|end|saved", 200),
                                 ("display", "cut|bag|entry|quote|reply|public|bill|stand|goal|slot", 2600),
                                 ("care", "cut|bag|entry|quote|reply|public|bill|stand|lot|role|task|shift|slot|invalid", 2600),
                                 ("owners", "life|owner", 380),
                                 ("edges", "edge|edgecut", 2200),
                                 ("street", "mode|guide|shelf|place|actors|gear|post|order|menu|review|reply|"
                                  "market|snapshot|bill|stock|stop", 400),
                                 ("lift", "cursor|drop|return|inside", 1800),
                                 ("market", "guide|state|ask|retail|bid|purchase|public|request|offer|"
                                  "iron|lot|selected|window|visible|shield|armor|shelves|sample|legacy|draw|pick|review|"
                                  "choice|shared|refused|customer|stock|supply|article|fixture|prepared", 1800),
                                 ("party", "loaded|login|admitted|change|attempt|order|disconnect|end|saved|"
                                  "offered|answered|declining|entry|decision", 2600),
                                 ("origin", "start|forest|guide|walk|seat|card|town|logout", 1550),
                                 ("lesson", "cut|enter|leave|roll|route", 350),
                                 ("steps", "rate|skill|save|item|template|report", 3000)):
        file = lab.safe(lab.stage / "_lw" / (name + ".tsv"))
        if file.exists():
            lines = file.read_text("utf-8-sig").splitlines()
            lab.require(len(lines) <= count and all(re.fullmatch(
                r"(?:" + allowed + r")(?:\t[-a-zA-Z0-9_]+)+", line) for line in lines), "Visit receipt")
            event[name] = lines


def seal(lab, event, index, *, tailor=False, display=False, care=False, community=False, plots=False, doubles=False):
    logged_in = "True"
    last = 3 if community else 2
    if "desk" in event:
        import visit_desk
        visit_desk.session(event, index)
        logged_in = str(index == 1)
    if doubles:
        import visit_tailor
        import check_visit_doubles
        if "fair" in event:
            import visit_fair
            visit_tailor.session(event, index, guard=visit_fair.pressure)
        elif "sacrifice" in event:
            import visit_sacrifice
            visit_tailor.session(event, index, guard=visit_sacrifice.pressure)
        elif "quiet" in event or "bid" in event or "clinic" in event:
            import visit_quiet
            visit_tailor.session(event, index, guard=visit_quiet.pressure)
        elif "rescue" in event:
            import visit_resident
            visit_tailor.session(event, index, guard=visit_resident.pressure)
        else:
            visit_tailor.session(event, index, guard=check_visit_doubles.pressure)
        logged_in = str(index == 1)
    if plots:
        import home_plots
        import visit_tailor
        visit_tailor.session(event, index, guard=home_plots.pressure)
        logged_in = str(index == 1)
    if tailor or display:
        import visit_tailor
        if display:
            import visit_display
            people = 3 if community else 2 if care else 1
            visit_tailor.session(event, index, last=last, guard=lambda e: visit_display.pressure(e, people))
        else:
            visit_tailor.session(event, index)
        if index == 0 or (community and index != 1):
            logged_in = "False"
    if "origin" in event or "party" in event:
        if index == 0:
            lab.require(any(x.startswith("admitted\t") for x in event.get("party", [])),
                        "Did not finish the native origin or admission")
    saves = [x.split("\t") for x in event["steps"] if x.startswith("save\t")]
    prior = index < last
    rows = event["rows"]
    lab.require(len(saves) == rows[-1]["saves"] == len(event["strategies"]) == int(prior) and
                not rows[0]["saves"] and all(not x["saves"] for x in rows if x["clients"]),
                "Unexpected visit write count")
    if prior:
        lab.require(event["save"] and saves[0][2:] == ["False", "False", "1", logged_in, "True"] and
                    rows[-2]["kind"] == "end" and not rows[-2]["saves"] and rows[-1]["kind"] == "saved",
                    "Unattributed client visit save")
        event["nativeLogout"] = False
        event["pair"] = lab.verify_pair()
        lab.require(event["pair"]["sequence"] == index + 1, "Client visit sequence drift")
    else:
        lab.require(not any(r["clients"] for r in rows) and "client" not in event,
                    "Visitor on the read-only boot")


def series(lab, args, meta, env):
    if getattr(args, "visit_watch", False):
        return lab.launch(meta, args, env, 0, False)
    if getattr(args, "visit_desk", False):
        import visit_desk
        return visit_desk.series(lab, args, meta, env)
    if getattr(args, "visit_saves", False):
        import visit_saves
        return visit_saves.driver(args.label).series(lab, args, meta, env)
    if getattr(args, "visit_music", False):
        import visit_music
        return visit_music.series(lab, args, meta, env)
    if getattr(args, "visit_doubles", False):
        import visit_doubles
        return visit_doubles.series(lab, args, meta, env)
    if getattr(args, "visit_aid", False):
        import visit_aid
        return visit_aid.series(lab, args, meta, env)
    if getattr(args, "visit_stations", False):
        import visit_stations
        return visit_stations.series(lab, args, meta, env)
    if getattr(args, "visit_hire", False):
        import visit_hire
        return visit_hire.series(lab, args, meta, env)
    if getattr(args, "visit_plots", False):
        import home_plots
        return home_plots.series(lab, args, meta, env)
    if lab.party_visit(args):
        import visit_expedition
        return visit_expedition.series(lab, args, meta, env)
    if getattr(args, "visit_community", False):
        import visit_community
        return visit_community.series(lab, args, meta, env)
    if args.visit_supplies:
        import visit_supplies
    tailor = getattr(args, "visit_tailor", False)
    display = getattr(args, "visit_display", False)
    if display or tailor:
        from matched import stage_files
        parent_files = {}
    for i in (0, 1, 2):
        if i:
            if display or tailor:
                lab.require(stage_files(lab) == parent_files, "Single-client parent changed")
            parent = meta["boots"][-1]["pair"]
            lab.require(lab.verify_pair() == parent, "Child source drift")
        lab.launch(meta, args, env, i, i < 2)
        if args.visit_supplies:
            visit_supplies.capture(lab, args, meta, env, i)
        if tailor:
            import visit_tailor
            visit_tailor.capture(lab, meta, i, parent_files)
        if getattr(args, "visit_care", False):
            import visit_care
            visit_care.capture(lab, meta, i, parent_files)
        elif display:
            import visit_display
            visit_display.capture(lab, meta, i, parent_files)
        if args.visit_choices:
            events = meta["boots"][i].get("market", [])
            for tag, expected in (("choice\tarrival", i == 0), ("choice\tloaded", i > 0),
                                  ("choice\tsaved", i < 2), ("choice\tend", True)):
                lab.require(sum(s.startswith(tag + "\t") for s in events) == int(expected),
                            "Incomplete Tinker visit")
        if args.visit_street:
            import visit_street
            visit_street.check_boot(meta["boots"][i])
        if args.visit_tool:
            events = meta["boots"][i].get("market", [])
            lab.require(sum(s.startswith("legacy\t") for s in events) == int(i == 0) and
                        sum(s.startswith("draw\t") for s in events) == int(i == 0) and
                        sum(s.startswith("shelves\tloaded\t") for s in events) == int(i > 0) and
                        sum(s.startswith("shelves\tsaved\t") for s in events) == int(i < 2),
                        "Incomplete tool opening")
        if i == 0 and args.visit_armor:
            events = meta["boots"][0].get("market", [])
            lab.require(sum(s.startswith("sample\t") for s in events) == 3 and
                        sum(s.startswith("armor\tarrival\t") for s in events) == 1 and
                        sum(s.startswith("armor\tsaved\t") for s in events) == 1 and
                        any(s.startswith("purchase\t") for s in events), "No witnessed first Armorer visit")
        if i == 0 and args.visit_iron:
            events = meta["boots"][0].get("market", [])
            lab.require(sum(s.startswith("iron\tarrival\t") for s in events) == 1 and
                        sum(s.startswith("iron\tsaved\t") for s in events) == 1,
                        "No verified opening and first iron save")
        if i == 0 and args.visit_market:
            import visit_market
            visit_market.age(lab, meta)
        if i == 2:
            lab.require(lab.verify_pair() == parent, "Unexpected child writes")
        if i:
            recovered = lab.verify_pair(previous=True)
            lab.require(recovered == meta["boots"][0]["pair"], "Previous generation changed")
            meta["boots"][i]["previous"] = recovered
