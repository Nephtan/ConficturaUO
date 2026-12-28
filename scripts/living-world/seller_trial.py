"""Only the reviewed material completion and exact Tailor reads may differ in this registration."""
from hashlib import sha256
import json
from pathlib import Path

import umbra
from umbra import require

TREE = '3b083141d480c800ce7b1dd64f8e5e90e7abbab7'
PIN = 'fc789eed3ecc6cb1c0950e53dda4aab756b28865bc7622d83de3a93554fbb48a'


def registration(meta):
    if 'saleWatch' not in meta:
        return None
    mark = meta['saleWatch']
    raw = (Path(__file__).resolve().parents[2] / 'docs/living-world/evidence/seller-inputs.json').read_bytes()
    raw = raw.replace(b'\r\n', b'\n')
    require(mark['input'] == PIN == sha256(raw).hexdigest() and meta['args']['label'] == 'lw311'
            and meta['dataTree'] == TREE and meta['workBoundary']['study'] == 'Iron-58'
            and meta['workBoundary']['attempt'] == 1 and meta['workBoundary']['seconds'] == 480
            and meta['livelihood']['authorized'] == 'team-Iron-58' and 'timerDelay' not in meta,
            'Unknown seller registration')
    return json.loads(raw)


def expected(trace, key, value):
    if trace is None:
        return value
    if key == 'dataTree':
        return TREE
    for field, (before, after) in trace['changes'].items():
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
