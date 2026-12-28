"""Validate the closed display-only component against the same runtime source and product registry."""
from hashlib import sha256
from io import BytesIO
import gzip
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from check_machine import check as machine

root = Path(__file__).resolve().parents[2]
menu = 'Data/Scripts/Custom/Shardfolk/StreetTradeMenu.cs'
sites = ('ToolStockCases', 'ToolInspection')


def read(file):
    return json.loads(gzip.decompress(file.read_bytes()))


def pinned(component):
    paths = dict(component['stockInputs'])
    for name in sites:
        paths['scripts/living-world/' + name + '.cs.txt'] = component['stages'][name + '.cs']
    for key, filename in [('driver', 'components.py'), ('compiler', 'lint.py')]:
        paths['scripts/living-world/' + filename] = component[key]
    # Check the original source once archived, even when later trials change a shared file.
    rev = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--diff-filter=A', '--',
                                   'docs/living-world/evidence/lw336.json.gz'], cwd=root).strip()
    if rev:
        blob = subprocess.check_output(['git', 'archive', '--format=zip', rev.decode(), *paths], cwd=root)
        with ZipFile(BytesIO(blob)) as archive:
            files = {p: archive.read(p) for p in paths}
    else:
        files = {p: (root / p).read_bytes() for p in paths}
    for filename, digest in paths.items():
        source = files[filename].replace(b'\r\n', b'\n')
        assert digest in {sha256(s).hexdigest() for s in (source, source.replace(b'\n', b'\r\n'))}, filename


def verify(component, smoke):
    assert __debug__ and component['success'] and smoke['success']
    assert component['head'] == smoke['head'] == smoke['source']
    assert component['dirty'] == [menu] and list(smoke['edits']) == [menu]
    assert len(component['stockInputs']) == 117
    pinned(component)
    case = component['attempts']['ToolInspection']
    assert case['exit'] == 0 and case['accepted'] and case['output'][-1] == 'ToolInspection checked'
    serials, types, stock, uses, each, diff = (set() for _ in range(6))
    for line in case['output']:
        if not line.startswith('label '):
            continue
        prefix, old, label = line.split('|')
        _, item, identity, made, charges, health, limit = prefix.split()
        assert identity not in serials and item not in types
        types.add(item)
        serials.add(identity)
        if made == 'True':
            stock.add(item)
        else:
            assert made == 'False'
        name = re.sub(r'([a-z])([A-Z])', r'\1 \2', item)
        terms = []
        if charges != '-1':
            assert int(charges) > 1
            uses.add(item)
            terms.append(charges + ' uses left')
        assert old == name + (f' ({terms[0]})' if terms else '')
        if health != '-1':
            assert 1 < int(health) <= int(limit)
            each.add(item)
            terms.append(f'{health}/{limit} durability')
        assert label == name + (' (' + ', '.join(terms) + ')' if terms else '')
        if label != old:
            diff.add(item)
    assert len(types) == 23 and types - stock == {'Nails', 'Axe', 'TinkersTools'}
    assert types - uses == {'Hatchet', 'Axe', 'Scissors'} and diff == each == {'Hatchet', 'Axe', 'Pickaxe'}

    assert smoke['edits'][menu] == component['stockInputs'][menu] and machine(smoke)
    boot, = smoke['boots']
    assert boot['audited'] and not boot['save'] and boot['forceCompile']
    assert all(not any(row[k] for k in ('accounts', 'clients', 'residents', 'saves', 'carry'))
               for row in boot['rows'])
    assert not smoke['truth']['missing'] and not smoke['truth']['duplicates']
    assert menu.lower().removeprefix('data/scripts/') not in smoke['truth']['unlisted']
    print('23 tool confirmations, 20 recipes, 20 with uses and three with durability. Matching clean startup.')


if __name__ == '__main__':
    evidence = root / 'docs/living-world/evidence'
    verify(*(read(evidence / f'lw{n}.json.gz') for n in (336, 337)))
