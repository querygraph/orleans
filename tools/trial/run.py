#!/usr/bin/env python3
"""tools/trial/run.py BUILDS FILE PLAN: times builds of Orleans on FILE while memory is as full of other files as in the Arena.

A line of PLAN is a number of rounds, how the memory is filled before each run, and the builds: `6 small now back ahead`.
A build may have settings of the environment after it, `now+ORLEANS_EARLY=0`: then one build is compared with itself.
The first build is what the others are compared with. The order changes from round to round. All times are by the clock
that only goes forward. A run's work is counted twice: what Linux says of the process, and what all processors did,
since some of the work is done by threads of Linux's own.
"""
import ctypes, gc, mmap, multiprocessing, os, random, resource, statistics, subprocess, sys, time

builds, file, plan = sys.argv[1:4]
MB = 1 << 20
OTHER = '/var/tmp/orleans-other'      # Files of zeros that take no room on the disk.
FREE = 2600                           # MB that are free in the Arena when Mathlib begins.
WATCHED = ['pgscan_direct', 'pgsteal_direct', 'pgsteal_kswapd', 'compact_stall', 'compact_success', 'thp_fault_alloc', 'thp_fault_fallback', 'pswpout']


def root(command):
    subprocess.run(['sudo', 'sh', '-c', command], check=True)


def read_all(path, size, how):
    """Reads a file in pieces of a MB (`large`), page by page (`small`), or page by page in no order (`scattered`).

    `scattered:N:M` holds single pages in place too (`break_up`). Linux gives back the pages that were read first. After `scattered` they lie anywhere, so it has to move others
    for each huge page."""
    f = os.open(path, os.O_RDONLY)
    step = MB
    if how != 'large':
        # Linux doesn't read ahead then, and takes the pages one by one.
        os.posix_fadvise(f, 0, 0, os.POSIX_FADV_RANDOM)
        step = 64 << 10 if how == 'small' else 4096
    places = list(range(0, size, step))
    if how == 'scattered':
        random.shuffle(places)
    room = [bytearray(step)]
    for at in places:
        os.preadv(f, room, at)
    os.close(f)


def ready():
    """How many huge pages Linux has ready. PluPlu's report counts 445 of them in the Arena when Mathlib begins."""
    out = 0
    for line in open('/proc/buddyinfo'):
        counts = [int(x) for x in line.split('zone')[1].split()[1:]]
        out += sum(n << k for k, n in enumerate(counts[9:]))
    return out


PINS = []


def pipes(pages):
    """Pipes for so many pages: what is spliced into one stays where it is until the pipe is closed, and Linux can't move it.
    By itself Linux gives a user whose pipes hold 16,384 pages no more than two for each further one, and a write would wait for ever."""
    root('echo 0 > /proc/sys/fs/pipe-user-pages-soft')
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    resource.setrlimit(resource.RLIMIT_NOFILE, (min(hard, 1 << 16), hard))
    for k in range(pages):
        if k % 16 == 0:
            PINS.append(os.pipe2(os.O_NONBLOCK))
        yield PINS[-1][1]


def break_up(free, cached):
    """Takes `FREE` MB and gives them back but for `free` single pages anywhere in them, and holds `cached` single pages of
    the files that fill the rest. No huge page can be made where one of these lies."""
    libc = ctypes.CDLL(None, use_errno=True)
    size = FREE * MB
    room = mmap.mmap(-1, size, mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS)
    for k in range(0, size, 4096):
        room[k] = 1
    start = ctypes.addressof(ctypes.c_char.from_buffer(room))
    for w, k in zip(pipes(free), random.sample(range(size // 4096), free)):
        if libc.vmsplice(w, (ctypes.c_size_t * 2)(start + 4096 * k, 4096), ctypes.c_size_t(1), 0) != 4096:
            sys.exit('vmsplice: ' + os.strerror(ctypes.get_errno()))
    gc.collect()
    room.close()
    for w in pipes(cached):
        f = os.open('%s%d' % (OTHER, random.randrange(4)), os.O_RDONLY)
        os.posix_fadvise(f, 0, 0, os.POSIX_FADV_RANDOM)
        assert os.splice(f, w, 4096, offset_src=4096 * random.randrange(3700 * MB // 4096)) == 4096
        os.close(f)


def unpin():
    while PINS:
        for f in PINS.pop():
            os.close(f)


def fill(how):
    """Drops what is cached, fills the memory with other files, and lets a program take `FREE` MB and end."""
    unpin()
    root('sync; echo 3 > /proc/sys/vm/drop_caches; echo 1 > /proc/sys/vm/compact_memory')
    how, *pins = how.split(':')
    if how == 'empty':
        return
    readers = []
    size = 3700 * MB
    for k in range(4):
        path = '%s%d' % (OTHER, k)
        if not os.path.exists(path):
            with open(path, 'wb') as f:
                f.truncate(size)
        readers.append(multiprocessing.Process(target=read_all, args=(path, size, how)))
    for r in readers:
        r.start()
    for r in readers:
        r.join()
    if pins:
        return break_up(*map(int, pins))
    subprocess.run([sys.executable, '-c', 'b = bytearray(%d << 20)\nfor k in range(0, len(b), 4096): b[k] = 1' % FREE], check=True)


def words(path):
    return {l.split()[0].rstrip(':'): int(l.split()[1]) for l in open(path)}


def busy():
    """Seconds that all processors have worked: for programs, in Linux, and for others."""
    v = [int(x) / os.sysconf('SC_CLK_TCK') for x in open('/proc/stat').readline().split()[1:9]]
    return [v[0] + v[1], v[2] + v[5] + v[6], v[7]]


def of_threads():
    """Seconds of Linux's threads that make room."""
    out = 0
    for pid in os.listdir('/proc'):
        if pid.isdigit():
            try:
                stat = open('/proc/%s/stat' % pid).read()
            except OSError:
                continue
            name = stat[stat.index('(') + 1:stat.rindex(')')]
            if name.startswith(('kswapd', 'kcompactd')):
                v = stat[stat.rindex(')') + 2:].split()
                out += (int(v[11]) + int(v[12])) / os.sysconf('SC_CLK_TCK')
    return out


def run(name, how):
    fill(how)
    memory = words('/proc/meminfo')
    there = ready()
    build, *settings = name.split('+')
    env = dict(os.environ)
    env.update(s.split('=', 1) for s in settings)
    before, work, room = words('/proc/vmstat'), busy(), of_threads()
    t = time.monotonic()
    r = subprocess.Popen([os.path.join(builds, build), 'check', file, '4', '--lean=format'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    # Linux gives a run's own account, with the most memory that it had, to whoever waits for it. It writes a few lines,
    # so nothing of it waits for a reader meanwhile.
    _, status, used = os.wait4(r.pid, 0)
    t = time.monotonic() - t
    r.returncode = os.waitstatus_to_exitcode(status)
    said, told = r.stdout.read(), r.stderr.read()
    r.stdout.close()
    r.stderr.close()
    after, done, made = words('/proc/vmstat'), busy(), of_threads()
    out = {'time': t, 'user': used.ru_utime, 'linux': used.ru_stime, 'all': sum(done[:2]) - sum(work[:2]), 'room': made - room,
           'stolen': done[2] - work[2], 'most': used.ru_maxrss / 1e6}
    print('%-6s %6.2f s | %5.1f s in the program, %5.1f in Linux; all processors %5.1f, of that to make room %4.1f; stolen %.1f; at most %.2f GB | %s, exit %d | free before: %d MB, huge pages ready %d, cached %d MB' % (
        name, t, out['user'], out['linux'], out['all'], out['room'], out['stolen'], out['most'], said.strip(), r.returncode, memory['MemFree'] >> 10, there, memory['Cached'] >> 10))
    print('       ' + ', '.join('%s %d' % (k, after.get(k, 0) - before.get(k, 0)) for k in WATCHED))
    for line in told.splitlines():
        print('       ' + line)
    sys.stdout.flush()
    if r.returncode != 0:
        sys.exit('%s: exit %d' % (name, r.returncode))
    return out


for line in open(plan):
    line = line.split('#')[0].split()
    if not line:
        continue
    rounds, how, names = int(line[0]), line[1], line[2:]
    print('\n=== %d rounds, memory: %s, builds: %s' % (rounds, how, ' '.join(names)))
    got = {name: [] for name in names}
    for k in range(rounds):
        order = names[k % len(names):] + names[:k % len(names)]
        for name in order if k // len(names) % 2 == 0 else order[::-1]:
            got[name].append(run(name, how))
    print('\n--- %d rounds, memory: %s; beside the median the difference to `%s` in the same round, with its standard error' % (rounds, how, names[0]))
    for name in names:
        text = '%-6s' % name
        for what in ['time', 'user', 'linux', 'all', 'most']:
            x = [g[what] for g in got[name]]
            text += ' | %s %6.2f' % (what, statistics.median(x))
            if name != names[0]:
                d = [a - b[what] for a, b in zip(x, got[names[0]])]
                text += ' %+6.2f ± %.2f' % (statistics.mean(d), statistics.stdev(d) / len(d) ** 0.5 if len(d) > 1 else 0)
        print(text)
    sys.stdout.flush()
