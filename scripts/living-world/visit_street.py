"""Sterile human priority and stale confirmation. No native gameplay changes."""
from pathlib import Path

import iron_ask
import iron_inputs

paths = ("Mobiles/Civilized/ShardGreeter.cs",) + tuple(
    "Custom/Shardfolk/" + x + ".cs" for x in
    ("StreetTradeMenu", "Acquaintance", "WorkRoute", "StreetOffers", "MarketStop",
     "WorkLots", "WorkshopOrders", "CraftWork"))


def install(lab, meta):
    trace = meta["streetVisit"] = {"driver": lab.sha(Path(__file__))}
    iron_ask.install(lab, meta, component=True)
    iron_inputs.install(lab, meta)
    lab.install(meta, "CatalogCases")
    lab.install(meta, "VisitStreet")

    def patch(name, *pairs):
        target = lab.safe(lab.stage / lab.SCRIPT / name)
        before = lab.sha(target)
        body = target.read_text("utf-8-sig")
        for old, new in pairs:
            lab.require(body.count(old) == 1, "Street visit anchor " + name + " " + old[:55])
            body = body.replace(old, new)
        lab.atomic(target, body.encode("utf-8-sig"))
        trace[target.stem] = [before, lab.sha(target)]
        if target.stem.startswith("LW"):
            meta["probes"][target.stem[2:]] = lab.sha(target)

    start = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    patch("LWVisit.cs", (start, "            VisitStreet.Start(Account[0]);\n" + start))
    patch("LWCatalogCases.cs", ("public static class CatalogCases", "public static partial class CatalogCases"),
          ("public static void Initialize()", "private static void Unused()"))
    source = lab.here / "InputChecks.cs.txt"
    trace["counter"] = lab.sha(source)
    text = source.read_text("utf-8-sig")
    namespace = "namespace Server.Custom.Confictura.Shardfolk"
    low = text.index(namespace)
    counter = text[low:text.index("namespace ConficturaLab", low)]
    lab.require(counter.count("internal static bool InputsHere") == 1, "Workshop counter drift")
    patch("LWVisitStreet.cs", ("// Reuse the prepared counter entry.", counter.rstrip()))
    move = "            m.MoveToWorld(loc, map);"
    patch(paths[0], (move, move + "\n            LW.VisitStreet.Arrival(m, page);"))
    entry = "                entries.Add(new StreetEntry(from, offer));"
    review = "                Viewer.SendGump(new Confirm(this));"
    reply = "                    if (info == null || info.ButtonID != 1)"
    stale = '                    End("The offer or goods changed. Nothing changed hands.");'
    patch(paths[1], (entry, '            {\n' + entry +
                     '\n                LW.VisitStreet.Menu("menu", from, offer, 0);\n            }'),
          (review, review + '\n                LW.VisitStreet.Menu("review", Viewer, Offer, 0);'),
          (reply, '                    LW.VisitStreet.Menu("reply", reply.Viewer, reply.Offer, '
                  'info == null ? -1 : info.ButtonID);\n' + reply),
          (stale, '                    LW.VisitStreet.Menu("reply", Viewer, Offer, -2);\n' + stale))


def check_boot(boot):
    """Fail closed before another client. The offline audit also joins physical custody and bills."""
    i = boot["index"]
    events = [s.split("\t") for s in boot.get("street", ())]
    if not events or events[0] != ["mode", str(i), "True", "True", "True"] or any(
            row[0] == "stop" for row in events):
        raise RuntimeError("Market visit not initialized or stopped")
    market = [row[1] for row in events if row[0] == "market"]
    clicks = [int(row[1]) for row in events if row[0] == "reply"]
    orders = [row[1:3] for row in events if row[0] == "order"]
    if (market != [["posted", "human-bought"], ["posted", "settled"], []][i] or
            clicks != [[1], [1, -2], []][i] or
            orders != [[["wait", "True"]], [["wait", "True"], ["answer", "True"]], []][i]):
        raise RuntimeError("Unproven priority or stale response")
