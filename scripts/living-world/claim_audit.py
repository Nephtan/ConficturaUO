"""Observe all admissions and leases at small scale. Keep both raw queue stops intact."""
from pathlib import Path
import re


def install(lab, meta):
    lab.install(meta, "ClaimAudit")
    staged = lab.stage / lab.SCRIPT
    dest = lab.safe(staged / "Custom/Shardfolk/StandingSpots.cs")
    text = dest.read_text("utf-8-sig")
    for name, verb in (("resident", "release"), ("body", "expire")):
        source = "                Claims.Remove("+name+");"
        lab.require(text.count(source) == 1, "Lease removal site")
        text = text.replace(source, '                if (Claims.Remove('+name+'))\n'
                            '                    LW.ClaimAudit.Edge('+name+', "'+verb+'", Claims.Count);')
    for anchor, code in (
            ("            Claims[actor].Position = point;",
             '            Lease redirected = Claims[actor];\n'
             '            LW.ClaimAudit.Redirect(actor, Claims.Count, redirected.Until, redirected.Map,\n'
             '                redirected.Position, redirected.Epoch, previous);'),
            ("            current.Until = now + TimeSpan.FromSeconds(15);",
             '            LW.ClaimAudit.Set(actor, "renew", Claims.Count, current.Until, current.Map, '
             'current.Position, current.Epoch);'),
            ("                Until = now + TimeSpan.FromSeconds(15) };",
             '            LW.ClaimAudit.Set(actor, "claim", Claims.Count, Claims[actor].Until, facet, chosen, profile.IntentEpoch);'),
            ("        internal static int Count { get { return Claims.Count; } }", """
        internal static void Inventory(int number)
        {
            foreach (KeyValuePair<ResidentMobile, Lease> pair in Claims)
            {
                Lease lease = pair.Value;
                LW.ClaimAudit.Read(number, pair.Key, lease.Until, lease.Map, lease.Position, lease.Epoch);
            }
            LW.ClaimAudit.Flush(number, Claims.Count);
        }""")):
        lab.require(text.count(anchor) == 1, "Lease observation site")
        text = text.replace(anchor, anchor+"\n"+code)
    lab.atomic(dest, text.encode())
    scale = lab.safe(staged / "LWScale.cs")
    body = scale.read_bytes()
    anchor = b"reserved = StandingSpots.Count;"
    lab.require(body.count(anchor) == 1, "Scale inventory site")
    lab.atomic(scale, body.replace(anchor, anchor + b"\n            StandingSpots.Inventory(number);"))
    meta["probes"].update(Scale=lab.sha(scale), claimSites=lab.sha(dest), claimDriver=lab.sha(Path(__file__)))


def collect(lab, event, folder):
    path = lab.safe(folder / "claims.tsv")
    if path.is_file():
        lines = path.read_text("utf-8-sig").splitlines()
        lab.require(0 < len(lines) <= 8000 and all(re.fullmatch(
            r"(claim|renew|redirect|release|expire|arrived|poll|held)(\t(-?\d+|True|False)){3,19}", s) for s in lines),
            "Scale claim capture")
        event["claims"] = lines
