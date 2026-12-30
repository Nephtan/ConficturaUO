"""Offline checks for the one full-world Owner registration. No game or network activity."""
from dataclasses import replace
from pathlib import Path
import subprocess
import sys
import tempfile

import lab
import observer_build
import observer_policy as policy
from observer_records import Journal, Pilot
import owner_world as world
from check_observer import BASE, EXTERNAL, KEY, TAG, io, refuses


def model():
    comparison = []
    base = replace(BASE, handles=438, private=530894848, virtual=847564800)
    facts = {k:True for k in policy.REQUIRED}

    def check(guard, i, meter, town, expected, warning=None):
        verdict = guard.pulse(KEY, i, meter, town, facts)
        assert verdict.why == expected, (i, meter, town, expected, verdict)
        flags = sum(1 if j == 1 else 2 for j in guard.counts.flags)
        assert warning is None or warning == flags, (i, warning, flags)
        floor = guard.counts.floors[-1] if guard.counts.floors else -1
        row = [*vars(meter).values(), *(town or (-1,)*4), flags, floor]
        comparison.append(" ".join(map(str, row))+"|"+",".join(expected))

    def series(handles, expected=(), warning=None, pressure=False):
        guard = world.OwnerEnvelope(KEY)
        comparison.append("#")
        for i, v in enumerate(handles):
            last = i == len(handles)-1
            queues = (4,0,0,17+i) if pressure else (4,0,0,17)
            check(guard, i, replace(base, ms=i*5000, handles=v), queues if i else None,
                  expected if last else (), warning if last else None)

    small = policy.Observer(KEY)
    assert small.pulse(KEY, 0, base, None, facts).why == ("process-budget",)
    for field in ["private", "virtual", "threads"]:
        limit = 48 if field == "threads" else 1792*policy.MIB
        for value in [limit-1, limit]:
            comparison.append("#")
            check(world.OwnerEnvelope(KEY), 0, replace(base, **{field:value}), None,
                  ("process-budget",) if value == limit else ())
    for stride in (1, 3):
        for target in ("handles", "timers", "waiting", "routes", "reserved", "waiting-total", "both"):
            guard = world.OwnerEnvelope(KEY)
            origin = int(target not in ("handles", "timers"))
            n = 4*stride+origin
            comparison.append("#")
            for i in range(n+1):
                step = max(0, (i-origin)//stride)
                meter = replace(base, ms=i*5000, handles=438+(step if target == "handles" else 0),
                                queue=step if target == "timers" else 0)
                # Growth of either population must remain visible through changes in the other.
                residents = step if target in ("waiting", "both") else 0
                total = 15 + (step if target in ("waiting-total", "both") else 0)
                w = "0123"[:residents]+f":{total-residents-2}:2:{total}" if i else ""
                r, s = ("0123"[:step] if target == name else "" for name in ("routes", "reserved"))
                town = world.OwnerStream.town(i, w, r, s, 66999)
                alarms = ("waiting", "waiting-total") if target == "both" else (target,)
                expected = alarms if target != "handles" and i == n else ()
                flag = (1 if stride == 1 else 2) if target == "handles" and i == n else 0
                check(guard, i, meter, town, expected, flag)
    # Both raw flags survive, including on the exact sample of an unrelated hard stop.
    series(list(range(432,445)), warning=3)
    series(list(range(432,438)), ("waiting-total",), warning=1, pressure=True)
    series([511])
    series([512], ("startup",))
    series([432,495])
    series([432,496], ("handle-jump",))
    series([432,495,527])
    series([432,495,528], ("handle-minute",))
    series([432]+[480]*12+[528])  # the earlier low is outside the trailing minute
    series([432]+[480]*11+[528], ("handle-minute",))
    for opening, ceiling in ((432,624), (500,640)):
        prefix = [opening]+[opening+60]*13+[opening+120]*13
        if opening == 432:
            prefix += [opening+170]*13
        series(prefix+[ceiling-1])
        series(prefix+[ceiling], ("handle-budget",))
    series([432]+[492]*13+[552]*13+[559]*94)
    series([432]+[492]*13+[552]*13+[560]*94, ("high-floor",))
    series([432]*60+[444]*60+[456]*61, ("rising-floor",))
    series([432+i//120 for i in range(1081)], ("slow-drift",))
    print("Raw rises annotated. Both growth strides stop on timers and all four queue series.")
    return comparison


def mixed(folder, comparison):
    read = world.OwnerStream.town
    assert read(1, "3102:9:1:14", "10", "32", 14) == (4,2,2,14)
    assert read(2, ":0:3:3", "", "", 30) == (0,0,0,3)
    for code, inputs in (
            ("queue-source", [("00:1:0:3","",""), ("4:0:0:1","",""), (":0:0:0","4",""),
                              (":0:0:0","","22"), (":0:0:0","","4")]),
            ("waiting-schema", [("0123","",""), ("01:-1:0:1","",""), (":1:0:1:0","",""),
                                ("0:1::2","",""), (":01:0:1","","")]),
            ("waiting-count", [("01:1:1:3","",""), (":100:0:100","","")])):
        for w,r,s in inputs:
            with refuses(code):
                read(1, w, r, s, 90)
    with refuses("queue-source"):
        read(0, ":0:0:0", "", "", 100)
    with refuses("waiting-size"):
        world.OwnerEnvelope(KEY).pulse(KEY, 1, BASE, (1,0,0), {})
    # Exercise the exact injected collector and native growth mirror with synthetic
    # bindings. No server, network, real citizens or original account payloads.
    envelope = (lab.here/"ObserverEnvelope.cs.txt").read_text("utf-8-sig")
    for old, new in world.ENVELOPE:
        assert envelope.count(old) == 1
        envelope = envelope.replace(old, new)
    source = (lab.root/observer_build.CUSTOM/"ActorRoutine.cs").read_text("utf-8-sig")
    owns = source[source.index("internal static bool OwnsRoutine("):source.index("internal static void RegisterCitizen(")]
    code = envelope + """
namespace LW {
    public static class Session {
        public static string Key(Mobile m, string cause) {
            ObserverIO.Check(m.Serial >= 0 && m.Serial < 4, cause);
            return m.Serial.ToString();
        }
    }
}
public class Mobile {
    public int Serial;
    public bool Deleted;
    public Map Map = new Map();
}
public class ResidentMobile : Mobile {}
public enum AIType { AI_Citizen, Other }
public class BaseCreature : Mobile {
    public AIType AI;
    public object AIObject, ControlMaster, SummonMaster, Account;
    public bool Player, Controlled, Summoned;
}
public class Map {
    public static Map Internal = new Map();
    public bool Active = true;
    public Map GetSector(Mobile m) { return this; }
}
public class ResidentRegistry {
    public static object ActiveProfile(Mobile m) { return m; }
}
public class ObserverIO {
    public static void Check(bool ok, string why) { if (!ok) throw new Exception(why); }
}
public class World {
    public static Dictionary<int, Mobile> Mobiles = new Dictionary<int, Mobile>();
    public static Mobile FindMobile(int id) { return Mobiles[id]; }
}
public static class Mixed {
    private sealed class Entry { public Mobile Actor; public LinkedListNode<Entry> Slot; }
    private static Dictionary<Mobile, Entry> Entries = new Dictionary<Mobile, Entry>();
    private static LinkedList<Entry> Waiting = new LinkedList<Entry>();
    """ + owns + observer_build.WAITING_CENSUS + """
    static Entry Add(Mobile m) {
        var entry = new Entry { Actor = m };
        World.Mobiles.Add(m.Serial, m);
        Entries.Add(m, entry);
        entry.Slot = Waiting.AddLast(entry);
        return entry;
    }
    static void Reject(string label) {
        int r, t;
        try { ObserverCensus(out r, out t); }
        catch (Exception e) { if (e.Message == label) return; throw; }
        throw new Exception("Missed "+label);
    }
    public static int Verify(string path) {
        int r, t;
        for (int i = 0; i < 4; ++i) Add(new ResidentMobile { Serial = i });
        var npc = new BaseCreature { Serial = 4 };
        Entry a = Add(npc);
        Entry b = Add(new BaseCreature { Serial = 5, Map = new Map { Active = false } });
        if (ObserverCensus(out r, out t) != "0123:1:1:6" || r != 4 || t != 6) throw new Exception("mixed");
        npc.Controlled = true; Reject("waiting-citizen"); npc.Controlled = false;
        npc.Deleted = true; Reject("waiting-citizen"); npc.Deleted = false;
        npc.Account = new object(); Reject("waiting-citizen"); npc.Account = null;
        npc.AI = AIType.Other; Reject("waiting-citizen"); npc.AI = AIType.AI_Citizen;
        Entries[npc] = b; Reject("waiting-binding"); Entries[npc] = a;
        b.Slot.Value = a; Reject("waiting-binding"); b.Slot.Value = b;
        World.Mobiles[4] = new Mobile(); Reject("waiting-binding"); World.Mobiles[4] = npc;
        Add(new ResidentMobile { Serial = 6 }); Reject("waiting-resident");
        LW.ObserverEnvelope guard = null;
        int count = 0;
        foreach (string row in System.IO.File.ReadLines(path)) {
            if (row == "#") { guard = new LW.ObserverEnvelope(); continue; }
            string[] parts = row.Split('|');
            int[] v = Array.ConvertAll(parts[0].Split(' '), Int32.Parse);
            string reason = guard.Pulse(v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7],v[8],v[9],v[10],v[11],v[12]);
            if ((reason ?? "") != parts[1] || guard.Warning != v[13] || guard.Floor != v[14])
                throw new Exception("mirror "+row+" "+reason);
            ++count;
        }
        return count;
    }
}
"""
    (folder/"mixed.cs").write_text(code, encoding="utf-8-sig")
    (folder/"mixed.txt").write_text("\n".join(comparison), encoding="ascii")
    result = subprocess.run([lab.pwsh, "-NoProfile", "-NonInteractive", "-Command",
                             "$ErrorActionPreference='Stop'; Add-Type -Path './mixed.cs'; "
                             "[Mixed]::Verify((Resolve-Path -LiteralPath './mixed.txt').Path)"],
                            cwd=folder, timeout=60, capture_output=True, text=True)
    assert not result.returncode and int(result.stdout) == len(comparison)-comparison.count("#"), result.stderr[-1200:]
    print("Mixed ownership and both native/host waiting series matched", result.stdout.strip(), "pulses")


def roster(folder):
    for i, count in enumerate([1491, 1, 1490, 1492]):
        ledger = Journal(folder/str(i), TAG)
        try:
            stream = world.OwnerStream(ledger, Pilot(ledger, None), KEY)
            def feed(kind, raw):
                stream.feed(kind, 100001, raw, EXTERNAL, lambda:100005, [1, 0, 0])
            feed("configured","1")
            for bad in ("0,800483,66993", "1505,800483,66993", "1490,788860,66520"):
                with refuses("owner-world"):
                    feed("setup", bad+",11,12,13,14")
            feed("setup","1490,800483,66993,11,12,13,14")
            row = [0,100000,438,24,530894848,847564800,3,0,0,0,
                   0,0,6432143,432134,6,5,3212321,0,0,0,0,-1,0,0,0,20000,count,4,1,800483,66993]
            pulse = " ".join(map(str,row))+"||||"+io(0,100000)+"|"
            if count == 1491:
                feed("pulse",pulse)
                assert stream.started and stream.terminal()["disabled"] == 1490
                stream.feed("login", 102001, "102000 3", EXTERNAL, lambda:102005, [1, 0, 0])
                row[0:2] = [1,105000]
                row[8], row[22], row[28] = 20, 102000, 0
                pulse = " ".join(map(str,row))+"|2301:7:2:13|20|13|"+io(1,105000)+"|"
                stream.feed("pulse", 105001, pulse, EXTERNAL, lambda:105005, [1, 0, 0])
                assert ledger.read("health",1)[1:4] == ["2301:7:2:13","20","13"]
                assert list(stream.model.all_waiting) == [13] and list(stream.model.queues[1]) == [4]
            else:
                with refuses("pulse-stop"):
                    feed("pulse",pulse)
                assert stream.model.stop.why == ("roster",)
        finally:
            ledger.stream.close()
    print("Missing, extra, wrong world and mismatched slot counts rejected.")


def fixtures(folder):
    # No real files in adversarial controls.
    root = folder/"fixture"
    for key in world.PAYLOAD:
        dest = root/"Saves"/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(b"x")
    stage = root/"Saves"
    sample = world.inventory(stage,False)
    for name in ("Accounts", "ChatBeta8"):
        extra = stage/name
        extra.mkdir()
        with refuses("not-unpaired-legacy-world"):
            world.check_copy(stage,sample)
        extra.rmdir()
    (stage/"Mobiles/Mobiles.bin").write_bytes(b"y")
    with refuses("changed-world-copy"):
        world.check_copy(stage,sample)
    (root/"ShardfolkState").mkdir()
    with refuses("not-unpaired-legacy-world"):
        world.inventory(stage,False)
    orig = world.inventory(world.SOURCE,True)
    world.check_indices(world.SOURCE)
    assert orig == world.inventory(world.SOURCE,True)
    print("Matched 11 original world files and all indexes. No credential or chat file read.")


if __name__ == "__main__":
    assert __debug__ and sys.dont_write_bytecode and sys.argv[1:] == ["--offline"]
    comparison = model()
    with tempfile.TemporaryDirectory() as folder:
        mixed(Path(folder), comparison)
        roster(Path(folder))
        fixtures(Path(folder))
