#!/usr/bin/env python3
"""Contact sheets of level 1. Run after summary.py.

 results/sheets/archive_N.png   one candidate for every occupied cell of the archive
 results/sheets/kinds_N.png     per register: candidates that differ most in where the surprise is, at most KINDS per register
                                and screen, chosen greedily by the overlap of the coarse maps, largest groups first
Every picture is produced again and its hash compared with the one of the big run."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import analyse as A  # noqa: E402
import sheets as Z  # noqa: E402

DIR = os.path.join(A.RES, "sheets")
PER = 24


def bits(m):
    return np.unpackbits(np.frombuffer(bytes.fromhex(m), np.uint8)).astype(bool)


def kinds(h, most):
    """Greedy: the largest group first, then the group whose map overlaps least with those chosen."""
    g = h.groupby("map").agg(n=("key", "size"), best=("score", "max")).sort_values(["n", "best"], ascending=False)
    maps = np.array([bits(m) for m in g.index])
    chosen, dist = [0], None
    while len(chosen) < min(most, len(g)):
        last = maps[chosen[-1]]
        inter, union = (maps & last).sum(1), (maps | last).sum(1)
        d = 1 - inter / np.maximum(union, 1)
        dist = d if dist is None else np.minimum(dist, d)
        i = int(np.argmax(dist * np.log1p(g.n.to_numpy())))
        if dist[i] < 0.5:
            break
        chosen.append(i)
    out = []
    for i in chosen:
        x = h[h["map"] == g.index[i]].sort_values(["ctrl", "score", "key"], ascending=[False, False, True]).iloc[0].copy()
        x["note"] = f"{int(g.n.iloc[i])} candidates\nwith this map"
        out.append(x)
    return out


def write(name, title, rows, R):
    good = 0
    for k in range(0, len(rows), PER):
        t = Z.render([dict(r) for r in rows[k:k + PER]], R)
        good += sum(x[1] for x in t)
        n = k // PER + 1
        Z.sheet([x[0] for x in t], os.path.join(DIR, f"{name}_{n}.png"), f"{title}  ({n})")
    print(f"{name}: {len(rows)} pictures, {good} with the same hash and score as in the run")


def main():
    os.makedirs(DIR, exist_ok=True)
    d = A.load()
    d["ctrl"] = A.controllability(d)
    h = d[d.hit]
    R = Z.L.Runner("sheets")
    a = pd.read_csv(os.path.join(A.RES, "level1-archive.csv"), dtype={"reg": str, "op": str, "hash": str, "hash3": str, "map": str}, keep_default_na=False)
    rows = []
    for i, x in enumerate(a.to_dict("records")):
        x["tag"], x["note"] = f"A{i + 1}", f"{x['members']} candidates\nin this cell"
        rows.append(x)
    write("archive", "Level 1 archive: one candidate per occupied cell (E0: x64sc 3.7.1 only)", rows, R)
    rows = []
    for (reg, scr), x in h.groupby(["reg", "screen"]):
        rows += kinds(x, 6 if reg == "d011" else 3)
    for i, x in enumerate(rows):
        x["tag"] = f"K{i + 1}"
    write("kinds", "Level 1: different places of surprise, per register and screen (E0: x64sc 3.7.1 only)", rows, R)
    pd.DataFrame(rows)[["tag", "screen", "line", "reg", "value", "cycle", "op", "score", "stolen", "first", "last", "note"]].to_csv(
        os.path.join(A.RES, "level1-kinds.csv"), index=False)
    R.close()


if __name__ == "__main__":
    main()
