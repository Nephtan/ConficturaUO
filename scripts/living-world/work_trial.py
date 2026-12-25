"""A narrow disposable alteration for an unequipped gatherer after a completed ordinary search."""
from pathlib import Path

root = "Data/Scripts/Custom/Shardfolk"
targets = ("WorkRoute.cs", "DailyLife.cs")


def install(lab, meta):
    proof = meta["choices"] = {"driver": lab.sha(Path(__file__))}
    lab.install(meta, "WorkTrial")

    def edit(name, *replacements):
        path = lab.safe(lab.stage / root / name)
        before = lab.sha(path)
        source = path.read_text("utf-8-sig")
        for old, new in replacements:
            lab.require(source.count(old) == 1, "Unexpected work comparison anchor in " + name)
            source = source.replace(old, new)
        lab.atomic(path, source.encode())
        proof[name] = [before, lab.sha(path)]

    edit("WorkRoute.cs",
         ("bool KeepGathering(ResidentMobile body, ResidentRecord person, Item parcel)",
          "bool KeepGathering(ResidentMobile body, ResidentRecord person, Item parcel, int missing = 0)"),
         ("if (tool == null || TownTrade.Balance(body) <= TradeBook.Reserve(person))",
          "if ((tool == null && missing <= 0) || TownTrade.Balance(body) <= TradeBook.Reserve(person))"),
         ("int replacement = WorkGear.Replacement(person, tool);",
          "int replacement = tool == null ? missing : WorkGear.Replacement(person, tool);"))

    anchor = "                            if (working && trip.Scan.EmptyStation(body.Map, home, use))"
    edit("DailyLife.cs",
         ("internal int Period, Choice, Slices, Visits;",
          "internal int Period, Choice, Slices, Visits;\n            internal Item Unplaced;"),
         ("                trip.MissedBankAfter);", """                trip.MissedBankAfter);
            if (trip.Unplaced != null)
            {
                WorkRoute.Need pending = work;
                if (WorkTrial.Enabled)
                    work = WorkTrial.Alternative(body, profile, trip.Unplaced, trip.Choice, work);
                if (pending == work)
                    trip.Unplaced = null;
                else
                    Notice(body, "recover-" + work.ToString(), trip.Unplaced.Serial.Value.ToString());
            }"""),
         (anchor, """                            if (work == WorkRoute.Need.Deliver && trip.Target == null)
                            {
                                trip.Unplaced = WorkTrial.Unplaced(body, profile, trip.Choice, trip.Scan.Finished);
                                Notice(body, !trip.Scan.Finished ? "delivery-limit" :
                                    trip.Unplaced == null ? "delivery-other" : "delivery-complete",
                                    trip.Unplaced == null ? "0" : trip.Unplaced.Serial.Value.ToString());
                            }
""" + anchor),
         ("            trip.Last = site;\n            trip.TriedFieldEdge = false;",
          "            trip.Unplaced = null;\n            trip.Last = site;\n            trip.TriedFieldEdge = false;"))
