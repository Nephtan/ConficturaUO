"""Pass through the ordinary career decisions. No remote stock, service actions or utterances."""
from pathlib import Path


def install(lab, meta, edit, one, section):
    scripts = lab.stage / lab.SCRIPT
    folder = scripts / "Custom/Shardfolk"
    parent = meta["journey"]
    info = parent["careers"] = dict(driver=lab.sha(Path(__file__)), prior={})

    def patch(path, transform):
        if path.stem in parent:
            info["prior"][path.stem] = parent[path.stem]
        edit(path, transform)

    def gates(source, start, end, checks, page="-1"):
        def observe(part):
            for name, expr in checks:
                part = one(part, expr, 'LW.Town.Career(body, "' + name + '", ' + page + ', ' + expr + ')')
            return part
        return section(source, start, end, observe)

    def town(source):
        source = one(source, 'person.Request == "lw-3" && person.Job == "Adventurer"',
                     'person.Request == "lw-2" && person.Job == "Mage"')
        identity = "                int id = body.Serial.Value, decisions;"
        source = one(source, identity, identity + '\n                if (!Cohort.Contains(id)) Cohort.Add(id);')
        anchor = "        private static int Traveler;"
        source = one(source, anchor, """        private static readonly List<int> Cohort = new List<int>();

        internal static bool Career(ResidentMobile actor, string stage, int operand, bool result)
        {
            if (actor != null && !finished && Cohort.Contains(actor.Serial.Value))
                Add("career", actor.Serial.Value, stage, operand, result);
            return result;
        }

        private static void Talk(ResidentMobile from, ResidentMobile to, string ignored)
        {
            if (!finished && from != null && to != null && Cohort.Contains(from.Serial.Value) && Cohort.Contains(to.Serial.Value))
                Add("career", from.Serial.Value, "spoken", to.Serial.Value, true);
        }

""" + anchor)
        for op, spaces in (("+", 12), ("-", 16)):
            subscribe = "DailyLife.Observed " + op + "= Notice;"
            source = one(source, subscribe, subscribe + "\n" + " "*spaces + "Neighborhood.Spoken " + op + "= Talk;")
        return source

    def magic(source):
        source = gates(source, "private static bool Prepared(", "private static int Minimum(", [
            ("pageMana", "body.Mana - spell.ScaleMana(spell.GetMana()) < (body.ManaMax + 4) / 5"),
            ("pageReagent", "body.Backpack.GetAmount(type) < 1")], "page")
        source = gates(source, "private static BattleMagic Choose(", "internal static bool ReadyForHunt(", [
            ("pageKnown", "book.HasSpell(page)"), ("pageSkill", "body.Skills.Magery.Value < Minimum(page)"),
            ("pageReady", "Prepared(body, book, spell, page)")], "page")
        return gates(source, "private static BattleMagic Choose(", "internal static bool ReadyForHunt(", [
            ("noBook", "book == null")])

    def learning(source):
        return gates(source, "internal static bool Learn(", "private static bool Ready(", [
            ("learned", "book.OnDragDrop(body, scroll) && scroll.Deleted && book.HasSpell(Numbers[i])")], "Numbers[i]")

    def alms(source):
        source = gates(source, "internal static bool AskForAlms(", "internal static bool FinishAlms(", [
            ("notSocial", 'person.Job != "Socialite"'), ("askOwns", "ActorRoutine.OwnsStep(body)"),
            ("attemptRemembered", "Acquaintance.Find(person, Alms, now) != null"),
            ("askTime", "HasTime(person, now)"), ("askFree", "FreeToGreet(body, now)"),
            ("askHost", "MayAsk(body, person, host)"),
            ("askDelayed", "body.NextSkillTime > TurnBasedCombatBridge.GetTime(body)"),
            ("askSkill", "body.UseSkill(SkillName.Begging)")])
        for line, tag in (('attempt.Fact = "Interrupted";', "almsPending"), ('attempt.Fact = "Attempted";', "almsAttempt"),
                          ("attempt.Value = amount;", "almsReceived")):
            value = "amount" if tag == "almsReceived" else "-1"
            pad = " "* (16 if tag == "almsReceived" else 12)
            source = one(source, line, line + '\n' + pad + 'LW.Town.Career(body, "' + tag + '", ' + value + ', true);')
        return source

    def begging(source):
        # Capture the result of each existing call. Do not sample another skill or query the donor again.
        stage = "                    ResidentMobile resident = m_From as ResidentMobile;"
        at = source.rindex(stage)
        part = source[at:]
        for name, test in (("almsKarmaRejected", "m_From.Karma < 0 && badKarmaChance > Utility.RandomDouble()"),
                           ("almsSkill", "m_From.CheckTargetSkill(SkillName.Begging, m_Target, 0.0, 125.0)"),
                           ("almsPacked", "m_From.AddToBackpack(gold)")):
            number = "consumed" if name == "almsPacked" else "-1"
            part = one(part, test, 'LW.Town.Career(resident, "' + name + '", ' + number + ', ' + test + ')')
        line = "                            int consumed = theirPack.ConsumeUpTo(typeof(Gold), toConsume);"
        part = one(part, line, line + '\n                            LW.Town.Career(resident, "almsDebit", consumed, consumed > 0);')
        return source[:at] + part

    def merchant(source):
        source = gates(source, "internal static bool Browse(", "internal static bool Accepts(", [
            ("stallSuitable", "Suitable(body, person, site, site.Entity as PlayerVendor)"),
            ("stallBudget", "Limit(body, person) <= 0")])
        return gates(source, "private static VendorItem Choose(", "internal static bool CheaperBow(", [
            ("stallValid", "Suitable(body, person, site, shop)"), ("stallPresent", "AtCounter(body, site)"),
            ("stallLimit", "ceiling <= 0"), ("stallNoBuyer", "buyers.Count == 0"),
            ("stallWanted", "Wanted(shop, offer, ceiling, person, tool)"), ("stallRoom", "ResidentEconomy.CanCarry(body, item)"),
            ("stallBetter", "savings > score")])

    def music(source):
        return gates(source, "internal static string Shop(", "return Learned;", [
            ("songMissing", "missing == null"), ("songReady", "ResidentEconomy.Ready(body, person)"),
            ("songNoLine", "line == null"), ("songNoGoods", "TownTrade.Buy(body, person, site, line, 1, Deal.Purchase) == null"),
            ("songPrepared", "Prepare(body, person)")])

    patch(scripts / "LWTown.cs", town)
    meta["probes"]["Town"] = parent["LWTown"][1]
    patch(folder / "HuntingTrip.cs", lambda text: one(text, "return BattleMagic.ReadyForHunt(body, person);",
          'return LW.Town.Gate(body, "mageReady", BattleMagic.ReadyForHunt(body, person));'))
    patch(folder / "BattleMagic.cs", magic)
    patch(folder / "MageCare.cs", learning)
    patch(folder / "MerchantWork.cs", merchant)
    patch(folder / "Neighborhood.cs", alms)
    patch(scripts / "System/Skills/Begging.cs", begging)
    patch(folder / "ResidentMusic.cs", music)
