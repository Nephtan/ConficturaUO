"""Aggregate evidence for one change in the stored lw431 cohort. Read no account or item text."""
import json
import struct
import xml.etree.ElementTree as ET

import world_store as w
from world_store import need

COPY = "Server.Custom.Confictura.CloneOfflinePlayerCharacters."


def index(cut, kind, observe):
    def read(ext):
        return w.unpack(cut["files"]["Saves/"+kind+"/"+kind+"."+ext])
    data = read("tdb")
    types = []
    pos = 4
    for _ in range(struct.unpack_from("<i",data)[0]):
        n = shift = 0
        while True:
            b = data[pos]
            pos += 1
            n |= (b&127)<<shift
            if b<128:
                break
            shift += 7
            need(shift<=28,"bad-type-length")
        need(0<n<=1024,"type-length")
        types.append(data[pos:pos+n].decode("utf8"))
        pos += n
    need(pos==len(data),"type-table")
    ids = read("idx")
    n = struct.unpack_from("<i",ids)[0]
    need(4+20*n==len(ids),"index-size")
    keep = {i:{} for i in observe}
    for code,key,offset,length in struct.iter_unpack("<iiqi",memoryview(ids)[4:]):
        need(0<=code<len(types),"type-index")
        name = types[code]
        if name in keep:
            bucket = keep[name]
            need(key not in bucket and offset>=0 and length>0,"object-index")
            bucket[key] = (offset,length)
    return n, list(keep.values())


def prior(cut):
    # w.lineage already checked the chain. Check each subsequent read against its retained key.
    parent = json.loads(w.observe(w.ROOT/cut["parent"]))
    need(w.name(parent)==cut["parent"],"changed-cut")
    return parent


def report():
    w.secure()
    head = cut = w.current()
    w.lineage(cut)
    while cut["number"]>31:
        cut = prior(cut)
    need(w.describe(cut)["checkpoint"]=="aee329cc0d9fbefc1e93af0ea72d53b1b3f4a7aeb207e73d857c4671264c9ba1",
         "wrong-chain")
    generations = (17,18,19,31)
    notices = {}
    bodies, stones, players, saved, report = {},{},{},{},[]
    while cut["number"]>=17:
        n = cut["number"]
        if n in generations:
            saved[n] = cut
            key = cut["marks"][-1][0]
            raw = w.unpack(cut["files"]["ShardfolkState/"+key+"/profiles.xml"])
            need(len(raw)<64*w.lab.MiB and b"<!DOCTYPE" not in raw and b"\0" not in raw,"profile-format")
            state = ET.fromstring(raw.decode("utf-8-sig"))
            need(state.findtext("Sequence")==str(n) and state.findtext("Generation")==key[17:]
                 and state.findtext("WorldKey")==cut["world"], "profile-pair")
            notices[n] = [int(row.findtext("Original")) for row in state.find("Services")
                          if row.findtext("Kind")=="OfflineLoss1"]
            cells, (stones[n],) = index(cut,"Items",[COPY+"DoubleTombstone"])
            actors, (bodies[n],players[n]) = index(cut,"Mobiles",[COPY+"CharacterClone","Server.Mobiles.PlayerMobile"])
            report.append(dict(generation=n,items=cells,mobiles=actors,stones=len(stones[n]),
                               copies=len(bodies[n]),players=len(players[n]),losses=len(notices[n])))
        cut = prior(cut)
    need(bodies[17].keys()==bodies[18].keys() and bodies[19].keys()==bodies[31].keys() and
         bodies[19].keys()<bodies[18].keys(),"unexpected-other-changes")
    gone, = bodies[18].keys()-bodies[19].keys()
    marker, = stones[18]
    need(not stones[17] and not stones[19] and not stones[31],"other-stones")
    # CharacterClone.Serialize v1 writes the original and a fallen flag. Only a fallen copy
    # adds its memorial and living body. Read just that suffix for the departed copy.
    def suffix(seq,fmt):
        buf = w.unpack(saved[seq]["files"]["Saves/Mobiles/Mobiles.bin"])
        at, length = bodies[seq][gone]
        end = at+length
        need(struct.calcsize(fmt)<=length and end<=len(buf),"copy-range")
        return struct.unpack_from(fmt,buf,end-struct.calcsize(fmt))
    ver, original, fallen, item, _ = suffix(18,"<iiBii")
    need((ver,fallen,item)==(1,1,marker) and suffix(17,"<iiB")== (1,original,0),"wrong-patient")
    need(all(original in players[n] for n in generations) and head==w.current(),"original-or-checkpoint")
    need(not notices[17] and not notices[18] and notices[19]==notices[31]==[original], "forfeit")
    return dict(generations=report[::-1],originalPresent=True,fallenBound=True,
                playerIndexStable=all(players[n].keys()==players[17].keys() for n in generations))


if __name__=="__main__":
    print(json.dumps(report()))
