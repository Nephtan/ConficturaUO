"""Run just the actual first-lesson and counter size methods with test inputs. No server."""
import os
import re
import sys
from pathlib import Path

import lab
import loot_source
import mage_supply
from check_expedition_turns import member
from umbra import one


def check():
    mage = (loot_source.BASE / "BattleMagic.cs").read_text("utf-8-sig")
    candidate = {"BattleMagic": mage_supply.magic(mage),
                 "Errands": mage_supply.errands(loot_source.candidate()["Errands"])}
    print(loot_source.fingerprints(candidate))
    updated = candidate["BattleMagic"]
    def block(src, first, after):
        start = src.index(first)
        return src[start:src.index(after, start)]

    attack = "\n".join(member(mage.splitlines(), "AttackSpell"))
    magery = lab.root / lab.SCRIPT / "Magic/Magery"
    spells = {41:("EnergyBolt",5), 29:("Lightning",3), 17:("Fireball",2), 11:("Harm",1), 4:("MagicArrow",0)}
    table = (magery / "MagerySpell.cs").read_text("utf-8-sig")
    costs = list(map(int,re.search(r"m_ManaTable = new int\[\] \{ ([\d, ]+) \}", table)[1].split(",")))
    assert "return m_ManaTable[(int)Circle];" in table
    assert "m_Amounts[i] = 1;" in (magery.parent / "Base/SpellInfo.cs").read_text("utf-8-sig")
    items = lab.root / lab.SCRIPT / "Items/Trades/Resources/Reagents"
    assert "get { return 0.1; }" in (items / "BaseReagent.cs").read_text("utf-8-sig")
    for page,(name, circle) in spells.items():
        source, = magery.glob("*/" + name + ".cs")
        text = source.read_text("utf-8-sig")
        reagents = re.findall(r"Reagent\.(\w+)", text)
        assert reagents and len(reagents) == len(set(reagents))
        for kind in reagents:
            item = (items / "Common" / (kind + ".cs")).read_text("utf-8-sig")
            assert ": BaseReagent" in item and "DefaultWeight" not in item
        args = ", ".join("typeof(" + t + ")" for t in reagents)
        site = ("case " + str(page) if page != 4 else "default") + ": return "
        attack = one(attack, site + "new " + name + "Spell(body, null);", site +
                     "new Spell { Cost=" + str(costs[circle]) + ", Reagents=new Type[]{" + args + "} };")
    attack = one(attack, "private static Spell AttackSpell", "internal static Spell AttackSpell")
    selection = "\n".join(member(mage.splitlines(), "Minimum")) + "\n"
    selection += block(updated, "        internal static Type FirstLesson", "        private static BattleMagic Choose")
    selection += re.search(r"        private static readonly int\[\] Preference = [^\n]+", mage)[0]
    errand = candidate["Errands"]
    sizing = block(errand, "        private static int LessonUnits", "        internal static bool Shopping")
    assert "int units = lesson > 0 ? lesson : Math.Min(line.Amount, need);" in errand
    assert "TownTrade.Buy(body, person, site, line, units, reason)" in errand
    fixture = loot_source.source("MageSupplyCheck")
    for label, methods in (("attacks",attack),("selection",selection),("sizing",sizing)):
        fixture = one(fixture, "/*" + label + "*/", methods)
    lab.preflight()
    with lab.exclusive():
        target = lab.safe(lab.stage / "Check.cs")
        target.write_text(fixture, "utf-8-sig", newline="\n")
        compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
        env = lab.environment(lab.stage)
        print("Check.cs", lab.sha(target))
        lab.command([str(compiler), "/nologo", "/platform:x86", "/target:exe", target.name], "compile.log", env)
        lab.command([str(lab.stage / "Check.exe")], "check.log", env)
        print((lab.stage / "check.log").read_text().strip())


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--offline"]
    check()
