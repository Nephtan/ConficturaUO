"""Build the isolated hunter candidate from the current scripts and verified M3 banking path."""
from hashlib import sha256
from pathlib import Path

from umbra import one

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "Data/Scripts/Custom/Shardfolk"
NAMES = ("HuntLoot", "WorkLots", "WorkRoute", "Errands", "Outfitter", "MageCare")


def source(name):
    return (HERE / (name + ".cs.txt")).read_text("utf-8-sig")


def cash():
    text = source("ExpeditionCash")
    text = text[text.index("using System;"):]
    text = one(text, "            LW.VisitDisplay.Exchange(ticket, pay, original, change, before, pack.GetAmount(typeof(Gold)));\n", "")
    text = one(text, "            return t == typeof(DDCopper) ? 10 : t == typeof(DDSilver) ? 5 : 0;",
               """            if (t == typeof(DDCopper) || t == typeof(DDSilver))
                return t == typeof(DDCopper) ? 10 : 5;
            return t == typeof(DDXormite) || t == typeof(DDJewels) || t == typeof(DDGemstones) ||
                t == typeof(DDGoldNuggets) ? 1 : 0;
        }

        private static int Value(Item item)
        {
            Type t = item.GetType();
            return t == typeof(DDXormite) ? 3 : t == typeof(DDJewels) || t == typeof(DDGemstones) ? 2 : 1;""")
    text = one(text, "                int gold = coins.Amount / Rate(coins);\n                int units = gold * Rate(coins);",
               """                int units = coins.Amount - coins.Amount % Rate(coins);
                int gold = units / Rate(coins) * Value(coins);
                if (gold > 60000)
                    continue;""")
    text = one(text, "if (Money(body, person, lot) != coins", "if (!person.Lots.Contains(lot) || Money(body, person, lot) != coins")
    return text


def loot(text):
    text = one(text, "        private int m_Index;\n", "")
    text = one(text, """            return item != null && !item.Deleted && item.Parent == m_Remains && item.Movable && item.Visible &&
                item.HeldBy == null && item.GetBounce() == null && item.Spawner == null &&
                !item.QuestItem && !item.Insured && item.BlessedFor == null && item.LootType == LootType.Regular &&
                !item.IsSecure && !item.IsLockedDown && item.Amount > 0 && item.Amount <= 60000 &&
                (item.GetType() == typeof(Gold) || Gem(item.GetType()));""",
               """            return item != null && item.Parent == m_Remains && HuntGoods.Plain(m_Actor, m_Profile, item) &&
                m_Actor.CanSee(item);
        }

        private Stack Choose()
        {
            WorkLots.Reconcile(m_Actor, m_Profile);
            HuntGoods goods = new HuntGoods(m_Actor, m_Profile);
            Stack best = null;
            int priority = 0;
            foreach (Stack stack in m_Stacks)
            {
                Item item = stack.Item;
                if (!Ordinary(item) || item.Amount != stack.Amount ||
                    (item.GetType() != typeof(Gold) && m_Profile.Lots.Count >= WorkLots.Limit) ||
                    !ResidentEconomy.CanCarry(m_Actor, item))
                    continue;
                m_Lifting = item;
                try
                {
                    if (m_Remains.IsCriminalAction(m_Actor) || !m_Remains.CanLoot(m_Actor, item))
                        continue;
                    int rank = goods.Rank(item, m_Remains);
                    if (rank > priority)
                    {
                        priority = rank;
                        best = stack;
                    }
                }
                finally
                {
                    m_Lifting = null;
                }
            }
            if (best != null)
                m_Stacks.Remove(best);
            return best;""")
    text = one(text, "if (m_Index == m_Stacks.Count)", "if (m_Stacks.Count == 0)")
    text = one(text, "            Stack stack = m_Stacks[m_Index++];",
               """            Stack stack = Choose();
            if (stack == null)
                return null;""")
    text = one(text, 'return "left-gem";', 'return "left-item";')
    return one(text, "                ResidentStats.Add(ResidentEvent.Gems, stack.Amount);",
               """                if (ExpeditionCash.Rate(item) != 0)
                    return "coins";
                if (!Gem(item.GetType()))
                    return "goods";
                ResidentStats.Add(ResidentEvent.Gems, stack.Amount);""")


def lots(text):
    text = one(text, "!Held(body, lot) && Stored(body, person, lot) == null &&",
               "!Held(body, lot) && !HuntGoods.Worn(body, lot) &&\n                Stored(body, person, lot) == null &&")
    text = one(text, "return item != null && !item.Deleted && units > 0 && units <= item.Amount;",
               "return item != null && !item.Deleted && ExpeditionCash.Rate(item) == 0 && units > 0 && units <= item.Amount;")
    text = one(text, "(!forSale || SaleQuantity(item, item.Amount))",
               """(!forSale || SaleQuantity(item, item.Amount) &&
                        (lot.Source != "Spoils" || !HuntGoods.Personal(person, item)))""")
    return one(text, 'return lot.Source == "Spoils" && (person.Job == "Adventurer" || person.Job == "Mage");',
               """return lot.Source == "Spoils" && (person.Job == "Adventurer" || person.Job == "Mage") &&
                !HuntGoods.Personal(person, item);""")


def outfit(text):
    anchor = "        internal static bool Fits(ResidentMobile body, ResidentRecord person, BaseArmor item)\n        {"
    text = one(text, anchor, anchor + """
            return Fits(body, person, item, null);
        }

        internal static bool Fits(ResidentMobile body, ResidentRecord person, BaseArmor item, Corpse source)
        {""")
    text = one(text, "(item.Parent != null && item.Parent != body.Backpack)",
               "(item.Parent != null && item.Parent != body.Backpack && item.Parent != source)")
    for arg in ("1", "item.PileWeight"):
        text = one(text, "item.Parent == null ? " + arg + " : 0",
                   "item.Parent != body.Backpack ? " + arg + " : 0")
    text = one(text, '                if (row.Kind != "Purchase")',
               '                if (row.Kind != "Purchase" || person.Lots.Exists(l => l.Serial == row.Item && l.Source == "Spoils"))')
    return one(text, """                if (piece != null && piece.Parent == body.Backpack && Change(body, person, piece))
                    return true;
            }
            return false;""", """                if (piece != null && piece.Parent == body.Backpack && Change(body, person, piece))
                    return true;
            }
            return HuntGoods.Use(body, person);""")


def studies(text):
    anchor = "        internal static bool Learn(ResidentMobile body, ResidentRecord person)"
    return one(text, anchor, """        internal static bool StudyPage(Type kind)
        {
            return Array.IndexOf(Pages, kind) >= 0;
        }

        internal static bool StudyFind(ResidentMobile body, SpellScroll scroll)
        {
            int i = Array.IndexOf(Pages, scroll.GetType());
            Spellbook book = Book(body);
            return i >= 0 && book != null && scroll.Amount == 1 && scroll.SpellID == Numbers[i] &&
                !book.HasSpell(Numbers[i]) && body.Backpack.GetAmount(scroll.GetType()) == 0;
        }

""" + anchor)


def candidate(base=BASE):
    data = {name:(base / (name + ".cs")).read_text("utf-8-sig") for name in NAMES}
    data.update(HuntLoot=loot(data["HuntLoot"]), WorkLots=lots(data["WorkLots"]),
                Outfitter=outfit(data["Outfitter"]), MageCare=studies(data["MageCare"]),
                HuntGoods=source("HuntGoods"), ExpeditionCash=cash())
    due = "(parcel == null || HomeShop.CashTarget(body, person) > 0) && TownTrade.BankDue(body, person)"
    data["WorkRoute"] = one(data["WorkRoute"], due, "(ExpeditionCash.Due(body, person) || (" + due + "))")
    anchor = "        internal static bool IsReagent(Type type)"
    errands = one(data["Errands"], anchor, """        internal static bool FoodKind(Type type)
        {
            return Array.IndexOf(Fare, type) >= 0;
        }

""" + anchor)
    data["Errands"] = one(errands, "                if (!TownTrade.Bank(body, person, site))",
                           """                int exchanged = ExpeditionCash.Exchange(body, person, site);
                bool movedMoney = TownTrade.Bank(body, person, site);
                if (exchanged > 0)
                    return "I exchanged valuables at the bank.";
                if (!movedMoney)""")
    return data


def fingerprints(data):
    return {k:sha256(v.encode("utf-8")).hexdigest() for k,v in data.items()}


def compile_inputs(lab, files):
    for name, code in candidate().items():
        src = BASE / (name + ".cs")
        dest = lab.safe(lab.stage / src.name)
        dest.write_text(code, encoding="utf-8-sig", newline="\n")
        if name in NAMES:
            files[files.index(src)] = dest
        else:
            lab.require(not src.exists(), "Unexpected hunt source")
            files.append(dest)


if __name__ == "__main__":
    for key, digest in fingerprints(candidate()).items():
        print(key, digest)
