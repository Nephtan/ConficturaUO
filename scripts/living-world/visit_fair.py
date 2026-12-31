"""One normal ClassicUO player on a completely synthetic Britain client study."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import check_backup_package as package
import crowd
import umbra

ARGS = ["lw429", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-aid", "fair"]
TREE = "40fbd254817d7fb5995b321db7fb27cfc9452566"
REGISTRY = "71902f1847e8ba86cbe6e5e6942e6dc00ccaaa38078981b0f7dbec762342cb66"
PLAN = "6f2c9e74bd5bc6318e6f7963b847c21b307a9681f21fc3c12ab36db30e1a7c61"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"), "Unexpected market visit")


def pin(meta):
    if meta["args"]["label"] != ARGS[0] or meta["registryProof"]["inputs"] != REGISTRY:
        raise RuntimeError("Unmatched market inputs")


def roster():
    raw = gzip.decompress((Path(__file__).resolve().parents[2] / "docs/living-world/evidence/lw427.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == PLAN
    trades = dict(Blacksmith="blacksmith", Tailoring="tailor", Bowcraft="bowyer",
                  Carpentry="carpenter", Tinkering="tinker", Lumberjacking="Woodcutter")
    rows = []
    for p in crowd.verify(json.loads(raw))[0]["roster"]:
        job = p["role"] if p["trade"] == "-" else trades[p["trade"]]
        rows.append((p["facet"], *p["home"], p["district"], job))
    assert len(rows) == 400 and len({p[4] for p in rows}) == 34 and len({p[5] for p in rows}) == 11
    return rows


def install(lab, meta, edit):
    for name in ("visit_fair.py","crowd.py","launch_activity.py","save_town.py","check_backup_package.py"):
        meta["aidInputs"]["drivers"][name] = lab.sha(lab.here/name)
    inputs = meta["fairSettings"] = {}
    for stem in ("Population","Places","HomeQuotas"):
        path = lab.safe(lab.stage / "Data/Shardfolk" / (stem + ".cfg"))
        before = lab.sha(path)
        lab.atomic(path, crowd.placement(stem, path.read_bytes()))
        inputs[stem] = [before,lab.sha(path)]
    sites = lab.safe(lab.stage / "Data/Shardfolk/VisitRoster.tsv")
    assert not sites.exists()
    lab.atomic(sites, "".join("\t".join(map(str,parts))+"\n" for parts in roster()).encode())
    inputs["homes"] = [PLAN,lab.sha(sites)]
    for name in ("Slots","Crowd","Growth"):
        lab.install(meta, name)

    # The only non-banned account is the visitor. Every offline character is freshly constructed.
    start = "            foreach (Mobile actor in World.Mobiles.Values)"
    edit("LWSlots.cs", [
        ("        [CallPriority(-100000)]\n        public static void Initialize()",
         "        internal static void Bind(Account visitor)"),
        ("(create && (Accounts.Count != 0", "(create && (Accounts.Count != 1"),
        (start,"            Growth.Prepare(create);\n"+start),
        ("if (!(actor is PlayerMobile)", "if (actor == visitor[0] || !(actor is PlayerMobile)"),
        ("bound == 0 || Accounts.Count != bound","bound != 871 || Accounts.Count != bound + 1"),
        ("Session.Locked = bound;", "Session.Locked = bound + 1;")])
    watch = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    bind = "            Session.Locked = 1;"
    edit("LWVisit.cs", [
        ("Accounts.Count == (fresh ? 0 : 1)", "Accounts.Count == (fresh ? 0 : 872)"),
        ("Accounts.Count == 1 && Account.Count == (fresh ? 0 : 1)", "Accounts.Count == (fresh ? 1 : 872) && Account.Count == (fresh ? 0 : 1)"),
        ("Accounts.Count == 1 && Account.Count <= 1","Accounts.Count == 872 && Account.Count <= 1"),
        (bind,"            Slots.Bind(Account);"),
        ("if (!(m is PlayerMobile) || m.Skills == null)", "if (m != Account[0] || !(m is PlayerMobile) || m.Skills == null)"),
        (watch, "            VisitFair.Start(Account);\n" + watch)])
    edit("LWGrowth.cs", [
        ("private const int Total = 633;","private const int Total = 871;"),
        ("? 105 : 28;", "? 155 : 48;"),
        ("if (stop > 28)", "if (stop > 48)"),
        ("List<Site> set = new List<Site>();",
         """if (name == "the City of Britain")
                {
                    x = 2960;
                    y = 1018;
                    z = 0;
                }
                List<Site> set = new List<Site>();""")])
    trigger = "        public static bool IsValidRegion(PlayerMobile player)"
    edit("Custom/PvE/CloneOfflinePlayerCharacters/CloneOfflinePlayerCharacters.cs",
         [(trigger, "        internal static bool LWPermitted(Region r) { return Permitted(r); }\n\n"+trigger)])
    # No artificial activation or player movement. Only real sectors near the client.
    text = (lab.here/"Crowd.cs.txt").read_text(encoding="utf-8-sig")
    watch_open = "            Enumerate();"
    edit("LWCrowd.cs", [
        (text[text.index("        private static void VisitSites()"):text.index("        private static void Summarize")], ""),
        (text[text.index("        internal static void Change("):text.index("        internal static void Observe(")], ""),
        ("            Summarize(0);", "            CivicTrace.Flush(Phase);\n            Summarize(0);"),
        ("                    Doubles.Add(c);","""                {
                    Doubles.Add(c);
                    if (Growth.Added(c))
                        Local[c] = true;
                }"""),
        (watch_open,watch_open+"\n            Growth.Fingerprint(cut);"),
        ("Core.LWCompleted", "VisitFair.Updates")])
    crowd.activity(edit, True)
    # Observe only after each native action. No new orders or artificial aging.
    price = '                    m_Vendor.SetVendorItem(item, price, description);'
    collect = '            HoldGold -= amountGiven;'
    edit("Mobiles/Base/PlayerVendor.cs", [
        (price, price+'\n                    LW.VisitFair.Trade("price", from, m_Vendor, item, price, 0);'),
        (collect, collect+'\n            LW.VisitFair.Trade("payout", to, this, null, amountGiven, 0);')])
    finish = "                return sold ? Result.Sold : refusal;"
    edit("Custom/Shardfolk/StallOrder.cs", [
        (finish, """                if (sold)
                    LW.VisitFair.Trade("sold", buyer, m_Vendor, m_Product, m_Price, tax);
""" + finish)])
    done = "            return true;\n        }\n\n        public virtual bool CheckVendorAccess(Mobile from)"
    edit("Mobiles/Base/BaseVendor.cs", [
        (done,'            LW.VisitFair.Trade("retail", buyer, this, null, totalCost, 0);\n'+done)])
    anchor = "        internal static int Count { get { return Claims.Count; } }"
    edit("Custom/Shardfolk/StandingSpots.cs", [(anchor, anchor + """
        internal static void VisitClaims()
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(ResidentRegistry.ActiveProfile(actor) != null);
        }""")])
    # Waiting also holds ordinary citizens. Check the entry and its owner, not only a count.
    key = "Custom/Shardfolk/ActorRoutine.cs"
    original = meta["aidInputs"]["observe"][key][0]
    here = "        internal static bool OwnsRoutine(Mobile actor)"
    edit(key, [(here, """        internal static bool FairRoster(int w, int total)
        {
            if (w != Waiting.Count || w != Entries.Count || w > World.Mobiles.Count)
                return false;
            int residents = 0;
            for (LinkedListNode<Entry> node = Waiting.First; node != null; node = node.Next)
            {
                Entry entry = node.Value;
                Entry registered;
                if (entry == null || entry.Slot != node || !OwnsRoutine(entry.Actor) ||
                    !Entries.TryGetValue(entry.Actor, out registered) || registered != entry ||
                    !Object.ReferenceEquals(World.FindMobile(entry.Actor.Serial), entry.Actor))
                    return false;
                if (entry.Actor is ResidentMobile)
                    ++residents;
            }
            return residents <= total;
        }

""" + here)])
    meta["aidInputs"]["observe"][key][0] = original


def collect(lab, event, folder):
    for name, kinds, limit in (
        ("fair","roster|cut|home|shop|unplaced|reply|trade|loop|fault",1200),
        ("crowd","phase|period|totals|plans|links|sample",800),
        ("turns","0",2),
        ("growth","open|end",2),
    ):
        path = lab.safe(folder/(name+".tsv"))
        if not path.exists():
            continue
        lines = path.read_text("utf-8-sig").splitlines()
        lab.require(0 < len(lines) <= limit and
                    all(re.fullmatch(r"(?:"+kinds+r")(?:\t[-a-zA-Z_0-9]+){1,36}", line) for line in lines),
                    "Unexpected synthetic market record")
        event[name] = lines


def pressure(event, locked=871):
    import lab
    rows = event["rows"]
    assert event["locked"] == locked and not event.get("incomplete") and len(event["guard"]) == len(rows)
    assert event["closedCounts"] == ["\t".join(str(row[k]) for k in lab.fields) for row in rows]
    q = []
    for ordinal, (line, row) in enumerate(zip(event["guard"], rows)):
        mark = line.split("\t")
        assert mark[:6] == list(map(str, (event["index"], ordinal, row["kind"], row["ms"],
                                             row["queue"], row["handles"])))
        poll = row["kind"] in ("pulse", "end")
        assert row["accounts"] == locked + 1 and row["residents"] == row["bodies"] == 400 and not row["carry"]
        assert 0 <= int(mark[6]) <= int(poll)*row["mobiles"]
        assert all(0 <= int(n) <= int(poll)*400 for n in mark[7:9])
        assert mark[9:] == [mark[8], "0", str(row["loops"] if poll else 0), "0", "-"]
        assert row["clients"] <= int(row["kind"] == "pulse" and event["index"] == 1)
        if poll:
            q.append([row["ms"], *map(int, mark[6:9])])
    assert q == event["queues"] and q


def rows(event, key, kind):
    return [entry.split("\t")[1:] for entry in event[key] if entry.startswith(kind+"\t")]


def traces(event, serials):
    plans = [list(map(int,row)) for row in rows(event,"crowd","plans")]
    assert len(plans)==400 and {p[1] for p in plans}==serials and all(len(p)==16 and p[0]==0 for p in plans)
    groups = [list(map(int,row)) for row in rows(event,"crowd","totals")]
    assert len(groups)==2 and [r[:2] for r in groups]==[[0,0],[0,1]] and all(len(r)==27 for r in groups)
    import launch_activity
    samples = [list(map(int, fields)) for fields in rows(event,"crowd","sample")]
    assert len(samples)==sum(r["kind"] != "saved" for r in event["rows"])
    assert all(len(p)==16 and p[0]==0 and p[3]==400 and p[10:12]==[871,871] for p in samples)
    for group in (0,1):
        assert groups[group][12:15]==[sum(p[7+group*6+j] for p in samples) for j in range(3)]
    period, = rows(event,"crowd","period")
    assert period[0]=="0"
    trace = dict(phases={0:1},plans={(0,row[1]):row[2:] for row in plans},
                 totals={(0,g[1]):g[3:] for g in groups},periods={0:list(map(int,period[1:]))})
    trace["turns"] = crowd.priority_rows(dict(turnWait=event["turns"]),trace)
    workload = launch_activity.reconcile_rounds(trace)[0]
    current, unique = groups[1][3:15], groups[1][15:]
    assert all(0 <= v <= min(n,871) for v,n in zip(unique,current))
    assert current[4]<=current[3]<=current[2]<=current[0] and current[1]<=current[0]
    assert sum(current[5:8])<=current[4] and current[8]<=current[7]
    assert all(0<=p[15]<=min(p[13],p[14]) and max(p[12:15])<=871 for p in samples)
    return dict(workload=workload, planning=sum(p[2] for p in plans), distinct=sum(p[2]>0 for p in plans),
                requests=current[3], grants=current[4], grantedBodies=unique[4],
                activeAI=unique[1], moves=current[5], visits=current[6], quiet=current[7])


def prefix(boots):
    import visit_tailor
    assert 1 <= len(boots) <= 3
    homes = rows(boots[0],"fair","home")
    assert len(homes) == len({p[1] for p in homes}) == 400
    serials = {int(p[1]) for p in homes}
    actors, visitor, originals, copies = set(),set(),set(),set()
    for i, event in enumerate(boots):
        visit_tailor.session(event, i, guard=pressure)
        assert not rows(event,"fair","fault")
        records = rows(event,"fair","roster")
        assert [p[:3] for p in records]==[["started","1","400"],["end","2","400"]]
        actors.update(tuple(r[3:]) for r in records)
        life = [p.split("\t") for p in event["growth"]]
        assert [r[0] for r in life] == ["open","end"]
        assert all(p[1]=="871" and len(p)==36 and sum(map(int,p[4:]))==871 for p in life)
        originals.update(tuple(r[1:]) for r in life)
        links = rows(event,"crowd","links")
        assert [p[0] for p in links]==["open","end"]
        for r in links:
            assert int(r[1])==int(r[4])+871 and r[2:4]==["0","0"] and r[4] in ("0","1") and r[6]=="871"
            copies.add(r[7])
        cuts = rows(event,"fair","cut")
        assert [p[0] for p in cuts if p[0] not in ("login","disconnect")] == [r["kind"] for r in event["rows"]]
        assert all(len(p)==25 and 0<=int(p[23])<24 and 0<=int(p[24])<60 for p in cuts)
        visitor.update((p[3],p[11],p[14],p[16]) for p in cuts)
        assert all(r[22]=="True" for r in cuts if r[0] in ("end","started","saved"))
        traces(event,serials)
    assert len(actors)==len(visitor)==len(originals)==len(copies)==1


def verify(meta):
    pin(meta)
    assert meta["aidInputs"]["tree"] == TREE and meta["testPolicy"] == "M4-95"
    assert len(meta["boots"]) == 3 and meta["viewer"]["access"] == "Player"
    prefix(meta["boots"])
    images = meta["aidImages"]
    assert [len(x) for x in images]==[43,66,66] and images[1]==images[2]
    first,second = (e["pair"]["manifest"] for e in meta["boots"][:2])
    package.verify(images[0],first)
    package.verify(images[1],second,first)
    homes = rows(meta["boots"][0],"fair","home")
    exact = 0
    for i,(h,wanted) in enumerate(zip(homes,roster())):
        assert int(h[0])==i and int(h[2])==wanted[0] and h[-1]==wanted[-1]
        assert max(abs(int(h[j+2])-wanted[j]) for j in (1,2)) <= 18
        exact += tuple(map(int,h[3:6])) == wanted[1:4]
    play = meta["boots"][1]
    activity = traces(play,{int(p[1]) for p in homes})
    assert activity["planning"] > 0
    life = rows(play,"fair","cut")
    assert [row[0] for row in life if row[0] in ("login","disconnect")]==["login","disconnect"]
    login, logout = (next(r for r in life if r[0]==k) for k in ("login","disconnect"))
    assert login[4]=="True" and login[9]=="True" and login[22]=="False" and logout[22]=="True"
    assert len(rows(play,"fair","loop")) == 1 and int(rows(play,"fair","loop")[0][0])>0
    offers, bought, deposited = {},[],[]
    prior = int(login[15])
    paid = int(login[13])
    for action,stamp,cycle,who,shop,item,value,tax,held,pack,bank,worker in rows(play,"fair","trade"):
        assert int(login[1])<=int(stamp)<=int(logout[1])
        if action=="sold":
            assert worker=="True" and int(who) in {int(p[1]) for p in homes} and shop==login[14]
            assert item in offers and offers[item][0]==value and int(stamp)-offers[item][1]>=600000000
            assert item not in bought and 0<=int(tax)<=int(value)
            prior += int(value)-int(tax)
            bought.append(item)
        else:
            assert who==login[3] and worker=="False"
            if action=="retail":
                assert int(value)>0 and shop!=login[14]
            elif action=="price":
                assert shop==login[14] and int(item)>0
                offers[item]=(value,int(stamp))
            else:
                assert action=="payout" and shop==login[14]
                prior -= int(value)
                paid += int(value)
                deposited.append(int(value))
                assert int(bank)==paid
        assert int(held)==prior
    print("Quoted",len(offers),"resident stall buyers",len(bought),"withdrawals",deposited)
    assert rows(play,"fair","reply") or rows(play,"fair","trade"), "No witnessed market action"
    assert int(logout[15])==prior
    last = rows(play,"fair","cut")[-1]
    cold = rows(meta["boots"][2],"fair","cut")[0]
    assert cold[11:18]==last[11:18] and cold[20]==last[20]
    print("Homes", exact, Counter(h[-1] for h in homes), "ordinary visitor", activity,
          "loop gaps (us)",rows(play,"fair","loop"), "replies",rows(play,"fair","reply")[:4])


def controls():
    from copy import deepcopy
    def line(*items):return "\t".join(map(str,items))
    group = [10,8,7,5,2,1,0,1,1,4,871,4]
    subjects=[4,4,4,3,2,1,0,1,1,4,871,4]
    r = [line("plans",0,i,1,0,0,int(i<9),*([0]*10))for i in range(1,401)]
    r+=[line("sample",0,888,18,400,*([0]*6),871,871,871,4,871,4),line("totals",0,0,0,*([0]*24)),line("totals",0,1,871,*group,*subjects),line("period",0,901,1,0,0)]
    ev=dict(crowd=r,rows=[dict(kind="end")],turns=[line(0,0,*([0]*10)),line(0,1,0,3,3,2,0,1,90,380,420,420)])
    def play(v):return traces(v,set(range(1,401)))
    assert play(ev)["moves"]==1
    for key,i,col,x in [('crowd',18,2,17),('crowd',400,14,6),('crowd',400,11,872),('turns',1,4,4),('turns',1,5,4),('turns',1,7,2),('crowd',402,20,3)]:
        bad = deepcopy(ev)
        parts = bad[key][i].split("\t")
        parts[col] = str(x)
        bad[key][i] = line(*parts)
        try:
            play(bad)
        except AssertionError:
            continue
        raise ValueError((key,i,col))
    print('Seven counterexamples rejected, no runtime')


if __name__ == "__main__" and sys.argv[1:]==["--controls"]:
    controls()
elif __name__ == "__main__" and sys.argv[1:]==["--prepare"]:
    import check_visit_aid
    check_visit_aid.preflight(sys.modules[__name__], 14)
elif __name__ == "__main__":
    assert __debug__ and sys.argv[1:]==["--closed"]
    raw = gzip.decompress((Path(__file__).resolve().parents[2]/
                          ("docs/living-world/evidence/"+ARGS[0]+".json.gz")).read_bytes())
    data = json.loads(raw)
    assert data["success"] and data["dataTree"]==TREE
    verify(data)
    print(sha256(raw).hexdigest())
