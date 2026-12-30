"""Offline adapter checks. Load a test library in x86 Windows PowerShell, never a shard."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

import lab
import observer_build as build
from lab import require


def fixture(paths, names):
    # Retain file identity checks on fixture-owned outputs only. Replace the process
    # API declarations at build time. There is no native process entry point in the test library.
    source = build.compiler_source(paths, names)
    start = source.index('        [DllImport("kernel32.dll")]\n        private static extern bool GetProcessTimes')
    end = source.index('        internal static byte[] EnvironmentBlock', start)
    source = source[:start] + source[end:]
    require(source.count("DllImport") == source.count("private static extern") == 1 and
            "extern bool GetFileInformationByHandle(" in source and
            source.count("Marshal.GetLastWin32Error()") == 1 and
            source.count("internal sealed class ObserverCompiler :") == 1, "Unexpected compiler API")
    source = source.replace("Marshal.GetLastWin32Error()", "AttributeError")
    source = source.replace("internal sealed class ObserverCompiler :", "internal sealed partial class ObserverCompiler :")
    cases = (lab.here/"ObserverCompilerCases.cs.txt").read_text("utf-8-sig")
    native = (lab.root/build.SYSTEM/"ScriptCompiler.cs").read_text("utf-8-sig")
    # Exercise the real reference, output, defines and discovery code on inert names.
    start = native.index("        private static List<string> m_AdditionalReferences")
    methods = native[start:native.index("        private static byte[] GetHashCode", start)]
    start = native.index("        public static string GetUnusedPath")
    methods += native[start:native.index("        public static Type FindTypeByFullName", start)]
    start = native.index("        public static string[] GetScripts")
    methods += native[start:native.index("\n    }", start)]
    require(cases.count("@@NATIVE@@") == 1, "Missing native methods")
    result = "using System;\n" + source + cases.replace("@@NATIVE@@", methods)
    require(result.count("DllImport") == 1 and "Process.Start" not in result and
            "CompileAssemblyFrom" not in result and "@@" not in result, "Nonfixture execution path")
    return result


def offline():
    build.fixed()
    files = lab.git("ls-tree", "-rz", "--name-only", "HEAD", lab.SCRIPT).split("\0")
    paths = [name[len(lab.SCRIPT):] for name in files if name.lower().endswith(".cs")
             and not {"bin", "obj"}.intersection(p.casefold() for p in Path(name).parts)]
    paths += ["LWWatchBritain.cs", "LWObserverStation.cs", "LWObserverEnvelope.cs", "LWOwnerVisit.cs", "LWSlots.cs"]
    cfg = Path("Data/System/CFG/Assemblies.cfg")
    refs = (lab.root/cfg).read_bytes()
    source = fixture(paths, refs.decode("utf-8-sig").splitlines())
    require(lab.scratch.resolve() == lab.scratch and lab.scratch.is_relative_to(lab.root), "Fixture path")
    lab.scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="adapter-", dir=lab.scratch) as folder:
        home = Path(folder)
        require(home.resolve() == home and home.parent == lab.scratch and not list(home.iterdir()), "Unexpected fixture")
        (home/cfg).parent.mkdir(parents=True)
        (home/cfg).write_bytes(refs)
        (home/"names").write_text("\n".join(paths), "utf-8")
        (home/"cases.cs").write_text(source, "utf-8-sig")
        (home/"sample.cs").write_text("public class FixtureProduct { }", "ascii")
        shell = Path(os.environ["SystemRoot"])/"SysWOW64/WindowsPowerShell/v1.0/powershell.exe"
        env = dict(SystemRoot=os.environ["SystemRoot"], windir=os.environ["SystemRoot"],
                   TEMP=folder, TMP=folder, LW_ROOT=folder)

        def invoke(args):
            completed = subprocess.run(args, cwd=home, env=env, capture_output=True, stdin=subprocess.DEVNULL,
                                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=45)
            if completed.returncode:
                raise RuntimeError((completed.stdout + completed.stderr).decode(errors="replace")[-1800:])
            return completed.stdout.decode("ascii").strip()

        for name in ("sample", "cases"):
            invoke([build.COMPILER, "/nologo", "/noconfig", "/target:library", "/platform:x86", "/r:System.dll",
                    "/r:System.Core.dll", "/r:Microsoft.CSharp.dll", "/out:"+name+".dll", name+".cs"])
        result = invoke([shell, "-NoProfile", "-NonInteractive", "-Command",
                         "$ErrorActionPreference='Stop';try { [void][System.Reflection.Assembly]::LoadFrom("
                         "[System.IO.Path]::GetFullPath('cases.dll')); [Server.Cases]::Run() } "
                         "catch { [Console]::Error.WriteLine($_.Exception.ToString());exit 1 }"])
        require(result.startswith("x86 Framework, 6773 scripts, ") and result.endswith("lifecycle simulated"),
                "Incomplete test report")
    require(not home.exists(), "Fixture not retired")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.parse_args()
    offline()
