"""One reviewed Workers Free interaction in a disposable, empty ClassicUO visit.

--check-free-inputs can only compile in the ordinary scratch directory. Only the
separate --workers-free launch can open a synthetic slot or update the meter.
"""
from contextlib import chdir, contextmanager
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time
from zipfile import ZipFile

import candidate_image
import free_component
import peer_visit as peer
import voice_visit as voice

LABEL = "lw478"
TREE = candidate_image.GUIDED.tree
REGISTRY = "65f3741d987a10a8cc1a348c84e4c09505424b465704c65443ee24221fbf13ac"
ARGS = [LABEL] + voice.ARGS[1:]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "free_visit.py",
          "QuietService.cs.txt", "FreeVoice.cs.txt", "FreeLogin.ps1", "peer_visit.py", "viewer.py",
          "free_component.py", "word_choices.py.txt", "candidate_image.py")
MODEL = "@cf/google/gemma-4-26b-a4b-it"
RATES = [9091, 27273]
PYTHON = Path(r"C:\Python313\python.exe")
PREVIOUS = "Evidence/11/checkpoint-a2f5c21614e6.json"
PREVIOUS_SHA = "a328f1b0d492de4dd7da7188cd5ec04f4dee17a443b171fa079488c4abc1c0a1"
PROVIDER_SOURCE = "a2f5c21614e667bd0864ecda8257dc353426cc62a09fe5e9e31d930a30ca414c"
EXTERNAL = {
    "Lab/TestLogin.ps1": "16f0ad490dff41be1e63c7d29eb143ab7cc0df80416cd067703fa5a3cb312d56",
    "Lab/phase.py": "6b2e1c3ce2cb340ef99b13006d8cbb1b370d70fba5d9dc2c186d51a07a1ec601",
    "Lab/stage.py": "4a8206a867cb2d1ed2790e72139d6f70d6546576446743654e7b23c30f1b6004",
    "Lab/server.py": "c108580aee09a6896ddf08a07aa05e1923fba71772e7bc9c153ff5fcd931f212",
    "Lab/storage.py": "4443df69cbce4f73b8829339f8523f7835a33507582e5b13db0a1f7429510e0b",
    "Lab/dialogue_free.py": "aaf18a31d7b7215ce2ec512b005dc888ffc7b3f4cd0db294716c532779a51f92",
    "Dialogue/worker.py": "63a77c266106b5a713eff2a29118700d5ac27d752e322281ca16d2c500db335b",
    "Dialogue/allowance.py": "2a6319a297c3c9a68b55bf35b18ee4776be6b94b597ec2a353b648f1322ff2bd",
    "Dialogue/voices.py": "4695b8d0d3a42c3de67b8fcbeaa6e21049c10720d46df47cef3bb0cd2f63e051",
    "CloudflareCheck.py": "9872905083c279622529cff26a8267d2fef40464d5dbd9673c3b4a7c87938541",
}


def dependencies(lab):
    for file, digest in EXTERNAL.items():
        path = lab.research/file
        lab.require(path.resolve() == path and path.stat().st_nlink == 1 and lab.sha(path) == digest,
                    "Reviewed Free helper changed")
    lab.require(PYTHON.is_file() and PYTHON.resolve() == PYTHON, "Missing isolated interpreter")


def provider_seal(lab):
    # The old archive supplies the unchanged service dependencies, never the
    # current script. Bind both the revised bridge and its companion to M4-242.
    seal = lab.research/PREVIOUS
    lab.require(seal.resolve() == seal and lab.sha(seal) == PREVIOUS_SHA, "Provider archive reference drift")
    record = json.loads(seal.read_bytes())
    files = {k:v for k,v in EXTERNAL.items() if not k.startswith("Lab/")}
    archive = lab.research/record["archive"]
    lab.require(record["candidate"] == PROVIDER_SOURCE and
                archive.resolve() == archive and archive.is_relative_to(lab.research) and
                lab.sha(archive) == record["digest"] and record["dialogue"] == files, "Provider archive changed")
    with ZipFile(archive) as package:
        for name, digest in {**files, "Lab/dialogue_free.py":EXTERNAL["Lab/dialogue_free.py"]}.items():
            lab.require(sha256(package.read(name)).hexdigest() == digest, "Different provider payload")
        path = lab.SCRIPT+"Custom/Shardfolk/DialogueProvider.cs"
        old = package.read("TestShard/"+path).replace(b"\r\n", b"\n")
    chosen = candidate_image.GUIDED
    proof, _, _ = candidate_image.inputs(chosen)
    lab.require(path == candidate_image.GUIDED_PATH and proof["updatedScripts"] == [path] and
                proof["predecessor"] == candidate_image.ROSTER.archive and
                proof["freeWorker"] == free_component.WORKER == sha256(free_component.build(lab.research)).hexdigest(),
                "Supplemental worker or candidate changed")
    with ZipFile(chosen.local) as package:
        current = package.read(path).replace(b"\r\n", b"\n")
    lab.require(sha256(old).hexdigest()=="0184a196d77ab7071b10c423144e4c860e3ea4953836a637210f0fcb876a1a56" and
                sha256(current).hexdigest()=="e1aa5619ee21ea862a443e0a460ac78f403ce57d46b0a53e62e7fbf2c5615cc5" and
                current == lab.safe(lab.stage/path).read_bytes().replace(b"\r\n",b"\n"), "Changed provider bridge")
    return record


def review_form(lab):
    header = ARGS + ["--workers-free"]
    lab.require(__debug__ and sys.argv[1:-3] == header and sys.executable == str(PYTHON)
                and sys.flags.dont_write_bytecode and sys.version_info[:2] == (3, 13),
                "A fresh Free dashboard review is required")
    day, used, setup = sys.argv[-3:]
    lab.require(day == time.strftime("%Y-%m-%d", time.gmtime()) and
                re.fullmatch("[0-9]{1,5}", used) and re.fullmatch("[0-9]{1,2}", setup),
                "Review the current UTC day and usage")
    return dict(day=day, workers_free=True, used=int(used), setup=int(setup),
                model=MODEL, rates=RATES, allow_word=False)


def lock(lab):
    review_form(lab)
    lab.require(lab.port == peer.ADDRESS[1] and not RECEIPT.exists() and
                lab.git("rev-parse", "HEAD:Data") == TREE and not lab.git("status", "--porcelain"),
                "Only the sealed synthetic Free visit")
    dependencies(lab)


@contextmanager
def slot(lab):
    # Keep both supervisors exclusive. Never restore a world or reuse an earlier slot.
    prior = lab.stage
    form = review_form(lab)
    search = sys.path[:]
    with chdir(lab.research):
        try:
            sys.path[:0] = [str(lab.research/"Lab"), str(lab.research/"Dialogue")]
            import server, storage, dialogue_free, allowance
        finally:
            sys.path[:] = search
    for name in ("stage", "phase", "storage", "server", "dialogue_free", "allowance", "voices"):
        file = Path(sys.modules[name].__file__).resolve()
        lab.require(file.relative_to(lab.research).as_posix() in EXTERNAL, "Unexpected helper path")
    dialogue_free.check_form(form, time.time)
    earlier = gzip.decompress(RECEIPT.with_name("lw477.json.gz").read_bytes())
    lab.require(sha256(earlier).hexdigest() == "22699b6cad8bcb8324c3ae14ae9ed6cf671296bce85634e242918bf84f5f7ef2",
                "Prior fallback receipt changed")
    previous = json.loads(earlier)["boots"][0]
    if form["day"] == previous["meterDay"]:
        with allowance.exclusive(allowance.LIVE):
            lab.require(reading(allowance.Meter(allowance.LIVE)) == previous["after"], "Prior usage changed")
    lab.require(allowance.CEILING == 8000 and allowance.RESERVE == 12 and
                allowance.LIMIT == 100 and allowance.utc(time.time() + 900) == form["day"], "Daily reset")
    with server.shard_lock(), free_component.stage(lab.research, server.safe):
        folder = server.slot(LABEL)
        lab.require(folder == lab.research/"Runs"/LABEL and not folder.exists(), "Fresh slot only")
        storage.allocate(folder, "stage", 1600*lab.MiB)
        try:
            lab.stage = folder
            yield
        finally:
            lab.stage = prior
            # Refuse redirects and partial recovery. Remove only this invocation's exact stage.
            lab.require(server.safe(folder) == lab.research/"Runs"/LABEL and
                        server.read(server.safe(folder/"_local/scratch.json")) ==
                        dict(id=LABEL, kind="stage", path=str(folder)), "Unowned stage")
            shutil.rmtree(folder)


def fixture(here):
    # Reuse lw465's empty-world admission and departure, never its outage adapter.
    old = (here/"QuietService.cs.txt").read_text("utf-8")
    parts = old[old.index("using System;"):old.index("        internal static bool Queue(")]
    parts += old[old.index("        private static void Heard("):old.index("        private static void Command(")]
    parts += old[old.index("        private static void Leave("):old.index("        private static void Report(")]
    for before, after in (
        ("Entered, Left, Steps, Previous, Count, Answers", "Entered, Left, Count, Answers"),
        ("        private static bool Ready, Corrected, Issued, Sold;\n", ""),
        ("        private static DialogueProvider.Request Held;\n", ""),
        ("!DialogueProvider.Available && ResidentRegistry", "DialogueProvider.Available && ResidentRegistry"),
        ("Sites[i], i == 0", "Sites[i], i == 2"),
        ('"Torin", "Crafter", "blacksmith"', '"Torin", "Socialite", null'),
        ("index == 0 ? AccessLevel.Owner", "index == 2 ? AccessLevel.Owner"),
        ("DialogueProvider.Simulate();",
         'Need(!DialogueProvider.Details && DialogueProvider.Report().StartsWith("Dialogue Free."), "mode");'),
        ("            Core.Slice += Inspect;\n", ""),
        ("Previous = (int)Seats[0].AccessLevel;\n            Ready = true;", 'Flag("all-in");'),
    ):
        assert parts.count(before) == 1
        parts = parts.replace(before, after)
    return (parts + (here/"FreeVoice.cs.txt").read_text("utf-8")).encode()


def prepare(lab, meta, env):
    dependencies(lab)
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.GUIDED.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and not meta["args"]["cold"] and not meta["edits"]
                and not any((lab.stage/p).exists() for p in ("Saves", "ShardfolkState", "_lab"))
                and {k.upper() for k in env if k.upper().startswith(("SF_", "LW_SEAT_"))} == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Fresh Player visit")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    lab.require(lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"],
                "Unregistered probe")
    lab.atomic(target, fixture(lab.here))
    meta["probes"]["Voices"] = lab.sha(target)
    for file in ("DialogueProvider.cs", "LocalTalk.cs", "SocialTalk.cs", "ResidentCommands.cs"):
        relative = lab.SCRIPT + "Custom/Shardfolk/" + file
        staged = lab.safe(lab.stage/relative)
        lab.require(staged.read_text("utf-8-sig") == (lab.root/relative).read_text("utf-8-sig"),
                    "Unexpected dialogue hook")
        meta.setdefault("unchangedDialogue", {})[file] = lab.sha(staged)
    meta["providerSeal"] = provider_seal(lab)["candidate"]
    meta["freeWorker"] = free_component.WORKER


def compile_only(lab, meta, env, details):
    from reservation_exchange import COMPILER
    lab.require(lab.stage.parent == lab.scratch and not any(k.startswith("SF_DIALOGUE") for k in env),
                "Offline scratch only")
    files = sorted((lab.stage/lab.SCRIPT).rglob("*.cs"))
    cfg = lab.safe(lab.stage/"Data/System/CFG/Assemblies.cfg")
    refs = cfg.read_text("utf-8-sig").splitlines() + ["ConficturaServer.exe"]
    rsp = ["/nologo", "/target:library", "/define:Framework_2_0", "/out:visit-check.bin"]
    rsp += ["/reference:"+item for item in refs]
    rsp += ['"'+str(lab.safe(p).relative_to(lab.stage))+'"' for p in files]
    lab.atomic(lab.stage/"visit.rsp", ("\n".join(rsp)+"\n").encode("utf-8-sig"))
    print("Scripts", len(files), "registry inputs", details["inputs"], "probe", meta["probes"]["Voices"], flush=True)
    lab.command([str(COMPILER), "/noconfig", "@visit.rsp"], "visit-check.log", env)
    log = (lab.stage/"visit-check.log").read_text(errors="replace")
    print("Compile only, warnings", log.count("warning CS"), "errors", log.count("error CS"), flush=True)
    lab.require(details["inputs"] == REGISTRY, "Inputs changed")


def arm(lab, meta, env):
    # Both seals must hold. The older provider archive never supplies gameplay code.
    import allowance, dialogue_free, server
    lock(lab)
    form = review_form(lab)
    lab.require(lab.stage == server.slot(LABEL) and meta["registryProof"]["inputs"] == REGISTRY
                and candidate_image.GUIDED.archive == meta["candidate"] and meta["dataTree"] == TREE
                and meta["exe"] == candidate_image.SHA and meta["head"] == lab.git("rev-parse", "HEAD")
                and meta["voiceInputs"] == {f:lab.sha(lab.here/f) for f in INPUTS} and
                not any((lab.stage/n).exists() for n in ("_lab", "Saves", "ShardfolkState")),
                "Fresh reviewed stage only")
    server.safe(lab.stage/"_lab").mkdir()
    records = {role:{"login":env["SF_NAME_"+role],
                    "pass":env["LW_VISIT_SECRET" if i == 0 else "LW_SEAT_"+role]}
               for i, role in enumerate(peer.ROLES)}
    shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    run = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-File", str(lab.here/"FreeLogin.ps1")],
                         input=json.dumps(records).encode("ascii"), capture_output=True, timeout=25,
                         cwd=lab.stage, env=dict(lab.environment(lab.stage), SF_LAB_FIXTURE="synthetic"),
                         creationflags=subprocess.CREATE_NO_WINDOW)
    lab.require(run.returncode == 0 and not run.stdout and not run.stderr and
                server.safe(lab.stage/"_lab/synthetic.dpapi").is_file() and
                server.fixture_settings(LABEL, "server") == records, "Synthetic fixture protection failed")
    dependencies(lab)
    record = provider_seal(lab)
    lab.require(record["candidate"] == meta["providerSeal"] and
                lab.sha(free_component.verify(lab.research,server.safe)) == meta["freeWorker"] == free_component.WORKER,
                "Provider seal changed")
    approval = dialogue_free.confirm(record, form, EXTERNAL)
    with allowance.exclusive(allowance.LIVE):
        meter = allowance.Meter(allowance.LIVE)
        lab.require(approval["available"] > 0 and not approval["words"] and
                    approval["day"] == allowance.utc(time.time()+900) and
                    approval["attempts"] == meter.read()["attempts"], "No reviewed Free allowance")
        meta["provider"] = dict(day=meter.day, free=True, model=MODEL, rates=RATES,
                                reserve=allowance.RESERVE, ceiling=allowance.CEILING, limit=allowance.LIMIT,
                                oneWord=False, protectedSeats=3, files=EXTERNAL, before=reading(meter))
    env.update(SF_LAB_FIXTURE="synthetic", SF_LAB_ROOT=str(lab.stage), SF_DIALOGUE_MODE="workers-free",
               SF_DIALOGUE_PYTHON=str(PYTHON))


def reading(meter):
    # Do not copy the account-wide reading, account identifiers, or helper output into the receipt.
    state = meter.read()
    return {key:state[key] for key in ("attempts", "settled", "reserved", "counts", "locked", "inTokens", "outTokens")}


class Hearing(voice.Hearing):
    def actions(self, players):
        switches = self.evidence.setdefault("switches", [])
        if len(switches) < 3:
            flag, command = (("all-in","off"), ("first","on"), ("second","off"))[len(switches)]
            if self.signaled(flag):
                players[1].s.sendall(peer.speak("[BotLlm " + command))
                switches.append([command, peer.qpc()])
                print("Synthetic operator requested", command, flush=True)


def collect(lab, event, folder):
    import allowance
    voice.collect(lab, event, folder)
    with allowance.exclusive(allowance.LIVE):
        meter = allowance.Meter(allowance.LIVE)
        event["meterDay"] = meter.day
        event["after"] = reading(meter)


def seal(lab, meta, event):
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 for r in event["rows"]) and not event.get("save")
                and len(event["hearing"]["players"]) == 2 and "failure" not in event["hearing"],
                "Incomplete Free visit")
    event["freeVisit"] = summary(meta)
    print("Validated local, assisted and local replies", event["freeVisit"], flush=True)


def summary(data):
    # A normal launch and exit do not prove inference. Reconcile both local controls,
    # the real worker settlement, delivery at the server, and each listener's packet.
    if not __debug__:
        raise RuntimeError("Enable assertions")
    assert not data["edits"] and data["head"] == data["source"] and data["providerSeal"] == PROVIDER_SOURCE
    assert data["freeWorker"] == free_component.WORKER
    assert data["args"]["label"] == LABEL and data["args"]["world"] == "empty"
    assert data["dataTree"] == TREE and data["candidate"] == candidate_image.GUIDED.archive
    assert data["exe"] == candidate_image.SHA and data["registryProof"]["inputs"] == REGISTRY
    boot, = data["boots"]
    settings, after = data["provider"], boot["after"]
    before = settings["before"]
    assert settings == dict(day=boot["meterDay"], free=True, model=MODEL, rates=RATES, reserve=12,
                            ceiling=8000, limit=100, oneWord=False, protectedSeats=3, files=EXTERNAL, before=before)
    assert not before["locked"] and not after["locked"] and before["attempts"] + 1 == after["attempts"] <= 100
    assert after["counts"] == dict(before["counts"], ok=before["counts"]["ok"]+1)
    assert after["reserved"] == before["reserved"]
    p, c = (after[key] - before[key] for key in ("inTokens", "outTokens"))
    charge = (p*RATES[0]+c*RATES[1]+999999)//1000000
    assert 0 < p <= 1024 and 0 < c <= 64 and 0 < charge == after["settled"] - before["settled"] <= 12
    h = boot["hearing"]
    assert (boot["shutdownMarks"] == dict(exiting=1, shutdown=1, done=True)
            and boot["client"]["exit"] == 0 and boot["client"]["established"] and "failure" not in h
            and not boot["save"] and boot["rows"][-1]["clients"] == 0
            and all(r["accounts"] == 4 and r["bodies"] == 2 and r["healthy"] == "True" and
                    r["saves"] == 0 for r in boot["rows"]))
    rows = [r.split("\t") for r in boot["voices"]]
    ticks = [int(r[1]) for r in rows]
    assert ticks == sorted(ticks)

    def many(key):
        return [r for r in rows if r[0] == key]

    def fields(key):
        return [" ".join(r[2:]) for r in many(key)]

    cast, = many("cast")
    assert len(set(cast[2:9])) == 7 and int(cast[10]) > 0
    assert not many("fail") and int(cast[9]) == h["hz"] and fields("ready") == ["7 7 7"]
    assert sorted(r[2] for r in many("in")) == sorted(r[2] for r in many("out")) == ["0","1","2"]
    assert fields("cmd") == [
        "2 Owner botllm False 1 False 0", "0 Player folktalk False 1 False 0",
        "2 Owner botllm True 2 False 0", "0 Player folktalk True 2 True 0",
        "2 Owner botllm False 3 False 1", "0 Player folktalk False 3 False 1"]
    assert [pair[0] for pair in h["switches"]] == ["off","on","off"]
    assert [r[2:] for r in many("ask") if r[5] == "True"] == [["0","0","Joy","True","Player","True","False"]]*3
    frame, = fields("frame")
    assert frame in ("1 Socialite Joy Quiet noWord", "1 Socialite Joy Market noWord")
    assert [r[0] if r[0] != "result" else r[2] for r in rows
            if r[0] in ("cmd","frame","answer","result","out")] == (
                "cmd cmd answer cmd cmd topic frame ok answer cmd cmd answer out out out").split()
    assert fields("result")[0] == "topic 0 0" and many("result")[1][4] == "0"
    elapsed = int(many("result")[1][3])
    assert 0 <= elapsed < 4000
    answers = many("answer")
    assert [r[2:7] for r in answers] == [[str(i), "0", cast[6], "Resident/Joy", "7"] for i in (1,2,3)]
    assert [" ".join(r[7:]) for r in answers] == [
        "Player False 1 False 0 1", "Player True 2 True 1 1", "Player False 3 False 1 2"]
    for i, (_, stamp) in enumerate(h["switches"]):
        boundary = int((many("in")[-1:] + answers)[i][1])
        assert boundary <= stamp < int(answers[i][1])
    assert [r[3:] for r in many("state") if r[2] == "reply"] == [
        s.split() for s in ("1 False 0 0 0 0 False", "2 True 1 1 0 0 False", "3 False 1 1 0 0 False")]
    assert fields("state")[-1] == "end 3 False 1 1 0 0 False"
    cuts = many("cut")
    assert cuts[-1][2] == "end" and cuts[-1][3:5] == ["7","7"]
    assert cuts[0][2] == "started" and len(cuts) == len(many("state"))
    assert [r[3:5] for r in cuts if r[2] == "reply"] == [["7","0"]]*3
    assert int(cuts[0][9]) > 0 and all(r[5:] == ["Player","100","7","0",cuts[0][9],cast[10],
                                               "True","True","True"] for r in cuts)
    local = sha256(b"I like hearing a table of strangers start laughing together.").hexdigest()
    assert [p["seat"] for p in h["players"]] == [1,2] and len(h["heard"]) == 6
    sequences = []
    for seat in (1,2):
        packets = [pkt for pkt in h["heard"] if pkt[1] == seat]
        assert len(packets) == 3
        for i, pkt in enumerate(packets):
            assert pkt[2:5] == [4, 0xAE, 0] and re.fullmatch("[a-f0-9]{64}", pkt[5])
            assert int(answers[i][1]) <= pkt[0] < int((answers + many("out"))[i+1][1])
        sequences.append([pkt[-1] for pkt in packets])
    assert sequences[0] == sequences[1] == [local, sequences[0][1], local] and sequences[0][1] != local
    return dict(local=2, assisted=1, listeners=2, workerMs=elapsed, prompt=p, completion=c, neurons=charge,
                speaker=cast[6], reply=sequences[0][1])
