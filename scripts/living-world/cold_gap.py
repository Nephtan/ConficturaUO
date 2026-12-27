"""Prepare historical economic deadlines only in a disposable four-person interval."""
from pathlib import Path
import shutil


def install(lab, meta, files):
    lab.install(meta, "ColdGap")
    proof = meta["coldGap"] = dict(driver=lab.sha(Path(__file__)), logic=meta["probes"]["ColdGap"])
    root = Path(lab.SCRIPT)
    if files is not None:
        files.append(lab.stage / root / "LWColdGap.cs")

    def edit(name, changes):
        key = root / (name + ".cs" if "/" in name else "Custom/Shardfolk/" + name + ".cs")
        path = lab.safe(lab.stage / key)
        if files is not None and not path.exists():
            original = lab.root / key
            path.parent.mkdir(parents=True, exist_ok=True)
            lab.require(files.count(original) == 1, "Clock control input")
            shutil.copyfile(original, path)
            files[files.index(original)] = path
        before = lab.sha(path)
        body = path.read_text("utf-8-sig")
        for prefix, replacement, count in changes:
            lab.require(body.count(prefix) == count, "Clock anchor " + name + " " + prefix)
            body = body.replace(prefix, replacement)
        lab.atomic(path, body.encode())
        proof[path.stem] = [before, lab.sha(path)]

    def cutoff(text, count=1):
        return text, "LW.ColdGap.Cutoff(" + text + ")", count

    edit("TradeBook", [cutoff("now - Retention", 4), cutoff("now - Hour", 2)])
    edit("CraftWork", [cutoff("now.AddHours(-2).Ticks", 2)])
    edit("GatheredCloth", [cutoff("now.AddHours(-2).Ticks")])
    edit("Errands", [cutoff("now.AddMinutes(-20).Ticks"), cutoff("now.AddMinutes(-3).Ticks")])
    edit("Mobiles/Base/BaseVendor", [
        ("DateTime.Now - m_LastRestock", "LW.ColdGap.Age(DateTime.Now, m_LastRestock)", 3)])
    edit("Trades/Harvest/HarvestBank", [
        ("DateTime.Now", "LW.ColdGap.OreNow(DateTime.Now)", 2)])
    edit("ResidentRegistry", [
        ("Acquaintance.Prune(profile, DateTime.UtcNow.Ticks);",
         "Acquaintance.Prune(profile, LW.ColdGap.Opening(profile, State.Sequence, State.SavedUtc, DateTime.UtcNow.Ticks));", 1)])
