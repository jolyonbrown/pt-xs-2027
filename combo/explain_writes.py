#!/usr/bin/env python3
"""Do the extra $D018 and $DD00 writes do anything beyond this simple model?

  A row's 40 characters are fetched once, from the screen memory in force at that moment. A partial row fetches only the columns right of
  its trigger; the others stay what they were, even if they came from another screen. The shapes come from the character set in force
  when each line is drawn. In idle lines the VIC shows the last byte of its bank.

The picture is drawn from the C64's memory by this model and compared in lines 51 to 250, except the lines in which the register was
written. Every different picture of the search is run once.    explain_writes.py [workers]"""
import collections
import csv
import gzip
import multiprocessing as mp
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import search as Q  # noqa: E402
import numpy as np  # noqa: E402
import combos as X  # noqa: E402
import sched as K  # noqa: E402

DROP = X.DROP
MEM = {}


def address(d018, dd00, what):
    bank = (~dd00 & 3) << 14
    return bank + ((d018 >> 4) << 10 if what == "screen" else (d018 >> 1 & 7) << 11)


def font_at(ram, a):
    rom = a & 0x7000 == 0x1000                  # banks 0 and 2: the character ROM; bank 1 holds a copy of it
    a = 0x5000 + (a & 0xFFF) if rom else a
    return ram[a:a + 2048]


def model(ram, col, cfg, spans, reg, val):
    """Window lines 51 to 250 as a list of 200 rows of 320 colours, or None where a line is not modelled. spans: [(from, to)] with `val`."""
    pos, mode = cfg
    top = 51 if pos is None else 74 + pos[2]
    first = 0 if pos is None else 40 * pos[0] + pos[1]

    def at(t):
        r = {K.D018: 0x34, K.DD00: 0x06}
        if any(a < t <= b for a, b in spans):
            r[reg] = val
        return r[K.D018], r[K.DD00]
    out = np.full((200, 320), 11, np.uint8)

    def idle(y):                                # the last byte of the bank; in bank 3 that is $FFFF, the interrupt vector
        v = ram[((~at(K.T(y, 35))[1] & 3) << 14) + 0x3FFF]
        return np.array([0 if v >> (7 - b % 8) & 1 else 11 for b in range(320)], np.uint8)
    if pos is not None:
        out[:23 + pos[2]] = 0
    buf, late = [], False

    def text(y, c):
        if y > 250:
            return
        ram_font = font_at(ram, address(*at(K.T(y, 35)), "font"))
        for x, (ch, co) in enumerate(buf):
            bits = ram_font[ch * 8 + c]
            for b in range(8):
                out[y - 51, 8 * x + b] = co if bits >> (7 - b) & 1 else 11
    for r in range((247 - top) // 8 + 1):
        m, y, i = mode[r] if r < len(mode) else 0, top + 8 * r, first + 40 * r
        scr = address(*at(K.T(y, 14 + m) if m not in (0, DROP) else K.T(y, 15)), "screen")
        own = [(ram[scr + (i + x) % 1024], col[(i + x) % 1024]) for x in range(40)]
        if m == 0:
            buf = own
            for c in range(8):
                text(y + c, c)
        elif m == DROP:
            for k in range(8):
                if y + k <= 250:
                    out[y + k - 51] = idle(y + k)
            if late:
                text(y, 7)
            else:                               # idle in the first line, the last line of the row above in the second
                text(y + 1, 7)
        else:
            buf = (buf[:m] + [(0xFF, 0)] * 3 + own[m + 3:])[:40]
            text(y, 7)
            for c in range(7):
                text(y + 1 + c, c)
        late = m not in (0, DROP)
    if late:
        text(top + 8 * ((247 - top) // 8) + 8, 7)
    return out


def job(j):
    scene, k, cands = j
    w, (name, cfg, lay, _) = Q.worker(), X.SCENES[scene]
    reg, val = X.WRITES[k]
    refs, out = Q.scene_refs(w, scene, k), []
    for ln, cy, g, h, sc, n in cands:
        r = Q.write_row(w, scene, k, ln, cy, g, *refs, keep=True)
        row, o = r[0], r[1]
        v, d = w.r.mods["C64MEM"][0] + 4, o["dump"]
        if not MEM:
            MEM["col"] = bytes(c & 15 for c in w.r.m.s.mem(0xD800, 1024, w.r.io))
        t = K.T(ln, cy)
        end = t + g if g else K.T(300, 1)
        exp = model(d[v:v + 65536], MEM["col"], cfg, [(t, end)], reg, val)
        f = o["frame"].reshape(312, 504)[51:251, 136:456]
        diff = (f != exp) & ~np.isin(f, (8, 9, 10, 13, 14, 15))
        for x in {ln, (end - 1) // 63}:
            if 51 <= x <= 250:
                diff[x - 51] = False
        lines = sorted({int(y) + 51 for y in np.flatnonzero(diff.any(1))})
        out.append((name, reg, val, ln, cy, g, n, int(sc), row[-2] == h, int(diff.sum()), lines[:8]))
    return out


if __name__ == "__main__":
    first, count = {}, collections.Counter()
    for d in csv.DictReader(gzip.open(os.path.join(Q.R.E.ROOT, "results", "combination-writes.csv.gz"), "rt", newline="")):
        if d["reg"] in ("d018", "dd00") and d["status"] != "nofit":
            s, k = int(d["scene"]), X.WRITES.index((int(d["reg"], 16), int(d["value"])))
            key = (s, k, d["hash"], d["length"])
            count[key] += 1
            first.setdefault(key, (int(d["line"]), int(d["cycle"]), int(d["length"]), d["hash"], d["score"]))
    jobs = collections.defaultdict(list)
    for key, c in first.items():
        jobs[key[:2]].append((*c, count[key]))
    todo = [(s, k, v[i:i + 60]) for (s, k), v in jobs.items() for i in range(0, len(v), 60)]
    if len(sys.argv) > 2:
        todo = [(s, k, v[::int(sys.argv[2])]) for s, k, v in todo]
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6, maxtasksperchild=20) as p:
        rows = [r for x in p.imap_unordered(job, todo, chunksize=1) for r in x]
    print(f"{len(rows)} different pictures (of {sum(count.values())} runs), {sum(r[8] for r in rows)} the same as in the search; "
          f"as the model says: {sum(r[9] == 0 for r in rows)}")
    left = sorted((r for r in rows if r[9]), key=lambda r: -r[9])
    for r in left[:25]:
        print(r[0], hex(r[1]), hex(r[2]), f"line {r[3]} cycle {r[4]} length {r[5]}: {r[9]} pixels, lines {r[10]} (score {r[7]}, {r[6]} runs)")
