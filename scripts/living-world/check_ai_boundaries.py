"""Rebuild the M4 hostile expansion decision from the bound C# survey. No game edits."""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
from pathlib import Path

import check_actors as ca


def consumers():
    # Each reader depends on the current shell. Never cache one across a switch.
    table = {}

    def add(group, owner, calls):
        for call in calls.split():
            assert (owner, call) not in table
            table[owner, call] = group

    conf = "Server.Custom.Confictura."
    add("exact-profile", conf+"AITacticalTargeting", "ResolveProfile")
    add("turn-selection", conf+"TurnBasedCombatConfiguration", "ResolveAI")
    add("turn-pulse", conf+"TurnBasedCombatManager", "ProcessAITurn")
    add("wall-rebase", conf+"TurnBasedCombatManager", "RebaseCooldowns")
    add("current-controller", ca.brain, "get_CurrentController")
    add("current-controller", ca.brain+".AITimer", "OnTick")
    add("charm", ca.root+".DeathAdderCharmTarget", "OnTarget")
    add("patrol", "Server.Regions.GuardedRegion", "TryPatrol")
    add("scripted-action", ca.base+"Revenant", "OnThink")
    add("dance-clock", ca.base+"SavageShaman", "BeginSavageDance")
    for owner in ("LoyaltyTimer", "LeaveNowTimer"):
        add("release", ca.base+owner, "OnTick")
    for owner in ("FrankenFighter", "GolemFighter", "Robot"):
        add("release", ca.base+owner, "OnBeforeDeath")
    sf = conf+"Shardfolk."
    add("routine-ownership", sf+"ActorRoutine", "OwnsRoutine")
    add("public-movement", sf+"CivicWalk", "Neighbor")
    add("party-movement", sf+"CompanionFormation", "Approach")
    add("party-movement", sf+"CompanionLife", "Wander")
    add("party-orders", sf+"CompanionParty", "Attack CanDirect Instruct NativeMovement SetStance")
    add("party-focus", sf+"CompanionParty.Focus", "Begin")
    add("effect", sf+"CreatureEffect", ".ctor Complete")
    add("hunt", sf+"HuntChoice", "Nearest")
    add("hunt", sf+"HuntRound", "Allows Start")
    return table


def assignment(row):
    kind, member, owner, caller = (row[k] for k in ("kind", "member", "owner", "caller"))
    if kind == "write" and member == "AI":
        assert row["target"] == ca.root
        return {".ctor": "construction", "OnAfterSpawn": "spawn", "Deserialize": "load",
                "SwitchTactics": "combat-switch", "Target": "summon-target",
                "MakeSlime": "mixture", "OnDoubleClick": "item", "SizeUpCrewMember": "crew"}[caller]
    if (kind == "write" and member in ca.switches) or (kind == "call" and member in ca.mutators):
        assert owner == ca.root and member != "AIObject"
        return "base-lifetime"


def classify(cases, rows, recovery=False):
    profiles = {x["owner"]: x for x in cases}
    readers = consumers()
    if recovery:
        readers["Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone",
                "OnAfterResurrect"] = "revival"
    observed = set()
    labels = Counter()
    hooks = defaultdict(list)
    report = []
    for r in rows:
        owner, caller, member = r["owner"], r["caller"], r["member"]
        category = assignment(r)
        if r["kind"] == "override":
            assert owner in profiles
            category = "override"
            hooks[owner].append(member+"@"+owner)
        if member == "AIObject" and r["kind"] != "declare":
            assert r["kind"] == "read" and r["target"] == ca.root
            observed.add((owner, caller))
            category = "shell-"+readers[owner, caller]
        if category:
            labels[category] += 1
            report.append(dict(scope="site", owner=owner, choice=category, basis=caller+"."+member,
                               location=ca.location(r)))
    assert observed == set(readers)
    assert sum(n for k, n in labels.items() if k.startswith("shell-")) == (49 if recovery else 47)
    assert labels.get("shell-revival", 0) == (2 if recovery else 0)
    assert {k: v for k, v in labels.items() if not k.startswith("shell-") and k != "override"} == {
        "base-lifetime": 22, "construction": 87, "spawn": 8, "load": 2, "combat-switch": 4,
        "summon-target": 2, "mixture": 1, "item": 2, "crew": 1}

    for name, row in profiles.items():
        chain = []
        p = name
        while p in profiles and p != ca.root:
            assert p not in chain
            chain.append(p)
            p = profiles[p]["parent"]
        for check in ca.actions | ca.sensitive | {ca.ranking, "ForcedAI"}:
            inherited = any(check+"@"+k in hooks[k] for k in chain)
            assert inherited == (check in row["flags"].split(",")), (name, check)
        status = row["status"]
        if name in ca.active:
            assert status == "existing/"+ca.active[name] and row["flags"] == "-" and not any(hooks[k] for k in chain)
            choice, reason = "existing-only", status
        elif status == "excluded" or row["group"] != ca.root or row["form"] == "abstract":
            choice, reason = "excluded", row["form"]+"/"+row["group"]
        elif status in ("dedicated-review", "role-study", "unlisted"):
            # Absence of an override does not establish hostility or ordinary encounter semantics.
            choice, reason = "dedicated", ("purpose-and-spawn-unproved" if status == "unlisted" else status)
        else:
            raise AssertionError(name)
        basis = [reason, row["flags"], row["constructorRequests"]]
        basis.extend(h for parent in chain for h in sorted(hooks[parent]))
        report.append(dict(scope="type", owner=name, choice=choice, basis="|".join(basis), location=row["sites"]))
    totals = Counter(r["choice"] for r in report if r["scope"] == "type")
    assert len(profiles) == sum(totals.values()) == 1450 and totals["existing-only"] == 5
    print("Decisions", dict(totals), "new opt-ins 0. Sites", dict(labels))
    return report


def audit(folder, source):
    meta, rows = ca.read(folder/"inv06.json")
    _, before = ca.read(folder/"inv05.json")
    assert meta["source"] == "ed996bd50fd04a26902d612c91330c6532b217fb"
    assert meta["actors"]["sha256"] == "f30066c041d067d8f0333ca43cc6659c58a32585665ced77248295cf8ee65dfe"
    assert [x for x in rows if x["member"] != "OnDamagedBySpell"] == before
    assert Counter(x["kind"] for x in rows if x["member"] == "OnDamagedBySpell") == {
        "declare": 1, "override": 19, "call": 13}
    cases = ca.analyze(meta, rows, source)
    assert sum("OnDamagedBySpell" in r["flags"] for r in cases) == 30
    for tag in ("inv05", "inv06"):
        reference = gzip.decompress((folder/(tag+"-families.tsv.gz")).read_bytes())
        view = [dict(r) for r in cases]
        if tag == "inv05":
            for r in view:
                r["flags"] = ",".join(h for h in r["flags"].split(",") if h != "OnDamagedBySpell") or "-"
        assert reference == gzip.decompress(ca.encode(view))
    result = ca.encode(classify(cases, rows))
    print("Decision table, expanded SHA256", hashlib.sha256(gzip.decompress(result)).hexdigest())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--emit", action="store_true", help="read and write output/lw only")
    parser.add_argument("--source-check", action="store_true")
    args = parser.parse_args()
    folder = Path("output/lw" if args.emit else "docs/living-world/evidence")
    encoded = audit(folder, args.source_check)
    output = folder/"inv06-decisions.tsv.gz"
    if args.emit:
        with output.open("xb") as f:
            f.write(encoded)
    else:
        assert gzip.decompress(output.read_bytes()) == gzip.decompress(encoded)
