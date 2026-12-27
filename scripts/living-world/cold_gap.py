"""Prepare historical economic deadlines only in a disposable four-person interval."""
from pathlib import Path
import shutil

TICKS = 10**7
LENGTH = 7201*TICKS
LOCAL = 21600*TICKS


def install(lab, meta, files, bind=False):
    lab.install(meta, "ColdGap")
    proof = meta["coldGap"] = dict(driver=lab.sha(Path(__file__)), logic=meta["probes"]["ColdGap"])
    root = Path(lab.SCRIPT)
    if files is not None:
        files.append(lab.stage / root / "LWColdGap.cs")

    def edit(name, changes):
        key = root / (name + ".cs" if "/" in name or name in ("LWTown", "LWIronInputs")
                      else "Custom/Shardfolk/" + name + ".cs")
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
    if "ironInputs" in meta:
        import iron_inputs
        edit("LWIronInputs", [cutoff("now - Retention")])
        lab.require(meta["coldGap"]["LWIronInputs"] == [iron_inputs.INPUT_LOGIC, iron_inputs.PREPARED_LOGIC],
                    "Changed prepared receipt cutoff")
    edit("MerchantWork", [cutoff("DateTime.UtcNow.AddHours(-1).Ticks", 2)])
    edit("CraftWork", [cutoff("now.AddHours(-2).Ticks", 2)])
    edit("GatheredCloth", [cutoff("now.AddHours(-2).Ticks")])
    edit("Errands", [cutoff("now.AddMinutes(-20).Ticks"), cutoff("now.AddMinutes(-3).Ticks")])
    edit("Mobiles/Base/BaseVendor", [
        ("DateTime.Now - m_LastRestock", "LW.ColdGap.Age(DateTime.Now, m_LastRestock)", 3)])
    edit("Trades/Harvest/HarvestBank", [
        ("DateTime.Now", "LW.ColdGap.OreNow(DateTime.Now)", 2)])
    registry = [
        ("Acquaintance.Prune(profile, DateTime.UtcNow.Ticks);",
         "Acquaintance.Prune(profile, LW.ColdGap.Opening(profile, State.Sequence, State.SavedUtc, DateTime.UtcNow.Ticks));", 1)]
    if bind:
        lab.require(meta["probes"]["Town"] == meta["deferSale"]["LWTown"][-1], "Missing worker choice")
        key = "Server.Engines.Harvest.HarvestBank.OpenOre(State.OreTrial, State.Sequence);"
        registry.append((key, """long gap = Int64.Parse(Environment.GetEnvironmentVariable("LW_RETURN_CUT"));
                if (gap != 0)
                {
                    if (State.Sequence < 3 || State.Sequence > 5 || gap < 0 ||
                        (State.Sequence == 3 ? gap != State.SavedUtc : gap >= State.SavedUtc))
                        throw new System.IO.InvalidDataException("Wrong closed generation.");
                    LW.ColdGap.Begin(gap);
                }
                """ + key, 1))
        stamp = 'Add("defer-mode", kind, DeferredSale.Enabled);'
        note = 'Add("defer-note", id, kind, note.Key, note.Subject, note.Value,\n' + \
            '                                note.SeenUtc, note.ExpiresUtc, note.Fact.Length);'
        edit("LWTown", [
            (stamp, """{
                    """ + stamp + """
                    Add("gap-mode", kind, ColdGap.Cut, ColdGap.Cut == 0 ? 0 : ColdGap.Length);
                }""", 1),
            (note, """{
                            """ + note + """
                            // Never record a private fact, profile key, or receipt id.
                            int marker = note.Fact.LastIndexOf('#'), original;
                            bool same = note.Key == DeferredSale.Expired ?
                                marker > 0 && Int32.TryParse(note.Fact.Substring(marker + 1), out original) &&
                                original > 0 && note.Fact == DeferredSale.Stock(body, person) + "#" + original :
                                note.Value == person.Serial && note.Fact == FieldWork.Occupation(person);
                            Add("defer-match", id, kind, note.Subject, same);
                        }""", 1)])
        meta["probes"]["Town"] = proof["LWTown"][1]
    edit("ResidentRegistry", registry)


def observed(boot, complete):
    if not boot.get("defer") or "prepared" not in boot or "elapsed" in boot:
        return False
    cut = boot["gapCut"]
    if not (cut > LENGTH if boot["prepared"] else cut == 0):
        return False
    expected = [[kind, str(cut), str(LENGTH if cut else 0)] for kind in ("opening","end")]
    modes, last = [], None
    for line in boot.get("town", []):
        v = line.split("\t")
        if last:
            if v[1:5] != ["defer-match", last[2], last[3], last[5]] or v[5:] not in (["True"],["False"]):
                return False
            last = None
        elif v[1] == "defer-match":
            return False
        elif v[1] == "defer-note":
            last = v
        elif v[1] == "gap-mode":
            modes.append(v[2:])
    return modes == (expected if complete else expected[:len(modes)]) and (not complete or not last)


def cut_for(boot):
    if "prepared" not in boot:
        assert "gapCut" not in boot
        return 0
    assert observed(boot, "oreWitness" in boot)
    return boot["gapCut"]


def validate(meta):
    from work_window import elapsed, opportunity
    from work_pair import policy
    assert policy(meta["args"]) == "prepared"
    hold = meta["window"]
    assert hold["samples"] == [] and opportunity(meta["boots"][:3]) == hold["basis"]
    saved, anchor = meta["boots"][2]["book"]["saved"], hold["anchor"]
    assert saved <= anchor[0] <= saved+90*TICKS
    enabled = hold["basis"]["eligible"]
    arms = meta["workPair"]["arms"]
    assert [a["name"] for a in arms] in (["control"], ["control", "prepared"])
    prepared = hold.get("prepared")
    if prepared is not None:
        assert enabled and "end" in arms[0] and prepared["cut"] == saved and prepared["ticks"] == LENGTH
        assert 960000 <= elapsed(anchor, prepared["ready"]) <= 1600000
    elif len(arms) > 1 or meta["success"] and enabled:
        raise AssertionError("No controlled interval")
    for arm in arms:
        changed = arm["name"] == "prepared"
        for j, i in enumerate(arm["indices"]):
            if i >= len(meta["boots"]):
                assert not meta["success"]
                break
            b = meta["boots"][i]
            assert cut_for(b) == (saved if changed else 0)
            if j or not b.get("book"):
                assert j or not meta["success"]
                continue
            opening, = [int(v.split("\t")[-1]) for v in b["town"] if "\tstamp\topening\t" in v]
            if changed:
                assert prepared["ready"][0] <= opening <= prepared["ready"][0]+180*TICKS
                assert opening < hold["basis"]["firstRelease"] <= saved+7200*TICKS < opening+LENGTH
            else:
                assert saved < opening < saved+180*TICKS
                assert not enabled or opening < hold["basis"]["firstRelease"]
    return enabled


def prepare(lab, meta, origin, used):
    from work_window import closed_control, snapshot, verified_parent
    hold = closed_control(meta)
    assert "prepared" not in hold and len(meta["boots"]) == 6 and validate(meta)
    lab.require(not lab.safe(lab.stage / "halt-window").exists(), "Requested pause")
    lab.headroom()
    lab.space()
    lab.continuation_room(used)
    verified_parent(lab, meta, origin)
    lab.require(lab.sha(Path(__file__)) == meta["coldGap"]["driver"] and
                lab.sha(lab.here / "lab.py") == meta["runner"] and
                lab.sha(lab.here / "work_pair.py") == meta["workPair"]["driver"], "Changed return harness")
    hold["prepared"] = dict(cut=meta["boots"][2]["book"]["saved"], ticks=LENGTH, ready=snapshot(lab))
    assert validate(meta)
    print("One prepared economic interval at verified G3. No elapsed or offline work credit.", flush=True)
    return hold["prepared"]["cut"]
