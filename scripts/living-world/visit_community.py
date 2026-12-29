"""One isolated four-boot integration. Never use a receipt to supply world state."""
from hashlib import sha256
from pathlib import Path
import re

import smith_source
import tool_return
from umbra import one

args = ['lw349', '--world', 'empty', '--probe', 'Visit', '--cold', '--seconds', '480', '--cpu', 'six',
        '--arch', 'x86', '--visit-display', '--visit-community']
seconds = (18, 480, 36, 8)

# LF source digests bind every shared fragment, including the original no-bid shop.
sources = dict(tool_return.PARTS,
               ToolReturn="f9f95771bb943f5b50a7396e47452e5a7650730c78dea7e395149fca21e350ae",
               VisitCare="fc6947f43278949e50f383bc184356428f42d44c93f6439901e73b633138b4ec")


def assemble(lab, meta):
    inputs = {}
    for name, digest in sources.items():
        raw = (lab.here / (name + '.cs.txt')).read_text('utf-8-sig')
        lab.require(sha256(raw.encode()).hexdigest() == digest, 'Source drift ' + name)
        inputs[name] = raw.splitlines()

    def fragment(a, b, name='ToolReturn'):
        return '\n'.join(inputs[name][a-1:b])

    pieces = {
        'market and actors': '\n'.join((fragment(3, 43), '    internal static class VisitDisplay',
                                       fragment(45, 50), fragment(52, 56).replace('Rows, Since', 'Rows'),
                                       fragment(58, 59))),
        'synthetic visitor': fragment(82, 106, 'VisitCare').replace('Anatomy', 'Mining').replace('Healing', 'Blacksmith'),
        'opening purchases': fragment(72, 179),
        'paid stock': fragment(181, 260),
        'offer registration': fragment(264, 278),
        'ordinary intentions and pause': fragment(280, 303),
        'physical inventory': fragment(357, 404),
        'lots and cold comparison': fragment(405, 417) + '\n' + fragment(441, 473),
    }
    script = lab.safe(lab.stage / lab.SCRIPT / 'LWVisitCommunity.cs')
    original = lab.sha(script)
    text = script.read_text('utf-8-sig')
    for key, body in pieces.items():
        marker, = [s for s in text.splitlines() if s.strip() == '// Include ' + key]
        text = one(text, marker, body)
    for key, name, a, b in tool_return.INCLUDE:
        marker, = [s for s in text.splitlines() if key in s and s.strip().startswith('// Include ')]
        text = one(text, marker, fragment(a, b, name))
    lab.require('// Include ' not in text and meta['smithCarry']['digest'] == smith_source.EXPECTED,
                'Incomplete community inputs')
    lab.atomic(script, text.encode())
    meta['probes']['VisitCommunity'] = lab.sha(script)
    lab.require(lab.sha(script) == '262f25657762fbbb6d90e6b10a66c2f39391743b32c68b4db25c77dbc8df3b18',
                'Changed integrated observer')
    meta['community'] = dict(fragments=sources, fixture=original, staged=lab.sha(script),
                             driver=lab.sha(Path(__file__)), durations=seconds)
    print('Community observer', lab.sha(script), flush=True)


def collect(lab, event, folder):
    data = lab.safe(folder / 'tool-return.tsv')
    note = lab.safe(folder / 'tool-stop.txt')
    if note.is_file():
        event['incomplete'] = True
        reason = note.read_text('utf-8-sig')
        if re.fullmatch(r'[a-zA-Z -]{1,50}', reason):
            event['communityStop'] = reason
    if not data.is_file():
        event['incomplete'] = True
        return
    lines = data.read_text('utf-8-sig').splitlines()
    event['toolRows'] = [s for s in lines if re.fullmatch(
        r'(turn|intent|public|cut|visitor|actor|bill|start|asset|lot|choice|menu|boundary|closed)'
        r'(\t[-a-zA-Z0-9_./|,]{1,130}){1,20}', s)]
    if not (0 < len(lines) == len(event['toolRows']) <= 2400):
        event['incomplete'] = True


def history(event):
    assert not event.get('incomplete')
    cuts = tool_return.cuts(event)
    visitors = [s.split('\t') for s in event['toolRows'] if s.startswith('visitor\t')]
    assert list(cuts) == [r[1] for r in visitors]
    for row in visitors:
        _, cut, who, bag, pocket, connections, online, internal, paused, stamp = row
        now = cuts[cut]
        now['person'] = (who, bag, pocket)
        assert int(pocket) == sum(int(a[4]) for a in now['asset'] if a[:2] == (who, bag) and a[3] == 'Gold')
        if cut in ('end', 'saved') or event['index'] != 1:
            assert (connections, online) == ('0', 'False')
        if event['index'] != 1 or cut == 'start':
            assert internal == 'True'
        if cut in ('end', 'saved', 'sealed'):
            assert paused == 'True'
    assert next(iter(cuts)) == 'start'
    if event['index'] < 3:
        assert cuts['sealed'] == cuts['end'] == cuts['saved']
    else:
        assert list(cuts) == ['start', 'end'] and cuts['end'] == cuts['start']
    return cuts


def series(lab, options, meta, env):
    from check_machine import published
    from matched import stage_files
    import visit_care
    import visit_display

    prior = files = parent = None
    for i in range(len(seconds)):
        if i:
            lab.require(stage_files(lab) == files and lab.verify_pair() == parent, 'Changed admission')
        lab.launch(meta, options, env, i, i < 3)
        event = meta['boots'][i]
        visit_display.edges(event)
        cuts = history(event)
        if i:
            lab.require(cuts['start'] == prior, 'Cold custody mismatch')
        image = stage_files(lab)
        lab.require(len(image) == (43 if i == 0 else 66), 'Unexpected generation membership')
        if i < 3:
            if i:
                event['previous'] = lab.verify_pair(previous=True)
                lab.require(event['previous'] == parent, 'Previous generation drift')
            parent = event['pair']
            lab.require(published(event) and lab.verify_pair() == parent, 'Write not paired')
            prior, files = cuts['saved'], image
        else:
            lab.require(files == image and lab.verify_pair() == parent, 'Cold image changed')
        fingerprint = '\n'.join(path.as_posix() + ' ' + digest for path, digest in sorted(image.items()))
        meta['display']['images'].append([len(image), sha256(fingerprint.encode()).hexdigest()])
        # Supplemental lifetime observations have no authority to change the hard stops.
        try:
            event['ownership'] = visit_care.ledger(event)
        except (AssertionError, KeyError, ValueError, IndexError):
            event['ownership'] = dict(incomplete=True)
        print('Community cut', i, list(cuts), 'stock and goal', prior['shop'][-5:], flush=True)
        if i == 0:
            lab.require(prior['shop'][-5:] == (2, 1, 0, 0, 0), 'No quiet opening stock')
        if i == 1:
            lab.require('paid' in cuts and 'alone' in cuts and 'target' in cuts and
                        prior['shop'][-5:-1] == (2, 1, 6, 1), 'No replenished unit to follow')
