#!/usr/bin/env python3
"""Damages the text of small exports, and compares what Orleans's reader and Lean's say of them.

  mutate-lines.py ORLEANS SECONDS JOBS SEED LIST [LEANCHECKER]

LIST names one export of Lean 4.38 a line, each accepted by Lean and by Orleans. A copy has one to three changes: a digit, a
byte, a bracket, a quote, an escape, a number that is negative, too long or a string, a line twice, away or in another place.
Printed, and kept in /tmp/mut-lines, is each file

  LEAN-REJECTS   that Orleans accepts and Lean doesn't
  LEAN-ACCEPTS   whose line Orleans rejects as none of the format, and Lean accepts the file
  CRASH, TIME    as in mutate-kernel.py

and at the end how many there were of each kind, and what Lean says where Orleans declines to answer ("unsure"): those that
Lean refuses are what Orleans's reader could still learn. Runs in the bench container, on format 3.2 only.
"""
import os, random, re, shutil, subprocess, sys, time, multiprocessing as mp
BIN, SECS, JOBS, SEED, LIST = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
LEAN = sys.argv[6] if len(sys.argv) > 6 else "/work/lean/lean-4.38.0-rc2-linux/bin/leanchecker"
ODD = [b' ', b'\t', b',', b'"', b'}', b'{', b'[', b']', b'-', b'.', b'e', b'\r', b'/', b':', b'\\', b'\x00', b'\x7f', b'\xff', b'\xc3\xa9', b'+']


def change(r, l):
    k = r.random()
    if not l: return r.choice([b' ', b'{}', b'[]', b'0', b'null'])
    i = r.randrange(len(l))
    numbers = [m.span() for m in re.finditer(rb'\d+', l)]
    words = [m.span() for m in re.finditer(rb'"[^"\\]+"', l)]
    if k < .35 and numbers:
        a, b = r.choice(numbers)
        n = l[a:b]
        return l[:a] + r.choice([b'0' + n, b'-' + n, n + b'.0', n + b'.5', n + b'e0', n + b'E1', b'"' + n + b'"', b'+' + n, b'[' + n + b']', b'true', b'null', b'', b'9' * 9,
                                 b'9' * 12, b'9' * 25, b'{}', bytes([48 + r.randrange(10)]) + n[1:]]) + l[b:]
    if k < .5 and words:
        a, b = r.choice(words)
        w = l[a:b]
        j = r.randrange(1, len(w) - 1)
        return l[:a] + r.choice([w[:j] + b'\\u%04x' % w[j] + w[j + 1:], w.upper(), w[1:-1], w[:-1], b"'" + w[1:-1] + b"'", b'null', b'0', w + b':0', w[:j] + b'\\x' + w[j:]]) + l[b:]
    if k < .7: return l[:i] + r.choice(ODD) + l[i:]
    if k < .8: return l[:i] + l[i + 1:]
    if k < .87: return l[:i] + bytes([l[i] ^ (1 << r.randrange(8))]) + l[i + 1:]
    if k < .9: return l[:i]
    if k < .94: return l + r.choice(ODD + [b' {}', b'//', b','])
    if k < .97: return r.choice(ODD) + l
    a, b = sorted((i, r.randrange(len(l))))
    return l[:a] + l[b:]


def one(job):
    seed, path = job
    r = random.Random(seed)
    lines = open(path, 'rb').read().split(b'\n')
    if lines and not lines[-1]: lines.pop()
    for _ in range(r.choice([1, 1, 1, 2, 3])):
        q = r.random()
        j = r.randrange(1, len(lines))
        if q < .9: lines[j] = change(r, lines[j])
        elif q < .94: lines[j:j + 1] = [lines[j], lines[j]]
        elif q < .97: del lines[j]
        else:
            m = r.randrange(1, len(lines))
            lines[j], lines[m] = lines[m], lines[j]
        if len(lines) < 2: return 'skip', seed, path, ''
    f = '/dev/shm/lines-%d.ndjson' % seed
    with open(f, 'wb') as h: h.write(b'\n'.join(lines) + b'\n')
    note = ''
    try:
        p = subprocess.run([BIN, 'check', f, r.choice('13'), '--lean=format'], capture_output=True, timeout=30)
        said = (p.stdout + p.stderr).decode(errors='replace').strip()[:200]
        kind = {0: 'accepted', 1: 'rejected', 2: 'unsure'}.get(p.returncode, 'CRASH%d' % p.returncode)
        if p.returncode == 1: kind = 'no line of the format' if 'of the format' in said else 'rejected by the kernel'
        if kind.startswith('CRASH'): note = said
        elif kind != 'rejected by the kernel':
            q = subprocess.run([LEAN, '--from-export', f], capture_output=True, timeout=60)
            lean = (q.stdout + q.stderr).decode(errors='replace').replace('\n', ' ')[:200]
            if kind == 'unsure': kind = 'unsure, Lean says %d' % q.returncode
            elif q.returncode != p.returncode:
                kind = 'LEAN-REJECTS' if p.returncode == 0 else 'LEAN-ACCEPTS'
                note = said + ' || ' + lean
    except subprocess.TimeoutExpired as e:
        kind, note = ('TIME', 'Orleans ran out of time') if e.cmd[0] == BIN else ('lean-time', '')
    if note:
        os.makedirs('/tmp/mut-lines', exist_ok=True)
        shutil.move(f, '/tmp/mut-lines/%s-%d.ndjson' % (kind, seed))
    else: os.unlink(f)
    return kind, seed, path, note


if __name__ == '__main__':
    files = [l.strip() for l in open(LIST) if l.strip()]
    files = [p for p in files if os.path.getsize(p) < 400000]
    r = random.Random(SEED)
    end = time.time() + SECS
    count = {}

    def jobs():
        s = SEED * 10_000_000
        while time.time() < end:
            s += 1
            yield s, r.choice(files)
    with mp.Pool(JOBS, maxtasksperchild=400) as pool:
        for kind, seed, path, note in pool.imap_unordered(one, jobs(), chunksize=1):
            count[kind] = count.get(kind, 0) + 1
            if note: print(kind, seed, path.split('/tests/')[-1], note, flush=True)
    for kind, n in sorted(count.items(), key=lambda x: -x[1]): print('%6d %s' % (n, kind))
