"""Offline, synthetic Admin checks. No login data, server, player or socket."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import admin_shard as admin
import admin_box as box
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
        public bool Banned, Removed;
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
    print("Synthetic game window, dialog, PID, handle replacement, interruption and one-time attention checks passed.")


def verify(folder):
    windows()
    assert lab.sha(COMPILER) == COMPILER_PIN
    code = folder/"control.cs"
    code.write_text((lab.here/"AdminAdmission.cs.txt").read_text("utf-8-sig") + STUB +
                    (lab.here/"AdminStartup.cs.txt").read_text("utf-8-sig"), "utf-8-sig")
    compiled = subprocess.run([COMPILER, "/nologo", "/platform:x86", "/out:control.exe", "control.cs"],
                              cwd=folder, capture_output=True, text=True, timeout=20)
    assert compiled.returncode == 0, compiled.stdout[-600:]
    for mode in ("", "duplicate", "banned", "slot", "rank", "account"):
        run = subprocess.run([folder/"control.exe"]+([mode] if mode else []), cwd=folder, timeout=5)
        assert run.returncode == 0, mode

    model = admin.AdminStream(None, SimpleNamespace(login=21), (5,10))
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
    test = folder/"run-admin-a03"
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
    def read(path):
        return (admin.STAGE/path).read_text("utf-8-sig")
    p = read("Data/System/Source/Network/PacketHandlers.cs")
    assert p.index("PMMessage.CharInWorld",p.index("void PlayCharacter(")) < p.index("ObserverIO.AdmitSlot")
    assert p.index("ObserverIO.AdmitSlot") < p.index("m.NetState.Dispose();",p.index("void PlayCharacter("))
    assert "ObserverIO.EnterSlot" in p and "from.Use(item);" in p and "ObserverIO.TravelItem" not in p
    a = read("Data/Scripts/System/Misc/Accounts.cs")
    assert a.count("LW.AdminAdmission.Request(")==2 and a.count("LW.AdminAdmission.Accepted(")==2
    assert a.count("acct.CheckPassword(pw)")==2 and "admin-authentication-unavailable" in a
    assert "ObserverIO.Entered" in read("Data/Scripts/Custom/Shardfolk/ResidentRemoval.cs")
    assert "OperatorPause" in read("Data/Scripts/LWObserverStation.cs")
    assert "AdminStartup.Fail(e.ExceptionObject as Exception)" in read("Data/System/Source/Main.cs")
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
