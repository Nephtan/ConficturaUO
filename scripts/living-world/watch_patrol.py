"""Single street exposure after normal startup cleanup. No restore or world writes."""
import secrets
import sys
from pathlib import Path

import candidate_image
import peer_visit as peer
import voice_visit as voice
import watch_street as street


LABEL = "lw470"
TREE = candidate_image.ROSTER.tree
REGISTRY = "91d97d618f00c96370ddfd34968d897bb135c1183256061ab7bb012b2707b6ab"
ARGS = [LABEL] + voice.ARGS[1:]
RECEIPT = street.RECEIPT.with_name(LABEL + ".json.gz")
INPUTS = street.INPUTS + ("watch_patrol.py", "WatchPatrol.cs.txt")
HOOKS = street.HOOKS + ("Mobiles/Base/PlayerMobile.cs",)


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the sterile patrol visit")


def script(shared, patrol):
    # Reuse the same three clients, admission, force census, response and native rights recorder.
    source = shared.decode("utf-8-sig").replace("\r\n","\n")
    anchors = ["        [CallPriority(", "        private static void Connect(",
               "        internal static void Panel(", "        private static void Aggression("]
    assert all(source.count(x)==1 for x in anchors)
    start, connect, panel, observe = [source.index(x) for x in anchors]
    assert start < connect < panel < observe
    body = source[connect:panel]
    body = body.replace('            if (Boot == 1)\n                ResidentRegistry.Pause(false);\n','')
    body = body.replace('Report("ready");', 'Observe("ready");')
    body = body.replace('        // At the first End, admit three ordinary residents on the now clear street.\n','')
    head = source[:start].replace("int Boot, Entered", "int Entered")
    code = head + patrol.decode("utf-8-sig").replace("\r\n","\n") + "\n" + body + source[observe:]
    assert "Boot" not in code and code.count("public static void Initialize()")==1
    return code.encode("utf-8")


def observe(path, data):
    if path in street.HOOKS:
        data = street.observe(path, data)
    if path in HOOKS[1:]:
        declaration = b"public override void OnDamage(int amount, Mobile from, bool willKill)"
        assert data.count(declaration)==1
        at = data.index(b"{", data.index(declaration))+1
        data = data[:at] + b"\n            LW.Voices.Wound(this, amount, from, willKill);" + data[at:]
    return data


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.ROSTER.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and not meta["args"]["cold"]
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_", "SF_DIALOGUE"))}
                    == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Patrol candidate")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, script((lab.here/"WatchStreet.cs.txt").read_bytes(), (lab.here/"WatchPatrol.cs.txt").read_bytes()))
    meta["probes"]["Voices"] = lab.sha(target)
    meta["voiceHooks"] = {}
    for path in HOOKS:
        dest = lab.safe(lab.stage/lab.SCRIPT/path)
        before = lab.sha(dest)
        lab.atomic(dest, observe(path, dest.read_bytes()))
        meta["voiceHooks"][path] = [before,lab.sha(dest)]


class Hearing(street.Hearing):
    def actions(self, players):
        # The stock menu was already covered by lw469. Only listen to broadcasts here.
        pass

    def receive(self, player, packet, stamp):
        if packet[0] in (0xAE,0x1C):
            super().receive(player,packet,stamp)


collect = voice.collect


def seal(lab, meta, event):
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 and r["accounts"] == 3 for r in event["rows"]) and not event.get("save")
                and len(event["hearing"]["players"]) == 2 and "failure" not in event["hearing"],
                "Incomplete patrol visit")
    print("Patrol rows",len(event["voices"]),flush=True)
