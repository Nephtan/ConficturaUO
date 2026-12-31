"""Account for retained commerce totals and individual settled receipts across continuing saves."""
from collections import Counter,defaultdict
from dataclasses import dataclass
import json
import sys
import xml.etree.ElementTree as ET

import save_bills
import world_store as w
from world_store import need


@dataclass
class Ledger:
    people: dict
    entries: dict
    totals: dict
    grants: dict
    roles: dict
    saved: int


TWO_HOURS = 2*60*60*10000000
TRADES = {"Blacksmith","Bowcraft","Carpentry","Tailoring","Tinkering"}
JOBS = {"Miner","Adventurer","Socialite","Merchant","Mage"}


def read(cut):
    key = cut["marks"][-1][0]
    raw = w.unpack(cut["files"]["ShardfolkState/"+key+"/profiles.xml"])
    need(len(raw)<64*w.lab.MiB and b"<!DOCTYPE" not in raw and b"\0" not in raw,"profile")
    state = ET.fromstring(raw.decode("utf-8-sig"))
    need(state.findtext("WorldKey")==cut["world"] and state.findtext("Sequence")==str(cut["number"]) and
         state.findtext("Generation")==key[17:],"profile-binding")
    import role_bills
    saved = int(state.findtext("SavedUtc"))
    people,entries,totals,grants,roles = {},{},{},{},{}
    for p in state.find("People"):
        identity = (p.findtext("Serial"),p.findtext("Id"),p.findtext("Incarnation"))
        serial,person,life = identity
        need(serial not in people and person and life,"reused-resident")
        people[serial] = (person,life)
        job, trade = p.findtext("Job"),p.findtext("Trade")
        need((job in JOBS and not trade) or (job=="Crafter" and trade in TRADES) or
             (job=="Miner" and trade=="Lumberjacking"),"career")
        roles[serial] = trade or job
        prior = 0
        for i,row in enumerate(p.find("Transactions")):
            fields = tuple(row.findtext(k) for k in save_bills.KEYS)
            ticket,kind,status = fields[:3]
            quantity,gold,tax,stamp = map(int,fields[6:10])
            need(kind in role_bills.KINDS and 0<quantity and 0<gold and 0<=tax<=gold and
                 (tax==0 or kind=="Listing") and 0<stamp<=saved and stamp>=prior,"invalid-amount")
            prior = stamp
            need(status=="Settled" and ticket.startswith(person+"/") and
                 ticket not in entries and (i==0)==(kind=="Grant"),"bad-bill")
            if not i:
                need(ticket==person+"/1" and quantity==1 and gold==1000,"funding")
                grants[serial] = fields
            else:
                entries[ticket]=(serial,kind,gold,tax,stamp,save_bills.signature(fields))
    need(len({person for person,life in people.values()})==len(people)==len(grants)==400,"census")
    for item in state.find("Ledger"):
        owner,kind = item.findtext("Counterparty"),item.findtext("Kind")
        id = (owner,kind)
        need(owner in people and id not in totals and item.findtext("State")=="Total" and
             item.findtext("Id")==people[owner][0]+"/"+kind,"unattributed-total")
        totals[id]=tuple(int(item.findtext(k)) for k in ("Quantity","Gold","Tax","CreatedUtc"))
    sequence = Counter()
    for (owner,kind),row in totals.items():
        sequence[owner] += row[0]
    for ticket,line in entries.items():
        serial = line[0]
        sequence[serial] += 1
        need(ticket==people[serial][0]+"/"+str(sequence[serial]+1),"ticket-sequence")
    return Ledger(people,entries,totals,grants,roles,saved)


def compare(a,b):
    need(a.people==b.people and a.grants==b.grants and a.roles==b.roles,"identity-grant")
    need(a.saved<=b.saved,"date-order")
    folded = defaultdict(list)
    for ticket,entry in a.entries.items():
        if ticket in b.entries:
            need(entry==b.entries[ticket],"changed-detail")
        else:
            # The save gives an upper bound on the age at the actual fold.
            need(b.saved-entry[4]>=TWO_HOURS,"premature-fold")
            folded[entry[:2]].append(entry)
    expected = dict(a.totals)
    # Quantity on a Total counts *receipts*, not purchased units. Grants never fold.
    for k,rows in folded.items():
        n,g,t,last = expected.get(k,(0,0,0,0))
        need(last<=min(r[4] for r in rows),"fold-order")
        expected[k]=(n+len(rows),g+sum(r[2] for r in rows),t+sum(r[3] for r in rows),max(r[4] for r in rows))
    need(expected==b.totals,"total-mismatch")
    new = [v for k,v in b.entries.items() if k not in a.entries]
    released = [r for bunch in folded.values() for r in bunch]
    return dict(added=len(new),folded=len(released),gold=sum(r[2] for r in released),
                tax=sum(r[3] for r in released),sales=sum(r[1]=="Sale" for r in new),
                proceeds=sum(r[2] for r in new if r[1]=="Sale"))


def controls():
    from dataclasses import replace
    actor = ("1","Sale")
    a = Ledger({"1":("id","1")},{"id/2":(*actor,50,0,11,"a"),"id/3":(*actor,5,0,12,"b")},{},{"1":"grant"},{"1":"Miner"},21)
    b = Ledger(a.people,{"id/3":a.entries["id/3"],"id/4":(*actor,1,0,23,"c")},{actor:(1,50,0,11)},a.grants,a.roles,TWO_HOURS+11)
    need(compare(a,b)==dict(added=1,folded=1,gold=50,tax=0,sales=1,proceeds=1),"positive")
    for wrong in [replace(b,totals={}),replace(b,people={}),replace(b,grants={}),replace(b,roles={}),
                  replace(b,entries=a.entries),replace(b,saved=TWO_HOURS+10),replace(b,saved=a.saved-1),
                  replace(b,entries=dict(b.entries,**{"id/3":(*actor,9,0,12,"d")}))] + [
        replace(b,totals={actor:row})
        for row in ((2,50,0,11),(1,49,0,11),(1,50,1,11),(1,50,0,12))]:
        try:
            compare(a,wrong)
        except w.Refusal:
            continue
        raise AssertionError("Bad retained commerce accepted")
    need(totals(b)["Miner"]==dict(members=1,sellers=1,listingBuyers=0,withReceipts=1,Sale=3,SaleGold=56),
         "gross-sale")
    print("12 turnover controls",file=sys.stderr)


def totals(ledger):
    """Only the protected XML links folded totals to synthetic residents. Export no identities."""
    by_actor = defaultdict(Counter)
    for who,kind,gold,*_ in ledger.entries.values():
        by_actor[who][kind] += 1
        by_actor[who][kind+"Gold"] += gold
    for (who,kind),(count,gold,tax,stamp) in ledger.totals.items():
        by_actor[who][kind] += count
        by_actor[who][kind+"Gold"] += gold
    roles = defaultdict(Counter)
    for who,role in ledger.roles.items():
        values = by_actor[who]
        group = roles[role]
        group.update(members=1,sellers=int(values["Sale"]>0),listingBuyers=int(values["Listing"]>0),
                     withReceipts=int(bool(values)))
        group.update(values)
    return roles


def chain(roles=False):
    w.secure()
    cut = w.current()
    w.lineage(cut)
    end = cut
    last = final = read(cut)
    count = Counter()
    span = []
    while cut["parent"]:
        parent = json.loads(w.observe(w.ROOT/cut["parent"]))
        need(w.name(parent)==cut["parent"],"link")
        w.successor(parent,cut)
        need(cut["number"]-parent["number"]==1,"coverage")
        first=read(parent)
        line=compare(first,last)
        if not roles:
            print(parent["number"],cut["number"],line)
        span.extend((last.saved-r[4])/10000000 for key,r in first.entries.items() if key not in last.entries)
        count.update(line)
        last=first
        cut=parent
    need(end==w.current(),"checkpoint-advanced")
    if not roles:
        print("sums",dict(count))
        return
    # A gap or totals in the first cut would leave earlier details unwitnessed.
    need(not last.totals and len(span)==count["folded"] and
         len(last.entries)+count["added"]==len(final.entries)+count["folded"],"history-gap")
    need(sum(row[0] for row in final.totals.values())==count["folded"],"folded-count")
    result = dict(first=cut["number"],through=end["number"],checkpoint=w.describe(end)["checkpoint"],
                  firstDetails=len(last.entries),finalDetails=len(final.entries),sinceFirst=dict(count),
                  ageAtFirstSaveAfterFoldSeconds=[min(span),max(span)] if span else [],
                  lifetime=totals(final))
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in (["--current"],["--roles"]):
        raise SystemExit("Use --current or --roles on the retained local world.")
    controls()
    chain(sys.argv[1:]==["--roles"])
