"""Offline, synthetic Admin checks. No login data, server, player or socket."""
from pathlib import Path
import hmac
import json
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import admin_shard as admin
import admin_box as box
import admin_link as link
import admin_window as ui
import lab
from observer_records import Fault
from observer_build import COMPILER, COMPILER_PIN


STUB = r"""
namespace Server {
    public enum AccessLevel { Player, Administrator, Owner }
    public class Mobile {
        public bool Deleted, Player=true;
        public int Serial;
        public object Backpack = new object();
        public Accounting.Account Account;
        public Network.NetState NetState;
        public AccessLevel AccessLevel=AccessLevel.Owner;
    }
    public class CallPriorityAttribute : System.Attribute { public CallPriorityAttribute(int i) {} }
    public class EventSink { public static System.Action WorldLoad; }
    public class World {
        public static Mobile Target;
        public static Mobile FindMobile(int i) { return Target; }
        public static System.Collections.ArrayList Items, Mobiles;
    }
    public class Core {}
    public class ScriptCompiler { public static System.Reflection.Assembly[] Assemblies; }
    public class ObserverIO {
        public static void Stop(string reason) { throw new System.InvalidOperationException(reason); }
        public static bool Freeze, Entered;
        public static System.Func<Network.NetState,Mobile,int,bool> AdmitSlot;
        public static System.Func<Network.NetState,Mobile,bool> EnterSlot;
        public static void Check(bool ok,string k) { if(!ok)throw new System.ArgumentException(k); }
    }
}
namespace Server.Network {
    public class NetState {
        public Mobile Mobile;
        public Accounting.Account Account;
        public System.Net.IPAddress Address=System.Net.IPAddress.Loopback;
    }
}
namespace Server.Accounting {
    public class Account {
        public string Username;
        public bool Banned, Removed, Restricted;
        public bool HasAccess(System.Net.IPAddress address) {
            return !Restricted && address.Equals(System.Net.IPAddress.Loopback);
        }
        public AccessLevel AccessLevel=AccessLevel.Owner;
        public Mobile[] Slots = new Mobile[7];
        public int Length { get { return Slots.Length; } }
        public Mobile this[int i] {get {return Slots[i];}}
        public void ForgetPrivateLogin(){Removed=true;}
    }
    public class Accounts {
        public static Account Primary;
        public static int Count=12;
        public static Account GetAccount(string id){return Primary;}
    }
}
namespace Server.Mobiles { public class PlayerMobile : Mobile { } }
namespace Server.Items {
    public class AccessLevelStone {
        public Mobile Owner;
        public AccessLevel NextAccessLevel;
        public bool IsChildOf(object pack) { return pack==Owner.Backpack; }
    }
}
namespace LW {
    internal class WatchBritain { public static PlayerMobile Guest; }
    internal class Session { public static int Locked; public static void Stone(bool flag){} }
    public class Test {
        private static void Need(bool yes) { if(!yes)throw new System.Exception(); }
        public static int Main(string[] args) {
            AdminStartup.Phase=AdminStartup.Step.Initialize;
            try {
                try { throw new System.UnauthorizedAccessException("private sentinel"); }
                catch (System.Exception ex) { AdminStartup.Fail(new System.Reflection.TargetInvocationException(ex)); }
                return 10;
            } catch (System.InvalidOperationException stop) {
                Need(System.Text.RegularExpressions.Regex.IsMatch(stop.Message,"^startup-initialize-denied-[a-p]{8}$"));
            }
            AdminStartup.Phase=AdminStartup.Step.Open;
            try { AdminStartup.Fail(new System.Xml.XmlException("private sentinel")); return 11; }
            catch (System.InvalidOperationException stop) { Need(stop.Message=="private-runtime"); }
            Environment.SetEnvironmentVariable("SF_NAME_owner","Admin");
            Environment.SetEnvironmentVariable("SF_NAME_player",null);
            Environment.SetEnvironmentVariable("SF_NAME_player2",null);
            Account a=Accounts.Primary=new Account{Username="Admin"};
            Account other=new Account{Username="Other"};
            Mobile m=World.Target=new PlayerMobile{Account=a,Serial=101};
            a.Slots[3]=m;
            AdminAdmission.Loaded(other);
            Need(other.Removed);
            AdminAdmission.Loaded(a);
            if(args.Length>0) {
                if(args[0]=="duplicate")AdminAdmission.Loaded(a);
                if(args[0]=="banned")a.Banned=true;
                if(args[0]=="restricted")a.Restricted=true;
                if(args[0]=="missing")Environment.SetEnvironmentVariable("SF_NAME_owner",null);
                if(args[0]=="alias")Environment.SetEnvironmentVariable("SF_NAME_player2","Other");
                if(args[0]=="slot")m.Account=other;
                if(args[0]=="rank")m.AccessLevel=AccessLevel.Administrator;
                if(args[0]=="account")a.AccessLevel=AccessLevel.Administrator;
                try { AdminAdmission.Bind(); } catch(ArgumentException){return 0;}
                return 1;
            }
            Need(AdminAdmission.Bind()==a && AdminAdmission.Body(null));
            NetState first=new NetState{Account=a}, second=new NetState{Account=a};
            Need(!AdminAdmission.Request(first,"Other",false));
            Need(!AdminAdmission.Request(second,"Admin",true));
            Need(AdminAdmission.Request(first,"ADMIN",false));
            AdminAdmission.Accepted(first,false);
            Need(!AdminAdmission.Request(first,"Admin",false));
            Need(AdminAdmission.Request(second,"Admin",true));
            AdminAdmission.Accepted(second,true);
            Need(a.Removed && !AdminAdmission.Request(second,"Admin",true));
            Need(!ObserverIO.AdmitSlot(first,m,3) && !ObserverIO.AdmitSlot(second,m,0));
            Need(ObserverIO.AdmitSlot(second,m,3) && !ObserverIO.AdmitSlot(second,m,3));
            Need(!ObserverIO.EnterSlot(second,m));
            m.NetState=second; second.Mobile=m;
            Need(ObserverIO.EnterSlot(second,m) && AdminAdmission.Login(m) && !ObserverIO.EnterSlot(second,m));
            ObserverIO.Entered=true;
            AccessLevelStone s=new AccessLevelStone{Owner=m,NextAccessLevel=AccessLevel.Owner};
            m.AccessLevel=AccessLevel.Player;
            Need(!AdminAdmission.Body(m));
            AdminAdmission.Swapped(m,s);
            Need(AdminAdmission.Body(m) && a.AccessLevel==AccessLevel.Owner);
            m.AccessLevel=AccessLevel.Owner; s.NextAccessLevel=AccessLevel.Player;
            AdminAdmission.Swapped(m,s);
            Need(AdminAdmission.Body(m));
            a.Slots[3]=null;
            Need(!AdminAdmission.Body(m));
            return 0;
        }
    }
}
"""


def links():
    visit = "ab"*16
    port, remote = 4000, 10001
    rows = [("server",2,0), ("server",5,remote), ("client",5,remote)]
    server = SimpleNamespace(key=(1,500), pid=1, poll=lambda:None, _handle=9)
    client = SimpleNamespace(key=(2,900), pid=2, poll=lambda:None, _handle=10)
    job = SimpleNamespace(audit=lambda:None, members=lambda:{1,2})
    tokens = SimpleNamespace(verify=lambda handle:None)

    def service(witness, page, data=rows):
        with patch.object(link.win, "peers", return_value=data):
            witness.service(page,port,job,server,client,tokens)

    def issue(witness, page, n, tag=visit, service_id=server.key, player_id=client.key, local=port, other=remote):
        slot = n*128
        nonce = bytes([n])*16
        msg = link.pair(tag,n,service_id,player_id,local,other,nonce)
        page[slot+8:slot+24] = nonce
        struct.pack_into("<i",page,slot+4,other)
        page[slot+24:slot+56] = hmac.digest(witness.key,b"request|"+msg,"sha256")
        page[slot] = n
        return msg

    witness, page = link.Witness(visit), bytearray(4096)
    service(witness,page)
    assert not witness.count and not any(page)
    for n in (1,2):
        msg = issue(witness,page,n)
        service(witness,page)
        assert witness.count == n and page[n*128+88] == n
        assert page[n*128+56:n*128+88] == hmac.digest(witness.key,b"verified|"+msg,"sha256")
        assert page[n*128+56:n*128+88] != page[n*128+24:n*128+56]
        service(witness,page)
        assert witness.count == n
    issue(witness,page,3)
    service(witness,page)
    assert witness.count==2 and not any(page[3*128+56:3*128+89])

    def reject(change=None, data=rows, expected="link-request", **kwargs):
        witness, page = link.Witness(visit), bytearray(4096)
        issue(witness,page,1,**kwargs)
        if change:
            change(page)
        prior = bytes(page)
        try:
            service(witness,page,data)
        except Fault as e:
            assert e.code==expected and witness.count==0 and bytes(page[128+56:128+89])==prior[128+56:128+89]
            return
        raise AssertionError("Unverified socket admitted")

    reject(tag="cd"*16)
    reject(service_id=(1,501))
    reject(player_id=(2,901))
    reject(player_id=(3,900))
    reject(local=port+1)
    reject(other=port,expected="link-port")
    reject(lambda p:p.__setitem__(128,2),expected="link-order")
    reject(lambda p:p.__setitem__(216,1),expected="link-order")
    reject(lambda p:p.__setitem__(136,2))
    reject(lambda p:p.__setitem__(152,p[152]^1))
    for broken in (rows[1:], rows[:2], rows[:1]+rows[2:], rows+[rows[1]],
                   rows[:2]+[("client",8,remote)], rows[:2]+[("client",5,remote+1)]):
        reject(data=broken,expected="link-no-pair")
    with patch.object(client,"poll",return_value=0):
        reject(expected="link-owners")
    with patch.object(job,"members",return_value={1,2,3}):
        reject(expected="link-owners")
    stale, page = link.Witness(visit),bytearray(4096)
    issue(stale,page,1)
    with patch.object(link.win,"peers",side_effect=lambda *_:(page.__setitem__(136,2),rows)[1]):
        try:
            stale.service(page,port,job,server,client,tokens)
        except Fault as e:
            assert e.code=="link-changed" and not stale.count and not page[216]
        else:
            raise AssertionError("Changed request approved")
    print("Two authenticated loopback proofs, third refused, 19 negative checks passed.")


def windows():
    # Synthetic Win32 return values only. Never enumerate the operator's desktop.
    rect = ui.w.RECT
    work = rect(0, 0, 1200, 800)
    assert ui.in_view(rect(880,600,1200,800), work)
    assert not ui.in_view(rect(881,600,1201,800), work)
    assert not ui.in_view(rect(-680,-601,320,199), work)
    client = SimpleNamespace(pid=22, poll=lambda: None)
    def pid(hwnd, ptr):
        ptr._obj.value = 22 if hwnd == 7 else 44
        return 1
    with patch.object(ui,"THREAD",pid):
        assert ui.belongs(client,7) and not ui.belongs(client,8)
        assert not ui.belongs(SimpleNamespace(pid=22, poll=lambda: 0),7)
    with patch.object(ui,"inspect") as detect, patch.object(ui,"present",return_value=True) as move, \
            patch.object(ui,"on_screen",return_value=True) as inside, \
            patch.object(ui,"belongs",return_value=True), patch.object(ui,"FLASH",return_value=0) as cue:
        observed = ui.Window()
        for kind in ("dialog","cloaked","small","unknown","ambiguous","blocked","minimized","other","absent"):
            detect.return_value = (kind,7)
            assert not observed.sample(client,0,True) and observed.state == kind
        move.assert_not_called()
        detect.return_value = ("game",7)
        assert not any(observed.sample(client,ms,True) for ms in (0,749,750,1749))
        move.assert_called_once_with(client,7)
        detect.return_value = ("game",8)
        assert not observed.sample(client,1750,True)
        detect.return_value = ("dialog",9)
        assert not observed.sample(client,2749,True)
        detect.return_value = ("game",8)
        assert not observed.sample(client,2750,True)
        inside.return_value = False
        assert not observed.sample(client,3750,True)
        inside.return_value = True
        assert not observed.sample(client,3751,True) and not observed.sample(client,4750,True)
        assert observed.sample(client,4751,True) and observed.cue(client)
        cue.assert_called_once()
        detect.return_value = ("game",10)
        assert not observed.cue(client) and not observed.sample(client,6000,False)
        assert observed.sample(client,7000,False)
        move.assert_called_once()
        cue.assert_called_once()
        changed = ui.Window()
        inside.return_value = False
        assert not changed.sample(client,7500,False)
        assert not changed.sample(client,7700,True)
        move.assert_called_once()
    print("Synthetic game window, dialog, PID, handle replacement, interruption and one-time attention checks passed.")


def build_guards():
    scope = box.Box()
    assert scope.count("server") == scope.count("client") == 2
    scope.compile_only = True
    assert scope.count("server") == 2
    scope.source_build = True
    assert scope.count("server") == 1 and scope.count("client") == 2
    scope.compile_only = False
    assert scope.count("server") == 2
    def fail(label, action):
        try:
            action()
        except Fault as ex:
            assert ex.code == label
            return
        raise AssertionError(label)
    child = SimpleNamespace(pid=13)
    for total, ids, baseline in ((2, {13}, None), (1, {14}, None), (1, {13}, 1), (1, {13, 14}, None)):
        job = SimpleNamespace(admitted_total=baseline, total=lambda:total, members=lambda:ids)
        fail("sealed-job", lambda:admin.sealed_server(job, child))
    audits = []
    job = SimpleNamespace(admitted_total=None, total=lambda:1, members=lambda:{13}, audit=audits.append)
    admin.sealed_server(job, child)
    assert job.admitted_total == 1 and audits == [False]
    seal = dict(response="a"*64, script="b"*64)
    env = {}
    admin.bind_assembly(env, seal)
    assert env == dict(LW_BUILD_MODE="verified", LW_RESPONSE_HASH="a"*64, LW_SCRIPT_HASH="b"*64)
    for invalid in (dict(seal, response=""), dict(seal, script="c"*63), dict(seal, response="x"*64)):
        fail("script-pin", lambda:admin.bind_assembly({}, invalid))
    page = bytes(256) + (admin.hashlib.sha256(b"script").hexdigest() +
                         admin.hashlib.sha256(b"arguments").hexdigest()).encode("ascii")
    admin.locked_product(page, b"script", b"arguments")
    for a, b in ((b"other", b"arguments"), (b"script", b"other"), (b"arguments", b"script")):
        fail("build-lock", lambda:admin.locked_product(page, a, b))
    print("Private loader pins, child policy and exact sole-server census passed.")


def transports():
    def accept(row, final=False):
        return census.accept("s1 "+row, interval=(1, 200), final=final)
    for bits in (1, 2, 4, 6):
        census = admin.SocketCensus()
        accept("0 0 0 0 0 1 0 0 0 0 0 1")
        accept("1 2 0 0 0 1 0 0 0 0 1 2")
        accept("2 2 0 2 0 1 0 0 0 0 2 3")
        assert census.live == 2
        accept(f"2 3 {bits} 2 0 1 0 0 0 1 2 4")
        accept(f"2 4 {bits} 2 0 1 0 0 0 0 1 5")
        for row in ("2 2 7 2 0 1 0 0 0 0 2 6", "2 4 7 3 0 0 1 0 0 1 1 7",
                    "2 4 7 4 2 0 1 0 1 0 0 8", "2 4 7 4 2 1 1 0 0 0 0 9",
                    "2 4 7 4 2 0 1 0 0 0 1 9", "1 4 7 4 2 0 1 0 0 0 0 9"):
            try:
                accept(row, True)
            except Fault:
                assert not census.finished
            else:
                raise AssertionError("Invalid socket settlement")
        accept(f"2 4 {bits} 4 2 0 1 0 0 0 0 10", True)
        assert census.finished and not census.live
    census = admin.SocketCensus()
    accept("1 2 0 0 0 1 0 0 0 0 1 2")
    accept("1 4 0 0 0 0 1 0 0 0 0 10", True)
    assert census.finished
    sim = SimpleNamespace(client=SimpleNamespace(poll=lambda:None), launcher=SimpleNamespace(poll=lambda:None),
                          screen=None, ready=None, parent_end=None, continued=None, client_start=1,
                          stream=SimpleNamespace(first_exit=None, pilot=SimpleNamespace(login=11), last=17),
                          proof=SimpleNamespace(count=2), request={}, alive=lambda:{}, visible=None)
    with patch.object(admin.win,"clock",return_value=18), patch.object(admin.service,"send_ready") as ready:
        admin.Supervision.handoff(sim, 1, None)
        ready.assert_called_once()
        assert sim.ready == 18 and sim.visible is None
        sim.parent_end, sim.audit_count, sim.stream.last = 19, 50, 300021
        sim.stream.model = SimpleNamespace(ordinal=60)
        admin.Supervision.handoff(sim, 1, False)
        assert sim.continued == [19, 300021, 50, 60] and sim.visible is None
    print("Admin one/two transport, interrupted read, disposition, relay overlap and advisory UI passed.")


def open_play(folder):
    admin.select()
    service = admin.service
    policy = service.policy
    assert service.Supervision.session_limit == 1800000 and admin.Supervision.session_limit is None
    assert service.Inbox.capacity == 32 and admin.PlayInbox.capacity == admin.build.FRAMES >= 128
    assert admin.PlayClock is admin.Supervision.clock_type and service.Supervision.clock_type is service.Pilot
    assert len(admin.build.BRITAIN) == len(set(admin.build.ROLES)) == 11
    assert all(max(abs(x-3010), abs(y-1010)) > 10 for _, x,y,_ in admin.build.BRITAIN)
    positions = [(x,y) for _,x,y,_ in admin.build.BRITAIN]
    assert max(sum(max(abs(x-a),abs(y-b)) <= 54 for a,b in positions) for x,y in positions) <= 6
    roles = "0123456789A"
    assert admin.AdminStream.town(1,roles+":12:1:24", roles, roles, 67000) == (11,11,11,24)
    for bad in ("00", "A0A", "B", "01234567890"):
        try:
            admin.AdminStream.town(1, bad+":0:0:"+str(len(bad)), "", "", 67000)
        except Fault:
            continue
        raise AssertionError("invalid queue owner")
    try:
        admin.owner_world.OwnerStream.town(1,"4:0:0:1","","",67000)
    except Fault:
        pass
    else:
        raise AssertionError("W03 widened")

    player = admin.PlayClock(None,None)
    sim = SimpleNamespace(client=SimpleNamespace(poll=lambda:None), launcher=SimpleNamespace(poll=lambda:0),
                          screen=2000, ready=None, parent_end=None, continued=None, client_start=1,
                          stream=SimpleNamespace(first_exit=None, pilot=player, last=2000),
                          proof=SimpleNamespace(count=0), request={}, alive=lambda:{}, visible=2000)
    with patch.object(admin.win,"clock",side_effect=[2001, 86401000, 86402000]), patch.object(service,"send_ready") as ready:
        admin.Supervision.handoff(sim, 0, None)
        admin.Supervision.handoff(sim, 0, None)
        assert sim.parent_end == 2001 and not sim.ready and not ready.called
        player.open(86401500,4)
        sim.proof.count = 2
        admin.Supervision.handoff(sim, 1, None)
        ready.assert_called_once()
        assert sim.ready == 86402000
    key = (44,55)
    facts = dict.fromkeys(policy.REQUIRED,True)
    def feed(model,i, depth=843, carry=0, town=(11,3,5,30)):
        meter = policy.Meter(1+i*5000, 440, 28, 600*policy.MIB, 820*policy.MIB, i//150, depth, 25, carry)
        player.report(meter, None, 0)
        return model.pulse(key,i,meter,town if i else None,facts)
    default, healthy = admin.owner_world.OwnerEnvelope(key), admin.PlayEnvelope(key)
    for i, depth in enumerate((842,843,844,846,865)):
        feed(default,i,depth,town=(4,3,2,17))
        assert feed(healthy,i,depth).state == policy.State.NORMAL
    assert "timers" in default.stop.why
    for i in range(5,17300):
        assert feed(healthy,i).state == policy.State.NORMAL
    assert len(healthy.counts.floors) == 288 and not player.eligible(440) and not player.threads
    assert "timer-carry" in feed(healthy,17300,carry=1).why
    for field, label in enumerate(("waiting", "routes", "reserved", "waiting-total")):
        model = admin.PlayEnvelope(key)
        for i in range(6):
            town = [1,1,1,15]
            town[field] += i
            result = feed(model,i,town=tuple(town))
        assert label in result.why
    journal = service.Journal(folder/"synthetic-play", "0"*32)
    try:
        stream = admin.AdminStream(journal, player,key)
        stream.feed("configured",1,"1",None,None,None)
        stream.feed("setup",5,"10,800483,66993,"+",".join(map(str,range(1,12))),None,None,None)
        stream.started = True
        for n in range(21):
            for actor in range(11):
                stream.feed("decision",10+n,f"{actor} Work 100 200 0 1",None,None,None)
        assert journal.read("actor10",20) == [30,"Work",100,200,0,1]
        for n in range(1441):
            journal.add("minutes",[n])
        assert journal.read("minutes",1440) == [1440]
        assert len(journal.last) == 1440+20*11
        assert journal.seal({"synthetic":True})["size"] <= 4*policy.MIB
    finally:
        journal.stream.close()
    print("Delayed sign-in, 24h synthetic clock, timer carry, four queue stops, 11 IDs and ring rollover passed.")


def verify(folder):
    transports()
    lab.helpers()
    with patch.object(lab, "stage", folder, create=True), patch.object(admin, "STAGE", folder), \
            patch.object(admin.files, "CONFIG", folder/"visitor/settings.json"):
        server, client = admin.credentials("0"*32, 1, folder)
        assert {key: val for key, val in server.items() if key.upper().startswith("SF_NAME_")} == {
            "SF_NAME_owner": "Admin"}
        assert not any(key.upper().startswith("SF_NAME_") for key in client)
        form = json.loads(admin.files.CONFIG.read_bytes())
        assert form["username"] == form["password"] == "" and not (form["autologin"] or form["saveaccount"])
        print("Real launch environment supplies only the exact Admin name to both server handlers.")
    build_guards()
    links()
    windows()
    assert lab.sha(COMPILER) == COMPILER_PIN
    code = folder/"control.cs"
    code.write_text((lab.here/"AdminAdmission.cs.txt").read_text("utf-8-sig") + STUB +
                    (lab.here/"AdminStartup.cs.txt").read_text("utf-8-sig"), "utf-8-sig")
    compiled = subprocess.run([COMPILER, "/nologo", "/platform:x86", "/out:control.exe", "control.cs"],
                              cwd=folder, capture_output=True, text=True, timeout=20)
    assert compiled.returncode == 0, compiled.stdout[-600:]
    for mode in ("", "duplicate", "banned", "slot", "rank", "account", "restricted", "missing", "alias"):
        run = subprocess.run([folder/"control.exe"]+([mode] if mode else []), cwd=folder, timeout=5)
        assert run.returncode == 0, mode

    model = admin.AdminStream(None, SimpleNamespace(login=21), (5,10))
    model.proofs = 2
    for short in ("", "one|1 2 3 4 5 6 1"):
        try:
            model.feed("settled",25,short,None,None,None)
        except Fault as error:
            assert error.code=="link-settlement" and not model.settled
        else:
            raise AssertionError("Unequal socket totals")
    assert model.expected_pause(0,0) and not model.expected_pause(21,0)
    model.feed("operator",22,"1",None,None,None)
    assert model.expected_pause(21,0)
    for bad in ("1","2"):
        try:
            model.feed("operator",23,bad,None,None,None)
        except Fault:
            continue
        raise AssertionError("unverified pause")
    model.feed("operator",24,"0",None,None,None)
    assert not model.expected_pause(21,0) and model.expected_pause(21,25)
    assert "-skiploginscreen" not in admin.private_client()
    gone = SimpleNamespace(poll=lambda timeout: 1)
    live = SimpleNamespace(poll=lambda timeout: None)
    test = folder/"run-admin-a07"
    target = test/"identity/input"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"partial synthetic copy")
    r = admin.Recovery()
    with patch.object(lab, "scratch", folder), patch.object(admin, "STAGE", test):
        assert not r.retire(gone) and target.exists()
        r.child = live
        assert not r.retire(gone) and target.exists()
        r.child = gone
        assert not r.retire(live) and target.exists()
        assert r.retire(gone) and not target.exists() and r.retire(gone)
        with patch.object(Path, "lstat", side_effect=PermissionError()):
            assert not r.retire(gone)
            try:
                box.absent(target)
            except PermissionError:
                pass
            else:
                raise AssertionError("Denial was accepted as absence")
    print("Synthetic partial-file recovery required both child and supervisor retirement.")
    print("Synthetic admission, original slot, two stone transitions, authority, pause and refusal checks passed.")
    open_play(folder)


def stage(digest):
    admin.select()
    files = admin.files
    assert files.fingerprint(admin.REVIEW) == digest and not admin.HOME.exists()
    meta = json.loads(admin.REVIEW.read_bytes())
    assert meta["source"] == lab.git("rev-parse", "HEAD") and meta["drivers"] == files.source()
    assert meta["world"]["accounts"] == meta["world"]["chat"] == 0
    assert not (admin.STAGE/"identity").exists()
    assert not (admin.STAGE/"Saves/Accounts").exists()
    assert (admin.STAGE/"Saves").is_dir() and files.endpoint_free()
    seal = meta["compileOnly"]
    assert seal["attached"] and 2 <= seal["processes"] <= 3 and seal["reload"]["processes"] == 1
    assert {p.name for p in (admin.STAGE/"verified").iterdir()} == {"Data.bin", "runtime.rsp"}
    for name, key in (("Data.bin", "script"), ("runtime.rsp", "response")):
        assert files.fingerprint(admin.STAGE/"verified"/name) == seal[key]
        assert box.absent(admin.STAGE/"_lw"/name)
    assert lab.sha(admin.STAGE/"ConficturaServer.exe") == meta["exe"]
    assert lab.sha(COMPILER) == COMPILER_PIN == meta["scriptCheck"]["compiler"]
    def read(path):
        return (admin.STAGE/path).read_text("utf-8-sig")
    compiler = read("Data/System/Source/ScriptCompiler.cs")
    assert compiler.index('if (mode == "verified")') < compiler.index('Hash(response) != ordered') < \
        compiler.index('output = Hold(path, expected)') < compiler.index('return bound;') < \
        compiler.index('mode != "source" || !Core.CompileOnly') < compiler.index("int exit = Run(")
    assert 'compiler.Verify(assembly);' in compiler and 'true, 0x80404,' in compiler
    assert 'Core.VerifySerialization();' in compiler and 'm_AdditionalReferences.Add(results.PathToAssembly);' in compiler
    p = read("Data/System/Source/Network/PacketHandlers.cs")
    assert p.index("PMMessage.CharInWorld",p.index("void PlayCharacter(")) < p.index("ObserverIO.AdmitSlot")
    assert p.index("ObserverIO.AdmitSlot") < p.index("m.NetState.Dispose();",p.index("void PlayCharacter("))
    assert "ObserverIO.EnterSlot" in p and "from.Use(item);" in p and "ObserverIO.TravelItem" not in p
    a = read("Data/Scripts/System/Misc/Accounts.cs")
    for route in ("Account", "Game"):
        body = a.split("public static void EventSink_"+route+"Login(", 1)[1].split("acct.CheckPassword(pw)", 1)[0]
        assert body.count("LW.AdminAdmission.Request(")==1
        assert body.count('String.Equals(e.Username, Environment.GetEnvironmentVariable("SF_NAME_owner")')==1
        assert "SF_NAME_player" not in body and "StringComparison.OrdinalIgnoreCase" in body
        assert body.index("LW.AdminAdmission.Request(")<body.index('ObserverIO.Phase("native-check")')<body.index("acct.HasAccess")
    assert a.count("LW.AdminAdmission.Request(")==2 and a.count("LW.AdminAdmission.Accepted(")==2
    assert a.count("acct.CheckPassword(pw)")==2 and "admin-authentication-unavailable" in a
    assert "ObserverIO.Entered" in read("Data/Scripts/Custom/Shardfolk/ResidentRemoval.cs")
    station = read("Data/Scripts/LWObserverStation.cs")
    roster = read("Data/Scripts/LWWatchBritain.cs")
    timer = read("Data/System/Source/Timer.cs")
    assert "OperatorPause" in station and "validation-limit" not in station and "1800000" not in station
    assert "Timer.PrivateCarry" in station and "int n = Timer.PrivateCompleted;" in station
    assert timer.index("prof.Finish();", timer.index("public static void Slice()")) < timer.index("PrivateCarry = m_Queue.Count;")
    assert "PrivateCarry == 0" in timer and "Pattern(1, carry);" in read("Data/Scripts/LWObserverEnvelope.cs")
    assert "EventSink.Login += new LoginEventHandler(OnLogin);" in read("Data/Scripts/Custom/ThirdParty/Staff Toolbar [2.0]/Toolbar.cs")
    assert "ResidentRegistry.Create(staff, Trades[i]," in roster and "staff.MoveToWorld(Districts[i], Land);" in roster
    assert "new Point3D(3010, 1010, 5)" not in roster and "[ObserveClose" not in roster
    assert meta["world"]["temporaryResidents"] == 11 and meta["world"]["roster"] == list(admin.build.ROLES)
    for role,x,y,z in admin.build.BRITAIN:
        assert '"'+role+'"' in roster and f"new Point3D({x}, {y}, {z})" in roster
    assert "Slots = 128" in station and "new long[77]" in station and "40 : 41" not in station
    assert all(("Activity["+str(i)+" + ") in station for i in (20,31,42,53,64))
    core = read("Data/System/Source/Main.cs")
    assert "AdminStartup.Fail(e.ExceptionObject as Exception)" in core
    assert "GetExtendedTcpTable" not in core and "AdminLink.Begin();" in core
    assert core.index("AdminLink.Begin();") < core.index("ScriptCompiler.Compile(") < core.index("AdminLink.CheckKey();") < core.index('ScriptCompiler.Invoke("Configure");')
    assert core.index("AdminLink.Prove(accepted, ordinal);") < core.index('Check(Now - proofStart < 1000, "link-expired");') < core.index("Children.Add(new Child")
    assert core.index("ordinal = Children.Count + 1;") < core.index("AdminLink.Prove(accepted, ordinal);") < core.index("Children.Add(new Child")
    assert 'Check(Children.Count < 2, "connection-limit");' in core and 'Children.Count < 2 && !Entered && !Freeze, "connection-changed"' in core
    network = read("Data/System/Source/Network/NetState.cs")
    assert "s.EndReceive(asyncResult)" in network and "s.EndSend(asyncResult)" in network
    assert "io-abort" not in core and "ObserverIO.Received" not in network
    assert "ObserverIO.Close(m_Socket)" in network and "ObserverIO.Retired(ns)" in network
    assert 'ObserverIO.Stop("admit-mage")' in read("Data/Scripts/LWWatchBritain.cs")
    assert "public class StatusPage : Timer\n    {\n        public static bool Enabled = false;" in read(
        "Data/Scripts/System/Misc/Logs.cs")
    assert not any((admin.STAGE/"Data/Books").iterdir())
    assert lab.sha(admin.STAGE/"Info/News.txt") == "5a95ab926593c2082a87d0cc39d7613cf29c224d26bbf74e1d75151873dec6dd"
    print("Pinned stage, world projection, credential-free preparation and gameplay dispatch verified.")


if __name__ == "__main__":
    assert __debug__ and sys.dont_write_bytecode
    if sys.argv[1:] == ["--offline"]:
        with tempfile.TemporaryDirectory(dir=lab.scratch) as name:
            verify(Path(name))
    elif len(sys.argv)==3 and sys.argv[1]=="--stage":
        stage(sys.argv[2])
    else:
        raise SystemExit("Use --offline or --stage <pin>.")
