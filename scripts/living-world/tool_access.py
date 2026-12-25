"""Mount only the reviewed H24/H36 route comparison on a disposable archive.

Read pinned data only. The old runner, stages, checkpoints and speculative
deferrals do not participate. The switch is private to the temporary script tree.
"""
import json
from pathlib import Path

pin = "08808fbd86c31a2d0e6756355931a281cbde82486c5da1392f0fcaeeaa815463"


def install(lab, meta):
    source = lab.research / "Lab/gear-road.json"
    lab.require(source.resolve() == source and lab.sha(source) == pin, "Tool reference drift")
    changes = json.loads(source.read_text("utf-8-sig"))["changes"]
    trace = meta["choices"] = {"driver": lab.sha(Path(__file__)), "reference": pin, "policy": "access"}
    # The current StreetBounds includes the portal review and time-limited floor membership.
    # Retain those checks rather than importing the older footprint.
    marker = "            internal bool Excludes(ResidentMobile body, Waypoint site, DateTime now)"
    changes["BankVisit"] = [(marker, """            internal bool Outside(ResidentMobile body, Waypoint site, DateTime now)
            {
                return Current(body, now) && site.Facet == m_Map &&
                    (site.Focus.X + site.Reach < m_Left || site.Focus.X - site.Reach > m_Right ||
                    site.Focus.Y + site.Reach < m_Top || site.Focus.Y - site.Reach > m_Bottom);
            }

""" + marker)]
    # Both arms retain current probes and boot with the same catalogue. No worker can enter this
    # branch without a completed local and public search. Keep the missing-tool test in native code.
    directory = lab.stage / lab.SCRIPT / "Custom/Shardfolk"
    for name in ("BuilderWork", "DailyLife", "ResidentTravel", "RoadGraph", "BankVisit"):
        dest = lab.safe(directory / (name + ".cs"))
        before = lab.sha(dest)
        text = dest.read_text("utf-8-sig")

        def replace(old, new):
            nonlocal text
            lab.require(text.count(old) == 1, "Tool comparison anchor in " + name)
            text = text.replace(old, new)

        for i, (original, amended) in enumerate(changes[name]):
            if name == "RoadGraph" and i == 0:
                continue  # archived preview profiling fields
            if name == "ResidentTravel" and i == 2:
                continue  # comment only
            if name == "BuilderWork":
                amended = amended.replace("new BankVisit.StreetBounds(body, Route);",
                                          "new BankVisit.StreetBounds(body, Route, now);")
                amended = amended.replace("streets.Outside(body, s)", "streets.Outside(body, s, now)")
                amended = amended.replace("Route.ToolPreview = true;", "")
            replace(original, amended)
        if name == "DailyLife":
            local = "                trip.LocalToolsChecked = completeSearch;"
            replace(local, local + '\n                Notice(body, "access-local", trip.Work + ":" + completeSearch);')
            gate = "if (trip.LocalToolsChecked && completeSearch && WorkGear.Missing(body, profile, trip.ToolSearch) != null)"
            replace(gate, """Notice(body, "access-public", trip.ToolSearch + ":" + trip.LocalToolsChecked +
                    ":" + completeSearch + ":" + body.Map.MapIndex + ":" + body.X + ":" + body.Y + ":" + body.Z);
                if (trip.LocalToolsChecked && completeSearch && LW.Town.DistantTools &&
                    WorkGear.Missing(body, profile, trip.ToolSearch) != null)""")
        lab.atomic(dest, text.encode())
        trace[name] = [before, lab.sha(dest)]
