"""M4-67 publication and replay. A raw count alone can never authorize a pending interval."""
from hashlib import sha256
import re

from first_step import FirstStep, require, rises

GROWTH = ("queue","handles","waiting","routes","reserved")
PROOF = re.compile(r"\d+\t(?:started|pulse|end|saved)\t\d+\t\d+\t(?:NORMAL|PENDING|RESOLVED|STOP)"
                   r"\t(?:True|False)\t(?:-|[0-9]+/[0-9]+(?:,[0-9]+/[0-9]+)*)(?:\t[0-3]){5}\t(?:True|False)")


def flags(history, index):
    return sum(1 if s == 1 else 2 for s in rises(history,index))


def seal(rows, counts):
    """Return the number of people lines committed by the last observed marker."""
    return sum(int(s.split("\t")[10])+1 for s in rows[:counts] if s.split("\t")[2] in ("pulse","end"))


def prefixes(event, closing=False):
    """Independent replay on raw Town lines. Never use a trailing clean pulse to excuse a stop."""
    counts, guard = event["closedCounts"], event["guard"]
    queues, log, native = event["queues"], event["town"], event["publications"]
    index = event["index"]
    require(len(guard) == len(counts) == len(native) and index in (0,1,2), "Missing guard or publication")
    passive = event.get("firstStep") == "M4-95"
    decision = FirstStep(index == 1)
    process = []
    header = []
    checked = []
    cursor = 0
    ended = False
    for seq,(line,item,verdict) in enumerate(zip(counts,guard,native)):
        fields = line.split("\t")
        require(len(fields)==29 and all(s.isdecimal() for i,s in enumerate(fields) if i not in (0,10)),
                "Bad process evidence")
        kind, when = fields[0], int(fields[1])
        poll = kind in ("pulse","end")
        require((not seq and kind=="started") or
                (seq and ((poll and not ended) or (kind=="saved" and ended and event["save"]
                                                    and counts[seq-1].startswith("end\t")))), "Process order")
        process.append([int(fields[16]),int(fields[15])])
        mask = [flags(process,k) for k in range(2)]
        mark = item.split("\t")
        want = [index,seq,kind,when,*process[-1]]
        require(len(mark)==14 and mark[:6]==list(map(str,want)), "Mismatched process marker")
        require(int(fields[4])==event["locked"] and fields[5]==fields[23]=="0" and
                fields[10]=="True" and int(fields[14]) < 1792*1024*1024 and
                fields[8]==fields[9] and int(fields[8])<=25 and int(fields[11])==int(ended),
                "Unhealthy census")
        if seq:
            require(when >= previous and (not poll or when-previous<=20000), "Sample gap")
        previous = when
        state = "NORMAL"
        cut = 0
        if poll:
            ended = kind=="end"
            n = int(mark[10])
            require(len(header)<len(queues) and n>0 and cursor+n<len(log), "Incomplete Town pulse")
            q = queues[len(header)]
            require(len(q)==4, "Bad queue row")
            header.append(q)
            cut = q[0]
            mask.extend(flags(header,k) for k in range(1,4))
            segment = [r.split("\t") for r in log[cursor:cursor+n]]
            trailer = log[cursor+n].split("\t")
            cursor += n+1
            require(mark[6:10] == list(map(str, [*q[1:],q[3]])) and
                    mark[11:13] == [fields[20],"0"] and len(trailer)==6 and
                    trailer[1:3]==["flush","0"] and int(trailer[0])>=cut and int(trailer[3])>0 and
                    trailer[4:]==[fields[20], str(ended)],"Incomplete block")
            stage, = [r for r in segment if r[1]=="reason" and r[3]=="stage"]
            require(stage[4:6]==[kind,str(index)] and stage[7]==fields[8] and stage[12]=="True",
                    "Unverified service")
            if passive:
                decision.inventory(segment, q, ended)
                decision.previous, decision.finished = cut, ended
            else:
                state = decision.report(segment,q,ended,any(mask[:4]))
            checked.append(state)
        else:
            require(mark[6:13]==["0"]*7 and not decision.wait, "Unexpected census")
            mask.extend([0,0,0])
        flag = next((name for name,m in zip(GROWTH,mask) if m),"-")
        require(state!="STOP" and (passive or not any(mask[:4])) and mark[13]==flag, "Stop or missing raw alarm")
        expected = [seq,kind,when,cut,state,state=="PENDING",decision.keys,*mask,False]
        require(verdict == "\t".join(map(str,expected)), "Host and native guards disagree")
    require(cursor==len(log) and header==queues, "Unmatched Town or queue row")
    if closing:
        require(ended and not decision.wait and counts[-1].startswith("saved\t" if event["save"] else "end\t"),
                "Missing terminal closure")
    return checked


def publication_files(lab, folder):
    numbers = {int(f.stem[9:]) for f in folder.glob("decision-*.tsv") if re.fullmatch(r"decision-\d+",f.stem)}
    require(numbers == set(range(len(numbers))) and len(numbers) <= 128,"Discontinuous publication")
    result = []
    for i in range(len(numbers)):
        line = lab.safe(folder/("decision-%d.tsv"%i)).read_text("utf-8-sig")
        require(line.endswith("\n") and PROOF.fullmatch(line[:-1]), "Malformed verdict")
        result.append(line[:-1])
    return result


def digest(sample):
    return sha256("\n".join(sample).encode()).hexdigest()


class Publications:
    def __init__(self,event):
        self.event = event
        self.committed = None
        self.seen = self.cuts = self.lines = 0

    def collect(self, lab, folder):
        # Preserve a stopped slice as evidence even if it failed before the last poll.
        event = self.event
        if "closedCounts" in event:
            event["rows"] = [{key:value if key in ("kind","healthy") else int(value)
                              for key,value in zip(lab.fields,line.split("\t"))}
                             for line in event["closedCounts"]]
        try:
            event["publications"] = publication_files(lab,folder)
        except (ValueError, RuntimeError, OSError):
            event["incomplete"] = True
            event["publications"] = []
        if list(folder.glob("decision-*.part")):
            event["incomplete"] = True

    def sample(self, lab, folder, meta, final):
        event = self.event
        require(not event.get("incomplete"), "Incomplete final marker")
        marks = publication_files(lab,folder)
        high = len(marks)
        require(high>=self.seen, "Lost marker")
        if not high:
            require(not final, "No complete report")
            return []
        if high==self.seen and not final:
            return event["rows"]

        def read(name,n):
            f = lab.safe(folder/(name+".tsv"))
            values = f.read_text("utf-8-sig").splitlines() if f.exists() else []
            require(len(values)>=n and (not final or len(values)==n), "Incomplete "+name)
            return values[:n]

        counts = read("counts",high)
        guard = read("umbra",high)
        cuts = sum(r.split("\t")[1] in ("pulse","end") for r in marks)
        headers = read("queues",cuts)
        rows = seal(guard,high)
        log = read("people",rows)

        def pin(p,r,q):
            return [digest(x[:n]) for x,n in ((counts,p),(guard,p),(marks,p),(log,r),(headers,q))]

        require(not self.seen or self.committed == pin(self.seen,self.lines,self.cuts), "Prefix changed")
        locked = int(lab.safe(folder/"locked.tsv").read_text())
        require(locked==1486, "Different locked fixture")
        snapshot = dict(index=event["index"],save=event["save"],firstStep=event.get("firstStep"),locked=locked,guard=guard,closedCounts=counts,
                        publications=marks,town=log,queues=[list(map(int,v.split("\t"))) for v in headers])
        if final:
            require(all(event[k]==snapshot[k] for k in ("publications","town","queues","guard","closedCounts")),
                    "Unmatched final record")
        records = lab.pressure(meta,event,folder,(counts,headers),evidence=snapshot,final=final)
        self.seen,self.lines,self.cuts = high, rows, cuts
        self.committed = pin(high,rows,cuts)
        return records
