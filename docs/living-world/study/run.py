"""From the clean LivingWorld repo root: python -B docs/living-world/study/run.py recording r1
Windows Python 3.13. One empty disposable stage, no source checkout changes."""
from pathlib import Path
import ast, hashlib, json, os, re, shutil, socket, subprocess, sys, tempfile, time, zipfile
from datetime import datetime, timezone

root = Path.cwd().resolve()
here = Path(__file__).resolve().parent
pin = '893923cc6ac314234c2eead202fe915d1364def9'
arm, label = sys.argv[1:]
assert arm in ('native','disabled','recording') and re.fullmatch('[a-z][a-z0-9]{1,7}',label)
assert here == root/'docs/living-world/study' and root.drive == 'C:'
out = here/(label+'.json')
assert not out.exists()
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok, msg):
    if not ok: raise RuntimeError(msg)
def safe(p):
    assert p.resolve() == p and p.is_relative_to(stage)
    return p
def atomic(path, data):
    safe(path).write_bytes(data)
def run(cmd, cwd, **kw):
    subprocess.run(cmd,cwd=cwd,check=True,timeout=180,**kw)

# Reuse only the hash-pinned isolation, environment and port helpers as source.
# No imports, launches, writes or session access in the earlier lab.
lab = Path(r'D:\ConficturaUOTestTools\Research\Shardfolk')
old = lab/'Lab/stage.py'
assert sha(old) == '4a8206a867cb2d1ed2790e72139d6f70d6546576446743654e7b23c30f1b6004'
MSBUILD = Path(r'C:\Program Files\Microsoft Visual Studio\2022\Community\MSBuild\Current\Bin\MSBuild.exe')
SCRIPT = 'Data/Scripts/'
for node in ast.parse(old.read_text('utf-8-sig')).body:
    if isinstance(node,ast.FunctionDef) and node.name in ('environment','available','isolate'):
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(old),'exec'))
port = 39274
available(port)
runs = [p for p in (lab/'Runs').iterdir() if p.name != 'Clients']
assert sum((p/'ConficturaServer.exe').exists() for p in runs) < 2
assert sum(f.stat().st_size for p in runs for f in p.rglob('*') if f.is_file()) + 1500*2**20 < 4*2**30
assert shutil.disk_usage(lab).free > 102*2**30 and shutil.disk_usage(root).free > 4*2**30
assert not list(root.glob('lwtmp*'))
meta = dict(arm=arm, label=label, source=pin, isolation=sha(old), port=port, utc=datetime.now(timezone.utc).isoformat())
with tempfile.TemporaryDirectory(prefix='lwtmp',dir=root) as temp:
    stage = Path(temp)
    package = stage/'input.zip'
    run(['git','archive','--format=zip','-0','-o',str(package),pin,'Data','scripts/Generate-TurnBasedCombatCompatibility.ps1',
         'docs/codebase-audit/outputs/cross-tree-runtime-inventory.csv','*.dll', 'Spawns'],root)
    with zipfile.ZipFile(package) as z:
        for n in z.namelist():
            assert not Path(n).anchor and '..' not in Path(n).parts
            assert not set(n.lower().split('/')).intersection({'saves','logs','backups','accounts.xml'})
        z.extractall(stage)
    package.unlink()
    assert not (stage/'Saves').exists()
    logs = stage/SCRIPT/'System/Misc/Logs.cs'
    logs.write_bytes(logs.read_bytes().replace(b'\r\n',b'\n'))
    meta['changes'] = isolate(stage,port)
    env = environment(stage)
    env.update(LW_ROOT=str(stage),LW_ARM=arm,POWERSHELL_TELEMETRY_OPTOUT='1')
    ps = r'C:\Program Files\PowerShell\7\pwsh.exe'
    def command(args,name):
        with (stage/name).open('wb') as log:
            try:
                run(args,stage,env=env,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception:
                print((stage/name).read_text(errors='replace')[-1800:])
                raise
    core = stage/'Data/System/Source'
    command([str(MSBUILD),str(core/'Server.csproj'),'/nologo','/v:minimal','/nr:false','/t:Rebuild',
             '/p:Configuration=Release','/p:Platform=x86','/p:UseSharedCompilation=false'],'build.log')
    for name in ('ConficturaServer.exe','ConficturaServer.exe.config'):
        shutil.copyfile(core/'bin/Release'/name,stage/name)
    exe = stage/'ConficturaServer.exe'
    meta['exe'] = sha(exe)
    print('Core built',arm,flush=True)
    probe = here/'Cohort.cs.txt'
    shutil.copyfile(probe,stage/SCRIPT/'LWCohort.cs')
    meta['probe'] = sha(probe)
    meta['runner'] = sha(Path(__file__))
    if arm != 'native':
        for name,marker,subject,kind in [
            ('Mobiles/Base/Behavior.cs','private bool Decide()','m_Mobile','decision'),
            ('Custom/ThirdParty/OmniAI/OmniAI Shared.cs','public bool TryToHeal()','m_Mobile','consider'),
            ('Custom/Shardfolk/RoadCare.cs','internal static bool Treat(ResidentMobile body, ResidentRecord person, bool urgent)','body','road'),
            ('Custom/Combat/TurnBased/TurnBasedCombatManager.cs','private void ProcessAITurn(TurnParticipant participant)','participant.Mobile','turn')]:
            p = stage/SCRIPT/name
            raw = p.read_bytes()
            assert raw.count(marker.encode()) == 1
            i = raw.index(b'{',raw.index(marker.encode()))+1
            p.write_bytes(raw[:i]+('\n            if (LW.Cohort.Enabled) LW.Cohort.Mark('+subject+', "'+kind+'");').encode()+raw[i:])
            meta['changes'][name] = dict(original=hashlib.sha256(raw).hexdigest(),isolated=sha(p))
        p = stage/SCRIPT/'Custom/Shardfolk/ActorRoutine.cs'
        raw = p.read_bytes()
        marker = b'entry.Busy = true;'
        i = raw.index(marker,raw.index(b'private static bool Decide(Entry entry, bool turn)'))+len(marker)
        raw = raw[:i]+b'\n            if (LW.Cohort.Enabled) LW.Cohort.Mark(actor, "decision");'+raw[i:]
        marker = b'Observer sink = Observed;'
        assert raw.count(marker)==1
        raw = raw.replace(marker,b'if (LW.Cohort.Enabled && shell == null) LW.Cohort.Mark(actor, decision);\n            '+marker)
        meta['changes'][str(p.relative_to(stage))]=dict(original=sha(p),isolated=hashlib.sha256(raw).hexdigest())
        p.write_bytes(raw)
        p = stage/SCRIPT/'Items/Trades/Misc/Bandage.cs'
        raw = p.read_bytes()
        for marker, after, subject, kind in [
            (b'context.m_DirectAI = true;',True,'healer','direct'),
            (b'context.m_Registered = true;',True,'healer','registered'),
            (b'm_Patient.Heal((int)toHeal, m_Healer, false);',False,'m_Patient','before'),
            (b'm_Patient.Heal((int)toHeal, m_Healer, false);',True,'m_Patient','after')]:
            assert raw.count(marker)==1
            i=raw.index(marker)+(len(marker) if after else 0)
            raw=raw[:i]+('\n                    if (LW.Cohort.Enabled) LW.Cohort.Mark('+subject+', "'+kind+'");\n').encode()+raw[i:]
        meta['changes'][str(p.relative_to(stage))]=dict(original=sha(p),isolated=hashlib.sha256(raw).hexdigest())
        p.write_bytes(raw)
    command([ps,'-NoProfile','-NonInteractive','-File',str(stage/'scripts/Generate-TurnBasedCombatCompatibility.ps1'),
             '-RepositoryRoot',str(stage)],'register.log')
    meta['register'] = sha(stage/'docs/turn-based-combat/compatibility-register.csv')
    available(port)
    print('Starting sterile copy',flush=True)
    with (stage/'console.txt').open('wb') as stream:
        proc = subprocess.Popen([str(exe),'-service','-nocache'],cwd=stage,env=env,stdin=subprocess.DEVNULL,
                              stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        start = time.monotonic()
        try:
            while proc.poll() is None:
                assert time.monotonic()-start < 100 and shutil.disk_usage(lab).free > 100*2**30
                time.sleep(.2)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(10)
    if not (stage/'closed.txt').exists():
        for p in [stage/'console.txt',stage/'result.tsv',*stage.rglob('*.log')]:
            if p.exists() and p.name not in ('register.log','build.log'):
                print(p.name,p.read_text(errors='replace')[-1100:])
        raise RuntimeError('missing shutdown')
    meta.update(exit=proc.returncode, closed=(stage/'closed.txt').read_text(), rows=(stage/'result.tsv').read_text().splitlines())
    meta['log']=[l for l in (stage/'Data/Logs/Console.log').read_text(errors='replace').splitlines()
                 if re.search(r'Listening:|event=bandage_|event=group_|STALL:|processors|Scripts:|Exiting|ERROR|[Ee]xception|[Dd]isabled by local',l)]
    assert not (stage/'Saves/Mobiles/Mobiles.bin').exists()
    print('Closed',meta['closed'],len(meta['rows']))
available(port)
meta['released']=not stage.exists()
out.write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
