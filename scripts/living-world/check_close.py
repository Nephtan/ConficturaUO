"""Inject deterministic completion order and I/O faults only into a sterile offline build."""
import re

import umbra

CASES = ("late", "fast", "refusal", "failure", "callback", "inline", "hook", "publisher",
         "decay", "disconnect", "confirm", "shutdown", "crash", "standard", "dual", "city", "city-veto", "city-before")


def replace(lab, files, base, name, pairs):
    original = base / name
    target = lab.safe(lab.stage / ("Check" + original.name))
    text = original.read_text("utf-8-sig")
    for old, new in pairs:
        text = umbra.one(text, old, new)
    lab.require(not target.exists() and files.count(original) == 1, "Private build path")
    target.write_bytes(text.encode())
    files[files.index(original)] = target
    return text


def core(lab, files, base):
    files.append(lab.here / "CloseProbe.cs.txt")
    block = replace(lab, files, base, "Main.cs", [
        ("Process.Start(ExePath, Arguments);", "++CloseProbe.Launched;"),
        ("m_Process.Kill();", "++CloseProbe.Retired;")])
    lab.require("Process.Start(" not in block and ".Kill();" not in block, "Unintercepted terminal")
    replace(lab, files, base, "World.cs", [
        ("                WaitForNativeWrites();", "                CloseProbe.BeforeWait();\n                WaitForNativeWrites();"),
        ("m_WriteFailure = error.GetType().Name;\n            m_DiskWriteHandle.Set();",
         "++CloseProbe.FailedSignals;\n            m_WriteFailure = error.GetType().Name;\n            m_DiskWriteHandle.Set();"),
        ("public static void NotifyDiskWriteComplete()\n        {",
         "public static void NotifyDiskWriteComplete()\n        {\n            ++CloseProbe.Signals;"),
        ("public static void Broadcast(int hue, bool ascii, string text)\n        {",
         "public static void Broadcast(int hue, bool ascii, string text)\n        {\n            CloseProbe.Broadcast(text);"),
        ("strategy.ProcessDecay();", 'if (CloseProbe.Mode == "decay") throw new IOException("Injected decay");\n'
                                     "            strategy.ProcessDecay();")])
    replace(lab, files, base, "Persistence/ParallelSaveStrategy.cs", [
        ("closer.Start();", '++CloseProbe.Queued;\n                if (CloseProbe.Mode == "refusal") '
                            'throw new ThreadStateException();\n                closer.Start();')])
    replace(lab, files, base, "Persistence/SequentialFileWriter.cs", [
        ("fileStream.EndWrite(asyncResult);", "fileStream.EndWrite(asyncResult);\n                CloseProbe.CheckPage(fileStream.Name);"),
        ("fileQueue.Flush();", "fileQueue.Flush();\n            ++CloseProbe.Drained;"),
        ("fileStream.Flush(true);", "CloseProbe.Force(fileStream);"),
        ("fileStream.Close();", "fileStream.Close();\n                    ++CloseProbe.Closed;")])


def scripts(lab, files):
    base = lab.root / lab.SCRIPT
    replace(lab, files, base, "Custom/Shardfolk/ResidentStore.cs", [
        ("if (ThreadPool.QueueUserWorkItem(Publish, snapshot))",
         'if (CloseProbe.Mode != "publisher" && ThreadPool.QueueUserWorkItem(Publish, snapshot))'),
        ("World.WaitForNativeWrites();", "World.WaitForNativeWrites();\n                CloseProbe.Publish();")])
    block = replace(lab, files, base, "System/Misc/CrashGuard.cs", [
        ("Process.Start(Core.ExePath, Core.Arguments);", "++CloseProbe.CrashLaunch;"),
        ("Core.Process.Kill();", "")])
    lab.require("Process.Start(" not in block and ".Kill();" not in block, "Unintercepted crash exit")
    base = lab.here
    original = base / "CheckRotation.cs.txt"
    files.append(original)
    replace(lab, files, base, original.name, [
        ("public static class CheckRotation", "public static partial class CheckRotation"),
        ("        World.SnapshotDrain += ResidentStore.Drain;",
         "        World.SnapshotDrain += ResidentStore.Drain;\n        World.SnapshotStatus += ResidentStore.Status;"),
        ("        if (scenario == \"read\")", """        if (scenario == "recover")
        {
            Need(State.Sequence == 1 && World.Items.Count == 1, "wrong prior generation");
            foreach (Item item in World.Items.Values)
                Need(item is Board && item.Amount == 1 && (int)item.Serial == Int32.Parse(File.ReadAllText("marker")), "prior item");
            Console.WriteLine("PASS recover");
            return;
        }
        if (scenario == "read")"""),
        ("        Write(1, true);\n#if CONSOLE_INTERCEPTED",
         '''        if (scenario.StartsWith("close-"))
        {
            CloseCases(scenario.Substring(6));
            Console.WriteLine("PASS " + scenario);
            return;
        }
        Write(1, true);
#if CONSOLE_INTERCEPTED''')])
    files.append(lab.here / "CheckClose.cs.txt")


def observe(lab, scenario, output):
    if scenario in ("read", "recover"):
        return
    rows = re.findall(r"^CLOSE [a-z-]+(?: \d+){13}$", output, re.M)
    lab.require(len(rows) == 1 and rows[0].split()[1] == scenario[6:], "Missing close counters")
    print(rows[0], flush=True)
