#!/usr/bin/env python3
"""Writes a file that Lean accepts anew, with its declarations in another order or using each other in a
circle, and compares what the kernels say of it.

  mutate-order.py ORLEANS SECONDS JOBS SEED LIST [LEANCHECKER]

LIST names one export of Lean 4.38 a line, each accepted by Lean and by Orleans. Orleans replays a file
in its own order if every constant is there before it is used, and in Lean's otherwise; and K2 keeps
what it found from one declaration to the next. So a theorem that is its own proof, or two that prove
each other, must not pass because a larger one that uses them was checked first, and a good file must
pass in any order. Each file made goes to Orleans with one thread and with four, to K0 alone, and to
Lean's own checker. Printed, and kept in /tmp/mut-order, is each file on which two of them differ:

  BAD            Orleans accepts it and K0 doesn't
  THREADS        Orleans says one thing with one thread and another with four
  LEAN-REJECTS   Orleans accepts it and Lean doesn't
  LEAN-ACCEPTS   Orleans rejects it and Lean doesn't
  CRASH          Orleans ends in any way but its own three exit codes
  TIME           one of them needs more than ten seconds

and at the end how many files there were of each change, by what was said of them. One seed gives the
same files.
"""
import copy, json, os, random, shutil, subprocess, sys, time, multiprocessing as mp
sys.setrecursionlimit(20000)
NAMES = {'name', 'levelParams', 'all', 'ctors', 'induct', 'ctor'}
base = {}
class File:
    """The records of an export, by their numbers."""
    def __init__(self, path):
        self.names, self.levels, self.exprs, self.decls = {}, {}, {}, []
        lines = [l for l in open(path, encoding='utf-8', errors='surrogateescape').read().split('\n') if l]
        self.meta = lines[0]
        for l in lines[1:]:
            o = json.loads(l)
            if 'in' in o: self.names[o.pop('in')] = o
            elif 'il' in o: self.levels[o.pop('il')] = o
            elif 'ie' in o: self.exprs[o.pop('ie')] = o
            else: self.decls.append(o)
    def fork(self):
        f = copy.copy(self); f.names = dict(self.names); f.levels = dict(self.levels); f.exprs = dict(self.exprs)
        f.decls = copy.deepcopy(self.decls); return f
    def add(self, table, o):
        """The number of this record, a new one if there is none: an exporter writes nothing twice."""
        for k, v in table.items():
            if v == o: return k
        k = max(table, default=0) + 1; table[k] = o; return k
    def name(self, pre, text): return self.add(self.names, {'str': {'pre': pre, 'str': text}})
    def constant(self, d):
        """The constant of a declaration's record, at its own parameters."""
        us = [self.add(self.levels, {'param': p}) for p in d['levelParams']]
        return self.add(self.exprs, {'const': {'name': d['name'], 'us': us}})
    def text(self):
        out, nm, lv, ex = [self.meta], {0: 0}, {0: 0}, {}
        def put(o): out.append(json.dumps(o, ensure_ascii=False, separators=(',', ':')))
        def name(i):
            if i not in nm:
                o = copy.deepcopy(self.names[i]); v = o[next(iter(o))]; v['pre'] = name(v['pre'])
                nm[i] = o['in'] = len(nm); put(o)
            return nm[i]
        def level(i):
            if i not in lv:
                o = copy.deepcopy(self.levels[i]); k = next(iter(o))
                o[k] = [level(x) for x in o[k]] if k in ('max', 'imax') else level(o[k]) if k == 'succ' else name(o[k])
                lv[i] = o['il'] = len(lv); put(o)
            return lv[i]
        def parts(o):
            k = next(iter(o)); v = o[k]
            if k == 'app': return [(v, 'fn'), (v, 'arg')]
            if k in ('lam', 'forallE'): return [(v, 'type'), (v, 'body')]
            if k == 'letE': return [(v, 'type'), (v, 'value'), (v, 'body')]
            if k == 'proj': return [(v, 'struct')]
            if k == 'mdata': return [(v, 'expr')]
            return []
        def expr(i):
            todo = [i]
            while todo:
                e = todo[-1]
                if e in ex: todo.pop(); continue
                need = [v[k] for v, k in parts(self.exprs[e]) if v[k] not in ex]
                if need: todo += need; continue
                o = copy.deepcopy(self.exprs[e]); k = next(iter(o)); v = o[k]
                for w, f in parts(o): w[f] = ex[w[f]]
                if k == 'sort': o[k] = level(v)
                elif k == 'const': v['name'] = name(v['name']); v['us'] = [level(u) for u in v['us']]
                elif k == 'proj': v['typeName'] = name(v['typeName'])
                elif k in ('lam', 'forallE', 'letE'): v['name'] = name(v['name'])
                ex[e] = o['ie'] = len(ex); put(o); todo.pop()
            return ex[i]
        def walk(o):
            if isinstance(o, list): return [walk(x) for x in o]
            if not isinstance(o, dict): return o
            r = {}
            for k, v in o.items():
                if k in NAMES and isinstance(v, int) and not isinstance(v, bool): r[k] = name(v)
                elif k in NAMES and isinstance(v, list) and all(isinstance(x, int) for x in v): r[k] = [name(x) for x in v]
                elif k in ('type', 'value', 'rhs') and isinstance(v, int): r[k] = expr(v)
                else: r[k] = walk(v)
            return r
        for d in self.decls: put(walk(d))
        return '\n'.join(out) + '\n'
def body(d):
    k = next(iter(d)); return d[k] if k in ('thm', 'def', 'opaque') else None
def wrapped(f, d, e, n):
    """`e` under `n` functions that give back what they get, so that its declaration is a large one."""
    x = f.name(0, 'h'); v = f.add(f.exprs, {'bvar': 0})
    g = f.add(f.exprs, {'lam': {'binderInfo': 'default', 'body': v, 'name': x, 'type': d['type']}})
    for _ in range(n): e = f.add(f.exprs, {'app': {'fn': g, 'arg': e}})
    return e
def twin(f, r, at, text):
    """Declaration `at` once more under another name, somewhere: its record."""
    d = copy.deepcopy(f.decls[at]); b = body(d); b['name'] = f.name(b['name'], text + "'"); b['all'] = [b['name']]
    n = len(f.decls); f.decls.insert(r.choice([at, at + 1, at + 1, r.randrange(at, n + 1), r.randrange(n + 1)]), d); return b
def mutate(r, f):
    n = len(f.decls); own = [k for k in range(n) if body(f.decls[k])]
    kinds = ['move', 'move', 'early', 'swap', 'slice', 'shuffle', 'drop', 'again'] if n > 1 else []
    if own: kinds += ['self', 'self', 'pair', 'pair', 'three', 'chain', 'chain', 'type']
    if not kinds: return None
    kind = r.choice(kinds); at = r.choice(own) if own else 0; name = kind
    if kind == 'move':
        for _ in range(r.choice([1, 1, 2, 5])): d = f.decls.pop(r.randrange(n)); f.decls.insert(r.randrange(n), d)
    elif kind == 'early': d = f.decls.pop(r.randrange(min(n, 8))); f.decls.insert(r.randrange(n), d)
    elif kind == 'swap': i, j = r.randrange(n), r.randrange(n); f.decls[i], f.decls[j] = f.decls[j], f.decls[i]
    elif kind in ('slice', 'shuffle'):
        i = r.randrange(n); j = min(n, i + 2 + r.randrange(max(1, n))); part = f.decls[i:j]
        if kind == 'slice': part.reverse()
        else: r.shuffle(part)
        f.decls[i:j] = part
    elif kind == 'drop': f.decls.pop(r.randrange(n))
    elif kind == 'again': f.decls.insert(r.randrange(n + 1), copy.deepcopy(r.choice(f.decls)))
    else:
        d = body(f.decls[at])
        if kind == 'self': d['value'] = wrapped(f, d, f.constant(d), r.choice([0, 0, 1, 3]))
        elif kind == 'type': d['type'] = f.add(f.exprs, {'forallE': {'binderInfo': 'default', 'name': d['name'], 'type': f.constant(d), 'body': d['type']}})
        elif kind == 'pair':
            o = twin(f, r, at, 'b'); d['value'] = wrapped(f, d, f.constant(o), r.choice([0, 0, 2])); o['value'] = wrapped(f, d, f.constant(d), r.choice([0, 0, 2]))
        elif kind == 'three':
            o = twin(f, r, at, 'b'); q = twin(f, r, f.decls.index(next(x for x in f.decls if body(x) is d)), 'c')
            d['value'] = f.constant(o); o['value'] = f.constant(q); q['value'] = f.constant(d)
        elif kind == 'chain': o = twin(f, r, at, 'b'); d['value'] = wrapped(f, d, f.constant(o), r.choice([0, 0, 2]))
    if own and r.random() < .75:
        # And a larger one that uses it, which is checked before it.
        i = next((k for k, x in enumerate(f.decls) if kind in ('self', 'pair', 'three', 'chain', 'type') and body(x) is d), None)
        if i is None: i = r.choice([k for k, x in enumerate(f.decls) if body(x)] or [None])
        if i is not None: t = body(f.decls[i]); u = twin(f, r, i, 'u'); u['value'] = wrapped(f, t, f.constant(t), r.choice([1, 8, 40, 200])); name += '+user'
    return name
def one(job):
    seed, path = job; r = random.Random(seed)
    if time.time() > END: return ('none', 'late', seed, path, '')
    if path not in base: base[path] = File(path)
    f = base[path].fork(); kind = mutate(r, f)
    if not kind: return ('none', 'skip', seed, path, '')
    p = '/dev/shm/order-%d.ndjson' % seed
    with open(p, 'w', encoding='utf-8', errors='surrogateescape') as h: h.write(f.text())
    def ask(threads, **e):
        q = subprocess.run([BIN, "check", p, threads, "--lean=format"], env=dict(os.environ, **e), capture_output=True, timeout=10)
        return q.returncode, (q.stdout + q.stderr).decode(errors="replace").strip()[:200]
    note = ''
    try:
        a, said = ask("1"); b, said4 = ask("4"); c, said0 = ask("1", ORLEANS_KERNELS="k0")
        q = subprocess.run([LEAN, "--from-export", p], capture_output=True, timeout=10)
        lean = q.returncode; text = (q.stdout + q.stderr).decode(errors="replace").replace("\n", " ")[:260]
        what = 'takes' if a == 0 else 'refuses' if a == 1 else 'declines'
        if a == 1 and 'of the format' in said: what = 'unread'
        if a not in (0, 1, 2) or b not in (0, 1, 2): what = 'CRASH'; note = said + ' | ' + said4
        elif a != b: what = 'THREADS'; note = said + ' | ' + said4
        elif 0 in (a, b) and c != 0: what = 'BAD'; note = said0
        elif a in (0, 1) and lean in (0, 1) and a != lean and what != 'unread': what = 'LEAN-REJECTS' if a == 0 else 'LEAN-ACCEPTS'; note = said + ' || ' + text
    except subprocess.TimeoutExpired as e: what = 'TIME'; note = str(e)[:200]
    if note: os.makedirs('/tmp/mut-order', exist_ok=True); shutil.move(p, '/tmp/mut-order/%s-%d.ndjson' % (what, seed))
    else: os.unlink(p)
    return kind, what, seed, path, note
if __name__ == '__main__':
    BIN, SECS, JOBS, SEED, LIST = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    LEAN = sys.argv[6] if len(sys.argv) > 6 else "/work/lean/lean-4.38.0-rc2-linux/bin/leanchecker"
    files = [l.strip() for l in open(LIST) if l.strip()]
    r = random.Random(SEED); END = time.time() + SECS; count = {}
    def jobs():
        s = SEED * 10_000_000
        while time.time() < END: s += 1; yield s, r.choice(files)
    with mp.Pool(JOBS, maxtasksperchild=400) as pool:
        for kind, what, seed, path, note in pool.imap_unordered(one, jobs(), chunksize=1):
            count.setdefault(kind, {}); count[kind][what] = count[kind].get(what, 0) + 1
            if note: print(what, kind, seed, path.split('/tests/')[-1], note, flush=True)
    count.pop('none', 0)
    for kind in sorted(count): print('%-14s' % kind, count[kind])
