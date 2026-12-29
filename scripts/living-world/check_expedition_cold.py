"""Negative controls on immutable copies of the failed cold read. Never open the stage."""
from copy import deepcopy
import gzip
from hashlib import sha256
import json

from check_first_expedition import ROOT, reconcile
from visit_expedition import final_custody


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    raw = gzip.decompress((ROOT / 'docs/living-world/evidence/lw352.json.gz').read_bytes())
    assert sha256(raw).hexdigest() == 'a7540fde06c9c92b890c0f8313b259ed03f868d912e2540d492e49281c2ab4fe'
    data = json.loads(raw)
    _, client, cold = data['boots']
    original = reconcile(client)['saved']
    history = reconcile(cold)
    assert history['loaded'] == original != history['end']
    actual = final_custody(original, history, cold)
    assert actual == dict(match='empty-visitor-box-removed', owner=1, serial=1073741870,
                          utc=639341061783400839, after=1)
    assert original == history['loaded'] != history['end']

    # A literal equality without the change is still legal. With the event it is inconsistent.
    equal = deepcopy(history)
    equal['end'] = deepcopy(original)
    unchanged = deepcopy(cold)
    del unchanged['property'][1]
    for i in (1, 2):
        unchanged['property'][i] = unchanged['property'][i].replace('\t-1\t-1\t', '\t1073741870\t0\t')
    assert final_custody(original, equal, unchanged) == dict(match='literal')

    def wrong(index, value):
        def edit(c, e):
            row = e['property'][1].split('\t')
            row[index] = str(value)
            e['property'][1] = '\t'.join(row)
        return edit

    tests = {
        'no cleanup': lambda c, e: e['property'].pop(1),
        'missing initial': lambda c, e: e['property'].pop(0),
        'duplicate': lambda c, e: e['property'].insert(1, e['property'][1]),
        'no disappearance': lambda c, e: c.update(end=deepcopy(original)),
        'unrelated entry': lambda c, e: c['loaded']['gear'].pop(),
        'lost equipment': lambda c, e: c['end']['gear'].pop(),
        'changed serial': lambda c, e: c['end']['gear'][-1].__setitem__(2, '1073741999'),
        'changed skill': lambda c, e: c['end']['skill'][-1].__setitem__(2, '501'),
        'retained pointer': lambda c, e: c['end']['actor'][0].__setitem__(5, '1073741870'),
        'altered receipt': lambda c, e: c['end']['bill'][-1].__setitem__(6, '7'),
        'not cold': lambda c, e: e.update(index=1),
        'connected': lambda c, e: e['rows'][1].update(clients=1),
        'missing phase': lambda c, e: e['visit'].pop(1),
        'changed pack': lambda c, e: e['property'].__setitem__(3, e['property'][3].replace('1840', '1841')),
        'wrong owner': wrong(3, 3), 'wrong box': wrong(4, 1073741848), 'nonempty': wrong(5, 1),
        'unowned': wrong(6, 'False'), 'still attached': wrong(7, 'True'), 'no cleanup frame': wrong(8, 'False'),
        'wrong method': wrong(9, 'Remove'), 'wrong interval': wrong(1, 2), 'late': wrong(2, 639341061840763721),
    }
    for name, modify in tests.items():
        c, e = deepcopy(history), deepcopy(cold)
        modify(c, e)
        try:
            final_custody(original, c, e)
        except (AssertionError, ValueError):
            continue
        raise AssertionError(name)

    # Both the saved and loaded states agree, but a disappearing child cannot be normalized.
    prior = deepcopy(original)
    prior['gear'].append(['1', '1073741870', '1073741999', 'Bandage', '1', '0', '0', '-1', '-1'])
    try:
        final_custody(prior, dict(loaded=deepcopy(prior), end=history['end']), cold)
    except AssertionError:
        pass
    else:
        raise AssertionError('lost child')
    print('lw352 literal difference preserved. Two accepted controls and', len(tests)+1, 'rejected changes.')


if __name__ == '__main__':
    main()
