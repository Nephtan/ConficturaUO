"""Test only the service-opening reader. The 25 synthetic locations are not gameplay evidence."""
import gzip
from hashlib import sha256
import json
import sys

import mixed_town as m
import population_trial as p

assert __debug__ and sys.argv[1:] == ["--offline"]
raw = gzip.decompress((p.lab.root/"docs/living-world/evidence/lw393.json.gz").read_bytes())
assert sha256(raw).hexdigest() == "6948d05220f02335d889b6deae9c7b22e38928f453ede777aa4f5e1bdc3cea24"
b = json.loads(raw)['boots'][1]
old=m.registration(b)
b['neighborhoods']=p.SELECTION
expected={}
proofs=[]
def injected(s):
    r=s.split('\t')
    if len(r)>3 and r[1:2]==['reason'] and r[3]=='registered':
        i=int(r[4])
        district=p.DISTRICTS[i]
        town,name,mapno,x,y,z=m.SITES[district]
        h=(x+6,y+4*(i%5),z) if i not in (14,22) else (x-6,y,z)
        sx,sy=x,h[1]
        r[5:9]=map(str,(mapno,*h))
        route=[0,"reason",i,"street",district,town,mapno,8,2,"Merchant",sx,sy,z,*h,"Bard",True,5,sx+(1 if h[0]>sx else -1),sy,z,2]
        proofs.append('\t'.join(map(str,route)))
        expected[r[2]]=r[4:12]
    return '\t'.join(r)
base=[injected(r) for r in b['town']]
assert len(proofs)==25
b['town']=base+proofs
assert m.registration(b)==expected
controls=0
for failure in ('duplicate','missing','sight','site','wrong','width','count','disconnected'):
    f=proofs[0].split('\t')
    if failure=='sight': f[19]=str(int(f[19])+3)
    if failure=='site': f[13]=str(int(f[13])+1); f[18]='6'
    if failure=='wrong': f[4]='1'
    if failure=='width':f.pop()
    if failure=='count':f[7]='0'
    if failure=='disconnected':f[18]='1'
    b['town']=base+proofs[1:]+['\t'.join(f)]*(2 if failure=='duplicate' else 0 if failure=='missing' else 1)
    try:m.registration(b)
    except RuntimeError: controls+=1
    else:raise AssertionError(failure)
print('Offline reconstructed from unchanged 25 initial skill records:',len(expected),'valid openings +',controls,'rejections')
