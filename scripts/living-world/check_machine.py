"""Cross-check built images, processor masks, strategy, native manifest progression and GC receipts."""
import re
import sys
from check_scale import read


def published(boot):
    mark = boot["publication"]
    # Capture is inside Save. Publish can overlap it. Neither residual measures scheduler delay.
    return (0 < mark["sequence"] == boot["pair"]["sequence"] and
            mark["people"] == boot["rows"][-1]["bodies"] and
            0 <= boot["pauseMs"] <= boot["drainMs"] and
            0 <= mark["captureUs"] <= 1000*boot["pauseMs"]+1 and
            0 <= mark["writerUs"] <= 1000*boot["drainMs"]+1)


def check(data):
    if "catalogPair" in data and data["success"]:
        from catalog_pair import views
        return all([check(view) for _, view in views(data)])
    if "comparison" in data:
        from check_match import views
        return all([check(view) for _, view in views(data)]) and data["success"]
    args = data["args"]
    original = args["arch"]
    expected = original
    pair = None
    print(args["label"], data["source"][:10], args["cpu"], "architecture trial", data["success"])
    if not data["success"]:
        print("interrupted", data.get("stop", data.get("failure")))
    assert all(re.fullmatch("[0-9a-f]{64}", v) for table in (data["coreInputs"], data["dependencies"])
               for v in table.values())
    assert {"zlib32.dll", "zlib64.dll"} <= data["dependencies"].keys()
    assert len(data["images"]) == (2 if args["other_reader"] else 1)
    for build, facts in data["images"].items():
        host = facts["hostProfile"]
        assert host["arch"] == host["platformTarget"] == build
        assert "/p:PlatformTarget=" + build in facts["flags"]
        assert "/p:Platform=" + host["build"].split("|")[1] in facts["flags"]
        if build == "x64" and host["build"] == "Release|x64":
            assert {"/p:AllowUnsafeBlocks=true", "/p:DefineConstants=TRACE",
                    "/p:Optimize=true", "/p:DebugType=pdbonly"} <= set(facts["flags"])
        assert (host["machine"], host["magic"]) == ((332, 267) if build == "x86" else (34404, 523))
        assert (facts["addressLimit"] is None) == (build == "x64")
        assert ("delta" in host) == (args["cpu"] == "dual")
        if args["cpu"] == "dual":
            key, prior, current = host["delta"]
            assert key == "Data/System/Source/Persistence/SaveStrategy.cs" and prior != current
            assert data["coreInputs"]["Persistence/SaveStrategy.cs"] == current
        print(" ", build, facts["exe"][:16], host["selector"], host["logical"])
    for boot in data["boots"]:
        if "runtime" not in boot:
            assert not data["success"]
            continue
        i = boot["index"]
        if args["other_reader"] and i % 2:
            expected = "x64" if original == "x86" else "x86"
        else:
            expected = original
        image = data["images"][expected]
        host = image["hostProfile"]
        assert expected == boot["arch"] == boot["runtime"][0]
        assert boot["exe"] == image["exe"] and boot["forceCompile"]
        assert boot["addressLimit"] == image["addressLimit"]
        core, clr, mask = map(int, boot["environment"][:3])
        assert mask == sum(1 << k for k in data["logical"]) == host["mask"]
        assert args["cpu"] == "host" or len(data["logical"]) == 6
        assert all(r["word"] == (4 if expected == "x86" else 8) for r in boot["rows"])
        assert all(not image["addressLimit"] or image["addressLimit"] - r["virtual"] > 256*2**20
                   for r in boot["rows"])
        if args["probe"] == "Town" and data["success"]:
            from market_window import manual_cut
            assert manual_cut(boot), "Unreconciled Town save or rotation"
            assert not ("configuration" in data and args["seconds"] > 480), "Unsupported configured Town span"
        if boot["save"] and data["success"]:
            if "manualWriter" in data:
                assert data["manualWriter"] == 1
                if args["label"] == "lw432" and args["probe"] == "Visit" and i == 1:
                    # Boot zero used Session.Write. The connected boot let
                    # AutoSave finish instead, with its own publication evidence.
                    import visit_linked
                    assert args["visit_aid"] == "linked" and "publication" not in boot
                    assert visit_linked.verify(data) == data["service"]
                    print("  connected automatic generation", boot["pair"]["sequence"])
                else:
                    assert published(boot)
                    print("  publisher", boot["publication"])
            strategy = "dual" if args["cpu"] == "dual" or 1 < core <= 16 else "parallel" if core > 16 else "standard"
            assert boot["strategies"] and set(boot["strategies"]) == {strategy}
            if pair and "sequence" in pair:
                assert boot["pair"]["sequence"] == pair["sequence"] + 1
            pair = boot["pair"]
        print(" ", i, boot["runtime"], "core/CLR", core, clr, boot["strategies"], "pause", boot.get("pauseMs"),
              "drain", boot.get("drainMs"), "peak virtual MiB", max(x["virtual"] for x in boot["rows"])//2**20)
    if args["other_reader"] and data["success"]:
        assert len(data["boots"]) == 3 and [b["save"] for b in data["boots"]] == [True, True, False]
    return data["success"]


if __name__ == "__main__":
    done = True
    for filename in sys.argv[1:]:
        done = check(read(filename)) and done
    if not done:
        sys.exit(1)
