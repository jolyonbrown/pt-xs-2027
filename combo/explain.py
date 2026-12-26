#!/usr/bin/env python3
"""Second pass over every combination with interaction: do two known rules explain it?

  dark   POSITION hides its working lines in an invalid graphics mode, which is black (Bauer 3.7.3.6 to 3.7.3.8). Where a border is open, the
         mode counts there as well: background and idle pattern become black, from the write that sets the mode to the one that ends it.
  tail   A text row that starts in line 244 to 247, or a partial row that starts in line 243, ends below line 250. With the lower border
         open its last lines are visible.

Every candidate is run again, must give the same picture as in the search, and is compared with the expectation after both rules.
Writes build/combo/explained.csv: one row per kind of leftover.    explain.py [workers] [every n-th]"""
import collections
import csv
import gzip
import json
import multiprocessing as mp
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import search as Q  # noqa: E402
import numpy as np  # noqa: E402
import combos as X  # noqa: E402
import scenes as Z  # noqa: E402
import sched as K  # noqa: E402
import score as C  # noqa: E402

FONT = [None]
SPRITE = np.isin(np.arange(16), (8, 9, 10, 13, 14, 15))


def tail(w, exp, cfg, dump):
    """The lines of the last text row that lie below line 250, drawn from memory with a model of the VIC's row buffer."""
    pos, mode = cfg
    top = 51 if pos is None else 74 + pos[2]
    first = 0 if pos is None else 40 * pos[0] + pos[1]
    if FONT[0] is None:
        ram = w.r.mods["C64MEM"][0] + 4
        FONT[0] = (dump[ram + 0x4C00:ram + 0x5000], bytes(c & 15 for c in w.r.m.s.mem(0xD800, 1024, w.r.io)), dump[ram + 0x5000:ram + 0x5800])
    vm, col, font = FONT[0]
    buf, last = [], (247 - top) // 8
    for r in range(last + 1):
        m = mode[r] if r < len(mode) else 0
        i = first + 40 * r
        own = [(vm[(i + x) % 1024], col[(i + x) % 1024]) for x in range(40)]
        if m != X.DROP:
            buf = (buf[:m] + [(0xFF, 0)] * 3 + own[m + 3:])[:40] if m else own
    if m == X.DROP:
        return
    y0 = top + 8 * last                    # a partial row shows its line 7 first, then lines 0 to 7
    for y in range(251, y0 + (9 if m else 8)):
        c = y - y0 - (1 if m else 0)
        for x, (ch, co) in enumerate(buf):
            line, bits = exp[y * 504 + 136 + 8 * x:y * 504 + 144 + 8 * x], font[ch * 8 + c]
            for b in range(8):
                if not SPRITE[line[b]]:
                    line[b] = co if bits >> (7 - b) & 1 else 11


def dark(exp, b):
    """Changes exp; returns the pixels within 8 of a switch (the tolerance of the score) where the colour before it is right as well."""
    near, before = np.zeros(C.N, bool), exp.copy()
    d = sorted((t, e.val) for e, t, _, _ in b["plan"] if e.reg == K.D011)
    for (t, v), (u, _) in zip(d, d[1:] + [(K.T(300, 1), 0)]):
        if v & 0x60 == 0x60:
            part = exp[Q.C2.pos(t):Q.C2.pos(u)]
            part[(part != 6) & ~SPRITE[part]] = 0
            for p in (Q.C2.pos(t), Q.C2.pos(u)):
                near[p - C.TOL:p + C.TOL] = True
    return near, before


def job(i):
    w, (kind, cfg) = Q.worker(), X.configs()[i]
    rows = [d for d in csv.DictReader(gzip.open(os.path.join(Q.DIR, "layers_%03d.csv.gz" % i), "rt", newline="")) if d["score"] not in ("", "0")]
    rows = rows[i % EVERY[0]::EVERY[0]]
    if not rows:
        return []
    alone, out = w.r.go(Z.build(cfg))["frame"].copy(), []
    for d in rows:
        lay = (int(d["sprites"], 16), int(d["sy"]), d["side"] == "1", d["updown"] == "1")
        row, o, exp, mask, b = Q.layer_row(w, cfg, lay, alone, keep=True)
        same = row[-2] == d["hash"]
        exp = exp.copy()
        near, before = dark(exp, b)
        if lay[3]:
            tail(w, exp, cfg, o["dump"])
        left = o["frame"] != exp
        left &= ~(near & ((o["frame"] == before) | (o["frame"] == 0)))
        judged = np.ones((312, 504), bool)
        have = w.layer_ref(lay[0], lay[1], b["opened"], lay[3])[1]
        for ln in set(b["opened"]) - set(have):
            judged[ln:ln + 2] = False
        left &= judged.ravel()
        out.append((i, kind, d["sprites"], d["sy"], int(lay[2]), int(lay[3]), same, int(d["score"]), int(left.sum()), Q.runs(left, o["frame"], exp)))
    return out


EVERY = [int(sys.argv[2]) if len(sys.argv) > 2 else 1]

if __name__ == "__main__":
    todo = [i for i in range(941) if os.path.exists(os.path.join(Q.DIR, "layers_%03d.csv.gz" % i))]
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6, maxtasksperchild=20) as p:
        rows = [r for x in p.imap_unordered(job, todo, chunksize=1) for r in x]
    n, same = len(rows), sum(r[6] for r in rows)
    print(f"{n} with interaction run again, {same} with the same picture; fully explained: {sum(r[8] == 0 for r in rows)}")
    groups = collections.defaultdict(list)
    for r in rows:
        if r[8]:
            groups[(r[1], r[4], r[5], " ".join(":".join((x.split(":")[0], x.split(":")[2])) for x in r[9].split()[:4]))].append(r)
    path = os.path.join(Q.R.E.ROOT, "build", "combo", "explained.csv")
    with open(path, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow("kind side updown first_lines number least most example_config example_sprites example_sy example_runs".split())
        for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            wr.writerow([*k, len(v), min(r[8] for r in v), max(r[8] for r in v), v[0][0], v[0][2], v[0][3], v[0][9]])
            print(len(v), k, v[0][8], "config", v[0][0], v[0][2], v[0][3], v[0][9][:150])
