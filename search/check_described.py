#!/usr/bin/env python3
"""Checks sentences of results/level2-summary.md against pixels and chip state, not against the eye."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import level2 as Q  # noqa: E402
import space as X  # noqa: E402
import space2 as X2  # noqa: E402

R = Q.Runner("words")
X0 = 136                                              # first column of the window


def frame(s, p, reg, a, c, g):
    refs = Q.Refs(s, X2.values(s).index((reg, a)), R.static((s, reg, X.base(s)[reg], "S")))
    row, f, _, _ = R.pair(s, p, reg, a, g, c, refs, keep=True)
    return np.frombuffer(f, np.uint8).reshape(312, 504)


def say(what, ok):
    print("yes" if ok else "NO ", what)
    return ok


base = R.static((0, X.D011, 0x1B, "S")).reshape(312, 504)
win = slice(X0, X0 + 320)
row = lambda f, ln, k=0: f[ln:ln + 8 - k, win]  # noqa: E731
good = []
f = frame(0, 2, X.D011, 0x18, 56, 63)
good.append(say("P7: lines 132-138 show lines 123-129 (previous row) again", (f[132:139, win] == base[123:130, win]).all()))
good.append(say("P7: the row that belonged in 131-138 is in 139-146", (row(f, 139) == row(base, 131)).all()))
f = frame(0, 2, X.D011, 0x18, 60, 63)
good.append(say("P8: all lines but 131-138 as in the undisturbed picture", (np.delete(f, range(131, 139), 0)[:, win][:250 - 8] == np.delete(base, range(131, 139), 0)[:, win][:250 - 8]).all()))
good.append(say("P8: line 132 shows line 130 again, 133-138 are all alike", (f[132, win] == base[130, win]).all() and (f[133:139, win] == f[133, win]).all()))
for c, g in ((60, 27), (60, 45)):
    f, r = frame(0, 2, X.D011, 0x1A, c, g), c + g - 63
    old, new = f[132:139, win] == base[123:130, win], f[132:139, win] == base[131:138, win]
    k = 8 * (r - 14)
    good.append(say(f"P4, r={r}: lines 132-138, first {r - 14} columns = previous row, from column {r - 14 + 3} on = own row, one line late", old[:, :k].all() and new[:, k + 24:].all()))
for c, g in ((57, 21), (63, 21), (47, 45)):
    f, r = frame(0, 2, X.D011, 0x1C, c, g), c + g - 63
    n = r - 14
    a, b = f[139:243, win], base[139:243, win]
    good.append(say(f"P1, r={r}: rows from 139 on are {n} characters further right", (a[:, 8 * n:] == b[:, :320 - 8 * n]).all()))
f = frame(0, 0, X.D011, 0x18, 60, 8)
good.append(say("P3: every row is one higher", (f[51:243, win] == base[59:251, win]).all()))
f = frame(0, 0, X.D011, 0x18, 40, 27)
good.append(say("P2, c=40: every row is 14 characters further left", (f[51:251, X0:X0 + 320 - 112] == base[51:251, X0 + 112:X0 + 320]).all()))
f = frame(0, 2, X.D011, 0x1A, 8, 52)
good.append(say("P5: lines 131-138 show lines 123-130 again, later rows are one lower", (row(f, 131) == row(base, 123)).all() and (f[139:251, win] == base[131:243, win]).all()))
f = frame(0, 7, X.D011, 0x1F, 8, 52)
good.append(say("P6: 131-134 are shown eight times, 131-162, later rows are four lower", all((f[ln:ln + 4, win] == base[131:135, win]).all() for ln in range(131, 163, 4))
                and (f[171:251, win] == base[139:219, win]).all()))
b = R.restored(0, 51, X.D011, 0x10, 63)
f, _, _, st = R.parts(b)
f = np.frombuffer(f, np.uint8).reshape(312, 504)
good.append(say("P13: one colour from line 52 to 250, VCBASE 1000 all the same", len(np.unique(f[52:251])) == 1 and struct.unpack("<H", st[:2])[0] == 1000))
R.close()
print(sum(good), "of", len(good))
