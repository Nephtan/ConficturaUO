"""Two prepared lawful customers with native starter funds. All edits confined to a disposable copy."""
from pathlib import Path
import re


paths = ("System/Misc/CharacterCreation.cs", "Mobiles/Base/BaseVendor.cs", "LWSlots.cs")


def install(lab, meta):
    folder = lab.stage / lab.SCRIPT
    pins = meta["counterSale"] = {"driver": lab.sha(Path(__file__))}

    def replace(index, pairs):
        f = lab.safe(folder / paths[index])
        before = lab.sha(f)
        txt = f.read_text("utf-8-sig")
        for old, new in pairs:
            lab.require(txt.count(old) == 1, "Native counter anchor drift")
            txt = txt.replace(old, new)
        lab.atomic(f, txt.encode("utf-8-sig"))
        pins[f.stem] = [before, lab.sha(f)]

    anchor = "        private static void AddBackpack(Mobile m)"
    replace(0, [(anchor, """        // No account import or login. Assemble the ordinary native starter pack once.
        internal static PlayerMobile CounterCustomer(string name)
        {
            if (m_Mobile != null)
                throw new InvalidOperationException("Current player creation");
            PlayerMobile actor = new PlayerMobile();
            m_Mobile = actor;
            try
            {
                using (new RegenRates.RatePreview(actor))
                    actor.Player = true;
                ApplyStartingCaps(actor);
                actor.Race = Race.Human;
                actor.Body = 400;
                actor.Name = name;
                actor.Hunger = actor.Thirst = 20;
                AddBackpack(actor);
                actor.InitStats(45, 25, 20);
                return actor;
            }
            finally
            {
                m_Mobile = null;
            }
        }

""" + anchor)])
    a = "                list.Sort(new BuyItemStateComparer());"
    b = "                if (table.Count > 0)\n                {\n                    SendPacksTo(from);"
    c = "        internal void RefreshShop(Mobile from)\n        {"
    d = "                Restock();\n        }\n\n        public virtual void VendorBuy(Mobile from)"
    replace(1, [(a, a+'\n                LW.CounterSale.Retail(this, from, list);'),
                (b, '                LW.CounterSale.Listed(this, from, table);\n'+b),
                (c, c+'\n            LW.CounterSale.Refresh(this, from, "before");'),
                (d, d.replace("Restock();", 'Restock();\n            LW.CounterSale.Refresh(this, from, "after");'))])
    a = "            foreach (Mobile actor in World.Mobiles.Values)"
    replace(2, [(a, "            LW.CounterSale.Identify(create);\n"+a)])
    meta["probes"]["Slots"] = pins["LWSlots"][1]


def collect(lab, boot, folder):
    f = lab.safe(folder / "counter.tsv")
    raw = f.read_text("utf-8-sig", errors="replace").splitlines() if f.exists() else []
    rows = [r for r in raw[:256] if re.fullmatch(
        r"(?:63821|64983)\t(?:state|access|buy|sell|offer|listed|refresh|retail|stop|cut)(?:\t[A-Za-z0-9_-]{1,32}){2,45}", r)]
    boot.update(counter=rows, badCounter=len(raw)-len(rows))
