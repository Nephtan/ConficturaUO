"""One matched sterile owner observation. No ordinary roster or pressure decision here."""
from pathlib import Path
from time import perf_counter_ns
import hashlib
import re
import secrets

import chain
import walk_trace


COMMAND = ["lw296", "--probe", "Reservations", "--cold", "--seconds", "32"]
TREE = "aa997a85c1952fa308fd27dc8d7236f1f725f832"


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def one(source, before, after):
    check(source.count(before) == 1, "Reservation observation site drift")
    return source.replace(before, after)


def session(source):
    site = "        private static void Report(string kind)"
    source = one(source, site, """        private static int Publication = -1;
        internal static string Stamp;
        private static readonly string Boot = Environment.GetEnvironmentVariable("LW_RES_BOOT");

""" + site)
    observer = "            if (Observed != null)\n                Observed(kind);"
    source = one(source, observer, """            long sampling = Stopwatch.GetTimestamp();
            Town.OwnerTicks = 0;
            Stamp = "\\t" + Boot + "\\t" + (++Publication);
""" + observer + """
            long duration = Stopwatch.GetTimestamp() - sampling;""")
    return one(source, "p.Threads.Count }) + Environment.NewLine);",
               'p.Threads.Count }) + Stamp + "\\t" + duration + "\\t" + Town.OwnerTicks +\n'
               '                    "\\t" + Environment.GetEnvironmentVariable("LW_OWNER") + Environment.NewLine);')


def town(source, snippet):
    anchor = "        public static void Initialize()"
    source = one(source, anchor, snippet.rstrip() + "\n\n" + anchor)
    site = "                int id = body.Serial.Value, decisions;"
    source = one(source, site, site + '\n                if (kind == "opening")\n                    RememberOpening(body, person);')
    site = "            ResidentTravel.Progress += Route;"
    source = one(source, site, site + "\n            if (!admission)\n                PreparedWalks();")
    source = one(source, "reserved + Environment.NewLine);", "reserved + Session.Stamp + Environment.NewLine);")
    return one(source, 'Slices.Count + "\\t" + finished);',
               'Slices.Count + "\\t" + finished + "\\t" + Rows.Count + Session.Stamp);')


def claims(source):
    for site, replacement in chain.lease_sites():
        source = one(source, site, replacement)
    return source


def install(lab, meta, env):
    folder = lab.stage / lab.SCRIPT
    snippet = lab.here / "ReservationProbe.cs.txt"
    trace = meta["journey"] = dict(driver=lab.sha(Path(__file__)), fragment=lab.sha(snippet),
                                    sites=lab.sha(Path(chain.__file__)))
    env.update(LW_PEOPLE="4", LW_CYCLE="1", LW_ROSTER="original")

    def edit(path, transform):
        p = lab.safe(path)
        old = lab.sha(p)
        lab.atomic(p, transform(p.read_text("utf-8-sig")).encode())
        trace[p.stem] = [old, lab.sha(p)]

    edit(folder / "LWSession.cs", session)
    meta["probes"]["Session"] = trace["LWSession"][1]
    edit(folder / "LWTown.cs", lambda s: town(s, snippet.read_text("utf-8")))
    spots = folder / "Custom/Shardfolk/StandingSpots.cs"
    edit(spots, claims)
    walk_trace.install(lab, meta, edit, one)
    site = '                LW.Town.Position(pair.Key, "held", l.Until, l.Map, l.Position, l.Epoch);'
    trace["beforeOwner"] = trace["StandingSpots"]
    edit(spots, lambda s: one(s, site, site + "\n                LW.Town.CaptureOwner(pair.Key);"))
    meta["reservationStudy"] = dict(actors=4, command=COMMAND, tree=TREE, parentSeconds=6, childSeconds=32)


def compare(lab, args, meta, env, used):
    parent = meta["boots"][0]["pair"]
    check(parent["sequence"] == 1, "Unexpected prepared generation")
    for index in (1, 2):
        lab.continuation_room(used)
        check(lab.verify_pair() == parent, "Prepared parent drift")
        lab.launch(meta, args, env, index, False)
        after = lab.verify_pair()
        check(after == parent, "Read arm wrote a generation")
        meta["boots"][-1]["unchanged"] = after


def complete(data):
    check(len(data) <= 2**20 and (not data or data.endswith(b"\n")), "Partial or oversized publication")
    lines = data.decode("utf-8-sig").replace("\r\n", "\n").split("\n")[:-1]
    check(all(row and re.fullmatch(r"[\t -~]+", row) for row in lines), "Invalid publication line")
    return lines


def read(folder, name):
    p = folder / name
    if not p.exists():
        return b""
    with p.open("rb") as f:
        return f.read(2**20 + 1)


class Publications:
    """One reader per sterile boot. Read the process append first and never retry a bad prefix."""

    def __init__(self, event, env):
        self.event = event
        self.key = secrets.token_hex(12)
        self.owner = event["index"] == 2
        env.update(LW_RES_BOOT=self.key, LW_OWNER=str(int(self.owner)))
        self.audit = event["observer"] = dict(boot=self.key, active=self.owner, reads=[], stopped=False)
        self.last = (b"",)*4
        self.marks = []
        self.poll = 0

    def sample(self, lab, folder, meta, final=False):
        check(not self.audit["stopped"], "Previous publication stop")
        start = perf_counter_ns()
        self.poll += 1
        try:
            raw = tuple(read(folder, name) for name in ("counts.tsv", "queues.tsv", "people.tsv", "slices.tsv"))
            counts, queues, people, ticks = map(complete, raw)
            check(len(counts) <= 9 and len(queues) <= 7 and len(people) <= 5000 and len(ticks) <= 100000,
                  "Publication bound")
            reports = [r.split("\t") for r in counts]
            counters = [q.split("\t") for q in queues]
            check(all(len(row) == len(lab.fields)+5 for row in reports) and all(len(q) == 6 for q in counters),
                  "Publication width")
            # Validate every original pressure input, including any complete intermediate samples.
            rows = lab.pressure(meta, self.event, folder, (["\t".join(r[:-5]) for r in reports],
                                                         ["\t".join(q[:-2]) for q in counters]))
            check(all(current.startswith(prior) for current, prior in zip(raw, self.last)),
                  "Prior prefix changed")
            changed = raw != self.last
            if changed or final:
                marks, town = self.join(rows, reports, counters, people, ticks, final)
                check(marks[:len(self.marks)] == self.marks, "Revised publication")
                self.marks = marks
                self.audit["marks"] = marks
                self.audit["sha256"] = [hashlib.sha256(b).hexdigest() for b in raw]
                if town:
                    lab.town_observations(self.event, folder, town, ticks)
                self.last = raw
            if reports or final:
                self.audit["reads"].append([self.poll, len(reports), len(self.marks), changed, final,
                                            perf_counter_ns()-start])
            return rows
        except Exception as exc:
            self.audit.update(stopped=True, failedPoll=self.poll, failure=type(exc).__name__)
            if "raw" in locals():
                self.audit["failedBytes"] = [len(data) for data in raw]
                self.audit["failedHashes"] = [hashlib.sha256(data).hexdigest() for data in raw]
            raise

    def kinds(self):
        parent = self.event["index"] == 0
        return ["started"] + ["pulse"] * (1 if parent else 6) + ["end"] + (["saved"] if parent else [])

    def join(self, rows, reports, counters, people, ticks, final):
        parent = self.event["index"] == 0
        kinds = self.kinds()
        check([r["kind"] for r in rows] == kinds[:len(rows)] and (not final or len(rows) == len(kinds)),
              "Missing or out of order process report")
        check(all(a["ms"] < b["ms"] for a, b in zip(rows, rows[1:])), "Process clock")
        for i, r in enumerate(reports):
            check(r[-5:-3] == [self.key, str(i)] and r[-1] == str(int(self.owner)) and
                  r[-3].isdecimal() and r[-2].isdecimal() and 0 <= int(r[-2]) <= int(r[-3]),
                  "Process publication identity")
        self.audit["process"] = [r[-5:] for r in reports]
        seals = [i for i, line in enumerate(people) if line.split("\t")[1:2] == ["flush"]]
        check(len(seals) == len(counters) == sum(r["kind"] in ("pulse", "end") for r in rows)
              and (not people or seals and seals[-1]+1 == len(people)), "Incomplete publication")
        town = list(people)
        start = loops = previous = when = 0
        marks = []
        for ordinal, end in enumerate(seals, 1):
            record, q = rows[ordinal], counters[ordinal-1]
            block = [r.split("\t") for r in people[start:end]]
            seal = people[end].split("\t")
            token = [self.key, str(ordinal)]
            check(len(seal) == 9 and seal[2] == "0" and seal[3].isdecimal() and int(seal[3]) > 0 and
                  seal[4] == str(record["loops"]) and seal[5] == str(record["kind"] == "end") and
                  seal[6] == str(len(block)) and seal[7:] == q[4:] == token, "Mismatched Town publication")
            samples = [r for r in block if r[1] == "queues"]
            check(len(samples) == 1 and samples[0][2:5] == q[1:4] and
                  samples[0][5:] == ["4", str(parent), "0", "True", "False"] and
                  int(samples[0][0]) <= int(q[0]) <= int(seal[0]) and 0 < int(q[0])-when < 10000,
                  "Town counter evidence")
            check(record["bodies"] == record["residents"] == 4 and
                  record["saves"] == 0 and all(0 <= int(v) <= 4 for v in q[1:4]), "Fixture population")
            self.witness(block, record["kind"], ordinal, int(q[3]), samples[0])
            times = [previous] + [int(r[0]) for r in block] + [int(seal[0])]
            check(all(a <= b for a, b in zip(times, times[1:])), "Town event order")
            previous, when = int(seal[0]), int(q[0])
            loops += int(seal[4])
            town[end] = "\t".join(seal[:6])
            marks.append([q[4:], seal[7:], record["ms"], when, previous, int(seal[6]), loops])
            start = end+1
        check(loops == len(ticks) and all(t.isdecimal() for t in ticks), "Missing slice measurements")
        return marks, town

    def witness(self, block, kind, ordinal, count, counter):
        check([r[2] for r in block if r[1] == "stamp"] == (["opening"] if ordinal == 1 else []) + [kind],
              "Missing census stamp")
        states = [r for r in block if r[1] == "state"]
        check(len(states) == (8 if ordinal == 1 else 4), "Incomplete resident history")
        crew = {r[2]: r[4] for r in states if r[3] == kind}
        check(len(crew) == 4 and set(crew.values()) == {"lw-0", "lw-1", "lw-2", "lw-3"} and
              all(len(r) == 32 and crew.get(r[2]) == r[4] and r[12] == "True" and
                  r[22:24] == ["False", "False"] and r[30:] == ["0", "0"] for r in states) and
              crew == self.audit.setdefault("actors", crew),
              "Changed actor identity")
        if ordinal == 1:
            check({r[2]: r[4] for r in states if r[3] == "opening"} == crew, "Incomplete opening roster")
        check(all(r[1] not in ("purpose", "bill", "market", "lot", "made", "cash", "opportunity") and
                  (r[1] != "act" or r[3] in ("Travel", "Rest", "wait", "watch", "cancel")) for r in block),
              "Activity outside prepared walks")
        held = [i for i, row in enumerate(block) if row[1] == "spot" and row[3] == "held"]
        check(count == len(held) == len({block[i][2] for i in held}) and
              sum(r[1] == "owner" for r in block) == (count if self.owner else 0), "Owner count")
        for i in held:
            spot = block[i]
            check(spot[2] in crew and i < block.index(counter), "Unbound lease")
            if self.owner:
                now = block[i+1]
                check(now[1:] == ["owner", spot[2], crew[spot[2]], spot[4], "True"] and
                      int(spot[0]) <= int(now[0]) <= int(counter[0]), "Active owner mismatch")
