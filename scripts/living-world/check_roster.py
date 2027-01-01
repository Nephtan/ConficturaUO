"""Reproduce synchronous disconnects without a shard, a listener, a world or credentials."""
import sys

import candidate_image as image
import check_candidate as source


def controls(build):
    files = source.material(image.ROSTER.tree)
    current = source.git("show",image.ROSTER.commit+":"+source.CSV)
    image.roster_source(files,current)
    record,program,configuration = image.inputs(build)
    data = source.git("show",build.commit+":"+source.CSV)
    if build == image.RECOVERY:
        # The only changed gameplay files between these two complete script libraries.
        prior = image.tree(build.commit)
        for path in image.ROSTER_PATHS:
            files[path] = prior[path]
        source.analyze(files,data,replaced=130)
        mode = "old"
    else:
        assert build == image.ROSTER
        mode = "fixed"
    scripts = {k:v for k,v in files.items() if k.startswith("Data/Scripts/") and k.endswith(".cs")}
    assert image.inventory(scripts)==record["scripts"]
    assert image.digest(data)==record["register"] and image.digest(configuration)==record["config"]
    assert image.digest(program)==image.SHA
    print(mode,build.commit,record["scripts"]["sha256"],flush=True)
    source.component(files,source.compare(files),data,roster=mode)


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in (["--original"],["--fixed"]):
        raise SystemExit("--original or --fixed")
    controls(image.RECOVERY if sys.argv[1]=="--original" else image.ROSTER)
