#!/usr/bin/env python3
"""What each of several changes does to the time, from few runs of builds that have some of them each.

    python3 -I tools/factorial.py DESIGN TIMES

One change at a time, against a base, wants as many runs for each change as for one. If every change is in half of the
builds, and any two together in a quarter of them, each run tells of all changes: 16 builds do for seven or
eight (a fractional factorial design), and changes that work only together show as a build that fits badly.

DESIGN has a line for each build: its name, and the changes that are in it. TIMES has a line for each run: the round, the
build, then seconds of wall clock, of user and of system time, and kilobytes, any number of columns. Run the builds
in rounds, each in another order: a round has its own base here, so that a machine that slows down does no harm.
Prints for each column the effect of each change, with its standard error, by least squares.
"""
import math, sys

COLUMNS = ["wall s", "user s", "system s", "memory KB"]


def solve(a, b):
    n = len(b)
    m = [row[:] + [x] for row, x in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(n):
            if r != i and m[r][i]:
                f = m[r][i] / m[i][i]
                m[r] = [x - f * y for x, y in zip(m[r], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def main(design, times):
    has = {line.split()[0]: set(line.split()[1:]) for line in open(design) if line.strip()}
    changes = sorted(set().union(*has.values()))
    runs = [line.split() for line in open(times) if line.strip()]
    rounds = sorted({r[0] for r in runs})
    x = [[float(r[0] == k) for k in rounds] + [float(c in has[r[1]]) for c in changes] for r in runs]
    p = len(x[0])
    square = [[sum(row[i] * row[j] for row in x) for j in range(p)] for i in range(p)]
    inverse = [solve(square, [float(i == j) for i in range(p)]) for j in range(p)]
    for col in range(len(runs[0]) - 2):
        y = [float(r[2 + col]) for r in runs]
        effects = solve(square, [sum(row[i] * v for row, v in zip(x, y)) for i in range(p)])
        left = [v - sum(a * b for a, b in zip(row, effects)) for row, v in zip(x, y)]
        spread = math.sqrt(sum(v * v for v in left) / max(1, len(y) - p))
        base = sum(effects[:len(rounds)]) / len(rounds)
        what = COLUMNS[col] if col < len(COLUMNS) else "column %d" % (col + 3)
        print("%s: %.4g without any, %d runs, which spread by %.2g" % (what, base, len(y), spread))
        for i, change in enumerate(changes):
            k = len(rounds) + i
            print("    %-12s %+.3g ± %.2g" % (change, effects[k], spread * math.sqrt(inverse[k][k])))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
