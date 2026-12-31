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


def read(cut):
    key = cut["marks"][-1][0]
    raw = w.unpack(cut["files"]["ShardfolkState/"+key+"/profiles.xml"])
    need(len(raw)<64*w.lab.MiB and b"<!DOCTYPE" not in raw and b"\0" not in raw,"profile")
    state = ET.fromstring(raw.decode("utf-8-sig"))
    need(state.findtext("WorldKey")==cut["world"] and state.findtext("Sequence")==str(cut["number"]) and
         state.findtext("Generation")==key[17:],"profile-binding")
    people,entries,totals,grants = {},{},{},{}
    for p in state.find("People"):
        identity = (p.findtext("Serial"),p.findtext("Id"),p.findtext("Incarnation"))
        serial,person,life = identity
        need(serial not in people and person and life,"reused-resident")
        people[serial] = (person,life)
        for i,row in enumerate(p.find("Transactions")):
            fields = tuple(row.findtext(k) for k in save_bills.KEYS)
            ticket,kind,status = fields[:3]
            need(status=="Settled" and ticket.startswith(person+"/") and
                 ticket not in entries and (i==0)==(kind=="Grant"),"bad-bill")
            if not i:
                need(ticket==person+"/1" and int(fields[7])==1000,"funding")
                grants[serial] = fields
            else:
                entries[ticket]=(serial,kind,int(fields[7]),int(fields[8]),int(fields[9]),save_bills.signature(fields))
    need(len(people)==len(grants)==400,"census")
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
    return Ledger(people,entries,totals,grants)


def compare(a,b):
    need(a.people==b.people and a.grants==b.grants,"identity-grant")
    folded = defaultdict(list)
    for ticket,entry in a.entries.items():
        if ticket in b.entries:
            need(entry==b.entries[ticket],"changed-detail")
        else:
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
    actor = ("1","Sale")
    a = Ledger({"1":("id","1")},{"id/2":(*actor,50,0,11,"a"),"id/3":(*actor,5,0,12,"b")},{},{"1":"grant"})
    b = Ledger(a.people,{"id/3":a.entries["id/3"],"id/4":(*actor,1,0,23,"c")},{actor:(1,50,0,11)},a.grants)
    need(compare(a,b)==dict(added=1,folded=1,gold=50,tax=0,sales=1,proceeds=1),"positive")
    for wrong in [Ledger(b.people,b.entries,{},b.grants), Ledger({},b.entries,b.totals,b.grants),
                  Ledger(b.people,b.entries,b.totals,{}),Ledger(b.people,a.entries,b.totals,b.grants),
                  Ledger(b.people,dict(b.entries,**{"id/3":(*actor,9,0,12,"d")}),b.totals,b.grants)] + [
                  Ledger(b.people,b.entries,{actor:row},b.grants)
                  for row in ((2,50,0,11),(1,49,0,11),(1,50,1,11),(1,50,0,12))]:
        try:
            compare(a,wrong)
        except w.Refusal:
            continue
        raise AssertionError("Bad retained commerce accepted")
    print("9 turnover controls")


def chain():
    w.secure()
    cut = w.current()
    last=read(cut)
    count = Counter()
    while cut["parent"]:
        parent = json.loads(w.observe(w.ROOT/cut["parent"]))
        need(w.name(parent)==cut["parent"],"link")
        w.successor(parent,cut)
        need(cut["number"]-parent["number"]==1,"coverage")
        first=read(parent)
        line=compare(first,last)
        print(parent["number"],cut["number"],line)
        count.update(line)
        last=first
        cut=parent
    print("sums",dict(count))


if __name__=="__main__":
    if not __debug__ or sys.argv[1:]!=["--current"]:
        raise SystemExit("Use --current on the retained local world.")
    controls()
    chain()
