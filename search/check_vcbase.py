#!/usr/bin/env python3
"""Rules read from 3.7.2 as formulas for VCBASE at line 300 and stolen cycles, tested on every row of level 2 they apply to (screens text and
mcbitmap, DEN set). The groups were chosen after looking at the results; the formulas have no free number."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import space2 as X2  # noqa: E402
import table2 as T2  # noqa: E402

t = T2.Table()
vcbase = np.array([int(x[2:4] + x[:2], 16) if x else -1 for x in t.texts["state"]])[np.asarray(t.state)]
c = t.cycle.astype(int)
g = np.array(X2.GAP_LIST)[t.gi]
r = c + g - 63                                        # restore cycle in the next line
ys = t.value & 7
base = (t.ri == 0) & (t.status == 0) & (t.screen < 2) & (t.value & 16 > 0)
L30, TOP, ROW, ROWS = (t.pat == p for p in (0, 1, 2, 7))
c1 = np.ones(X2.TOTAL, int)
RULES = [
    ("P1  no bad line at the start of 51 or 131, one from restore cycle r = 15-53 on",
     base & (TOP | ROW) & (ys != 3) & (ys != 2) & (r >= 15) & (r <= 53), 1000 - (r - 14), -(r - 12)),
    ("P2  line 48 or 50 becomes a bad line in cycle c = 14-53", base & ((L30 & (ys == 0)) | (TOP & (ys == 2) & (r < 14))) & (c >= 14) & (c <= 53),
     (1000 + 54 - c) % 1024, None),
    ("P3  line 48 becomes a bad line in cycle 58-62", base & L30 & (ys == 0) & (c >= 58) & (c <= 62), 16 * c1, 0 * c1),
    ("P4  line 130 becomes one in cycle 58-62, line 131 from r = 15-53 on", base & ROW & (ys == 2) & (c >= 58) & (c <= 62) & (r >= 15) & (r <= 53),
     1000 * c1, -(r - 12)),
    ("P5  line 130 is a bad line from its start", base & ROW & (ys == 2) & (c <= 13) & (c + g >= 56), 960 * c1, None),
    ("P6  lines 135, 143, 151, 159 are", base & ROWS & (ys == 7) & (c <= 13) & (c + g >= 56), 840 * c1, None),
    ("P7  line 131 becomes one in cycle 55-57 (or 63: too late, not at all)", base & ROW & (ys != 3) & (ys != 2) & (np.isin(r, (55, 56, 57, 63))), 960 * c1, -43 * c1),
    ("P8  line 131 becomes one in cycle 58-62", base & ROW & (ys != 3) & (ys != 2) & (r >= 58) & (r <= 62), 1000 * c1, -43 * c1)]
n = bad = 0
for name, m, v, s in RULES:
    miss = int((vcbase[m] != v[m]).sum())
    ms = "" if s is None else f", stolen cycles differ in {int((t.stolen[m] != s[m]).sum())}"
    print(f"{name}: {int(m.sum())} rows, VCBASE differs in {miss}{ms}; interaction {int(t.inter[m].min())}-{int(t.inter[m].max())}")
    n, bad = n + int(m.sum()), bad + miss
print(n, "rows,", bad, "differ")
sys.exit(bad > 0)
