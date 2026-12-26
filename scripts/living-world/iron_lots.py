"""One disposable decision change. Do not split a lot, ask for more quotes or read the shop."""
from pathlib import Path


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
                        (next == loose && stack.Amount + part.Amount < TradeBook.DirectLimit - 2) ||"""))
    if not component:
        stamp = 'Add("stamp", kind, DateTime.UtcNow.Ticks);'
        edit("LWTown", (stamp, stamp + """
            if (kind == "opening" || kind == "end")
                Add("packing-mode", kind, WorkLots.KeepSmall);"""))
        meta["probes"]["Town"] = proof["LWTown"][-1]
