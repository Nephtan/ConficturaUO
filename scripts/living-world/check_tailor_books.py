"""Offline only. Run production book constructors and serialization against synthetic ledgers."""
from base64 import b64decode, b64encode
from collections import Counter
from datetime import datetime
import gzip
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[2]
scripts = root / "Data/Scripts"
lab = root / "output/lw"
probe = Path(__file__).with_name('TailorBooks.cs.txt')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def execute():
    compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    assert shutil.disk_usage(root).free > 4 * 1024**3
    assert not list(lab.glob('run-*'))
    entries = sorted(p for p in scripts.rglob('*.cs') if not {'bin', 'obj'} & set(p.relative_to(scripts).parts))
    tracked = subprocess.check_output(['git', 'ls-files', '-z', 'Data/Scripts/*.cs'], cwd=root)
    assert set(entries) == {root/name for name in tracked.decode().split('\0') if name} and len(entries) == 6762
    cfg = root / 'Data/System/CFG/Assemblies.cfg'
    names = cfg.read_text('utf-8-sig').splitlines() + ['System.Core.dll', 'ConficturaServer.exe']
    assert len(names) == 11 and all(Path(n).name == n for n in names)
    with TemporaryDirectory(dir=lab, prefix='books-') as tmp:
        folder = Path(tmp)
        for name in names:
            if (root/name).is_file():
                shutil.copyfile(root/name, folder/name)
        shutil.copyfile(probe, folder/'Books.cs')
        args = ['/nologo', '/target:exe', '/platform:x86', '/define:Framework_2_0', '/main:LW.TailorBooks',
                '/out:Books.exe', 'Books.cs']
        args += ['/reference:"%s"' % n for n in names]
        args += ['"%s"' % path for path in entries]
        (folder/'check.rsp').write_text('\n'.join(args)+'\n', encoding='utf-8-sig', newline='\n')
        run = subprocess.run([compiler, '/noconfig', '@check.rsp'], cwd=folder, capture_output=True, timeout=90)
        log = (run.stdout + run.stderr).decode(errors='replace').splitlines()
        if run.returncode or any('Books.cs(' in line for line in log):
            print('\n'.join(row for row in log if 'error ' in row or 'Books.cs(' in row)[:3000])
            raise RuntimeError('compile')
        run = subprocess.run([folder/'Books.exe'], cwd=folder, capture_output=True, timeout=30)
        if run.returncode:
            print((run.stdout+run.stderr).decode(errors='replace')[-3500:])
            raise RuntimeError('probe')
        return run.stdout.decode().splitlines()


def key(item, art, hue):
    def field(value):
        return bytes([len(value)]) + value.encode('ascii')
    data = field('Server.Mobiles.SBTailor') + field('Server.Mobiles.GenericBuyInfo')
    data += field('Server.Items.' + item) + struct.pack('<4i', art, hue, 0, 0)
    return b64encode(hashlib.sha256(data).digest()).decode()


kit = key('SewingKit', 0x4C81, 0xB61)
marker = key('Scissors', 0xF9F, 0)


def decode(payload):
    """Read the actual v3 writer order independently of the in-engine reader."""
    stream = BytesIO(b64decode(payload, validate=True))

    def number():
        n = 0
        for b in range(0, 35, 7):
            part = stream.read(1)[0]
            n |= (part & 127) << b
            if part < 128:
                return n
        raise ValueError('unexpected quantity')

    delta = datetime(2026, 12, 13, 1, 2, 3) - datetime.min
    assert struct.unpack('<q', stream.read(8))[0] == (delta.days*86400 + delta.seconds)*10**7
    result = {}
    while True:
        flag = stream.read(1)[0]
        if flag == 0:
            break
        assert flag == 1
        name = stream.read(number()).decode()
        assert name not in result and len(name) >= 44
        limit, amount = number(), number()
        assert 0 <= amount <= limit <= 10000
        result[name] = (amount, limit)
    assert stream.read() == struct.pack('<i', 8174951)
    return result


def compact(data):
    return hashlib.sha256(json.dumps(data, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()


def reconstruct(lines, corrected):
    raw, other, pilots = {}, {}, {}
    for row in lines:
        label, *fields = row.split()
        if label.startswith("pilot"):
            i, *measures = map(int, fields)
            assert (label, i) not in pilots
            pilots[label, i] = measures
            continue
        i, j, a, m, visible, count = map(int, fields[:6])
        ledger = decode(fields[7])
        active = list(ledger)[:count]
        assert marker in active and len(active) == count
        assert (kit in active) == (a >= 0) and visible == max(0, a)
        assert (a, m) == (ledger[kit] if kit in active else (-1, -1))
        if kit in active:
            assert active.index(kit) <= 1 and active.index(kit) + 1 == active.index(marker)
        ordered = kit in ledger and list(ledger).index(kit) < list(ledger).index(marker)
        assert ordered == (a >= 0)
        name = (label, i, j)
        assert name not in raw
        raw[name] = (a, m, ledger, count)
        other[name] = [fields[6], count - (a >= 0), [(k, v) for k, v in ledger.items() if k != kit]]
    assert len(raw) == 306 and len(pilots) == 32
    cohort = range(1, 17)
    draws = {i: raw['original', i, 0] for i in cohort}
    assert raw['hidden', 2, 3][0] == -1 and raw['hidden', 2, 3][2][kit] == (3, 3)
    assert raw['zero', 2, 0][:2] == (0, 3)
    records, pairs, counts = [], [], Counter()
    for i, (amount, limit, items, count) in draws.items():
        original = [count, sum(v[0] for v in items.values()), amount, 0]
        assert pilots['pilot4', i] == original
        migrated = pilots['pilot3', i]
        assert migrated[0] + migrated[3] == count
        records.append([i, *original[:3], *migrated])
        transitions = []
        for j, new_draw in draws.items():
            a, m, ledger, rows = raw['cold', i, j]
            expected = (amount, limit) if corrected else ((-1, -1) if new_draw[0] < 0 else
                                                          items.get(kit, new_draw[:2]))
            assert (a, m) == expected
            assert items.items() <= ledger.items()
            assert rows == new_draw[3] + (a >= 0) - (new_draw[0] >= 0)
            kind = ('active' if amount >= 0 else 'empty') + ('Listed' if a >= 0 else 'Unlisted')
            counts[kind] += 1
            transitions.append(a)
        pairs.append(transitions)
    depleted, restored = [], []
    for j, draw in draws.items():
        a, m, ledger, _ = raw['depleted', 2, j]
        assert ledger[kit] == (0, 3) and (a, m) == ((0, 3) if corrected or draw[0] >= 0 else (-1, -1))
        depleted.append(a)
        a, m, ledger, _ = raw['reappear', 3, j]
        assert ledger[kit] == (3, 3) and (a, m) == ((-1, -1) if corrected or draw[0] < 0 else (3, 3))
        restored.append(a)
    return dict(labels='-1 absent, 0 active sold out, positive amount as listed',
                columns='seed | original rows, units, kit | simulated pilot v3 rows, units, kit, hidden',
                shops=records, activeKitByParentAndDraw=pairs, transitions=dict(counts),
                depleted=depleted, hidden=restored, exactPilotV4=len(draws),
                allOtherTermsAndShelves=compact(list(other.items())), allRows=compact(lines))


def retained():
    evidence = root/'docs/living-world/evidence'
    observed = {}
    for n in (305, 306, 307):
        path = evidence / ('lw%d.json.gz' % n)
        boots = json.loads(gzip.decompress(path.read_bytes()))['boots']
        clocks, contacts, samples, purchases = set(), [], [], []
        for boot in boots:
            rows = [s.split('\t') for s in boot['town']]
            menus = []
            for row in rows:
                if row[1:3] == ['shop', '65625']:
                    assert row[3:8] == ['Tailor', '1', '2655', '3268', '0'] and row[9:11] == ['True', 'True']
                    clocks.add(row[11])
                    menus.append(None)
                if row[1:4] == ['retail', '65625', 'SewingKit']:
                    assert row[5] == '9' and menus[-1] is None
                    menus[-1] = int(row[4])
                if row[1:4] == ['refresh', '542', '65625']:
                    assert row[5] == row[6] and row[5] in clocks
                    contacts.append(int(row[0]))
                if row[1:5] == ['shelf', '542', 'after', '65625'] and row[7] == 'SewingKit':
                    assert row[13] in clocks and row[12] == '9'
                    cash = [r for r in rows if r[1:6] == ['cash', '542', 'after', 'Practice', '65625']
                            and r[6] == row[5] and r[7:10] == ['SewingKit', '1', '9']]
                    if not cash:
                        continue  # The same shelf is also observed during unrelated business.
                    assert len(cash) == 1 and cash[0][11] == '991' and cash[0][14] == 'True'
                    purchases.append([int(row[0]), int(row[10]), int(row[11])])
            samples.append(menus)
        assert len(clocks) == 1
        observed[str(n)] = dict(gzip=digest(path), positiveRows=samples, unchangedContacts=contacts,
                                restockTicks=clocks.pop(), paidAfterAndMax=purchases)
    assert [item['positiveRows'] for item in observed.values()] == [
        [[None, None], [13]], [[1, 1], [1, None], [None, None]], [[3, 3], [None]]]
    assert [item['paidAfterAndMax'] for item in observed.values()] == [[[33337, 12, 13]], [[39397, 0, 1]], []]
    return observed


def proof():
    files = [Path(__file__), probe, scripts/'Mobiles/Civilized/Vendors/Tailor.cs',
             scripts/'Custom/Shardfolk/TownTrade.cs', scripts/'System/Misc/Settings.cs']
    files.extend(scripts/'Mobiles/Base'/name for name in (
        'StoreSalesList.cs', 'ShopCatalog.cs', 'ShopShortages.cs', 'BaseVendor.cs', 'GenericBuy.cs'))
    sources = {p.name: hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest() for p in files}
    return dict(scope='synthetic v3 stock tails and book constructors, no server entry point',
                core=digest(root/'ConficturaServer.exe'), lf=sources, observed=retained(),
                synthetic=reconstruct(execute(), False))


def main():
    results = proof()
    target = 'tailor-v3.json'
    if sys.argv[1:] == ['--record']:
        with (lab/target).open('x', encoding='utf-8', newline='\n') as out:
            json.dump(results, out, indent=2)
            out.write('\n')
    else:
        assert not sys.argv[1:]
        assert json.loads((root/'docs/living-world/evidence'/target).read_bytes()) == results
    synthetic = results['synthetic']
    print(synthetic['transitions'], synthetic['allRows'])
    print('shelves then units for initial and simulated import',
          [sum(r[i] for r in synthetic['shops']) for i in (1, 2, 4, 5)])


if __name__ == '__main__':
    main()
