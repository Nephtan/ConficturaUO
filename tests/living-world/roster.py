"""Exercise the PowerShell profile switch only in a four-file temporary copy."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "ops/living-world"
PINS = json.loads((TOOL / "manifests/roster.json").read_bytes())


class ProfileTest(unittest.TestCase):
    def test_transition(self):
        (ROOT / "output").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="lw-roster-", dir=ROOT / "output") as work:
            root = Path(work)
            cfg = root / "Data/Shardfolk"
            shutil.copytree(ROOT / "Data/Shardfolk", cfg)
            here = root / "ops/living-world"
            (here / "manifests").mkdir(parents=True)
            shutil.copy(TOOL / "Roster.ps1", here)
            shutil.copy(TOOL / "manifests/roster.json", here / "manifests")
            def invoke(action, ok=True):
                result = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-File",
                                         str(here / "Roster.ps1"), action],
                                        env={k:v for k,v in os.environ.items() if k.upper() != "PSMODULEPATH"},
                                        capture_output=True, timeout=30, cwd=root)
                self.assertEqual(result.returncode == 0, ok, result.stderr[:800])
            def files():
                return {p.name:p.read_bytes() for p in cfg.iterdir()}
            stock = files()
            invoke("Status")
            invoke("Enable400")
            launch = files()
            self.assertEqual({name for name in launch if launch[name] != stock[name]},
                             {k + ".cfg" for k in PINS})
            for k, pins in PINS.items():
                self.assertEqual(hashlib.sha256(launch[k+".cfg"]).hexdigest(), pins["launch"])
            invoke("Enable400")
            self.assertEqual(launch, files())
            invoke("PreparePull")
            self.assertEqual(stock, files())
            path = cfg / "Places.cfg"
            path.write_bytes(launch[path.name])
            invoke("Status", False)
            invoke("Enable400")
            self.assertEqual(launch, files())
            path.write_bytes(launch[path.name]+b"# private\n")
            private = files()
            invoke("PreparePull", False)
            invoke("Enable400", False)
            self.assertEqual(private, files())


if __name__ == "__main__":
    unittest.main()
