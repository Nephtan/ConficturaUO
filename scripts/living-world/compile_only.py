"""Use the tracked compile-only entry point in an empty, exclusive LivingWorld stage."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import lab


def check():
    lab.preflight()
    exe = 'ConficturaServer.exe'
    known = '95fdae80d7d86035b38350b374e3a971217c1f11dcdaf33efad6943c4293c4e0'
    lab.require(lab.sha(lab.root/exe) == known, 'Review the compile-only mode of the replacement core')
    names = lab.git('ls-files', '-z', 'Data/Scripts/*.cs').strip('\0').split('\0')
    actual = {p.relative_to(lab.root).as_posix() for p in (lab.root/'Data/Scripts').rglob('*.cs')
              if not {'bin', 'obj'} & set(p.relative_to(lab.root).parts)}
    lab.require(actual == set(names) and len(names) > 0, 'Script inventory')
    stamp = hashlib.sha256()
    args = ['-service', '-nocache', '-compileonly']
    with lab.exclusive() as used:
        for rel in [exe, exe+'.config', 'OrbServerSDK.dll', 'UOArchitectInterface.dll',
                    'Data/System/CFG/Assemblies.cfg'] + names:
            src = lab.root/rel
            dst = lab.safe(lab.stage/rel)
            lab.require(src.resolve() == src and src.is_file(), 'Input path')
            data = src.read_bytes()
            stamp.update(rel.encode()+b'\0'+hashlib.sha256(data.replace(b'\r\n', b'\n')
                         if rel.endswith('.cs') else data).digest())
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        lab.require(used + lab.usage([lab.stage]) + 600*lab.MiB < 4*lab.GiB and
                    lab.sha(lab.stage/exe) == known, 'Compile stage')
        run = subprocess.run([lab.stage/exe, *args], cwd=lab.stage, stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=120)
        log = lab.stage/'Data/Logs/Console.log'
        lines = (log.read_text('utf-8-sig', errors='replace') if log.exists() else '').splitlines()
        marker = 'Scripts: Compile-only verification completed successfully.'
        if run.returncode != 0 or sum(marker in s for s in lines) != 1:
            print('\n'.join(lines[-20:]))
            raise RuntimeError('No compile-only proof')
        lab.require(not (lab.stage/'Saves').exists() and (lab.stage/'Data/Data.bin').is_file(), 'Stage artifacts')
        return dict(core=known, args=args, scripts=len(names), inputs=stamp.hexdigest(), exit=run.returncode,
                    marker=marker, diagnostics=[s for s in lines if 'warning' in s.lower() or ' CS' in s])


if __name__ == '__main__':
    if sys.argv[1:]:
        raise SystemExit('No arguments')
    print(json.dumps(check(), indent=2))
