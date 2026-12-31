"""Guarded Umbra observations. No fork, prepared clock, pressure exemption or retry."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re

from check_cycle import difference, mining_generation
from check_trade_audit import imports, iron_orders, roles, rows
from matched import Parent, stage_files
from work_pair import frames, identity
from work_window import replay

REFERENCE = "cef0bbe45452c42a1728d359a3cca1a870bdd6f343149f7290e2dbcdce2487b9"
# The passive fixtures extracted chain.lease_sites since lw294. Pin the new driver
# separately and require every before/after hash it produces to match the old one.
CHAIN = "5c4a2f85d48eb10a3fa759e667a47b3f14d5fc10acea65553c4ed4ede88b3e84"
STAGED = {"LWSession": "c73ec00997f27d5d7ebebfbe0e035dca8ea67458bbb78eec70e068cb4a24b502",
          "LWTown": "9923120ddefeda0749c779cd87c210e1b194e9cc2a715e21800dca9abfd1f5ff",
          "StandingSpots": "43e34b23791bb83b35b8c445db98d7f002f45a81eeaca85802e886e5cb3adb0b"}
GUARD = "36cb508dc67622e586d5bc958e0da4c065bac78780cc31d8c609e79f1b31639b"
JOBS = ["Miner", "blacksmith", "tailor", "tinker"]
CREW = [("Miner", "-"), ("Crafter", "Blacksmith"), ("Crafter", "Tailoring"), ("Crafter", "Tinkering")]
ARTISAN_JOBS = ["carpenter"] + JOBS[1:]
ARTISAN_CREW = [("Crafter", "Carpentry")] + CREW[1:]
MODES = ("ACCESS", "ASK", "DEFER", "REMNANT", "PAID_UNIT", "WORK_FIRST")
LOCK = ("dataTree", "probes", "tradeAudit", "flow", "coreInputs", "ironAsk", "ironInputs",
        "deferSale", "coldGap", "journey", "choices", "oreBanks", "continuity", "workCost",
        "workFirst", "changes", "tinkerCatalog", "armorerCatalog", "addressLimit", "manualWriter")


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def reference():
    source = Path(__file__).resolve().parents[2] / "docs/living-world/evidence/lw294.json.gz"
    raw = gzip.decompress(source.read_bytes())
    require(hashlib.sha256(raw).hexdigest() == REFERENCE, "Unknown economic reference")
    return json.loads(raw)


def options(original):
    return dict(original["args"], label="lw300", roster="umbra", periods=1, pair_work=None,
                common=0, prepared_window=False, return_window=False)


def expected(meta, key):
    return dict(meta[key], driver=CHAIN) if key == "flow" else meta[key]


def one(text, anchor, replacement):
    require(text.count(anchor) == 1, "Ordinary observation anchor drift")
    return text.replace(anchor, replacement)


def session(src):
    # Feed the actual recorded values into the stop check without a second process read.
    src = one(src, 'File.AppendAllText("_lw/counts.tsv", String.Join("\\t", new object[] {',
              'object[] observed = new object[] {')
    src = one(src, 'p.Threads.Count }) + Environment.NewLine);', r'''p.Threads.Count };
                File.AppendAllText("_lw/counts.tsv", String.Join("\t", observed) + Environment.NewLine);
                UmbraGuard.Record(observed);''')
    anchor = "            int before = saves;"
    return one(src, anchor, "            UmbraGuard.BeforeWrite(name);\n" + anchor)


def town(src, fragment):
    # Reuse only the identity observer. Journey already registers the four actors.
    start = fragment.index("        private static readonly Dictionary<int, Origin>")
    end = fragment.index("        private static readonly int[] Distances")
    witness = one(fragment[start:end], "            Cohort.Add(body.Serial.Value);", "")
    witness = one(witness, '            Add("owner",', '            UmbraGuard.Owner(same);\n            Add("owner",')
    anchor = "        public static void Initialize()"
    src = one(src, anchor, witness + anchor)
    site = "                int id = body.Serial.Value, decisions;"
    src = one(src, site, site + '\n                if (kind == "opening")\n                    RememberOpening(body, person);')
    site = '            Flush();\n        }\n\n        private static void Flush()'
    src = one(src, site, '            UmbraGuard.Census(waiting, pending, reserved, Rows.Count, Slices.Count, drops);\n' + site)
    return one(src, '"Miner", "blacksmith", "tailor", "Adventurer",',
               '"Miner", "blacksmith", "tailor", "tinker",')


def claims(src):
    site = '                LW.Town.Position(pair.Key, "held", l.Until, l.Map, l.Position, l.Epoch);'
    return one(src, site, site + "\n                LW.Town.CaptureOwner(pair.Key);")


def install(lab, meta, env):
    original = reference()
    if "toolTown" in meta:
        import tool_town as umbra_life
        umbra_life.verify_inputs(meta, original)
    elif "livelihood" in meta:
        import umbra_life
        umbra_life.verify_inputs(meta, original)
    else:
        require(meta["args"] == options(original) and meta["head"] == meta["source"] and not meta["edits"]
                and all(json.loads(json.dumps(meta[k])) == expected(original, k) for k in LOCK),
                "Different pilot before observation")
    trace = meta["umbra"]
    fragment = lab.here / "ReservationProbe.cs.txt"
    trace.update(origin=REFERENCE, roster=JOBS, fragment=lab.sha(fragment))
    folder = lab.stage / lab.SCRIPT
    for file, edit, digest in (
            ("LWSession", session, meta["probes"]["Session"]),
            ("LWTown", lambda s: town(s, fragment.read_text("utf-8-sig")), meta["probes"]["Town"]),
            ("Custom/Shardfolk/StandingSpots", claims, meta["journey"]["StandingSpots"][1])):
        path = lab.safe(folder / (file + ".cs"))
        require(lab.sha(path) == digest, "Changed observer input")
        updated = edit(path.read_text("utf-8-sig"))
        require("PreparedWalks" not in updated and "ReservationExchange" not in updated, "No prepared activity")
        lab.atomic(path, updated.encode())
        trace[path.stem] = [digest, lab.sha(path)]
        require(trace[path.stem][1] == STAGED[path.stem], "Changed passive observer")
    for file, digest in (("WorkshopOrders", meta["workFirst"]["terms"][1]),
                         ("MarketStop", meta["workFirst"]["veto"][1])):
        require(lab.sha(folder / "Custom/Shardfolk" / (file + ".cs")) == digest, "Pilot source drift")
    lab.install(meta, "UmbraGuard")
    require(meta["probes"]["UmbraGuard"] == GUARD, "Changed original stop mirror")
    for key in ("Session", "Town"):
        meta["probes"][key] = trace["LW" + key][1]
    if "livelihood" in meta:
        umbra_life.skills(lab, meta)
    if "timerDelay" in meta:
        import timer_delay
        timer_delay.install(lab, meta, env)
    if "workBoundary" in meta:
        import work_boundary
        work_boundary.install(lab, meta)
    if "workshop" in meta:
        if "toolTown" in meta:
            import tool_town as workshop_trial
        else:
            import workshop_trial
        workshop_trial.observe(lab, meta)
    if "mixedTown" in meta:
        import mixed_town
        mixed_town.install(lab, meta)
    env["LW_OWNER"] = "1"


def pin(meta, event, env, seconds):
    index = event["index"]
    last = 2
    if "livelihood" in meta:
        if "toolTown" in meta:
            import tool_town as umbra_life
            umbra_life.pin(meta, event, env)
        else:
            import umbra_life
        last = umbra_life.limit(meta)
        if "marketCycle" in meta:
            import market_cycle
            market_cycle.gate(meta, index, last)
        event["openingSkills"] = True
    if "timerDelay" in meta:
        import workshop_trial
        allowed = (3, 5) if workshop_trial.combined(meta) and "toolTown" not in meta else (2,)
        if "toolTown" in meta and meta["args"]["label"] == umbra_life.COMMUNITY:
            allowed = (3,)
        require(last in allowed and env.get("LW_DELAY") == "1", "Unregistered timer window")
        event["timed"] = True
    mixed = "mixedTown" in meta
    require(mixed == bool(event.get("mixedTown")) and
            index == len(meta["boots"]) and 0 <= index <= last and event["save"] == (index < last)
            and seconds == (6 if index == 0 else 8 if index == last else 480) and event["batchSurplus"] == 10
            and all(env.get("LW_" + k) == "1" for k in MODES)
            and all(env.get("LW_" + key) == value for key, value in dict(
                OWNER="1", RETURN_CUT="0", PEOPLE="25" if mixed else "4",
                ROSTER="staged" if mixed else "umbra", CYCLE="1", TWICE="0",
                STERILE="0", WRITER="1", LOCKED="1", ARCH="x86").items()), "Ordinary boot boundary")
    event.update(ask=True, remnant=True, paid_unit=True, work_first=True, defer=True, gapCut=0,
                 prepared=False, termsHeld=meta["ironInputs"]["termsHeld"], workSeconds=seconds,
                 observer={"active": True, "passive": True})


def retain(lab, event, folder, *, native=False):
    if native:
        lab.require(lab.native_control, "Unexpected original observer")
    health = "absent" if native else "(?:True|False)"
    # Capture the entire closed numeric prefix even if the host stopped at an earlier alarm.
    event["writeReturned"] = (folder / "save.tsv").is_file()
    event["guard"] = []
    for key, file, pattern in (
        ("guard", "umbra", r"\d+\t\d+\t(?:started|pulse|end|saved)(?:\t\d+){10}\t(?:-|queue|handles|waiting|routes|reserved|incomplete)"),
        ("queues", "queues", r"\d+(?:\t\d+){3}"),
        ("closedCounts", "counts", r"(?:started|pulse|end|saved)(?:\t\d+){9}\t" + health + r"(?:\t\d+){18}")):
        path = lab.safe(folder / (file + ".tsv"))
        if path.exists():
            raw = path.read_text("utf-8-sig")
            lines = raw.splitlines()
            accepted = [s for s in lines if re.fullmatch(pattern, s)]
            if len(accepted) != len(lines) or not raw.endswith("\n"):
                event["incomplete"] = True
            event[key] = [list(map(int, s.split("\t"))) for s in accepted] if key == "queues" else accepted


def alarms(boot):
    # Independent forward scan. Every endpoint, including the last, counts on each stride.
    for records, fields in ((boot["rows"], {"queue": "queue", "handles": "handles"}),
                            (boot["queues"], {"waiting": 1, "routes": 2, "reserved": 3})):
        for name, key in fields.items():
            for step in (1, 3):
                for end in range(4 * step, len(records)):
                    window = [records[i] for i in range(end - 4*step, end + 1, step)]
                    values = [v[key] for v in window]
                    if all(a < b for a, b in zip(values, values[1:])):
                        yield dict(metric=name, end=end, stride=step, values=values)


def evidence(lab, boot, clean=True, *, first_step=False):
    jobs, roster = (ARTISAN_JOBS, ARTISAN_CREW) if boot.get("workshops") else (JOBS, CREW)
    index, counters = boot["index"], boot["queues"]
    mixed = boot.get("mixedTown")
    if mixed:
        import mixed_town
        jobs, roster = mixed_town.JOBS, mixed_town.CREW
    stream = rows(boot)
    guard = [s.split("\t") for s in boot["guard"]]
    passive = boot.get("testPolicy") == lab.TEST_POLICY
    admitted = set()
    if first_step:
        import step_publication
        require(mixed and clean and boot["firstStep"] == (lab.TEST_POLICY if passive else "M4-67"), "Unknown mixed study")
        states = step_publication.prefixes(boot, True)
        require(states == boot["stepStates"], "Lost step decision")
        admitted = {i for i,s in enumerate(states) if s == "PENDING"}
        require(len(admitted) <= 1 and ("RESOLVED" in states) == bool(admitted), "Unresolved alarm")
    process = boot["rows"]
    require(not boot.get("incomplete") and process and len(guard) == len(process) and
            ["\t".join(str(r[k]) for k in lab.fields) for r in process] == boot["closedCounts"],
            "Uncertain process history")
    kinds = [r["kind"] for r in process]
    expected = ["started"] + ["pulse"]*kinds.count("pulse") + ["end"] + ["saved"]*int(boot["save"])
    require(kinds == (expected if clean else expected[:len(kinds)]), "Uncertain boot order")
    at = seen = tick = owners = different = 0
    crew = None
    for seq, (r, mark) in enumerate(zip(process, guard)):
        require(mark[:6] == list(map(str, (index, seq, r["kind"], r["ms"], r["queue"], r["handles"])))
                and (passive and first_step or mark[-1] == ("reserved" if seen in admitted and r["kind"] == "pulse" else "-") or not clean and seq == len(guard)-1), "Unmatched pressure witness")
        if r["kind"] not in ("pulse", "end"):
            require(mark[6:13] == ["0"]*7, "Unexpected census")
            continue
        ms, w, p, h = counters[seen]
        n = int(mark[10])
        block = stream[at:at+n]
        seal = stream[at+n]
        require(mark[6:10] == list(map(str, (w, p, h, h))) and mark[11:13] == [str(r["loops"]), "0"] and
                seal[1:3] == ["flush", "0"] and seal[4:] == [str(r["loops"]), str(r["kind"] == "end")],
                "Counter or slice mismatch")
        queues = [s for s in block if s[1] == "queues"]
        count = mixed_town.population(boot, seen, block, r) if mixed else 4
        require(len(queues) == 1 and int(queues[0][0]) <= ms <= int(seal[0])
                and queues[0][2:9] == [str(w), str(p), str(h), str(count), str(index == 0), "0", "True"],
                "Counter does not describe this crew")
        stamps = [s[2] for s in block if s[1] == "stamp"]
        require(stamps == (["opening"] if seen == 0 else []) + [r["kind"]], "Missing census")
        for state in stamps:
            actors = [s for s in block if s[1] == "state" and s[3] == state]
            current = {s[2]: s[4] for s in actors}
            require(len(actors) == len(current) == count and
                    (not crew or crew.items() <= current.items()) and
                    sorted((s[4], s[5], s[6]) for s in actors) ==
                    sorted(("lw-"+str(i), *role) for i, role in enumerate(roster[:count])), "Changed roster")
            crew = current
        held = [i for i, s in enumerate(block) if s[1] == "spot" and s[3] == "held"]
        require(len(held) == len({block[i][2] for i in held}) == h == sum(s[1] == "owner" for s in block),
                "Incomplete passive ownership")
        for i in held:
            spot, owner = block[i:i+2]
            require(owner[1:4] == ["owner", spot[2], crew[spot[2]]] and owner[5:] == ["True"]
                    and int(spot[0]) <= int(owner[0]) <= ms, "Missing active identity")
            owners += 1
            different += owner[4] != spot[4]  # Keep real epoch changes visible. No pressure exemption.
        seen += 1
        tick += r["loops"]
        at += n+1
    require(at == len(stream) and seen == len(counters) and tick == len(boot["ticks"]),
            "Unaccounted observation")
    if mixed and not clean:
        require(not boot["writeReturned"] and guard[-1][-1] != "-" and index == 1,
                "Not a stopped mixed prefix")
        jobs = jobs[:len(crew)]
    require([s[2:] for s in stream if s[1] == "admission"] ==
            ([[str(i), job, "True"] for i, job in enumerate(jobs)] if index == int(bool(mixed)) else []),
            "Unverified admission")
    if clean:
        raw = list(alarms(boot))
        require(boot["save"] == boot["writeReturned"] and seen > 0, "Suspect Town cut")
        if passive:
            require(raw == boot["rawGrowth"] and not admitted, "Growth history mismatch")
        else:
            require(len(raw) == len(admitted) and
                    all(a["metric"] == "reserved" and a["end"] in admitted for a in raw), "Suspect Town cut")
    return dict(people=crew, reports=len(guard), surveys=seen, owners=owners, epochDifferences=different,
                slices=tick, drops=0)


def seal(parent):
    require(all(hashlib.sha256(block).hexdigest() == digest for digest, block in parent.blocks.items())
            and set(parent.hashes.values()) == set(parent.blocks), "Independent admission changed")
    return dict(files=len(parent.hashes), manifest=parent.pair["manifest"],
                image=hashlib.sha256(json.dumps(sorted((k.as_posix(), v) for k, v in parent.hashes.items())).encode()).hexdigest())


def enrollment(lab, life=None, timing=False, bounded=False, sale=False, native=False, cycle=False):
    import workshop_trial
    require(__debug__, "Assertions required")
    workshop = timing and bounded
    readers = (workshop_trial.COLD_LABEL, workshop_trial.EVIDENCE_LABEL, workshop_trial.REPLICA_LABEL)
    require(cycle is False or ((cycle is True or cycle in readers) and life and workshop),
            "Unregistered return")
    require(not workshop or (native and sale), "Specific workshop observation only")
    require(not sale or (life and bounded), "Seller observation requires the strict cutoff")
    require(not native or sale, "Native skill observation requires the seller cutoff")
    original = reference()
    args = argparse.Namespace(**(options(original) if life is None else
                                  life.options(original, timing, bounded, sale, native, cycle)))
    meta = dict(args=vars(args), helperPins=lab.pins, runner=lab.sha(Path(lab.__file__)), start=lab.utc(),
                boots=[], success=False, umbra=dict(driver=lab.sha(Path(__file__)), starts=1))
    if life:
        meta["livelihood"] = dict(driver=lab.sha(Path(life.__file__)), authorized="99ed3fa7" if timing else "109c1af1")
    if workshop:
        if cycle:
            import market_cycle
            meta["marketCycle"] = dict(plan=market_cycle.plan())
            if cycle in readers:
                meta["rollingReader"] = lab.sha(lab.here / "work_window.py")
            if cycle in (workshop_trial.EVIDENCE_LABEL, workshop_trial.REPLICA_LABEL):
                meta["deadlineObserver"] = lab.sha(lab.here / "deadline_evidence.py")
            if cycle == workshop_trial.REPLICA_LABEL:
                meta["replicationOf"] = workshop_trial.FIRST_LIFE
        workshop_label, workshop_study = workshop_trial.registration(meta)
        meta["workshop"] = dict(input=workshop_trial.PIN, driver=lab.sha(Path(workshop_trial.__file__)))
        meta["timerDelay"] = dict(study=workshop_study, attempt=1)
    elif timing:
        require(life and args.label == "lw306" and args.periods == 1, "Unexpected timer registration")
        meta["timerDelay"] = dict(study="P13-B", attempt=1)
    if bounded:
        label = workshop_label if workshop else "lw312" if native else "lw311" if sale else "lw307"
        require(life and args.label == label
                and args.periods == 2,
                "Unregistered work")
        study = workshop_study if workshop else "Iron-62" if native else "Iron-58" if sale else "Iron-50"
        meta["livelihood"]["authorized"] = "team-" + study
        meta["workBoundary"] = dict(study=study, attempt=1, seconds=480)
        if sale:
            import seller_trial
            meta["saleWatch"] = dict(driver=lab.sha(Path(seller_trial.__file__)), input=seller_trial.PIN)
            if native:
                meta["nativeTown"] = seller_trial.SKILL_INPUT
    return args, meta


def run(lab, life=None, timing=False, bounded=False, sale=False, native=False, cycle=False, community=None):
    lab.preflight()
    if community is not None:
        import tool_town
        require(life is tool_town and timing and bounded and sale and native and not cycle, "Ordinary market only")
        life.authorize(lab, community)
        args, meta = life.enrollment(lab, community)
    else:
        args, meta = enrollment(lab, life, timing, bounded, sale, native, cycle)
    original, study = reference(), meta["umbra"]
    out = lab.scratch / (args.label + ".json")
    require(not list(lab.scratch.glob(args.label + ".*")) and
            not (lab.root / "docs/living-world/evidence" / (args.label + ".json.gz")).exists(), "Spent admission")
    with lab.exclusive() as used:
        meta["otherMiB"] = round(used/lab.MiB, 1)
        if community is not None and community == life.COMMUNITY:
            import check_lab_listener
            meta["listenerPreflight"] = check_lab_listener.check(lab)
        parent = None
        # Allocate the only identifier before preparation. An interrupted command cannot retry.
        with out.open("x", encoding="utf8") as receipt:
            try:
                env = lab.prepare(meta, args)
                require(meta["input"] == original["input"], "Different admission")
                if community is not None and community == life.ARTISANS:
                    life.same_workshops(lab, meta)
                meta["stageMiB"] = round(lab.usage([lab.stage])/lab.MiB, 1)
                lab.continuation_room(used)
                previous = close = orders = image = None
                index, last = 0, life.limit(meta) if life else 2
                while index <= last:
                    if "replicationOf" in meta:
                        import workshop_trial
                        workshop_trial.same_candidate(meta)
                    if index:
                        lab.continuation_room(used)
                        require(lab.verify_pair() == previous and seal(parent) == study["admission"],
                                "Unverified generation")
                        require(previous["sequence"] == index and stage_files(lab) == image, "Changed work parent")
                        if index == last:
                            require(study.get("workClean") and len(image) == 66, "No cold authority")
                    if life:
                        life.ready(lab, meta, index, last)
                    if cycle:
                        import market_cycle
                        market_cycle.gate(meta, index, last)
                    if bounded and index:
                        study.setdefault("beforeLoad", []).append(sorted(image.values()))
                    lab.launch(meta, args, env, index, index < last)
                    boot = meta["boots"][-1]
                    boot["verified"] = evidence(lab, boot)
                    require(boot["locked"] == original["locked"], "Unexpected synthetic slots")
                    opening, end = frames(boot)
                    if cycle and index == 3 and last == 5:
                        market_cycle.opened(meta, opening["utc"])
                    if index:
                        boot["previous"] = lab.verify_pair(previous=True)
                        delta = boot["coldDelta"] = difference(close, opening)
                        # A read-only boot does not rotate the native pair.
                        prior = previous if boot["save"] else meta["boots"][index-2]["pair"]
                        require(boot["previous"] == prior and identity(close) == identity(opening) and
                                not any(n for k, n in delta.items() if k not in ("outings", "resting")),
                                "Cold custody mismatch")
                    else:
                        _, debits = imports(rows(boot), 1, roles(meta))
                        require(not any(x["unplaced"] for x in debits), "Unassigned admission debit")
                    orders = iron_orders(boot, orders)["close"]
                    if life:
                        life.check_skills(boot, meta["boots"][index-1] if index else None)
                    if community is not None:
                        life.custody(lab, meta, boot)
                    if index < last:
                        mining_generation(meta, boot)
                        replay(meta["boots"])
                        previous = boot["pair"]
                        require(lab.verify_pair() == previous, "Unverified save")
                        close = end
                        if index == 0:
                            parent = Parent(lab, previous)
                            study["admission"] = seal(parent)
                            image = parent.hashes
                            if cycle:
                                market_cycle.anchor(lab, meta)
                        else:
                            image = stage_files(lab)
                            require(len(image) == 66, "Work image incomplete")
                            if life:
                                life.closed(meta, image)
                                if index == 2:
                                    last = life.limit(meta)
                            study["workClean"] = True
                            if cycle and index == 2 and last == 5:
                                market_cycle.wait(lab, meta, used, parent, image)
                    else:
                        require(lab.verify_pair() == previous and stage_files(lab) == image,
                                "Cold verification wrote data")
                        study["coldFiles"] = len(image)
                        if bounded:
                            study["finalHashes"] = sorted(stage_files(lab).values())
                            require(study["finalHashes"] == sorted(image.values()), "Changed cold image")
                        if "deadlineObserver" in meta:
                            import workshop_trial
                            if community is not None:
                                require(len(meta["boots"]) == life.limit(meta) + 1, "Partial community")
                            study["coldBook"] = workshop_trial.cold_book(meta["boots"], community is not None and last == 2)
                    index += 1
                meta.update(success=True, endMiB=round(lab.usage([lab.stage])/lab.MiB, 1))
            except Exception as ex:
                meta["failure"] = type(ex).__name__
                if isinstance(ex, RuntimeError) and re.fullmatch("[a-zA-Z -]{1,80}", str(ex)):
                    meta["stop"] = str(ex)
                if meta["boots"]:
                    boot = meta["boots"][-1]
                    study.update(blockedAt=boot["index"], suspect=True, custodyCredit=False)
                    if "rows" in boot and "queues" in boot:
                        study["alarms"] = list(alarms(boot))
                    if parent:
                        study["originalIntact"] = seal(parent) == study["admission"]
                        actual = stage_files(lab)
                        study["unchangedOnDisk"] = actual == parent.hashes
                        if life and image is not None:
                            study["unchangedLastImage"] = actual == image
                        if bounded:
                            study["finalHashes"] = sorted(actual.values())
                lab.diagnostics()
                raise
            finally:
                meta["end"] = lab.utc()
                json.dump(meta, receipt, indent=2)
                receipt.write("\n")
    require(not lab.stage.exists(), "Stage remains")
    lab.available(lab.port)
    print("Closed", last-1, "work periods and released stage and port", flush=True)
