"""Approved Umbra work candidate and separate single-admission registrations."""
from hashlib import sha256
import json
from pathlib import Path

from check_cycle import follow_miner, mining, samples
from check_trade_audit import rows
from opening_trial import build, hashes, names
import umbra
from umbra import require
import work_first_town
import seller_trial
import workshop_trial

TREE = '514feda4d78ed11a21fe2e48ffc94e0a806254b1'
CATALOG = ['cd7267f56ea120fd802d383c8fbccbb36f6cb3522255c54f13e428dfa6407f62',
           '503df2878340d371da5448bd9ceaebd8d6c638f2a6068df1217b1d1ef2128d76']
PRICE = {'GenericSell.cs': '0e7b66a6b95c27b23f11af04f62fbbd3805b7c108b8bf1cea77cc0c12f672fc9',
         'ShopCatalog.cs': '4b4a784b24779f426dbe4e39d85a5c431e66f5d33d784eccf70874324d2f1dff',
         'StoreSalesList.cs': '8eb6df9754b94dc55eac28a6df9841ad2f2ed6df4d5cdcf044b2d19913223c73'}
SKILLS = 'b1d3ee6cfb322dd9d18fbe02bf434429150df4b2c1f194b7370976b36cd79949'
COMPOSED = {'DailyLife.cs': '7220c424ddba06705164a5897fe1094548a88cb7de9fa36e0cfd7fbe9afdc7ce',
            'ResidentRegistry.cs': 'eb8dc2d6359199f1feb4501eb27eefcb9bfddbab3f5443f68ef2e01a87c8c49f'}
WITNESS = 'dc523a0d68326d9d397bfc0c6fc42f00b2a0e6ced05763a7386a3d69282af11f'


def options(ref, timing=False, bounded=False, sale=False, native=False, cycle=False):
    require((not (timing and bounded) or native) and (not sale or bounded) and (not native or sale), 'Different observations')
    label = 'lw312' if native else 'lw311' if sale else 'lw307' if bounded else 'lw306' if timing else 'lw305'
    require(not cycle or (timing and bounded and native), 'Unbound return')
    if timing and bounded:
        label = workshop_trial.RETURN_LABEL if cycle else workshop_trial.LABEL
        if cycle in (workshop_trial.COLD_LABEL, workshop_trial.EVIDENCE_LABEL, workshop_trial.REPLICA_LABEL):
            label = cycle
    return dict(umbra.options(ref), label=label,
                periods=1 if timing and not bounded else 2,
                visit_choices=False, visit_supplies=False)


def priced_work(lab, meta, env):
    trace = registered_options(meta, umbra.reference())
    require(meta['head'] == meta['source']
            and meta['dataTree'] == seller_trial.expected(trace, 'dataTree', TREE) and not meta['edits']
            and meta['tinkerCatalog'] == meta['armorerCatalog'] == CATALOG[0]
            and meta['tradeAudit']['ShopCatalog'] == CATALOG
            and not lab.git('status', '--porcelain', '--', 'Data', 'scripts/living-world'),
            'Different livelihood work candidate')
    prices = seller_trial.prices(trace, PRICE)
    for file, digest in prices.items():
        source = lab.root / lab.SCRIPT / 'Mobiles/Base' / file
        path = lab.safe(lab.stage / source.relative_to(lab.root))
        require(sha256(source.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == digest
                and (file == 'ShopCatalog.cs' or path.read_bytes() == source.read_bytes()),
                'Unverified supply terms')
    meta['livelihood']['prices'] = prices
    work_first_town.materialize(lab, meta)
    env['LW_WORK_FIRST'] = '1'


def registered_options(meta, ref):
    # Admission, every boot and the saved work cut must use the same registration.
    workshop_trial.combined(meta)
    trace = seller_trial.registration(meta)
    if 'workBoundary' in meta and trace is None:
        require(meta['workBoundary']['study'] == 'Iron-50' and meta['livelihood']['authorized'] == 'team-Iron-50'
                and meta['dataTree'] == TREE, 'Unregistered strict work')
    cycle = workshop_trial.registration(meta)[0] if 'rollingReader' in meta else 'marketCycle' in meta
    require(meta['args'] == options(ref, 'timerDelay' in meta, 'workBoundary' in meta, trace is not None,
                                    'nativeTown' in meta, cycle),
            'Unregistered livelihood options')
    return trace


def verify_inputs(meta, ref):
    trace = registered_options(meta, ref)
    require(meta['source'] == meta['head'] and not meta['edits']
            and meta['livelihood']['prices'] == seller_trial.prices(trace, PRICE), 'Unregistered worker')
    # Preserve every older registration. The seller pass has its own six-file manifest.
    for k in umbra.LOCK:
        value = umbra.expected(ref, k)
        if k == 'dataTree':
            value = TREE
        elif k in ('armorerCatalog', 'tinkerCatalog'):
            value = CATALOG[0]
        elif k == 'tradeAudit':
            value = dict(value, ShopCatalog=CATALOG)
        elif k == 'coreInputs' and 'timerDelay' in meta:
            import timer_delay
            require(value['Timer.cs'] == timer_delay.ORIGINAL, 'Unknown core')
            value = {**value,'Timer.cs':timer_delay.PINS['Timer']}
        if k == 'coreInputs' and 'workBoundary' in meta:
            import work_boundary
            require(value['Timer.cs'] == meta['workBoundary']['original'], 'Unknown source clock')
            pins = work_boundary.pins_for(meta)
            value = {**value,'Timer.cs':pins['Timer']}
        require(json.loads(json.dumps(meta[k])) == seller_trial.expected(trace, k, value), 'Changed pilot ' + k)


def inputs(lab, base):
    return {k: base / ('Data/Shardfolk' if k.endswith('.cfg') else lab.SCRIPT+'Custom/Shardfolk') / k
            for k in names}


def witness(source):
    # Only the four synthetic residents at the two existing inventory boundaries.
    key = '            Add("skills", id, kind, body.Skills[SkillName.Mining].BaseFixedPoint,'
    return umbra.one(source, key, '''            if (kind == "opening" || kind == "end")
                Add("opening-skills", id, kind, (int)body.Opening, body.Skills[SkillName.ArmsLore].BaseFixedPoint,
                    body.Skills.GetBaseTotal());
''' + key)


def skills(lab, meta):
    trace = meta['livelihood']
    raw = (lab.root / 'docs/living-world/evidence/starting-skills.json').read_bytes().replace(b'\r\n', b'\n')
    require(sha256(raw).hexdigest() == SKILLS, 'Unrecognized skill approval')
    pins = json.loads(raw)
    seller = seller_trial.registration(meta)
    if seller:
        require(all(lab.sha(lab.safe(lab.stage / k)) == v for k, v in seller['files'].items()),
                'Changed staged shops or seller')
    original = {k: p.read_text('utf-8-sig') for k, p in inputs(lab, lab.root).items()}
    target = seller_trial.skill(seller, 'candidate', pins['candidateSHA256'])
    paths = inputs(lab, lab.stage)
    before = {k: lab.safe(p).read_text('utf-8-sig') for k, p in paths.items()}
    if 'nativeTown' in meta:
        # The branch already contains the upgrade. Only the existing witnesses are added.
        require(hashes(original) == target and hashes(before) == seller['native']['composed'],
                'Different native skills')
        after = dict(before)
    else:
        require(hashes(original) == seller_trial.skill(seller, 'canonical', pins['canonicalSHA256']) and
                hashes(build(original, False)) == target, 'Changed opening logic')
        require(hashes(before) == {**pins['canonicalSHA256'], 'DailyLife.cs': meta['workFirst']['DailyLife'][1],
                'ResidentRegistry.cs': meta['coldGap']['ResidentRegistry'][1]}, 'Opening precondition')
        after = build(before, False)
    require(hashes(after) == seller_trial.skill(seller, 'composed', {**pins['candidateSHA256'], **COMPOSED}),
            'Unexpected combined skills')
    if seller:
        after['DailyLife.cs'] = seller_trial.seller_edges(after['DailyLife.cs'])
        require(hashes(after)['DailyLife.cs'] == seller['recorded'], 'Different public receipt observation')
        meta['saleWatch']['recorded'] = seller['recorded']
    for k, p in paths.items():
        lab.atomic(p, after[k].encode())
    town = lab.safe(lab.stage / lab.SCRIPT / 'LWTown.cs')
    require(lab.sha(town) == umbra.STAGED['LWTown'], 'Different passive witness')
    lab.atomic(town, witness(town.read_text('utf-8-sig')).encode())
    require(lab.sha(town) == WITNESS, 'Different opening observation')
    meta['probes']['Town'] = WITNESS
    trace.update(reference=SKILLS, before=hashes(before), after=hashes(after), witness=WITNESS,
                 drivers={k: lab.sha(lab.here / k) for k in ('starting_skills.py', 'opening_trial.py',
                          'work_first_town.py', 'check_cycle.py', 'work_window.py', 'stock.py')})


def limit(meta):
    # An offline accounting result cannot reopen a failed enrollment.
    require('failure' not in meta and 'stop' not in meta and not meta.get('umbra', {}).get('suspect'),
            'Closed enrollment')
    if 'timerDelay' in meta and not workshop_trial.combined(meta):
        require('miningCut' not in meta and len(meta['boots']) <= 3 and meta['args']['periods'] == 1,
                'Only one ordinary work period')
        return 2
    cut = meta.get('miningCut')
    if cut is None:
        require(len(meta['boots']) <= 2, 'Missing closed block decision')
        return 3
    require(cut['parent'] == meta['boots'][2]['pair'] and cut['parent']['sequence'] == 3 and
            not cut['problems'], 'Unverified continuation')
    if not cut['continue']:
        return 3
    require(cut['reason'] == 'follow production' and cut['charges'] and cut['tools']
            and cut['ore'] and not cut['possibleLink'], 'No justified continuation')
    return 5


def ready(lab, meta, index, last):
    require(last == limit(meta) and index == len(meta['boots']) <= last and
            all(b.get('verified') and b['pair']['sequence'] == b['index'] + 1 for b in meta['boots']),
            'Incomplete history')
    session, files = umbra.STAGED['LWSession'], 6773
    workshop = workshop_trial.combined(meta)
    if 'timerDelay' in meta:
        import timer_delay
        import work_boundary
        session, files = timer_delay.PINS['Session'], 6774
        timed = dict(timer_delay.PINS, Timer=work_boundary.pins_for(meta)['Timer']) if workshop else timer_delay.PINS
        require(meta['timerDelay']['pins'] == timed, 'Missing timer witness')
    if 'workBoundary' in meta:
        import work_boundary
        pins = work_boundary.pins_for(meta)
        session = pins['Session']
        require(meta['workBoundary']['pins'] == pins and meta['coreInputs']['Timer.cs'] == pins['Timer']
                and all(work_boundary.verify(b) == b['workProof'] for b in meta['boots']),
                'Missing work cut')
    seller = registered_options(meta, umbra.reference())
    if workshop:
        workshop_trial.check_reader(lab, meta)
        require(meta['workshop']['recorded'] == seller['workshop']['observed'] ==
                lab.sha(lab.safe(lab.stage / workshop_trial.ORDERS)) and
                all(b.get('timed') and b.get('timingProof') and
                    ('beforeDequeue' in b['timingProof']) == (b['workSeconds'] == 480) for b in meta['boots']),
                'Lost workshop or timing witness')
    if seller:
        require(meta['saleWatch']['recorded'] == seller['recorded'] == meta['livelihood']['after']['DailyLife.cs'],
                'Changed public receipt observation')
    require(meta['registryProof']['files'] == files and meta['livelihood']['after'] ==
            {k: lab.sha(lab.safe(path)) for k, path in inputs(lab, lab.stage).items()},
            'Opening input changed')
    for path, digest in (('LWTown.cs', WITNESS), ('LWUmbraGuard.cs', umbra.GUARD),
                         ('LWSession.cs', session), ('Mobiles/Base/ShopCatalog.cs', CATALOG[1])):
        require(lab.sha(lab.safe(lab.stage / lab.SCRIPT / path)) == digest, 'Changed runtime evidence')


def check_skills(boot, prior):
    stream = rows(boot)
    pairs = [r for r in stream if r[1] == 'opening-skills']
    require(len(pairs) == 8 and all(r[4] == '1' and r[3] in ('opening', 'end') for r in pairs),
            'Unwitnessed creation')
    frames = [s for s in samples(stream) if s['mark'] in ('opening', 'end')]
    require(len(frames) == 2, 'Missing boundary')
    result = {}
    for s in frames:
        values = {}
        for r in pairs:
            if r[3] != s['mark']:
                continue
            actor = int(r[2])
            skill = s['skills'][actor]
            if boot.get('workshops'):
                require(len(r) == 8, 'Unwitnessed carpentry skill')
            values[s['people'][actor]['request']] = [skill[k] for k in ('mining','smith','tailor','timber','tinker')] + [
                int(r[5]), int(r[6])] + ([int(r[7])] if boot.get('workshops') else [])
        require(len(values) == 4, 'Invalid skill ownership')
        result[s['mark']] = values
    if prior:
        require(result['opening'] == prior['skillCuts']['end'], 'Skills changed at reload')
    else:
        expected = {'lw-0': [500,500,0,0,0,0,1000], 'lw-1': [500,500,0,0,0,0,1000],
                    'lw-2': [0,0,500,0,0,500,1000], 'lw-3': [500,0,0,0,500,0,1000]}
        if boot.get('workshops'):
            expected = {key: vector + [0] for key, vector in expected.items()}
            expected['lw-0'] = [0,0,0,500,0,0,1000,500]
        require(result['opening'] == result['end'] == expected, 'Incorrect skill baseline')
    boot['skillCuts'] = result


def seal_work(meta, image):
    boot = meta['boots'][-1]
    boot['imageDigest'] = sha256(json.dumps(sorted((p.as_posix(), h) for p, h in image.items())).encode()).hexdigest()
    if 'workBoundary' in meta:
        boot['savedHashes'] = sorted(image.values())


def closed(meta, image):
    seal_work(meta, image)
    if meta['boots'][-1]['index'] == 2:
        meta['miningCut'] = decision(meta)
        print('G3 livelihood checkpoint', meta['miningCut'], flush=True)


def decision(meta):
    # Use the same saved prefix at runtime and in closed-history verification.
    require(len(meta['boots']) >= 3, 'No second work close')
    meta = dict(meta, boots=meta['boots'][:3], success=False)
    decision = follow_miner(meta)
    report = mining(meta)
    actor = str(report['miner'])
    decision['ore'] = sum(int(r[5]) for b in meta['boots'][1:] for r in rows(b)
                          if r[1:3] == ['made', actor] and r[7] == 'Gather' and r[4].endswith('Ore'))
    earned = {t['index'] for t in report['tools'] if t['earnedReplacement']}
    decision['possibleLink'] = any(earned.intersection(s.get('charges', {})) for s in report['sales'])
    require(not decision['problems'], 'Unreconciled mining cut')
    if decision['continue'] and (not decision['ore'] or decision['possibleLink']):
        decision.update({'continue': False, 'reason': 'check mixed renewal' if decision['ore'] else 'no material'})
    return decision
