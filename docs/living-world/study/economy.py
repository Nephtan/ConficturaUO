"""Read only retained synthetic receipts. No server, lab imports or player inputs."""
import hashlib, json
from pathlib import Path
from collections import Counter
e=Path(r'D:\ConficturaUOTestTools\Research\Shardfolk\Evidence')
def read(name):
    p=e/(name+'.json')
    data=p.read_bytes()
    print(name,hashlib.sha256(data).hexdigest())
    return json.loads(data.decode('utf-8-sig'))
iron=read('06/h48-fp547')
for side in [0,1]:
    print('arrival', [r[1] for r in iron['exposed'][side]['744'] if r[3:] == ['road-arrived','102']])
    for row in iron['peer'][side]:
        if row['product']=='IronIngot':
            print('iron', row['buyer'],row['units'],row['price'],row['remaining'],row['appeared'],row['related'])
print('shield', Counter((b,k,v.split('|')[-2]) for b,t,k,v in iron['buyerReviews']['744']
                        if v.startswith('1073789637|') and '|65916|' in v))
for k in ('Sale','repeatSale'):
    both,left,right,none=iron['results']['craft']['pair'][k]
    print(k,both+left,both+right,'of',both+left+right+none)
checkout=read('07/kit-checkout-fp531')
buys=[(key,b[3],b[4]) for key,p in checkout['people'].items() for b in p['buys']
      if b[1] in ('Healer','Priest') and b[2]=='Bandage']
print('customers, units, paid',len(set(k for k,u,p in buys)),sum(u for k,u,p in buys),sum(p for k,u,p in buys))
print('first stock',checkout['people']['1159']['stock'])
cold=read('07/kit-cold-fp532')
again=read('07/kit-refill-fp532')
print('repeat',again['who'],again['orders'],again['funds'])
for key,path in [(again['cold'],'07/kit-cold-fp532'),(cold['checkout'],'07/kit-checkout-fp531'),
                 (cold['before']['chain'],'11/chain-trips-fp531'),(cold['after']['chain'],'11/chain-trips-fp532')]:
    assert hashlib.sha256((e/(path+'.json')).read_bytes()).hexdigest()==key
