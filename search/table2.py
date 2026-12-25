#!/usr/bin/env python3
"""Level 2 rows as compact columns.

    table2.py collect    build/level2/table/*.npy from the chunk files; also checks that no candidate is missing or double
    table2.py export     build/level2/level2-SCREEN-PATTERN.csv.gz: all raw rows
    table2.py refs       build/level2/refs.csv.gz: one row per reference frame"""
import csv
import gzip
import json
import multiprocessing as mp
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import level2 as Q  # noqa: E402
import space as X  # noqa: E402
import space2 as X2  # noqa: E402

TAB = os.path.join(Q.DIR, "table")
STATUS = ["ok", "noref", "cpu", "bus", "pattern", "late", "failed", "jam"]
INTS = dict(score=np.int32, beyond=np.int32, inter=np.int32, first=np.int16, last=np.int16, lines=np.int16, side=np.int32, topbottom=np.int32, stolen=np.int16)
TEXTS = ("map", "smap", "perline", "state")


def one(c):
    with gzip.open(Q.chunk_file(c), "rt", newline="") as f:
        rows = list(csv.reader(f))
    k0 = X2.key(*c, 0, 1)
    assert [int(r[0]) for r in rows] == list(range(k0, k0 + 882)), c
    col = list(zip(*rows))
    d = {n: col[Q.FIELDS.index(n)] for n in ("status", "hash", "hash3", *INTS, *TEXTS)}
    out = {"status": np.array([STATUS.index(x) for x in d["status"]], np.uint8),
           "hash": np.array([int(x or "0", 16) for x in d["hash"]], np.uint64),
           "unsteady": np.array([x != "" for x in d["hash3"]])}
    for n, t in INTS.items():
        out[n] = np.array([int(x or 0) for x in d[n]], t)
    return k0, out, {n: d[n] for n in TEXTS}


def collect():
    os.makedirs(TAB, exist_ok=True)
    cols, ids = {}, {n: {"": 0} for n in TEXTS}
    text = {n: np.zeros(X2.TOTAL, np.int32) for n in TEXTS}
    seen = 0
    with mp.Pool(4) as p:
        for k0, out, tx in p.imap_unordered(one, Q.chunk_list(), chunksize=8):
            for n, v in out.items():
                cols.setdefault(n, np.zeros(X2.TOTAL, v.dtype))[k0:k0 + 882] = v
            for n, v in tx.items():
                t = ids[n]
                text[n][k0:k0 + 882] = [t.setdefault(x, len(t)) for x in v]
            seen += 882
    assert seen == X2.TOTAL
    for n, v in {**cols, **text}.items():
        np.save(os.path.join(TAB, n + ".npy"), v)
    with open(os.path.join(TAB, "texts.json"), "w") as f:
        json.dump({n: list(t) for n, t in ids.items()}, f)
    print(seen, "rows; distinct", {n: len(t) for n, t in ids.items()})


class Table:
    """Columns as attributes; key columns are computed. idx(...) selects."""

    def __init__(self):
        for f in os.listdir(TAB):
            if f.endswith(".npy"):
                setattr(self, f[:-4], np.load(os.path.join(TAB, f), mmap_mode="r"))
        self.texts = json.load(open(os.path.join(TAB, "texts.json")))
        k = np.arange(X2.TOTAL, dtype=np.int64)
        self.cycle = (k % 63 + 1).astype(np.uint8)
        self.gi = (k // 63 % X2.NG).astype(np.uint8)
        self.vi = (k // (63 * X2.NG) % X2.NV).astype(np.uint8)
        self.pat = (k // (63 * X2.NG * X2.NV) % X2.NP).astype(np.uint8)
        self.screen = (k // (63 * X2.NG * X2.NV * X2.NP)).astype(np.uint8)
        vals = [X2.values(s) for s in X.SCREENS]
        self.regs = list(dict.fromkeys(r for r, _ in vals[0]))
        lut = np.array([[self.regs.index(r) for r, _ in v] for v in vals], np.uint8)
        val = np.array([[a for _, a in v] for v in vals], np.uint8)
        self.ri = lut[self.screen, self.vi]
        self.value = val[self.screen, self.vi]
        self.ran = self.status <= 1
        self.cls = np.where(self.score == 0, 0, np.where(self.beyond == 0, 1, np.where(self.inter == 0, 2, 3))).astype(np.uint8)

    def row(self, k):
        k = int(k)
        d = dict(key=k, screen=int(self.screen[k]), pattern=int(self.pat[k]), vi=int(self.vi[k]), reg=self.regs[self.ri[k]], value=int(self.value[k]),
                 gap=X2.GAP_LIST[self.gi[k]], cycle=int(self.cycle[k]), cls=int(self.cls[k]), hash=f"{int(self.hash[k]):016x}", status=STATUS[self.status[k]])
        d.update({n: int(getattr(self, n)[k]) for n in INTS})
        d.update({n: self.texts[n][getattr(self, n)[k]] for n in TEXTS})
        return d


def export():
    for s in X.SCREENS:
        for p in range(X2.NP):
            path = os.path.join(Q.DIR, f"level2-{X.SCREENS[s]}-{X2.PATTERNS[p][0]}.csv.gz")
            with gzip.open(path, "wt", newline="", compresslevel=6) as f:
                f.write(",".join(Q.FIELDS) + "\n")
                for vi in range(X2.NV):
                    with gzip.open(Q.chunk_file((s, p, vi)), "rt", newline="") as g:
                        f.write(g.read())
            print(os.path.basename(path), os.path.getsize(path) // 1024, "KB")


def ref_rows():
    for j in Q.ref_jobs():
        head, _ = Q.read_ref_head(Q.ref_file(*j[:3]))
        for r in head["rows"]:
            yield j[2], r


def refs():
    n = 0
    with gzip.open(os.path.join(Q.DIR, "refs.csv.gz"), "wt", newline="", compresslevel=6) as f:
        w = csv.writer(f)
        w.writerow(Q.REF_FIELDS)
        for _, r in ref_rows():
            w.writerow(r)
            n += 1
    print(n, "reference rows")


if __name__ == "__main__":
    {"collect": collect, "export": export, "refs": refs}[sys.argv[1]]()
