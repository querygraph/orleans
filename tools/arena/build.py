#!/usr/bin/env python3
"""Build the Lean Kernel Arena's small tests, following lka.py's create_test.
Usage: build.py [-j N] [name-substring ...]   (run inside the container)"""
import os, shlex, shutil, subprocess, sys, yaml
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path("/work/arena")
SRC = ROOT / "src"
OUT = ROOT / "tests"
WORK = ROOT / "work"
LOGS = ROOT / "logs"
GROUPS = ["bad-prelude", "bugs", "corner-cases", "other", "perf"]
MULTI = ["tutorial", "renovation"]
ENV = dict(os.environ, PATH=f"{ROOT}/bin:/work/lean/lean-4.38.0-rc2-linux/bin:" + os.environ["PATH"])
LEANEXPORT = "/work/lean/lean-4.38.0-rc2-linux/bin/leanexport"

def sh(cmd, cwd, log, env=ENV):
    with open(log, "a") as f:
        f.write(f"$ {cmd}\n"); f.flush()
        return subprocess.run(cmd, shell=True, cwd=cwd, env=env, stdout=f, stderr=f).returncode

def fresh(name, source=None):
    w = WORK / name
    shutil.rmtree(w, ignore_errors=True)
    if source: 
        w.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, w)
        (w / "lean-toolchain").unlink(missing_ok=True)   # no elan here
        shutil.rmtree(w / ".lake", ignore_errors=True)
    else:
        w.mkdir(parents=True)
    return w

def export(module, decls, cwd, out, log):
    cmd = f"LEAN_ABORT_ON_PANIC=1 lake env {LEANEXPORT} {module}"
    if decls:
        cmd += " -- " + " ".join(shlex.quote(str(d)) for d in decls)
    return sh(cmd + f" > {shlex.quote(str(out))}", cwd, log)

def single(name):
    t = yaml.safe_load((SRC / "tests" / f"{name}.yaml").read_text())
    out = OUT / f"{name}.ndjson"; tmp = OUT / f"{name}.ndjson.tmp"
    out.parent.mkdir(parents=True, exist_ok=True)
    log = LOGS / f"{name}.log"; log.parent.mkdir(parents=True, exist_ok=True); log.write_text("")
    rc = 0
    if t.get("module"):
        w = fresh(name, SRC / t["dir"])
        rc = sh(f"lake build {t['module']}", w, log) or export(t["module"], t.get("export-decls"), w, tmp, log)
    elif t.get("run"):
        w = fresh(name, SRC / t["dir"]) if t.get("dir") else fresh(name)
        rc = sh(t["run"], w, log, dict(ENV, OUT=str(tmp)))
    elif t.get("leanfile"):
        w = fresh(name)
        shutil.copy(SRC / t["leanfile"], w / "Test.lean")
        (w / "lakefile.toml").write_text('name = "test"\n\n[[lean_lib]]\nname = "Test"')
        rc = sh("lake build Test", w, log) or export("Test", t.get("export-decls"), w, tmp, log)
    else:
        shutil.copy(SRC / t["file"], tmp)
    if rc != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        return [(name, None, "FAILED")]
    tmp.replace(out)
    return [(f"{name}.ndjson", t["outcome"], "ok")]

def multiple(name):
    t = yaml.safe_load((SRC / "tests" / f"{name}.yaml").read_text())
    log = LOGS / f"{name}.log"; log.parent.mkdir(parents=True, exist_ok=True); log.write_text("")
    w = fresh(name, SRC / t["dir"])
    tmp = WORK / f"{name}.out"; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
    if sh(t["run"], w, log, dict(ENV, OUT=str(tmp))) != 0:
        return [(name, None, "FAILED")]
    dest = OUT / name; shutil.rmtree(dest, ignore_errors=True); dest.mkdir(parents=True)
    res = []
    for sub, outcome in {"good": "accept", "bad": "reject", "either": "either"}.items():
        for p in sorted((tmp / sub).glob("*.ndjson")):
            assert not (dest / p.name).exists(), p
            shutil.copy(p, dest / p.name)
            info = p.with_suffix(".info.json")
            if info.exists(): shutil.copy(info, dest / info.name)
            res.append((f"{name}/{p.name}", outcome, "ok"))
    return res or [(name, None, "FAILED")]

def main():
    args = sys.argv[1:]; jobs = 6
    if args[:1] == ["-j"]: jobs = int(args[1]); args = args[2:]
    names = [f"{g}/{p.stem}" for g in GROUPS for p in sorted((SRC / "tests" / g).glob("*.yaml"))]
    work = [(single, n) for n in names] + [(multiple, n) for n in MULTI]
    if args: work = [(f, n) for f, n in work if any(a in n for a in args)]
    # The libraries (Init, Std) are built only when named, as `lib:init`: they are large.
    work += [(single, a[4:]) for a in args if a.startswith("lib:")]
    with ThreadPoolExecutor(jobs) as ex:
        results = [r for rs in ex.map(lambda fn: fn[0](fn[1]), work) for r in rs]
    failed = [r[0] for r in results if r[2] != "ok"]
    if not args:
        with open(ROOT / "expected.tsv", "w") as f:
            for path, outcome, st in results:
                if st == "ok": f.write(f"{path}\t{outcome}\n")
    print(f"built {len(results) - len(failed)}, failed {len(failed)}: {failed}")

main()
