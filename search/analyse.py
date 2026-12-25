#!/usr/bin/env python3
"""Reads results/level1.csv.gz; prints the tables of results/level1-summary.md and picks representatives.

Nothing here changes a score. Archive as in section 3 of the proposal: 8 sizes x 4 shares in the border x 8 levels of stolen
cycles x 3 periods. In every occupied cell the representative is the candidate with the best controllability."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import engine as E  # noqa: E402
import space as X  # noqa: E402

RES = os.path.join(E.ROOT, "results")
SIZE = [1, 9, 65, 513, 2049, 8193, 20481, 40961, 10**9]            # pixels: 8 classes
SIZE_NAMES = ["1-8", "9-64", "65-512", "513-2048", "2049-8192", "8193-20480", "20481-40960", "over 40960"]
STOLEN = [-10**6, -400, -60, 0, 1, 20, 60, 400, 10**6]             # extra cycles: 8 classes
SHARE = [-1, 0.001, 0.25, 0.75, 1.01]                              # share of the surprise outside the window


def load():
    d = pd.read_csv(os.path.join(RES, "level1.csv.gz"), dtype={"reg": str, "op": str, "hash": str, "hash3": str, "map": str,
                                                               "log": str, "state": str, "status": str}, keep_default_na=False, low_memory=False)
    for c in ("score", "lines", "first", "last", "side", "topbottom", "stolen"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["base"] = [X.in_force(s, l, int(r, 16)) for s, l, r in zip(d.screen, d.line, d.reg)]
    d["same"] = d.value == d.base
    d["real"] = d.status != "unrealisable"
    d["hit"] = d.score > 0
    return d


def archive(d):
    h = d[d.hit].copy()
    h["size"] = pd.cut(h.score, SIZE, right=False, labels=False)
    h["share"] = pd.cut((h.side + h.topbottom) / h.score, SHARE, right=False, labels=False)
    h["steal"] = pd.cut(h.stolen, STOLEN, right=False, labels=False)
    h["period"] = np.where(h.hash3 == "", 0, 1)
    return h


def controllability(d):
    """How many of the four neighbours (cycle -1, +1; value -1, +1 of the same register) are surprising too, but give a
    different picture. Values are neighbours in the list of space.py."""
    d = d.sort_values("key")
    hit, pic, reg = d.hit.to_numpy(), d["hash"].to_numpy(), d.reg.to_numpy()
    n = len(d)
    out = np.zeros(n, int)
    idx = np.arange(n)
    for step, valid in ((1, d.cycle.to_numpy() < 63), (-1, d.cycle.to_numpy() > 1), (63, None), (-63, None)):
        j = idx + step
        ok = (j >= 0) & (j < n)
        if valid is not None:
            ok &= valid
        j = np.where(ok, j, idx)
        same = (d.screen.to_numpy()[j] == d.screen.to_numpy()) & (d.line.to_numpy()[j] == d.line.to_numpy()) & (reg[j] == reg)
        out += ok & same & hit[j] & (pic[j] != pic)
    return pd.Series(out, index=d.index)


if __name__ == "__main__":
    d = load()
    print(len(d), d.status.value_counts())
