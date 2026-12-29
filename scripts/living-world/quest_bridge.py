"""One registered upgrade with an unbound old quarry, a new exact owner and two native clocks."""
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

import estate_bridge as bridge
from estate_bridge import OLD, NEW, TREE
from umbra import one

ARGS = ["lw379","--world","empty","--cpu","six","--probe","QuestBridge","--seconds","8","--cold","--periods","2"]
REGISTRIES = {OLD:"3669fbe1b4f008b6a81da74034803d1782b8143e8df93fa270fd99b1b83c9386",
              NEW:"9ac4975e2e0b9165a280fd5983ecbb4f50cabfcd9690aefb4cd90a24b87e87f7"}


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == TREE
                and lab.git("rev-parse",NEW+":Data") == TREE and not receipt.exists()
                and all(re.fullmatch("[a-f0-9]{64}", pin) for pin in REGISTRIES.values())
                and not lab.git("status","--porcelain"), "Only registered quest recovery")


def install(lab, meta):
    bridge.install(lab,meta)
    path = lab.safe(lab.stage/lab.SCRIPT/"System/Regions/Spawning/SpawnEntry.cs")
    original = lab.sha(path)
    src = path.read_text("utf-8-sig")
    for mode, anchor in (("true","writer.WriteDeltaTime((DateTime)m_NextSpawn);"),
                         ("false","m_NextSpawn = reader.ReadDeltaTime();")):
        src = one(src,anchor,"long prior = DateTime.Now.Ticks;\n                "+anchor+
                  "\n                LW.QuestBridge.Change(m_ID, "+mode+", prior, m_NextSpawn.Ticks);")
    anchor = "            int amount = Math.Max((m_Max - m_SpawnedObjects.Count) / 3, 1);"
    src = one(src,anchor,"            int oldCount = m_SpawnedObjects.Count;\n"+anchor)
    anchor = "            CheckTimer();\n        }\n\n        public void DeleteSpawnedObjects()"
    src = one(src,anchor,"            LW.QuestBridge.Fired(m_ID, m_SpawnedObjects.Count - oldCount);\n"+anchor)
    lab.atomic(path,src.encode())
    meta["questInputs"] = dict(driver=lab.sha(Path(__file__)), checker=lab.sha(lab.here/"check_quest_bridge.py"),
                               entry=[original,lab.sha(path)],regions=lab.sha(lab.safe(lab.stage/"Data/System/XML/Regions.xml")))


def series(lab, args, meta, used):
    import check_quest_bridge as check

    def cut(meta, i):
        if i in (1,2,3):
            b = meta["candidate"]["boots"][-1]
            archive = lab.safe(lab.stage/"ShardfolkState")
            key = lab.safe(archive/"HEAD").read_text("utf-8-sig").split()[0]
            file = lab.safe(archive/key/"profiles.xml")
            assert lab.sha(file) == b["image"][file.relative_to(lab.stage).as_posix()]
            root = ElementTree.fromstring(file.read_bytes())
            assert root.find("Villains") is not None and len(root.find("People")) == 0
            b["stored"] = [[int(r.findtext(k)) for k in ("Version","Owner","Book","Boss")]
                           for r in root.find("Villains")]
            b["profile"] = lab.sha(file)
        check.verify(meta,i)
    from types import SimpleNamespace
    bridge.series(lab,args,meta,used,check=SimpleNamespace(verify=cut))
