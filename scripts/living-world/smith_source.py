"""Isolate the tested local smith decision and charge tracking on a transient compile tree."""
from hashlib import sha256
import json
import shutil

from check_community_paths import BASE, LOCAL_INPUT, SCRIPT, workshop
import iron_inputs
import work_first


EXPECTED = 'd3acdf25810991a12ba8cb1716a9b51bc184b8b307e4400e0fd62b46b59488bb'


def isolate(lab, files):
    # Nothing in this path writes a game tree, project list or world. Only lint invokes it.
    old = workshop()
    lab.require(lab.stage.parent == lab.scratch and lab.stage.name.startswith('run-') and
                not lab.git('status','--porcelain','--','Data') and
                lab.git('rev-parse','HEAD:Data')==lab.git('rev-parse',LOCAL_INPUT+':Data'),
                'Expected the isolated community build')
    tally = len(files)
    target = lab.safe(lab.stage/SCRIPT)
    target.mkdir(parents=True,exist_ok=False)
    changed = ('DailyLife','WorkshopOrders','CraftWork','WorkLots')
    before = {}
    for name in changed:
        dest = target/(name+'.cs')
        src = BASE/SCRIPT/dest.name
        lab.require(files.count(src)==1,'Unexpected source '+name)
        before[name] = src.read_text('utf-8-sig')
        shutil.copyfile(src,dest)
        files[files.index(src)] = dest

    # Use the same installers, including the current partial WorkshopOrders declaration.
    # No market traces, roster, ColdGap, failure controls, price, movement or timer changes.
    meta = {'probes':{},'toolTown':{'compileOnly':True}}
    iron_inputs.install(lab,meta,recorded=False)
    work_first.install(lab,meta)
    for field in ('ironInputs','workFirst'):
        lab.require(all(meta[field][k]==old[field][k] for k in ('driver','logic')),
                    'Different smith source '+field)
    lab.require(set(meta['probes'])=={'WorkFirst','IronInputs'},'Unexpected study code')
    keys = {'IronInputs':('LW_REMNANT','LW_PAID_UNIT'),'WorkFirst':('LW_WORK_FIRST',)}
    for name,modes in keys.items():
        template = lab.safe(lab.stage/lab.SCRIPT/('LW'+name+'.cs'))
        text = template.read_text('utf-8-sig')
        # Restore the comparison wrapper only in memory for a two-way identity check.
        projected = text
        if name=='IronInputs':
            lab.require(text.count('now - Retention')==1, 'Receipt age boundary changed')
            projected = text.replace('now - Retention','LW.ColdGap.Cutoff(now - Retention)')
        lab.require(sha256(projected.encode()).hexdigest()==old['probes'][name], 'Changed accounting basis')
        for switch in modes:
            key = 'Environment.GetEnvironmentVariable("'+switch+'") == "1"'
            lab.require(text.count(key)==1,'Unexpected decision switch')
            text = text.replace(key,'true')
        dest = lab.safe(target/(name+'.cs'))
        lab.require(not dest.exists() and not (BASE/SCRIPT/dest.name).exists(),'Conflicting type file')
        template.rename(dest)
        lab.atomic(dest,text.encode())
        files.append(dest)

    resident = [path for path in files if path.is_relative_to(target)]
    lab.require(len(files)==len(set(files))==tally+2 and len(resident)==6 and
                set((lab.stage/lab.SCRIPT).rglob('*.cs'))==set(resident) and
                {p for p in files if p.is_relative_to(lab.stage)}==set(resident),
                'Unexpected compiler inputs')
    signed = {}
    for path in resident:
        text = path.read_text('utf-8-sig')
        lab.require(text!=before.get(path.stem) and 'LW.' not in text and 'LW_' not in text and
                    'Environment.GetEnvironmentVariable' not in text,'Leaked study dependency '+path.name)
        signed[path.name] = sha256(text.encode()).hexdigest()
    digest = sha256(json.dumps(signed,sort_keys=True).encode()).hexdigest()
    lab.require(digest==EXPECTED, 'Standalone smith source changed')
    print('Standalone comparison source SHA-256',digest)
