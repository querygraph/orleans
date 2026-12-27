"""compiler.py RATTLE OUT: lays out in OUT what tools/profile.sh builds of Rattle's compiler.

RATTLE is the folder `rattle` of a clone of Rattle in which ./bootstrap.sh has run once, for the one source
file that antt prints (build/compiler/backend/abi/tables/listings/src/lib.rt). OUT gets the crates that
`rattle build` needs, with tools/profile/counting.patch, and in OUT/crates.args a line for each, as the
compiler's command line wants them.
"""
import os
import re
import shutil
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
rattle, out = (os.path.abspath(path) for path in sys.argv[1:3])

# What the build step's modules name. Everything else is below these.
OWN = """compiler/backend/abi/layout compiler/backend/bodies:mir_library compiler/backend/build/objects
compiler/backend/build:backend compiler/backend/codegen compiler/backend/codegen/optimizing/worker:o3_worker
compiler/backend/fallback compiler/backend/link compiler/backend/link/versions:link_versions
compiler/backend/object compiler/backend/profile compiler/backend/runtime compiler/base compiler/cli
compiler/driver compiler/driver/files compiler/elaborate compiler/encoding compiler/engine compiler/limits
compiler/mir compiler/pool compiler/pool/parallel compiler/resolve compiler/types library/std""".split()


def folder(label):
    return label.split(":")[0]


def name(label):
    return re.split("[/:]", label)[-1]


def dependencies(label):
    """As bootstrap/steps.sh finds them."""
    found = [] if label == "library/core" else ["library/core"]
    for line in open(os.path.join(rattle, folder(label), "BUILD.bazel")):
        match = re.match(r'^ *(?:deps = \[)?"//([^"]*).*', line)
        if match and match[1] not in found:
            found.append(match[1])
    return found


crates = []


def visit(label):
    for below in dependencies(label):
        if below not in crates:
            visit(below)
    if label not in crates:
        crates.append(label)


for label in OWN:
    visit(label)
# The patch has O3's pipeline use the assembler too.
patch = os.path.join(rattle, "tools/profile/counting.patch")
extra = {"compiler/backend/codegen/optimizing/pipeline": ["compiler/backend/codegen/optimizing/x86/assemble:x64_assemble"]}

shutil.rmtree(out, ignore_errors=True)
lines = []
for label in crates:
    source = os.path.join(rattle, folder(label), "src")
    if not os.path.isdir(source):
        source = os.path.join(rattle, "build", folder(label), "src")
    if not os.path.isdir(source):
        sys.exit(f"{source} is missing: run ./bootstrap.sh in {rattle} first")
    into = os.path.join(out, folder(label))
    if not os.path.exists(into + "/src"):
        shutil.copytree(source, into + "/src", ignore=lambda _, names: [n for n in names if n.endswith(".antt")])
        shutil.copy(os.path.join(rattle, folder(label), "BUILD.bazel"), into)
    below = [name(it) for it in dependencies(label) + extra.get(folder(label), [])]
    lines.append(",".join([f"{name(label)}={folder(label)}/src/lib.rt"] + list(dict.fromkeys(below))))

command = os.path.join(rattle, "compiler/cli/rattle/src")
counting = os.path.join(out, "compiler/cli/counting/src")
os.makedirs(counting)
for module in ["build", "build.rt", "bodies.rt", "config.rt", "foreign.rt", "notes.rt"]:
    path = os.path.join(command, module)
    (shutil.copytree if os.path.isdir(path) else shutil.copy)(path, os.path.join(counting, module))
shutil.copy(os.path.join(here, "command.rt"), os.path.join(counting, "main.rt"))
shutil.copy(os.path.join(here, "proved.rt"), counting)
own = [name(label) for label in OWN]
lines.append(",".join(["counting=compiler/cli/counting/src/main.rt", "core"] + own))
open(os.path.join(out, "crates.args"), "w").write("\n".join(lines) + "\n")

os.makedirs(os.path.join(out, "compiler/cli/rattle/src"))
shutil.copy(os.path.join(command, "main.rt"), os.path.join(out, "compiler/cli/rattle/src"))
subprocess.run(["patch", "-s", "-p1", "-d", out, "-i", patch], check=True)


def edit(path, *changes):
    path = os.path.join(out, path)
    text = open(path).read()
    for old, new in changes:
        if old not in text:
            sys.exit(f"{path} hasn't {old!r}")
        text = text.replace(old, new)
    open(path, "w").write(text)


edit("compiler/base/src/lib.rt", ("pub mod counts;\n", ""))
edit("compiler/backend/link/src/counting.rt", ('"base::counts::', '"orleans::counts::'))
os.rename(os.path.join(out, "compiler/base/src/counts.rt"), os.path.join(out, "counts.rt"))
print(f"{len(lines)} crates")
