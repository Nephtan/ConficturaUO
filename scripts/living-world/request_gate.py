"""Compare the pinned H47 candidate in a disposable four-person world. No previous sessions."""
from pathlib import Path
import re


pin = "55af741cd9b3cbb6a20ee1c08a399e57956174b70f9551e58b17da5cc38c06c7"


def previous(path):
    # Only exact, digest-pinned source hunks. Never execute previous lab tooling.
    pieces = {}
    chunks = None
    for line in path.read_text("utf-8-sig").splitlines():
        if line.startswith("--- "):
            key = line.split("/")[-1]
            assert key in ("DailyLife.cs", "Errands.cs", "MarketStop.cs", "MarketTravel.cs") and key not in pieces
            chunks = pieces[key] = []
        elif line.startswith("+++ "):
            assert line == "+++ b/Data/Scripts/Custom/Shardfolk/" + key
        elif line.startswith("@@ "):
            match = re.fullmatch(r"@@ -\d+,(\d+) \+\d+,(\d+) @@", line)
            chunks.append(([], [], *map(int, match.groups())))
        else:
            assert line[0] in " +-"
            if line[0] != "+":
                chunks[-1][0].append(line[1:])
            if line[0] != "-":
                chunks[-1][1].append(line[1:])
    assert len(pieces) == 4
    return pieces


def install(lab, meta):
    path = lab.research / "Evidence/06/h47.patch"
    lab.require(path.resolve() == path and lab.sha(path) == pin, "Different H47 source")
    trace = meta["choices"] = dict(driver=lab.sha(Path(__file__)), reference=pin, policy="care")
    src = lab.stage / lab.SCRIPT
    shard = src / "Custom/Shardfolk"

    def write(dest, changes):
        dest = lab.safe(dest)
        before = lab.sha(dest)
        body = dest.read_text("utf-8-sig")
        for anchor, code in changes:
            lab.require(body.count(anchor) == 1, "H47 source mismatch in " + dest.name + " " + anchor[:80])
            body = body.replace(anchor, code)
        lab.atomic(dest, body.encode())
        trace[dest.name] = [before, lab.sha(dest)]

    for key, hunks in previous(path).items():
        changes = []
        for old, updated, n, m in hunks:
            lab.require(len(old) == n and len(updated) == m, "Invalid H47 hunk")
            changes.append(("\n".join(old), "\n".join(updated)))
        if key == "DailyLife.cs":
            # Select the original guard in the control. No additional search or price query in either case.
            a = "            bool checkedSupply = false;\n            if (canAttend && profile.Job == \"Adventurer\""
            changes.append((a, """            bool checkedSupply = !LW.Town.RequestGate && canAttend &&
                (trip.Choice > 0 || trip.Visits > 0 ||
                (trip.Work == WorkRoute.Need.Supplies && trip.Scan != null && trip.Scan.Finished));
            if (canAttend && profile.Job == "Adventurer" && !trip.AskedAboutDressings)
                LW.Town.Opportunity(body, trip.Choice, trip.Visits, trip.Work.ToString(),
                    trip.Scan == null ? -1 : trip.Scan.Finished ? 1 : 0, trip.DressingShops != null);
            if (LW.Town.RequestGate && canAttend && profile.Job == "Adventurer" """.rstrip()))
            a = "            ResidentEconomy.PublicOffer offer = ResidentEconomy.Destination(body, profile, now, counter, available, bandagesOnly);"
            changes.append((a, a + """
            if (bandagesOnly)
                Notice(body, "check-bandages", "public|" + (offer == null ? 0 : offer.Trader.Value));"""))
            a = "trip.Inquiry != null || trip.Delivery != null || trip.Dressings != null)\n                return false;\n            trip.CheckOffersAfter = now.AddSeconds(15);"
            changes.append((a, """trip.Inquiry != null || trip.Delivery != null || trip.Dressings != null)
            {
                if (bandagesOnly)
                    Notice(body, "check-bandages", "busy");
                return false;
            }
            trip.CheckOffersAfter = now.AddSeconds(15);"""))
        if key == "MarketTravel.cs":
            a = "            if (Offers.Count == 0 || person == null || (!needsTool && !inputs && person.Job != \"Adventurer\" &&"
            changes.append((a, """            if (bandagesOnly)
                DailyLife.Notice(body, "check-bandages", "board|" + Offers.Count);
""" + a))
            a = "            return best;\n        }\n\n        // Confirm the same notice in person."
            changes.append((a, """            if (bandagesOnly)
                DailyLife.Notice(body, "check-bandages", "scanned");
""" + a))
        if key == "Errands.cs":
            a = "            return line != null && line.Type == typeof(Bandage);"
            changes.append((a, """            DailyLife.Notice(body, "check-bandages", "examined|" + shop.Serial.Value +
                "|" + (line != null && line.Type == typeof(Bandage) ? units : 0));
""" + a))
        write(shard / key, changes)

    # Keep the existing heal context, payment and effect authoritative.
    a = "                    body.Use(cloth);"
    b = "                        target.Invoke(body, body);"
    write(shard / "RoadCare.cs", [
        (a, '                    LW.Town.Care(body, "try", cloth);\n' + a),
        (b, b + '\n                        LW.Town.Care(body, "invoked", cloth);')])
    reg = "                context.m_Registered = true;"
    done = "            if (!IsCurrent || m_TurnBasedSuspended)\n                return;\n\n            StopHeal();"
    effect = "                    m_Patient.Heal((int)toHeal, m_Healer, false);"
    write(src / "Items/Trades/Misc/Bandage.cs", [
        (reg, reg + '\n                if (healer == patient) LW.Town.Care(healer, "registered", null);'),
        (done, done + '\n            if (m_Healer == m_Patient) LW.Town.Care(m_Healer, "completion", null);'),
        (effect, '                    if (m_Healer == m_Patient) LW.Town.Care(m_Healer, "before", null);\n' +
         effect + '\n                    if (m_Healer == m_Patient) LW.Town.Care(m_Healer, "after", null);')])
