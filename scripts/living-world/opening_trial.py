"""One paused, account-free v0 -> v1 resident test. Entry point is the guarded lab only."""
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
from xml.etree import ElementTree as XML

import matched
import register
from starting_skills import candidate, migration, change

names = ['DailyLife.cs', 'CraftChoice.cs', 'Routines.cfg', 'ResidentMobile.cs', 'ResidentRegistry.cs']
keys = r'(?:oldadv|oldminer|new(?:10|[0-9])|legacy[0-3]|control)'
sha = lambda b: sha256(b).hexdigest()
hashes = lambda bodies: {k: sha(v.encode()) for k, v in bodies.items()}


def build(original, fault):
    life, craft, config, mobile, registry = (original[k] for k in names)
    life, craft, config = candidate(life, craft, config)
    mobile, registry = migration(mobile, registry)
    if fault:
        site = '            SupplyPoints(skills, first, a - left, a, before + left);'
        life = change(life, site, site + '\n            if (!fresh && person.Request == "oldadv")'
                      '\n                LW.Openings.Interrupt(body, person);')
        site = '                Quarantine("Missing, duplicated or ambiguous identities. Restore a matched generation.");'
        registry = change(registry, site, site + '\n                LW.Openings.Rejected();')
    return dict(zip(names, (life, craft, config, mobile, registry), strict=True))


def collect(lab, folder, event):
    for tag, regex in [('opening-error', r'[a-z0-9-]{1,20}'), ('partial', r'\d+\t500\t280\tPending'),
                       ('refused', r'unhealthy\tpaused\tsave-veto')]:
        path = lab.safe(folder / (tag + '.tsv'))
        if path.exists():
            value = path.read_text('utf-8-sig').strip()
            lab.require(re.fullmatch(regex, value), 'Invalid opening evidence')
            event[tag] = value
    path = lab.safe(folder / 'openings.tsv')
    if path.exists():
        lab.require(path.stat().st_size < 1024 * 1024, 'Unbounded opening evidence')
        rows = path.read_text('utf-8-sig').splitlines()
        lab.require(0 < len(rows) < 3000 and all(re.fullmatch(
            r'(?:entry|started|pulse|end|saved)\t(?:owner|item|skills)\t' + keys +
            r'\t\d+(?:\t[-a-zA-Z0-9,;_]*)+', row) for row in rows), 'Unrecognized opening evidence')
        event['opening'] = rows


def encoded(node):
    return [node.tag, (node.text or '').strip(), [encoded(child) for child in node]]


def image(lab, version, expected):
    # Directly decode the exact resident suffix in the native index, independently
    # of the runtime reader. Retain no character names, profile IDs or save files.
    head = lab.safe(lab.stage / 'ShardfolkState/HEAD').read_text('utf-8-sig').split()[0]
    people = XML.parse(lab.safe(lab.stage / 'ShardfolkState' / head / 'profiles.xml')).getroot()
    assert people.findtext('Paused') == 'true' and len(people.find('People')) == expected
    base = lab.stage / 'Saves/Mobiles'
    db = lab.safe(base / 'Mobiles.tdb').read_bytes()
    table, pos = [], 4
    for i in range(struct.unpack_from('<i', db)[0]):
        size = db[pos]
        assert 0 < size < 128
        table.append(db[pos+1:pos+1+size].decode())
        pos += size + 1
    assert pos == len(db)
    idx = lab.safe(base / 'Mobiles.idx').read_bytes()
    data = lab.safe(base / 'Mobiles.bin').read_bytes()
    count, = struct.unpack_from('<i', idx)
    assert count == expected + 1 and len(idx) == 4 + 20*count
    resident = 'Server.Custom.Confictura.Shardfolk.ResidentMobile'
    mobile, ranges = {}, []
    for kind, serial, offset, n in struct.iter_unpack('<iiqi', idx[4:]):
        assert 0 <= kind < len(table) and offset >= 0 and n > 0 and offset+n <= len(data)
        assert serial not in mobile and table[kind] == ('Server.Mobiles.PlayerMobile' if serial == 1 else resident)
        ranges.append((offset, offset+n))
        mobile[serial] = data[offset:offset+n]
    ranges.sort()
    assert 1 in mobile and all(b <= c for (_, b), (c, _) in zip(ranges, ranges[1:]))
    output = {}
    for p in people.find('People'):
        request = p.findtext('Request')
        assert re.fullmatch(keys, request) and request != 'control' and request not in output
        parts = (people.findtext('WorldKey'), p.findtext('Id'), p.findtext('Incarnation'))
        assert all(re.fullmatch('[a-f0-9]{32}', s) for s in parts)
        serial = int(p.findtext('Serial'))
        block = mobile.pop(serial)
        suffix = struct.pack('<i', version) + b''.join(b'\x01\x20' + s.encode() for s in parts)
        decision = block[-1] if version else 0
        if version:
            assert 1 <= decision <= 7
            suffix += bytes([decision])
        assert block.endswith(suffix)
        ref = sha('/'.join(parts).encode()).upper()
        # Resume time and intent reflect pause/reconcile. Preserve their separate evidence.
        plans = ('Intent', 'IntentEpoch', 'ResumeUtc')
        assert re.fullmatch(r'[a-zA-Z]+', p.findtext('Intent'))
        profile = {n.tag: sha(json.dumps(encoded(n), separators=(',', ':')).encode()) for n in p if n.tag not in plans}
        output[request] = dict(serial=serial, identity=ref, version=version, decision=decision,
                               suffix=sha(suffix), profile=profile, plans=[p.findtext(k) for k in plans],
                               transactions=len(p.find('Transactions')), lots=len(p.find('Lots')),
                               school=school(parts[1]))
    assert list(mobile) == [1] and len(output) == expected
    return output


def school(identity):
    # Independent projection from the saved id. Never infer school from the largest base.
    value = 2166136261 ^ 45
    for code in identity.encode('ascii'):
        value = ((value ^ code) * 16777619) & 0xffffffff
    return [40, 42, 41, 31][value % 4]


def files(lab):
    return {p.as_posix(): h for p, h in sorted(matched.stage_files(lab).items())}


def finish(lab, args, meta, env, used):
    from check_openings import verify
    lab.require(__debug__ and args.world == 'legacy' and args.probe == 'Openings' and
                not args.overlay and meta['input']['originalAccounts'] == 0 and len(meta['boots']) == 1 and
                meta['dataTree'] == 'aa997a85c1952fa308fd27dc8d7236f1f725f832', 'Synthetic opening input only')
    pins = json.loads((lab.root / 'docs/living-world/evidence/starting-skills.json').read_bytes())
    paths = {k: lab.safe(lab.stage / ('Data/Shardfolk' if k.endswith('.cfg') else
                        'Data/Scripts/Custom/Shardfolk') / k) for k in names}
    original = {k: p.read_text('utf-8-sig') for k, p in paths.items()}
    lab.require(hashes(original) == pins['canonicalSHA256'] and
                hashes(build(original, False)) == pins['candidateSHA256'], 'Unreviewed skill source')
    trace = meta['skills'] = dict(pins={}, images={}, files={}, methods={k: lab.sha(lab.here / k) for k in
        ['Openings.cs.txt', 'Session.cs.txt', 'lab.py', 'matched.py', 'legacy_seed.py', 'opening_trial.py',
         'check_openings.py', 'starting_skills.py']})
    parent = matched.Parent(lab, meta['boots'][0]['pair'], expected=2)
    assert lab.verify_pair(True) == meta['input']['opened']
    trace['images']['2'] = image(lab, 0, 6)
    trace['files']['2'] = files(lab)
    previous = parent.pair

    def pin(kind, expected):
        actual = {name: p.read_text('utf-8-sig') for name, p in paths.items()}
        lab.require(actual == expected, 'Different staged sources')
        trace['pins'][kind] = dict(inputs=hashes(actual), register=meta['register'], proof=meta['registryProof'])

    def install(kind, fault):
        lab.continuation_room(used)
        replacements = build(original, fault)
        for k, p in paths.items():
            lab.atomic(p, replacements[k].encode('utf-8'))
        register.install(lab, args, meta, env)
        pin(kind, replacements)
        assert lab.verify_pair() == parent.pair and matched.stage_files(lab) == parent.hashes

    pin('v0', original)
    verify(meta, 0)
    install('fault', True)
    try:
        lab.launch(meta, args, env, 90, False)
    except RuntimeError as error:
        if str(error) != 'Runtime did not reach startup':
            raise
        event = meta['boots'][-1]
        cut = lab.safe(lab.stage / '_lw')
        assert event['index'] == 90 and event['exit'] == 73 and not event.get('forced') and not event['rows']
        assert 'opening-error' not in event and not event.get('strategies') and not event['audited']
        assert event['partial'] == str(trace['images']['2']['oldadv']['serial']) + '\t500\t280\tPending'
        assert event['refused'] == 'unhealthy\tpaused\tsave-veto'
        assert not any((cut / key).exists() for key in ('save.tsv', 'writer.tsv', 'done', 'runtime.tsv'))
        assert lab.verify_pair() == parent.pair and matched.stage_files(lab) == parent.hashes
        trace['files']['veto'] = files(lab)
        trace['interruption'] = meta['boots'].pop()
        cut.rename(lab.safe(lab.stage / '_lw90'))
    else:
        raise RuntimeError('Interruption not observed')
    parent.restore(lab, parent.pair)
    trace['files']['restored'] = files(lab)
    install('candidate', False)
    for i in (1, 2, 3):
        lab.continuation_room(used)
        assert lab.verify_pair() == previous and files(lab) == trace['files'][str(i+1)]
        assert hashes({k: p.read_text('utf-8-sig') for k, p in paths.items()}) == pins['candidateSHA256']
        lab.launch(meta, args, env, i, i < 3)
        stamp = lab.verify_pair()
        if i < 3:
            assert stamp == meta['boots'][i]['pair'] and lab.verify_pair(True) == previous
            assert stamp['sequence'] == i+2
            previous = stamp
        else:
            assert stamp == previous and files(lab) == trace['files']['4']
        key = str(i+2) if i < 3 else 'cold'
        trace['images'][key] = image(lab, 1, 17)
        trace['files'][key] = files(lab)
        verify(meta, i)
    final_proof = register.proof(lab)
    assert all(final_proof[k] == meta['registryProof'][k] for k in ('inputs', 'files', 'driver'))
    print('Verified native decisions, rollback image, grants and cold custody', flush=True)
