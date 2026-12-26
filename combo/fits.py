#!/usr/bin/env python3
"""Question 1: which sprites may be fetched in the very lines where a trick works? All 256 sets, by the scheduler (no emulator), then the
largest set for every trick is run and traced. Writes results/combination-fits.csv.
"Does not fit": no way with STA, STX and INC/DEC/ASL/LSR. Other instructions might do better."""
import csv
import multiprocessing as mp
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner as R  # noqa: E402
import scenes as Z  # noqa: E402
from sched import NoFit  # noqa: E402

DROP, PLAIN = 0xFF, (None, ())
one = lambda m, r=10: tuple(m if j == r else 0 for j in range(25))  # noqa: E731
# name: (settings, first sprite line, side borders); row 10 starts in line 131
TRICKS = {
    "linecrunch, one row (lines 51-52)": ([((1, 39, 0), ())], 47, False),
    "linecrunch, 7 rows (lines 48-54)": ([((7, 39, 0), ())], 46, False),
    "linecrunch, 24 rows (lines 48-68 of 48-71)": ([((24, 39, 0), ())], 47, False),
    "DMA delay (line 73), any of 40 columns": ([((0, c, 0), ()) for c in range(40)], 72, False),
    "partial row, any of columns 1-36": ([(None, one(m)) for m in range(1, 37)], 125, False),
    "dropped row": ([(None, one(DROP))], 125, False),
    "side border, four ordinary lines running": ([PLAIN], 126, range(133, 137)),
    "side border, four ordinary lines running, DEC $D016": ([PLAIN], 126, range(133, 137)),
    "side border, one bad line alone": ([PLAIN], 126, range(131, 132)),
    "side border, eight lines running with a bad line": ([PLAIN], 126, range(129, 137)),
}


def fits(cfg, m, y, name):
    try:
        return Z.build(cfg, m, y, opened=TRICKS[name][2] or None, narrow=7 if "DEC" in name else 0)
    except NoFit:
        return None


def row(m):
    return [f"{m:02x}", bin(m).count("1")] + [sum(fits(c, m, y, n) is not None for c in cs) for n, (cs, y, _) in TRICKS.items()]


if __name__ == "__main__":
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as p:
        rows = p.map(row, range(256), chunksize=4)
    with open(os.path.join(R.E.ROOT, "results", "combination-fits.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sprites", "number", *TRICKS])
        w.writerows(rows)
    r, ok = R.Runner("fits"), True
    for i, (n, (cs, y, _)) in enumerate(TRICKS.items()):
        full = [x for x in rows if x[2 + i] == len(cs)]
        most = max(x[1] for x in full)
        sets = [x[0] for x in full if x[1] == most]
        free = [s for s in range(8) if any(int(x[0], 16) >> s & 1 for x in full)]
        bad = 0
        for c in cs:
            o = r.go(fits(c, int(sets[0], 16), y, n), int(sets[0], 16), y)
            bad += o["bad"] is not None
        ok &= not bad
        some = max(x[1] for x in rows if x[2 + i])
        print(f"{n}: up to {most} sprites (sets {' '.join(sets[:6])}{' ...' if len(sets) > 6 else ''}); sprites that can take part {free}; "
              f"for some settings up to {some}; traced {len(cs) - bad} of {len(cs)} as planned")
    r.close()
    print("PASS" if ok else "FAIL")
