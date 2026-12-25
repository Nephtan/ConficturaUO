"""Insert a checked set of passive observers in an archived stage, never in Data."""
from pathlib import Path


def install(lab, meta):
    path = lab.stage / lab.SCRIPT / "Custom/Shardfolk"
    traced = meta["flow"] = {"driver": lab.sha(Path(__file__))}

    def change(name, *ops):
        base = lab.stage / lab.SCRIPT / "Trades/Harvest" if name.startswith("Harvest") else path
        dest = lab.safe(base / (name + ".cs"))
        before = lab.sha(dest)
        text = dest.read_text("utf-8-sig")
        for anchor, first, last in ops:
            lab.require(text.count(anchor) == 1, "Flow anchor drift in " + name + " at " + anchor[:40])
            pad = " " * (len(anchor) - len(anchor.lstrip()))
            text = text.replace(anchor, ((pad + first + "\n") if first else "") +
                                anchor + (("\n" + pad + last) if last else ""))
        lab.atomic(dest, text.encode())
        traced[name] = [before, lab.sha(dest)]

    money = 'LW.Town.Money(body, kind, host, item, quantity, gold, tax, '
    change("ResidentEconomy",
           ("                bool settled = m_Book.Apply(profile, ticket, kind, host, item, quantity, gold, tax,",
            money + '"before");', ""),
           ("                    DateTime.UtcNow.Ticks, apply, spawner);", "",
            money + 'settled ? "after" : "refused");'))
    change("WorkLots", ("                Hunt = spawner == 0 ? null : HuntOrigin.From(spawner) });",
                        "", "LW.Town.Made(body, product, source, cost);"),
           ("                    first.Units = stack.Amount;",
            "LW.Town.Merged(body, first, next, stack, part);", ""))
    change("CraftWork",
           ("                order.System.CreateItem(body, order.Recipe.ItemType, order.Material, order.Tool, order.Recipe);",
            'LW.Town.Project(body, "try", order);', ""),
           ("            Item stock = attempt.Order.Stock;",
            'LW.Town.Project(body, interrupted ? "interrupted" : "end", attempt.Order);', ""))
    change("FieldWork",
           ("            Pending[body].Started = true;", "",
            'LW.Town.Field(body, Pending[body].Tool, Pending[body].Site.Focus, "start");'),
           ("            Pending.Remove(body);\n            if (ResidentRegistry.ActiveProfile(body) != job.Person || !body.Alive || !job.Started ||",
            'LW.Town.Field(body, job.Tool, job.Site.Focus, "stop");', ""),
           ("            ore.OnDoubleClick(body);", 'LW.Town.Consume(body, ore, "ore", "before", ingots);', ""),
           ("                hammer.Invoke(body, furnace);", "",
            'LW.Town.Consume(body, ore, "ore", "after", Ingots(body, person));'))
    change("GatheredCloth",
           ("            Use(body, scissors, bolt);",
            'LW.Town.Consume(body, bolt, "unroll", "before", scissors.Serial.Value);',
            'LW.Town.Consume(body, bolt, "unroll", "after", scissors.Serial.Value);'),
           ("            Use(body, scissors, input);",
            'LW.Town.Consume(body, input, "cut", "before", scissors.Serial.Value);',
            'LW.Town.Consume(body, input, "cut", "after", scissors.Serial.Value);'))
    change("RoadCare",
           ("                    body.Use(cloth);",
            'LW.Town.Consume(body, cloth, "bandage", "before", deficit);', ""),
           ("                        target.Invoke(body, body);", "",
            'LW.Town.Consume(body, cloth, "bandage", "target", deficit);'))
    change("HarvestBank",
           ("            if (m_Current == m_Maximum)\n            {", "int lwBefore = m_Current;", ""),
           ("                m_Current = 0;", "",
            "LW.Town.Deplete(from, amount, lwBefore, m_Current, m_Maximum, m_NextRespawn.Ticks);"))
    change("HarvestSystem",
           ("            double skillBase = from.Skills[def.Skill].Base;", "",
            "int lwUses = from is ResidentMobile ? Server.Custom.Confictura.Shardfolk.WorkGear.Uses(tool) : 0;"),
           ("            OnHarvestFinished(from, tool, def, vein, bank, resource, toHarvest);",
            "LW.Town.Swing(from, tool, lwUses, def.Skill, skillBase, failed, continueLoop, loc);", ""))
    change("StreetOffers",
           ("                if (!m_Book.Direct(customer, buyer.Serial, customer == null ? null : bid == null ? Next(customer) : bid.Ticket,",
            'LW.Town.Direct(buyer, seller, parcel, units, price, "before");', ""),
           ("                if (customer != null)\n                {",
            'LW.Town.Direct(buyer, seller, parcel, units, price, "paid");', ""))
