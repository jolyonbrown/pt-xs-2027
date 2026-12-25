#!/usr/bin/env python3
"""Level 2: counts, archives (one per register), and the list of what only the restore shows. Reads the table of table2.py; changes no score.

    analyse2.py tables     results/level2-tables.md
    analyse2.py archive    results/level2-archive.csv    best controllability in every occupied cell, per register
    analyse2.py top        results/level2-top.csv        per register the 40 largest interactions, one row per picture
    analyse2.py restore    results/level2-restore.csv    class 2, from the restore-alone frames, one row per picture"""
import collections
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import level2 as Q  # noqa: E402
import space as X  # noqa: E402
import space2 as X2  # noqa: E402
import table2 as T2  # noqa: E402

RES = os.path.join(Q.E.ROOT, "results")
CLASS = ["static frames", "A left", "restore alone", "only the pair"]
SIZE = [1, 9, 65, 513, 2049, 8193, 20481, 40961]             # as level 1: lower limits of the 8 sizes
SIZE_NAMES = ["1-8", "9-64", "65-512", "513-2048", "2049-8192", "8193-20480", "20481-40960", "over 40960"]
STOLEN = [-400, -60, 0, 1, 20, 60, 400]                      # 8 levels of extra stolen cycles
SHARE = [0.001, 0.25, 0.75]                                  # 4 shares outside the window


def cells(t):
    """Cell number of every row with interaction > 0, else -1: size x share outside the window x stolen cycles (period is always 1)."""
    size = np.searchsorted(SIZE, t.inter, side="right") - 1
    share = np.searchsorted(SHARE, (t.side + t.topbottom) / np.maximum(t.inter, 1), side="right")
    st = np.searchsorted(STOLEN, t.stolen, side="right")
    return np.where(t.inter > 0, (size * 4 + share) * 8 + st, -1).astype(np.int16)


def shift(a, step):
    out = np.zeros_like(a)
    if step > 0:
        out[:-step] = a[step:]
    else:
        out[-step:] = a[:step]
    return out


def neighbours(t):
    """For every row, how many of its six neighbours (cycle, gap, value -1/+1 in the lists) have interaction too and another picture."""
    hit, pic = t.inter > 0, np.asarray(t.hash)
    out = np.zeros(X2.TOTAL, np.uint8)
    axes = [(1, t.cycle < 63), (-1, t.cycle > 1), (63, t.gi < X2.NG - 1), (-63, t.gi > 0)]
    v = 63 * X2.NG
    same_up = (t.vi < X2.NV - 1) & (shift(t.ri, v) == t.ri)
    same_dn = (t.vi > 0) & (shift(t.ri, -v) == t.ri)
    for step, ok in axes + [(v, same_up), (-v, same_dn)]:
        out += ok & hit & shift(hit, step) & (shift(pic, step) != pic)
    return out


def tables():
    t = T2.Table()
    ran, cl = t.ran, t.cls
    o = []

    def table(title, first, names, key, extra=None):
        o.append(f"\n## {title}\n\n| {first} | candidates | not realisable | run | " + " | ".join(CLASS) + " | only the pair, share of run | interaction > 512 | distinct pictures, only the pair |\n|" + "---|" * 11 + "\n")
        for i, n in enumerate(names):
            m = key == i
            r = m & ran
            c = np.bincount(cl[r], minlength=4)
            p = r & (cl == 3)
            o.append(f"| {n} | {m.sum():,} | {(m & ~ran).sum():,} | {r.sum():,} | " + " | ".join(f"{x:,}" for x in c)
                     + f" | {c[3] / max(1, r.sum()):.1%} | {(p & (t.inter > 512)).sum():,} | {len(np.unique(t.hash[p])):,} |\n")
    st = np.bincount(t.status, minlength=len(T2.STATUS))
    p3 = ran & (cl == 3)
    o.append("## Totals\n\n")
    o.append(f"- candidates {X2.TOTAL:,}: " + ", ".join(f"{n} {k:,}" for n, k in zip(T2.STATUS, st)) + "\n")
    o.append(f"- run {ran.sum():,}; distinct pictures {len(np.unique(t.hash[ran])):,}; not steady {int(t.unsteady.sum()):,}\n")
    for i, n in enumerate(CLASS):
        m = ran & (cl == i)
        o.append(f"- class {i}, explained by {n}: {m.sum():,} ({m.sum() / ran.sum():.1%}), {len(np.unique(t.hash[m])):,} distinct pictures\n"
                 if i < 3 else f"- class {i}, {n}: {m.sum():,} ({m.sum() / ran.sum():.1%}), {len(np.unique(t.hash[m])):,} distinct pictures\n")
    o.append(f"- a reference frame is missing in {int((t.status == 1).sum()):,} rows, of these {int(((t.status == 1) & (t.inter > 0)).sum()):,} with interaction\n")
    o.append(f"- extra stolen cycles different from 0: {int((ran & (t.stolen != 0)).sum()):,}, of these without surprise {int((ran & (t.stolen != 0) & (cl == 0)).sum()):,}\n")
    table("By register", "Register", [f"${r:04X}" for r in t.regs], t.ri)
    table("By line pattern", "Pattern", [f"{n} ({', '.join(map(str, ls))})" for n, ls, _ in X2.PATTERNS], t.pat)
    table("By gap", "Gap", X2.GAP_LIST, t.gi)
    table("By screen", "Screen", list(X.SCREENS.values()), t.screen)
    o.append("\n## Size of the interaction: candidates\n\n| Pixels | " + " | ".join(f"${r:04X}" for r in t.regs) + " | all |\n|" + "---|" * (len(t.regs) + 2) + "\n")
    size = np.where(p3, np.searchsorted(SIZE, t.inter, side="right") - 1, -1)
    for i, n in enumerate(SIZE_NAMES):
        c = np.bincount(t.ri[size == i], minlength=len(t.regs))
        o.append(f"| {n} | " + " | ".join(f"{x:,}" for x in c) + f" | {c.sum():,} |\n")
    o.append("\n## By write cycle: candidates with interaction > 0\n\n| Cycle | run | " + " | ".join(f"${r:04X}" for r in t.regs) + " |\n|" + "---|" * (len(t.regs) + 2) + "\n")
    for c in range(1, 64):
        m = t.cycle == c
        h = np.bincount(t.ri[m & p3], minlength=len(t.regs))
        o.append(f"| {c} | {(m & ran).sum():,} | " + " | ".join(f"{x:,}" for x in h) + " |\n")
    cell = cells(t)
    o.append("\n## Archives\n\n| Register | occupied cells of 256 |\n|---|---|\n")
    for i, r in enumerate(t.regs):
        o.append(f"| ${r:04X} | {len(np.unique(cell[(t.ri == i) & p3]))} |\n")
    with open(os.path.join(RES, "level2-tables.md"), "w") as f:
        f.write("".join(o))
    print("".join(o))


def write_rows(path, rows):
    cols = list(rows[0])
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)


def archive():
    t = T2.Table()
    cell, ctrl = cells(t), neighbours(t)
    np.save(os.path.join(T2.TAB, "ctrl2.npy"), ctrl)
    rows = []
    for i, r in enumerate(t.regs):
        idx = np.flatnonzero((t.ri == i) & (cell >= 0) & (t.status == 0))
        if not len(idx):
            idx = np.flatnonzero((t.ri == i) & (cell >= 0))
        order = np.lexsort((idx, -t.inter[idx], -ctrl[idx].astype(int), cell[idx]))
        idx = idx[order]
        cs, first, n = np.unique(cell[idx], return_index=True, return_counts=True)
        for j in sorted(range(len(cs)), key=lambda j: -int(t.inter[idx[first[j]]])):
            k = idx[first[j]]
            rows.append({**t.row(k), "cell": int(cs[j]), "members": int(n[j]), "ctrl": int(ctrl[k])})
    write_rows(os.path.join(RES, "level2-archive.csv"), rows)
    print(len(rows), "cells;", collections.Counter(f"{r['reg']:04x}" for r in rows))


def top(n=40):
    t = T2.Table()
    ctrl = np.load(os.path.join(T2.TAB, "ctrl2.npy"))
    rows = []
    for i in range(len(t.regs)):
        idx = np.flatnonzero((t.ri == i) & (t.inter > 0) & (t.status == 0))
        idx = idx[np.lexsort((idx, -t.inter[idx]))]
        h, first, k = np.unique(t.hash[idx], return_index=True, return_counts=True)
        for j in np.argsort(first)[:n]:
            rows.append({**t.row(idx[first[j]]), "same_picture": int(k[j]), "ctrl": int(ctrl[idx[first[j]]])})
    write_rows(os.path.join(RES, "level2-top.csv"), rows)
    print(len(rows), "rows")


def restore():
    """Restore-alone frames that surprise and that some class 2 candidate contains, one per picture."""
    t = T2.Table()
    used = collections.Counter()
    idx = np.flatnonzero(t.cls == 2)
    lines0 = np.array([p[1][0] for p in X2.PATTERNS])
    gaps = np.array(X2.GAP_LIST)
    # every line of the pattern has the same restore cycle; count the frame of each line
    for p, (_, ls, _) in enumerate(X2.PATTERNS):
        sel = idx[t.pat[idx] == p]
        for ln in ls:
            tr = 63 * ln + t.cycle[sel].astype(int) + gaps[t.gi[sel]]
            u, n = np.unique(np.stack([t.screen[sel].astype(int), t.vi[sel].astype(int), tr]), axis=1, return_counts=True)
            for (s, v, x), k in zip(u.T.tolist(), n.tolist()):
                used[s, v, x] += k
    del lines0
    pics, frames, total = {}, 0, 0
    for vi, r in T2.ref_rows():
        if r[1] != "R" or r[6] != "ok":
            continue
        total += r[8] > 0
        k = used.get((r[0], vi, 63 * r[2] + r[3]), 0)
        if not r[8] or not k:
            continue
        frames += 1
        d = pics.setdefault(r[7], dict(screen=r[0], line=r[2], cycle=r[3], reg=int(r[4], 16), value=r[5], vi=vi, hash=r[7], score=r[8], first=r[10],
                                       last=r[11], side=r[12], topbottom=r[13], map=r[14], frames=0, pairs=0))
        d["frames"] += 1
        d["pairs"] += k
    rows = sorted(pics.values(), key=lambda d: (d["reg"], -d["score"]))
    write_rows(os.path.join(RES, "level2-restore.csv"), rows)
    print(f"class 2: {len(idx)} candidates; restore-alone frames with a surprise {total}, of these used by class 2 {frames}, distinct pictures {len(rows)}")
    print(collections.Counter(f"{d['reg']:04x}" for d in rows))
    json.dump(dict(candidates=len(idx), surprising=total, frames=frames, pictures=len(rows)), open(os.path.join(Q.DIR, "restore.json"), "w"))


if __name__ == "__main__":
    {"tables": tables, "archive": archive, "top": top, "restore": restore}[sys.argv[1]]()
