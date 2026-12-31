"""Fresh isolated Framework processes with the real item classes, before script initialization."""
import shutil
import subprocess

BASE = 'eb22d0f8ea77bdcaa3702900f8407ba8ae4a2d10'
MANAGER = 'Data/Scripts/Items/Magical/God/LevelItemManager.cs'


def run(lab, compiler, env):
    lab.require(not (lab.stage/'Saves').exists() and not (lab.stage/'ShardfolkState').exists(),
                "Empty control required")
    for asset in ('Data/Files/tiledata.mul','OrbServerSDK.dll','UOArchitectInterface.dll'):
        src = lab.root/asset
        lab.require(lab.git('hash-object',asset)==lab.git('rev-parse',BASE+':'+asset), "Unexpected control input")
        shutil.copyfile(src,lab.safe(lab.stage/src.name))
    source = lab.stage/'CheckLevels.cs'
    source.write_bytes((lab.here/'CheckLevels.cs.txt').read_bytes())
    # One source substitution only. Load each assembly in its own process.
    old = lab.stage/'PriorLevels.cs'
    old.write_bytes(subprocess.check_output(['git','show',BASE+':'+MANAGER],cwd=lab.root,timeout=30))
    response = (lab.stage/'scripts.rsp').read_text('utf-8-sig')
    path = str(lab.root/MANAGER)
    lab.require(response.count(path)==response.count('/out:Scripts.dll')==1, "Expected one level manager")
    control = response.replace(path,str(old)).replace('/out:Scripts.dll','/out:Prior.dll')
    (lab.stage/'prior.rsp').write_text(control, encoding='utf-8-sig',newline='\n')
    lab.command([str(compiler),'/noconfig','@prior.rsp'],'prior.log',env)
    for assembly,mode in (('Prior','old'),('Scripts','fixed')):
        exe = lab.stage/(mode+'.exe')
        lab.command([str(compiler),'/noconfig','/nologo','/platform:x86','/target:exe','/reference:System.dll',
                     '/reference:Core.exe','/reference:'+assembly+'.dll','/out:'+exe.name,source.name],mode+'build.log',env)
        lab.command([str(exe),mode],mode+'.log',env)
        output = (lab.stage/(mode+'.log')).read_text(errors='replace')
        lab.require('PASS '+mode in output, "No complete level evidence")
        print(output.strip(),flush=True)
    lab.require(not (lab.stage/'Saves').exists(), "Control wrote a world")
