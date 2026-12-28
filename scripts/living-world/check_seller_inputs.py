"""Compute candidate source digests only. No build, register, save, launch or prior-world loading."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import argparse
from hashlib import sha256
import json
from unittest.mock import patch

import lab
import machine
import umbra
import umbra_life as life
import seller_trial
from opening_trial import build, hashes
from seller_trial import seller_edges, TREE

OLD = '58ce5ba2bf44a06deaec217d1c6265920bacdf6f'


def diff(a, b, name='', out=None):
    if out is None:
        out = {}
    if isinstance(a, dict):
        assert set(a) == set(b), name
        for k in a:
            diff(a[k], b[k], (name+'.'+k).strip('.'), out)
    elif a != b:
        out[name] = [a, b]
    return out


class StopSource(Exception):
    pass


def no_io(*args, **kw):
    raise RuntimeError("Not an offline input")


def compute():
    assert __debug__ and lab.git("rev-parse","HEAD:Data")==TREE
    lab.preflight()
    lab.require(not lab.git('status','--porcelain','--','Data'), 'Committed inputs only')
    ref = umbra.reference()
    data = life.options(ref, bounded=True, sale=True)
    meta = dict(args=data, boots=[], umbra={}, livelihood=dict(authorized='team-Iron-58'),
                workBoundary=dict(study='Iron-58', attempt=1, seconds=480), saleWatch=dict(input=seller_trial.PIN))
    install = umbra.install
    raw = json.loads((lab.root/'docs/living-world/evidence/starting-skills.json').read_bytes())
    stamps = {}
    def sources(lab,args,meta,env):
        # Collect only source inputs, excluding the binary property.
        base=lab.stage/'Data/System/Source'
        meta['coreInputs'] = {f.relative_to(base).as_posix():lab.sha(lab.safe(f))
            for f in base.rglob('*') if f.is_file() and f.suffix in ('.cs','.csproj','.ico','.config')
            and not {'bin','obj'}.intersection(f.relative_to(base).parts)}
    def stop(lab,meta,env):
        original = {k:p.read_text('utf-8-sig') for k,p in life.inputs(lab,lab.root).items()}
        before = {k:p.read_text('utf-8-sig') for k,p in life.inputs(lab,lab.stage).items()}
        after=build(before,False)
        stamps['candidate']=diff(raw['candidateSHA256'], hashes(build(original,False)))
        stamps['canonical']=diff(raw['canonicalSHA256'], hashes(original))
        stamps['composed']=diff({**raw['candidateSHA256'],**life.COMPOSED},hashes(after))
        stamps['recorded']=sha256(seller_edges(after['DailyLife.cs']).encode()).hexdigest()
        prior={k:deepcopy(umbra.expected(ref,k)) for k in umbra.LOCK if k!='addressLimit'}
        import work_boundary
        assert prior['coreInputs']['Timer.cs']==work_boundary.BASE and meta['coreInputs']['Timer.cs']==work_boundary.PINS['Timer']
        prior['coreInputs']['Timer.cs']=work_boundary.PINS['Timer']
        prior['tradeAudit']['ShopCatalog']=life.CATALOG
        prior['armorerCatalog']=prior['tinkerCatalog']=life.CATALOG[0]
        staged={k:meta[k] for k in prior}
        stamps['changes']=diff(prior,json.loads(json.dumps(staged)))
        stamps['files']={p:lab.sha(lab.safe(lab.stage/p)) for p in
            lab.git('diff','--name-only',OLD,'HEAD','--','Data').splitlines()}
        stamps['retail']=meta['livelihood']['prices']['StoreSalesList.cs']
        assert stamps == json.loads((lab.root/'docs/living-world/evidence/seller-inputs.json').read_bytes())
        # Exercise source gates only. There is no image here. Use the old address
        # value as a test vector, never as a measurement or a gameplay receipt.
        meta['addressLimit'] = ref['addressLimit']
        life.verify_inputs(meta, ref)
        for path in ('args.label', 'args.periods', 'args.seconds', 'args.roster', 'workBoundary.study',
                     'saleWatch.input', 'dataTree', 'livelihood.prices', 'probes.Town', 'coreInputs.Timer.cs',
                     'workFirst.DailyLife', 'workFirst.veto', 'tradeAudit.BaseVendor', 'deferSale.StreetOffers'):
            altered = deepcopy(meta)
            parts = path.split('.', 1)
            target = altered[parts[0]] if len(parts) == 2 else altered
            assert parts[-1] in target, path
            target[parts[-1]] = 'unexpected'
            try:
                life.verify_inputs(altered,ref)
            except RuntimeError:
                continue
            raise AssertionError(path)
        install(lab,meta,env)
        assert len(meta['coreInputs']) == 123 and meta['workBoundary']['pins'] == work_boundary.PINS
        assert meta['livelihood']['after']['DailyLife.cs'] == stamps['recorded']
        assert meta['probes']['UmbraGuard'] == umbra.GUARD
        assert not meta['boots']
        raise StopSource
    with lab.exclusive(), patch.object(machine,'build',sources), \
            patch.object(umbra,'install',stop), patch.object(lab,'restore',no_io), patch.object(lab,'launch',no_io):
        try:
            with redirect_stdout(StringIO()):
                lab.prepare(meta,argparse.Namespace(**data))
        except StopSource:
            assert not any((lab.stage / x).exists() for x in ('Saves','ConficturaServer.exe','_imagex86'))
        else:
            raise RuntimeError('Input boundary not reached')
    return stamps

if __name__ == '__main__':
    answer = compute()
    assert len(answer['files']) == 6
    print('Six changed files, 123 core sources, 14 refusals. Offline source composition', answer['recorded'])
