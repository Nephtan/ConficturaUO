"""Exercise automatic backup rotation on a disposable world, with no listener or copied save."""
from hashlib import sha256
from pathlib import Path
import shutil

from check_backup_package import NATIVE, inventory, package
from check_backup_slot import catalogue, paired, slot


def run(lab, compiler, env, faults, console, exits, conversion, closes=False):
    source = lab.stage / "RotationHost.cs"
    source.write_text("class Host { static void Main(string[] a) { CheckRotation.Run(a[0]); } }\n", "ascii")
    lab.command([str(compiler),"/noconfig","/nologo","/platform:x86","/target:exe","/reference:Core.exe",
                 "/reference:Scripts.dll","/out:Rotation.exe",source.name], "rotation-build.log",env)
    for name in ("OrbServerSDK.dll","UOArchitectInterface.dll","Data/Files/tiledata.mul"):
        shutil.copyfile(lab.root/name,lab.safe(lab.stage/Path(name).name))

    def execute(root, scenario):
        for name in ("Rotation.exe","Core.exe","Scripts.dll","OrbServerSDK.dll","UOArchitectInterface.dll","tiledata.mul"):
            shutil.copyfile(lab.stage/name, lab.safe(root/name))
        (root/"synthetic.txt").write_text("".join(s+"\n" for s in NATIVE
            if s.split("/")[1] not in {"Guilds","Mobiles","Items"}), "ascii")
        log = "rotation-"+scenario+".log"
        try:
            lab.command([str(root/"Rotation.exe"),scenario],log,env)
        except RuntimeError:
            messages = (lab.stage/log).read_text(errors="replace").splitlines()
            print([s[:150] for s in messages if s.startswith(("WARNING:", "ROTATION "))][-4:])
            raise
        output = (lab.stage/log).read_text(errors="replace")
        lab.require("PASS "+scenario in output, "Unfinished backup control")
        if scenario in ("exit-after", "exit-writer"):
            lab.require("Original characters restored in memory." in output and
                        ("Disk recovery required." in output) == (scenario == "exit-writer"),
                        "Incorrect conversion warning")
        if scenario == "fault-blocked":
            lab.require("First world save refused" in output, "Missing first-save warning")
        if scenario in ("cmd-veto", "cmd-backup"):
            reason = "World saved, backup rotation paused" if scenario == "cmd-backup" else "No new world save"
            lab.require("Shutdown canceled. "+reason in output, "Wrong console refusal")
        if closes:
            check_close.observe(lab, scenario, output)
        print("PASS",scenario,flush=True)

    def empty(scenario):
        root = lab.safe(lab.stage/("fault" + str(next(cases)) if faults or console or exits or conversion else scenario))
        (root/"Info").mkdir(parents=True)
        (root/"Info/colors.set").write_bytes(b"")
        (root/"Info/settings.xml").write_bytes(b"<Synthetic />")
        execute(root, scenario)
        return root

    def pin(n):
        return (root/("cut-"+str(n))).read_text("ascii").split()[1]

    if closes:
        import check_close
        from check_backup_package import verify
        for scenario in check_close.CASES:
            root = empty("close-" + scenario)
            if scenario in ("late", "fast", "refusal", "shutdown", "crash", "confirm"):
                def image():
                    return {p.relative_to(root).as_posix():lab.sha(lab.safe(p))
                            for d in ("Saves", "ShardfolkState") for p in (root/d).rglob("*") if p.is_file()}
                before = image()
                lab.require(len(before) == 66 and verify(before, pin(2), pin(1)), "Unexpected synthetic pair")
                execute(root, "read")
                lab.require(before == image(), "Cold read altered evidence")
            elif scenario in ("failure", "callback", "inline", "hook", "publisher"):
                # Never repair the failed directory in place. Recover G1 using only
                # the prior HEAD, its archive and the old native files held in staging.
                key = (root/"cut-1").read_text("ascii").split()[0]
                prior = root/"Backups/Paired"/(".w-" + key[17:])
                cold = lab.safe(lab.stage / ("recovered-" + scenario))
                (cold/"Info").mkdir(parents=True)
                (cold/"ShardfolkState").mkdir()
                shutil.copytree(root/"ShardfolkState"/key, cold/"ShardfolkState"/key)
                for name in ("ShardfolkState/HEAD", "Info/colors.set", "marker"):
                    shutil.copyfile(root/name, cold/name)
                for name in NATIVE:
                    target = cold/name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(prior / name[6:], target)
                def recovered():
                    return {p.relative_to(cold).as_posix():lab.sha(lab.safe(p))
                            for d in ("Saves", "ShardfolkState") for p in (cold/d).rglob("*") if p.is_file()}
                before = recovered()
                lab.require(len(before) == 43 and verify(before, pin(1)), "Unverified prior cut")
                execute(cold, "recover")
                lab.require(recovered() == before, "Cold recovery changed evidence")
        return

    if conversion:
        scenarios = ("before", "after", "ambiguous", "cross", "stabled", "virtue", "public", "interrupted", "writer", "convert")
        cases = iter(range(len(scenarios)))
        for scenario in scenarios:
            target = empty("exit-"+scenario)
        def image():
            return {p.relative_to(target).as_posix():lab.sha(p) for d in ("Saves","ShardfolkState")
                    for p in (target/d).rglob("*") if p.is_file()}
        before = image()
        pins = [(target/("cut-"+str(n))).read_text("ascii").split()[1] for n in (2,1)]
        from check_backup_package import verify
        lab.require(len(before) == 66 and verify(before, *pins), "conversion image")
        execute(target, "converted-read")
        lab.require(image() == before, "cold conversion changed a file")
        return

    if exits:
        names = ("save", "quit", "restart", "veto", "backup", "skip", "skiprestart", "access",
                 "scheduled", "rejected", "disabled", "changed", "replacement", "retimed")
        cases = iter(range(len(names)))
        for scenario in names:
            empty("exit-"+scenario)
        return

    if console:
        cases = iter(range(7))
        for scenario in ("save", "shutdown", "restart", "shutdown-nosave", "restart-nosave", "veto", "backup"):
            empty("cmd-"+scenario)
        return

    if faults:
        cases = iter(range(10))
        for scenario in ("blocked","initial","writer","stage","hole","stale","absentpin","timestamp","extra","changed"):
            empty("fault-"+scenario)
        return

    root = empty("rotate")
    backups = root / "Backups/Paired"
    for n, name in enumerate(("Sixth Backup","Fifth Backup","Fourth Backup",
                              "Third Backup","Second Backup","Most Recent"), 2):
        path, = backups.glob(name+" (*)")
        files = inventory(path, flat=True)
        keys, info = paired(files,pin(n),pin(n-1))
        cut = {"Info/settings.xml": b"<Synthetic />", "Info/colors.set": b"",
               "Info/News.txt": ("before-"+str(n+1)).encode()}
        lab.require({k:sha256(v).hexdigest() for k,v in cut.items()}==info,"wrong configuration generation")
        prior, current = [(root/("cut-"+str(i))).read_text("ascii") for i in (n-1,n)]
        witness = catalogue(files, (root/"world").read_text("ascii"), current, prior)
        slot(path, pin(n), pin(n-1), sha256(witness).hexdigest())
        if n == 2:
            oldest = path, keys[0]
    lab.require(len(list((root/"Backups/PairedPins").iterdir())) == 6, "retired pin")
    print("Six slots G2 through G7 matched predecessor pins, separate Info and rotation receipts",flush=True)

    path, key = oldest
    fresh = lab.safe(lab.stage/"read")
    fresh.mkdir()
    shutil.copytree(path/"ShardfolkState",fresh/"ShardfolkState")
    for relative in NATIVE:
        item = fresh/relative
        item.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path/relative[6:],item)
    shutil.copytree(fresh/"Saves",fresh/"ShardfolkState"/key/"Saves")
    lab.require(package(fresh,pin(2),pin(1))==key,"restored generation")
    before = inventory(fresh)
    shutil.copytree(path/"Info",fresh/"Info")
    shutil.copyfile(root/"marker",fresh/"marker")
    execute(fresh,"read")
    after = {p.relative_to(fresh).as_posix():lab.sha(p) for d in ("Saves","ShardfolkState")
             for p in (fresh/d).rglob("*") if p.is_file()}
    lab.require(before==after and len(after)==66,"cold image changed")

    root = empty("veto")
    slot(next((root/"Backups/Paired").glob("Most Recent (*)")),pin(2),pin(1))
    for scenario in ("flat","archive","missing","collision","predecessor"):
        empty(scenario)
