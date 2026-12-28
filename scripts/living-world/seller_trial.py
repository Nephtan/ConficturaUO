"""Bind the seller observation to the exact shop, resident and skill inputs for each registration."""
from hashlib import sha256
import json
from pathlib import Path

import umbra
import workshop_trial
from umbra import require

TREE = '3b083141d480c800ce7b1dd64f8e5e90e7abbab7'
PIN = 'fc789eed3ecc6cb1c0950e53dda4aab756b28865bc7622d83de3a93554fbb48a'
NATIVE = '3bad5f0eac5bd64d15dd3901267e38f50805a8c8'
SKILL_INPUT = 'ca72ed99bff09b2e9bf15c4269f45048c71bd0556448c501f7ec0d42bc61d07b'


def registration(meta):
    if 'saleWatch' not in meta:
        require('nativeTown' not in meta, 'Missing public sale observation')
        return None
    mark = meta['saleWatch']
    folder = Path(__file__).resolve().parents[2] / 'docs/living-world/evidence'
    raw = (folder / 'seller-inputs.json').read_bytes().replace(b'\r\n', b'\n')
    native = 'nativeTown' in meta
    label, tree, study = ('lw312', NATIVE, 'Iron-62') if native else ('lw311', TREE, 'Iron-58')
    workshop = workshop_trial.combined(meta)
    if workshop:
        label, tree, study = workshop_trial.LABEL, workshop_trial.TREE, workshop_trial.STUDY
    require(mark['input'] == PIN == sha256(raw).hexdigest() and meta['args']['label'] == label
            and meta['dataTree'] == tree and meta['workBoundary']['study'] == study
            and meta['workBoundary']['attempt'] == 1 and meta['workBoundary']['seconds'] == 480
            and meta['livelihood']['authorized'] == 'team-' + study and ('timerDelay' in meta) == workshop,
            'Unknown seller registration')
    trace = json.loads(raw)
    if native:
        raw = (folder / 'native-town.json').read_bytes().replace(b'\r\n', b'\n')
        require(sha256(raw).hexdigest() == SKILL_INPUT == meta['nativeTown']
                and not set(meta).intersection(('workPair', 'window', 'nativeGate')), 'Unknown native opening')
        trace['native'] = json.loads(raw)
        trace['files'] = trace['native']['files']
    if workshop:
        trace['workshop'] = workshop_trial.manifest(meta)
        trace['files'].update(trace['workshop']['files'])
    return trace


def expected(trace, key, value):
    if trace is None:
        return value
    if key == 'dataTree':
        return workshop_trial.TREE if 'workshop' in trace else NATIVE if 'native' in trace else TREE
    for edits in (trace['changes'], trace.get('native', {}).get('changes', {}),
                  trace.get('workshop', {}).get('changes', {})):
        for field, (before, after) in edits.items():
            if field.startswith(key + '.'):
                site = field.split('.')[1]
                require(value[site] == before, 'Unexpected seller baseline')
                value = dict(value, **{site: after})
    return value


def skill(trace, key, values):
    if trace is None:
        return values
    old, new = trace[key]['DailyLife.cs']
    require(values['DailyLife.cs'] == old, 'Different opening composition')
    return {**values, 'DailyLife.cs': new}


def prices(trace, baseline):
    return dict(baseline, **{'StoreSalesList.cs': trace['retail']}) if trace else baseline


def seller_edges(source):
    # Public time and the outing identity only. No later polls or forward world queries.
    term = 'trip.Period + "/" + trip.Epoch + "/" + trip.Choice'
    source = umbra.one(source, '                trip.StockListing = listing;',
        '''            {
                trip.StockListing = listing;
                Notice(body, "delivery-ad", ''' + term + ''' + "/" + listing.Opened.Ticks);
            }''')
    source = umbra.one(source, '                trip.PaidStockEpoch = trip.Epoch;',
        '''                trip.PaidStockEpoch = trip.Epoch;
                Notice(body, "delivery-sale", ''' + term + ''' + "/" + listing.Opened.Ticks);''')
    return umbra.one(source, '                    FinishOuting(body, profile, "delivered");',
        '                    Notice(body, "delivery-paid", ' + term + ');\n' +
        '                    FinishOuting(body, profile, "delivered");')
