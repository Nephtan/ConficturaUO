"""Stage the isolated personal price comparison. No revaluation or new merchant demand."""
from pathlib import Path


def observed(boot, complete):
    actual = [s.split("\t")[2:] for s in boot.get("town", []) if "\task-mode\t" in s]
    expected = [[cut, str(boot["ask"])] for cut in ("opening", "end")]
    return actual == (expected if complete else expected[:len(actual)])


def install(lab, meta, component=False):
    proof = meta["ironAsk"] = dict(driver=lab.sha(Path(__file__)))
    lab.install(meta, "IronAsk")
    proof["methods"] = meta["probes"]["IronAsk"]

    def edit(name, *changes):
        path = lab.safe(lab.stage / lab.SCRIPT / ("" if name == "LWTown" else "Custom/Shardfolk") / (name + ".cs"))
        before = lab.sha(path)
        text = path.read_text("utf-8-sig")
        for old, new in changes:
            lab.require(text.count(old) == 1, "Iron ask drift " + name + " " + old[:60])
            text = text.replace(old, new)
        lab.atomic(path, text.encode())
        proof[name] = [before, lab.sha(path)]

    anchor = "Neighborhood.PrivateNote(key) ||"
    edit("Acquaintance", (anchor, "key == IronAsk.Key || " + anchor))
    sell = "if (!TownTrade.Sell(body, person, site, product, product.Amount))"
    factor = "            if (site.Entity is IronCounter)"
    edit("WorkRoute", (sell, """BaseVendor counter = site.Entity as BaseVendor;
            bool remember = IronAsk.Eligible(body, person, product, counter);
            int units = product.Amount;
            """ + sell),
         (factor, """            if (remember)
                IronAsk.Paid(person, counter, product.Serial, units);
""" + factor))
    # Pin the pricing decision for this listing. Revalidate its original native terms on every ordinary use.
    edit("StreetOffers",
         ("private readonly int Reference;", "private readonly int Reference, NativeAsk;"),
         ("int units, int price, int reference, DateTime now)",
          "int units, int price, int reference, DateTime now, int nativeAsk = 0)"),
         ("Reference = reference;", "Reference = reference;\n                NativeAsk = nativeAsk > 0 ? nativeAsk : price;"),
         ("Price == SupplyPrice(Body, Person, Parcel, Reference);",
          """NativeAsk == SupplyPrice(Body, Person, Parcel, Reference) &&
                        Price >= NativeAsk && Price <= (long)Units * Reference && Terms.Acceptable(Price, Units, Reference);"""))
    post = "current = new StreetOffer(body, person, stop, item, item.Amount, price, retail, now);"
    trace = "" if component else """
                if (item.GetType() == typeof(IronIngot))
                    LW.Town.Ask(body, person, item, price, chosen, retail, now);"""
    edit("MarketStop", (post, """int chosen = IronAsk.Choose(body, person, item, price, retail, now);
                current = new StreetOffer(body, person, stop, item, item.Amount, chosen, retail, now, price);""" + trace))
    if component:
        return
    stamp = 'Add("stamp", kind, DateTime.UtcNow.Ticks);'
    head = "int id = body.Serial.Value, decisions;"
    add = "        internal static void Price("
    edit("LWTown",
         (stamp, stamp + """
            if (kind == "opening" || kind == "end")
                Add("ask-mode", kind, IronAsk.Enabled);"""),
         (head, head + """
                if (kind == "opening" || kind == "end")
                    foreach (ExperienceRecord note in person.Memories)
                        if (note.Key == IronAsk.Key)
                            Add("ask-note", id, kind, note.Subject, note.Value, note.SeenUtc, note.ExpiresUtc);"""),
         (add, """        internal static void Ask(ResidentMobile body, ResidentRecord person, Item item,
            int floor, int chosen, int retail, DateTime now)
        {
            ExperienceRecord note = Acquaintance.Find(person, IronAsk.Key, now);
            Add("iron-ask", body.Serial.Value, item.Serial.Value, item.Amount, floor, chosen, retail,
                IronAsk.Reference(person, now), now.Ticks, note == null ? 0 : note.Subject,
                note == null ? 0L : note.SeenUtc);
        }

""" + add))
    meta["probes"]["Town"] = proof["LWTown"][1]
