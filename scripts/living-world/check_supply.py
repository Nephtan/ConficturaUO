"""Audit lw302 through the last valid entry. This receipt must stay incomplete."""
from collections import Counter
import gzip
import hashlib
import re
import subprocess
import sys
from pathlib import Path

from check_machine import published
from check_scale import read
from supply_terms import BASE, PATHS

HERE = Path(__file__).resolve().parents[2]
SOURCE = 'edcb6bde8525fcb9912e395a2a3daa463001b466'
REAGENTS = ('Garlic', 'Ginseng', 'MandrakeRoot', 'Nightshade', 'SpidersSilk')
TOOLS = ('SewingKit', 'FletcherTools')
FACTORY = (*REAGENTS, 'Bloodmoss', *TOOLS)


def read_blob(commit, file):
    return subprocess.check_output(['git', 'show', commit+':'+file], cwd=HERE, timeout=30)


def inventory(data):
    trace = data['supplies']
    assert trace['base'] == BASE and data['head'] == data['source'] == SOURCE and not data['edits']
    assert data['dataTree'] == '514feda4d78ed11a21fe2e48ffc94e0a806254b1'
    assert set(trace['prices']) == set(PATHS)
    for path in PATHS:
        assert trace['prices'][path] == [hashlib.sha256(read_blob(ver, path)).hexdigest() for ver in (BASE, SOURCE)]
    assert trace['oldProof']['files'] == data['registryProof']['files'] == 6764
    assert trace['oldProof']['inputs'] != data['registryProof']['inputs']
    for name, expected in trace['helpers'].items():
        src = read_blob(SOURCE, 'scripts/living-world/'+name)
        assert expected in [hashlib.sha256(s).hexdigest() for s in (src, src.replace(b'\n', b'\r\n'))]
    old, new = [read_blob(ver, PATHS[-1]).decode('utf-8-sig') for ver in (BASE, SOURCE)]
    token = '// Both the native draw and a missing common line'
    assert (new[new.index(token):].replace('SupplyPrices.Sewing', '3').replace('SupplyPrices.Fletching', '2')
            == old[old.index(token):])
    assert new.count('SupplyPrices.Sewing') == 4 and new.count('SupplyPrices.Fletching') == 1
    counts = Counter()
    roles = set()
    pattern = r'typeof\((' + '|'.join(FACTORY) + r')\),\s*([^,)\n]+)'
    for m in re.finditer(pattern, new):
        lead = new[:m.start()]
        book = re.findall(r'class (\w+) : SBInfo', lead)[-1]
        side = 'shelf' if 'BuyInfo' in lead.rsplit('Add(', 1)[-1] else 'bid'
        roles.add(book)
        counts[(m[1], side, m[2])] += 1
        if m[1] == 'Nightshade' and side == 'shelf':
            assert (m[2] == '4') == (book == 'SBAssassin')
        if m[1] == 'Bloodmoss' and side == 'bid':
            assert (m[2] == '4') == (book in ('SBMage', 'SBMageGuild'))
    expected = Counter()
    for product, n, base, buy in zip(FACTORY, (14,14,9,9,9,13,4,1),
            ('3','3','3','3','3','5','SupplyPrices.Sewing','SupplyPrices.Fletching'),
            ('2','2','2','2','2','3','1','1')):
        expected[product,'shelf',base] += n
        expected[product,'bid',buy] += n - (1 if n == 14 else 2 if product == 'Bloodmoss' else 0)
    expected.update([('Nightshade','shelf','4'), ('Nightshade','bid','2'), ('Bloodmoss','bid','4'),
                     ('Bloodmoss','bid','4')])
    assert len(roles) == 24 and counts == expected
    return len(roles), sum(n for (_, side, _), n in counts.items() if side == 'shelf'), counts.total()


def keyset():
    tags = set()

    def add(role, product, rate=0, side='normal', kind='fresh', tax=0):
        tags.add(f'{role}-{product}-{rate}-{side}-{kind}-{tax}')

    for product in (*REAGENTS, 'Bloodmoss'):
        for rate in (0,50,99,100):
            add('Herbalist', product, rate)
        add('Herbalist', product, side='guild')
        add('Herbalist', product, 100, tax=-30)
    for rate in (0,50,99,100):
        add('Mage', 'Bloodmoss', rate)
    for tax in (-30,50):
        add('Mage', 'Bloodmoss', 100, tax=tax)
    for tax in (50,-16,-17,-50,-51):
        add('Herbalist', 'Garlic', 100, tax=tax)
    tags.add('Herbalist-Garlic-100-normal-fresh-0-stale')
    for role in ('Tinker', 'Tailor', 'Bowyer'):
        product = TOOLS[int(role == 'Bowyer')]
        add(role, product)
        add(role, product, 100, kind='last')
        add(role, product, side='guild', tax=-30)
    for role, product in zip(('Tinker','Tailor','Assassin','Mage'), ('SewingKit','SewingKit','Nightshade','Bloodmoss')):
        add(role+'Guildmaster', product, side='guild')
    assert len(tags) == 61
    return tags


def amount(book, skill, percent, current, exempt):
    # Fixed endpoints. Check all witnessed effective rates with integer arithmetic.
    old = max(1, (book//2) * (100+3*skill)//100)
    if not current or exempt or book == 1:
        return old
    retail = 5 if book >= 3 else 3
    ceiling = (retail * min(percent, 100) + 50)//100 - 1
    if ceiling <= 0:
        return 0
    if book == 3 and ceiling >= 4:
        return old
    novice = min(ceiling, book//2)
    return min(old, (novice*(100-skill)+skill*ceiling)//100)


def check_pair(b, s, current):
    assert len(b) == 16 and len(s) == 23
    role, product = b[2:4]
    assert b[1] == s[1] and b[4:6] == s[2:4]
    assert int(b[4]) > 0 and int(b[5]) > 0
    parts = re.fullmatch(r'(\w+)-(\w+)-(\d+)-(\w+)-(\w+)-(-?\d+)(-stale)?', b[1])
    assert parts.groups()[:2] == (role, product)
    skill, guild, worn, stale = int(parts[3]), parts[4] == 'guild', parts[5] == 'last', bool(parts[7])
    rate, percent = 100 if guild else skill, 100+int(parts[6])
    after = 49 if stale else percent
    exempt = role == 'AssassinGuildmaster'
    if product in TOOLS:
        retail, book = ((9,11) if current else (3,2))[TOOLS.index(product)], 1
        assert 25 <= int(b[13]) <= 75 and int(s[8]) == (1 if worn else int(b[13]))
    elif product == 'Bloodmoss':
        retail, book = 5, 4 if role.startswith('Mage') else 3
    else:
        retail, book = 4 if exempt else 3, 2
    if product not in TOOLS:
        assert b[13] == s[8] == '0'
    ask = (retail*percent+50)//100
    assert list(map(int,b[6:9])) == [retail,percent,ask]
    assert int(b[9]) > 0 and int(b[10]) == int(b[9])-1
    assert int(b[11]) == 500 and int(b[12]) == 500-ask == int(s[18])
    assert s[4:8] == list(map(str,[book,skill,guild,rate]))
    bid = amount(book,rate,percent,current,exempt)
    paid = amount(book,rate,after,current,exempt)
    assert s[9:15] == list(map(str,[bid,after,paid>0,paid,paid,paid]))
    regular = not role.endswith('Guildmaster')
    assert int(s[15]) == (paid if regular else 0) and s[16] == 'True'
    assert int(s[17]) == paid and int(s[19]) == int(s[18])+paid
    assert s[20:22] == [str(paid>0),str(paid==0)]
    assert int(s[22]) == int(b[10]) + int(regular and paid>0)
    if current and not exempt:
        assert paid < ask
    return ask, paid


def scan(rows, current):
    keys = keyset()
    entries = [(i, b) for i,b in enumerate(rows) if b[0] == 'buy' and b[1] != 'legacy']
    assert len(entries) == 61 == sum(r[0] == 'sell' for r in rows)
    assert [r for r in rows if r[0] == 'restored'] == [['restored','0','0']]
    assert {b[1] for _, b in entries} == keys
    report = {}
    for i,b in entries:
        s = rows[i+1]
        assert s[0] == 'sell'
        report[b[1]] = check_pair(b,s,current)
    return report


def custody(old, new):
    assert [r[1] for r in old if r[0] == 'held'] == ['started','pulse','end','saved']
    assert [r[1] for r in new if r[0] == 'held'] == ['entry']
    owned, = [b for b in old if b[:2] == ['buy','legacy']]
    assert owned[2:4] == ['Tinker','SewingKit']
    assert owned[6:13] == ['3','100','3','8','7','500','497']
    for key, size in [('held',1), ('shelf',20), ('interest',298)]:
        take = lambda rows, cut: [r[2:] for r in rows if r[:2] == [key,cut]]
        original = take(old, 'saved')
        assert len(original) == size and take(old,'end') == take(old,'started') == original
        if key == 'shelf':
            kit, = [r for r in original if r[1] == 'SewingKit']
            assert kit[2:] == ['3','100','19585','2913','7','8']
            kit[2] = '9'
        if key == 'held':
            assert take(old,'pulse') == original
            r, = original
            assert r[0] == owned[4] and int(r[3]) > 0
            assert r[4:] == ['3','100','7','8',owned[5],owned[13],'497']
            r[4] = '9'
        assert take(new,'entry') == original


def verify(data):
    assert __debug__ and data['args']['label'] == 'lw302' and data['args']['world'] == 'empty'
    assert not data['success'] and data['stop'] == 'Settings missing cut'
    first, second = data['boots']
    assert [first['index'],second['index']] == [0,1]
    assert all(x['environment'][4:] == ['0','0','True'] and x['forceCompile'] for x in (first,second))
    assert published(first) and first['pair']['sequence'] == 1 and not second['rows'] and 'pair' not in second
    assert set(data['supplies']['files']) == {'1'} and len(data['supplies']['files']['1']) == 43
    early, late = first['supplies'], second['supplies']
    assert [r for r in early+late if r[0]=='failure'] == [late[-1]] == [['failure','seller']]
    screen = lambda rows: [r for r in rows if r[0]=='screen' and r[1].endswith('-0')]
    assert screen(early) == screen(late) and len(screen(early)) == 27
    assert [b[1:4]+b[9:11]+b[14:] for b in early if b[0]=='buy' and b[1]!='legacy'] == [
            b[1:4]+b[9:11]+b[14:] for b in late if b[0]=='buy']
    custody(early,late)
    scope = [k for k in keyset() if k.endswith(('fresh-0','last-0','fresh--30','fresh-50'))
             and not k.startswith('Assassin')]
    assert len(scope) == 55
    for current, rows in enumerate((early,late)):
        all_terms = scan(rows, current)
        selected = [all_terms[k] for k in scope]
        summary = (sum(a for a,p in selected),sum(p for a,p in selected),sum(p>a for a,p in selected),
                   sum(p==a for a,p in selected))
        assert summary == [(183,169,19,9),(252,93,0,0)][current]
        assert all_terms['AssassinGuildmaster-Nightshade-0-guild-fresh-0'] == (4,4)
        print('candidate' if current else 'old','55 ordinary retail, paid, gain, tie',summary,
              'all 61 payments',sum(p>0 for a,p in all_terms.values()))
    print('Old save -> first cold read only. Seller failed before second save.')


def challenge(data):
    from contextlib import redirect_stdout
    from io import StringIO
    blocked = 0
    for boot in data['boots']:
        rows = boot['supplies']
        sold = {s[3]: s for s in rows if s[0] == 'sell'}
        assert len(sold) == 61
        for row in reversed(rows):
            if row[0] not in ('buy','sell') or row[1] == 'legacy':
                continue
            if row[0] == 'buy':
                sale = sold.pop(row[5])
                assert sale[1] == row[1] and sale[2] == row[4]
                assert int(sale[19]) - int(sale[17]) + int(row[8]) == 500
            for slot in ([8,10,12] if row[0]=='buy' else [9,13,17,19,22]):
                old = row[slot]
                row[slot] = str(int(old)+1)
                try:
                    with redirect_stdout(StringIO()):
                        verify(data)
                except AssertionError:
                    blocked += 1
                else:
                    raise AssertionError('Undetected change')
                finally:
                    row[slot] = old
        assert not sold
    assert blocked == 976
    print('122 matched by item, rejected edits', blocked)


if __name__ == '__main__':
    path = Path(sys.argv[1])
    encoded = path.read_bytes()
    raw = gzip.decompress(encoded) if path.suffix == '.gz' else encoded
    assert hashlib.sha256(raw).hexdigest() == 'f64748b8d602d1e4356101e3d26396ddbcffc5e4e8012885d0e220f55387f0a5'
    data = read(path)
    print('books, retail, all source lines',inventory(data))
    verify(data)
    challenge(data)
