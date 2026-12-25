"""Prepared scheduler experiment only. No world-saving probes or live paths."""
from pathlib import Path
import shutil

import work_trial

modes = {"FlowControl": ("0", "0"), "FlowLimited": ("1", "1"), "FlowRecovery": ("1", "0")}


def install(lab, files, meta):
    folder = lab.stage / work_trial.root
    meta["flow"] = {"driver": lab.sha(Path(__file__)), "settings": modes}
    for name in ("FieldWork.cs",):
        source = lab.root / work_trial.root / name
        shutil.copyfile(source, folder / name)
        files[files.index(source)] = folder / name

    def edit(name, *changes):
        path = lab.safe(folder / name)
        before = lab.sha(path)
        data = path.read_text("utf-8-sig")
        for old, new in changes:
            lab.require(data.count(old) == 1, "Unexpected scheduler fixture anchor " + name)
            data = data.replace(old, new)
        lab.atomic(path, data.encode())
        meta["flow"][name] = [before, lab.sha(path)]

    # A single unit permits at most sixteen quick exclusions and one extra sector.
    # Never override the native finished flag, match, selection or transaction.
    anchor = "trip.SearchLimit = working ? 64 : 16;"
    match = "terrain ? (working ? 256 : 96) : 4, now);"
    choice = "            if (trip.Work != work)"
    limited = 'work == WorkRoute.Need.Deliver && Environment.GetEnvironmentVariable("LW_LIMIT") == "1"'
    edit("DailyLife.cs",
         (anchor, anchor + "\n                        if (" + limited + ") trip.SearchLimit = 1;"),
         (match, limited + " ? 1 : " + match),
         (choice, '            Notice(body, "flow-plan", trip.Choice + "/" + work);\n' + choice))
    anchor = "                hammer.Invoke(body, furnace);"
    edit("FieldWork.cs", (anchor, """            {
                hammer.Invoke(body, furnace);
                DailyLife.Notice(body, "flow-use", ore.Serial.Value + "/" + art + "/" + count + "/" +
                    (ore.Deleted ? "gone" : ore.ItemID + "/" + ore.Amount));
            }"""))
