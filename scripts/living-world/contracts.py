"""Pinned historical recruitment cases, staged only in the empty local shard."""
from pathlib import Path
import re

pin = "799f290167a22b6155f24e346c16bbed298f098c535324865b3de3b71d3371c3"
repeat = """
                // Invoke the same handler with a stale request while the first hire is still deployed.
                int balance = Charges(item);
                item.OnDoubleClick(P);
                int copies = 0;
                foreach (Mobile candidate in World.Mobiles.Values)
                {
                    BaseCreature body = candidate as BaseCreature;
                    if (body != null && !body.Deleted && body.ControlMaster == P && body != saddle)
                        ++copies;
                }
                Log("repeat", index, test, item.Visible, item.Deleted, balance, Charges(item),
                    pet.Serial.Value, Link(item), pet.Deleted, pet.ControlMaster == P, copies,
                    P.Followers, P.AllFollowers.Count, Horses(), pet.Controlled, pet.AIObject != null);
"""


def install(lab, meta):
    src = lab.research / "Lab/ContractTrial.cs"
    dest = lab.safe(lab.stage / lab.SCRIPT / "LWContracts.cs")
    lab.require(src.resolve() == src and lab.sha(src) == pin and not dest.exists(), "Recruitment source")
    body = src.read_text("utf-8-sig")
    lab.require(body.count("_lab/contract.tsv") == body.count("                Gold cargo=null;") == 1,
                "Recruitment fixture changed")
    text = body.replace("_lab/contract.tsv", "_lw/contract.tsv")
    text = text.replace("                Gold cargo=null;", repeat + "                Gold cargo=null;")
    lab.atomic(dest, text.encode())
    meta["probes"].update(Contracts=lab.sha(dest), recruitment=pin, adapter=lab.sha(Path(__file__)))


def collect(lab, event, folder):
    path = lab.safe(folder / "contract.tsv")
    if not path.exists():
        return
    lines = path.read_text("utf-8-sig").splitlines()
    keep = [s for s in lines if re.fullmatch(
        r"(use|release|ride|walk|repeat|outside|rest|done)(?:\t[-a-zA-Z0-9_]+){1,22}", s)]
    event["contracts"] = keep
    lab.require(len(keep) == len(lines) and 0 < len(keep) < 200 and keep[-1] == "done\t0",
                "Incomplete sterile contracts")
