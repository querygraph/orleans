#!/usr/bin/env python3
"""Breaks one record of a file that Lean accepts, and compares what the kernels say of it.

  mutate-kernel.py ORLEANS SECONDS JOBS SEED LIST [LEANCHECKER]

LIST names one export of Lean 4.38 a line, each accepted by Lean and by Orleans. Each broken copy goes
to Orleans as it is (K2, then K0); one that it accepts goes to K0 alone and to Lean's own checker, and
so does a tenth of those that a kernel rejects. Printed, and kept in /tmp/mut, is each file

  BAD            that K2 accepts and K0 doesn't
  LEAN-REJECTS   that Orleans accepts and Lean doesn't
  LEAN-ACCEPTS   that Orleans rejects and Lean doesn't (a changed `Nat.add` and the like is meant to be)
  CRASH          on which Orleans ends in any way but its own three exit codes
  TIME           on which Orleans takes more than thirty seconds; ask Lean how long it needs

and at the end how many there were of each kind; `refused` never got to a kernel. Runs in the bench
container, a minute for about five thousand files on eight threads. One seed gives the same files.
"""
import json, os, shutil, random, subprocess, sys, time, multiprocessing as mp
BIN, SECS, JOBS, SEED, LIST = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
LEAN = sys.argv[6] if len(sys.argv) > 6 else "/work/lean/lean-4.38.0-rc2-linux/bin/leanchecker"
base = {}
def load(p):
    if p not in base:
        lines = open(p, encoding='utf-8', errors='surrogateescape').read().split('\n')
        base[p] = [l for l in lines if l]
    return base[p]
def near(r, i):
    if i <= 0: return 0
    k = r.random()
    if k < .5: return max(0, i - 1 - r.randrange(min(i, 12)))
    if k < .8: return max(0, i - 1 - r.randrange(min(i, 200)))
    return r.randrange(i)
def mutate(r, lines):
    n = len(lines); decls = [k for k in range(max(1, n - 400), n) if not lines[k].startswith('{"i') and '"ie"' not in lines[k][:12] and '"ie":' not in lines[k]]
    for _ in range(300):
        at = r.randrange(1, n) if r.random() < .5 else max(1, n - 1 - r.randrange(min(n - 1, 300)))
        o = json.loads(lines[at])
        if 'ie' in o:
            i = o['ie']; k = [x for x in o if x != 'ie'][0]; v = o[k]
            if k == 'app': v[r.choice(['fn', 'arg', 'arg'])] = near(r, i)
            elif k in ('lam', 'forallE'):
                if r.random() < .15: o = {'ie': i, ('forallE' if k == 'lam' else 'lam'): v}
                else: v[r.choice(['type', 'body'])] = near(r, i)
            elif k == 'letE': v[r.choice(['type', 'value', 'body'])] = near(r, i)
            elif k == 'bvar': o[k] = max(0, v + r.choice([-1, 1]))
            elif k == 'proj':
                if r.random() < .6: v['idx'] = max(0, v['idx'] + r.choice([-1, 1]))
                else: v['struct'] = near(r, i)
            elif k == 'natVal': o[k] = str(max(0, int(v) + r.choice([-1, 1, 2, 2**64])))
            elif k == 'strVal': o[k] = v + 'x' if r.random() < .5 else v[1:]
            elif k == 'sort': o[k] = r.randrange(0, 6)
            elif k == 'const':
                if v['us'] and r.random() < .5: v['us'][r.randrange(len(v['us']))] = r.randrange(0, 8)
                elif r.random() < .1: v['us'] = v['us'] + [r.randrange(0, 4)] if r.random() < .5 or not v['us'] else v['us'][:-1]
                else:
                    for _ in range(40):
                        q = lines[r.randrange(1, n)]
                        if '"const"' in q:
                            q = json.loads(q)['const']
                            if len(q['us']) == len(v['us']) and q['name'] != v['name']: v['name'] = q['name']; break
                    else: continue
            else: continue
        elif 'il' in o:
            i = o['il']; k = [x for x in o if x != 'il'][0]
            if k in ('max', 'imax'):
                if r.random() < .5: o = {'il': i, ('imax' if k == 'max' else 'max'): o[k]}
                else: o[k][r.randrange(2)] = r.randrange(i)
            elif k == 'succ': o[k] = r.randrange(i)
            elif k == 'param': o[k] = max(1, o[k] + r.choice([-3, -2, -1, 1]))
            else: continue
        elif 'in' in o or 'meta' in o: continue
        else:
            k = [x for x in o][0]; v = o[k]
            if k in ('def', 'thm', 'opaque'):
                f = r.choice(['value', 'type', 'type']) ; v[f] = near(r, v[f] + 30 if r.random() < .3 else v[f])
                if r.random() < .1 and v['levelParams']: v['levelParams'] = v['levelParams'][:-1]
            elif k == 'inductive':
                part = r.choice(['types', 'ctors', 'recs']); 
                if not v[part]: continue
                q = r.choice(v[part])
                if part == 'recs' and q['rules'] and r.random() < .6: u = r.choice(q['rules']); u['rhs'] = near(r, u['rhs'])
                elif r.random() < .3:
                    b = [x for x in q if isinstance(q[x], bool)]; b = r.choice(b); q[b] = not q[b]
                else: q['type'] = near(r, q['type'])
            else: continue
        s = json.dumps(o, ensure_ascii=False, separators=(',', ':'))
        if s != lines[at]: return at, s
    return None
def one(job):
    seed, path = job
    r = random.Random(seed); lines = load(path); m = mutate(r, lines)
    if not m: return ('skip', seed, path, '')
    f = '/dev/shm/mut-%d.ndjson' % seed
    with open(f, 'w', encoding='utf-8', errors='surrogateescape') as h:
        h.write('\n'.join(lines[:m[0]])); h.write('\n' + m[1] + '\n'); h.write('\n'.join(lines[m[0] + 1:]) + '\n')
    def ask(**e):
        p = subprocess.run([BIN, "check", f, "1", "--lean=format"], env=dict(os.environ, **e), capture_output=True, timeout=30)
        return p.returncode, (p.stdout + p.stderr).decode(errors="replace").strip()[:200]
    try:
        code, said = ask(ORLEANS_BUDGET="500")
        kind = {0: "pass", 1: "fail", 2: "decline"}.get(code, "CRASH%d" % code)
        if code == 1 and "of the format" in said: kind = "refused"
        note = ""
        if code == 0:
            other, said = ask(ORLEANS_KERNELS="k0")
            if other != 0: kind = "BAD"; note = said + " <- " + m[1][:200]
        if not note and kind in ("pass", "fail") and (code == 0 or seed % 10 == 0):
            p = subprocess.run([LEAN, "--from-export", f], capture_output=True, timeout=60)
            lean = (p.stdout + p.stderr).decode(errors="replace").replace("\n", " ")[:260]
            if p.returncode != code: kind = "LEAN-REJECTS" if code == 0 else "LEAN-ACCEPTS"; note = said + " <- " + m[1][:160] + " || " + lean
            else: kind += "+lean"
        if code not in (0, 1, 2): note = said + " <- " + m[1][:200]
    except subprocess.TimeoutExpired as e:
        # A run of Orleans without an end may be a fault, a long one of Lean's isn't.
        kind, note = ("TIME", "Orleans ran out of time") if e.cmd[0] == BIN else ("lean-time", "")
    if note:
        os.makedirs("/tmp/mut", exist_ok=True); shutil.move(f, "/tmp/mut/%s-%d.ndjson" % (kind, seed))
    else: os.unlink(f)
    return (kind, seed, path, note)
if __name__ == '__main__':
    files = [l.strip() for l in open(LIST) if l.strip()]
    r = random.Random(SEED); end = time.time() + SECS; count = {}
    def jobs():
        s = SEED * 10_000_000
        while time.time() < end: s += 1; yield s, r.choice(files)
    with mp.Pool(JOBS, maxtasksperchild=400) as pool:
        for kind, seed, path, note in pool.imap_unordered(one, jobs(), chunksize=1):
            count[kind] = count.get(kind, 0) + 1
            if note: print(kind, seed, path.split('/tests/')[-1], note, flush=True)
    print(count)
