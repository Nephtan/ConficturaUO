"""Reconstruct the committed reserve quotes without asking any shop, resident or server."""
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import ceil, isclose
from pathlib import Path


def check():
    data = gzip.decompress((Path(__file__).resolve().parents[2] /
                            "docs/living-world/evidence/lw326.json.gz").read_bytes())
    assert __debug__ and sha256(data).hexdigest() == "17445bac2e3a33cf78515f0041a5b7f0994bc450e09988af6f4c5e0c50560e72"
    m = json.loads(data)
    case = m["attempts"]["ToolQuotes"]
    assert m["success"] and case["exit"] == 0 and case["accepted"]
    lines = [r.split() for r in case["output"] if r.startswith("quote ")]
    prices = []
    for line in lines:
        _, quantity, price, _, ask, _, uses, _, chance, _, net, _, score = line
        q, p, a = map(int, (quantity,price,ask))
        cost = p + Fraction(7,int(uses))
        success = Fraction(2,3)
        projected = success * a
        assert a == 1 + ceil(Fraction(2*p,q)) and isclose(float(chance),success)
        assert isclose(float(net),projected-cost,abs_tol=1e-10)
        # Recover the actual outlay from the candidate score independently of the hypothetical ask.
        assert isclose(float(success)*(1/float(score)-1),cost)
        prices.append((q,p,a,projected/(projected+cost),float(score)))
    assert [(x[0],x[1]) for x in prices] == [(q,p) for q in range(2,11) for p in range(1,3*q//2+2)]
    pairs = [(x,y) for x in prices for y in prices if x[0]==y[0] and x[1]<y[1]]
    adjacent = [(x,y) for x,y in pairs if x[1]+1==y[1]]
    assert len(pairs)==454 and len(adjacent)==79 and sum(x[2]<y[2] for x,y in adjacent)==27
    assert all(x[4]>y[4] for x,y in pairs)
    print("Earlier rank favored higher price",sum(x[3]<y[3] for x,y in pairs),"of",len(pairs))
    print("Cheaper identical input selected by rank in every comparison")


if __name__ == "__main__":
    check()
