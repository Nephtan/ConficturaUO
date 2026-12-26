"""One disposable decision change. Do not split a lot, ask for more quotes or read the shop."""
from pathlib import Path


def observed(boot, complete):
    actual = []
    expected = [[cut, str(boot["lots"])] for cut in ("opening", "end")]
    for line in boot.get("town", []):
        r = line.split("\t")
        if r[1] == "packing-mode":
            actual.append(r[2:])
        if r[1] != "packing":
            continue
        if not boot["lots"] or len(actual) != 1 or len(r) != 7 or not all(v.isdecimal() for v in r[2:]):
            return False
        actor, left, first, right, last = map(int, r[2:])
        if min(actor, left, first, right, last) < 1 or left == right or first + last >= 8:
            return False
    return actual == (expected if complete else expected[:len(actual)])


def install(lab, meta, component=False):
    proof = meta["ironLots"] = dict(driver=lab.sha(Path(__file__)))

    def edit(name, *changes):
        path = lab.safe(lab.stage / lab.SCRIPT / ("" if name == "LWTown" else "Custom/Shardfolk") / (name + ".cs"))
        before = lab.sha(path)
        source = path.read_text("utf-8-sig")
        for old, new in changes:
            lab.require(source.count(old) == 1, "Whole iron drift in " + name + ": " + old[:64])
            source = source.replace(old, new)
        lab.atomic(path, source.encode())
        proof[name] = [before, lab.sha(path)]

    edit("DailyLife", ("WorkLots.Consolidate(body, profile, now);",
                       "WorkLots.Consolidate(body, profile, now, trip.Choice < 2);"))
    old = "internal static void Consolidate(ResidentMobile body, ResidentRecord person, DateTime now)"
    comment = "            // Pack compatible output for an in-person handoff"
    guard = "if (part == null || part.Amount > TradeBook.DirectLimit - stack.Amount ||"
    witness = "" if component else " && LW.Town.Deferred(body, stack, part)"
    edit("WorkLots", (old, """internal static readonly bool KeepSmall = Environment.GetEnvironmentVariable("LW_LOTS") == "1";

        internal static void Consolidate(ResidentMobile body, ResidentRecord person, DateTime now, bool searching = false)"""),
         (comment, """            // Keep one existing output separate through the ordinary search when space permits.
            // Restore normal packing before advertising. A load within one large ore of a full
            // handoff stays together, including a useful shield batch.
            WorkLot loose = null;
            if (KeepSmall && searching && FieldWork.Miner(person) && !FieldWork.Loaded(body, person))
                loose = person.Lots.FindLast(l => l.Source == "Smelt" && l.Type == typeof(IronIngot).FullName);

""" + comment),
         (guard, guard + """
                        (next == loose && stack.Amount + part.Amount < TradeBook.DirectLimit - 2""" + witness + ") ||"))
    if not component:
        stamp = 'Add("stamp", kind, DateTime.UtcNow.Ticks);'
        anchor = "        internal static void Ask("
        edit("LWTown", (anchor, """        internal static bool Deferred(ResidentMobile body, Item stack, Item part)
        {
            if (Cycle && !finished)
                Add("packing", body.Serial.Value, stack.Serial.Value, stack.Amount, part.Serial.Value, part.Amount);
            return true;
        }

""" + anchor), (stamp, stamp + """
            if (kind == "opening" || kind == "end")
                Add("packing-mode", kind, WorkLots.KeepSmall);"""))
        meta["probes"]["Town"] = proof["LWTown"][-1]
