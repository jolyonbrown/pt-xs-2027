#!/usr/bin/env python3
"""Writes the tables of results/level1-summary.md (to results/level1-tables.md) and the representatives (results/level1-archive.csv)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import analyse as A  # noqa: E402
import space as X  # noqa: E402

O = []


def p(*a):
    O.append(" ".join(str(x) for x in a))


def table(t, index_names):
    p("| " + " | ".join(list(index_names) + list(t.columns)) + " |")
    p("|" + "---|" * (len(index_names) + len(t.columns)))
    for i, r in t.iterrows():
        i = i if isinstance(i, tuple) else (i,)
        p("| " + " | ".join([str(x) for x in i] + [f"{x:,.1%}" if str(c).startswith("share") else f"{int(x):,}" for c, x in r.items()]) + " |")
    p("")


def rates(d, by):
    g = d.groupby(by, sort=False)
    t = pd.DataFrame({"candidates": g.size(), "unrealisable": g.real.apply(lambda x: (~x).sum()), "run": g.real.sum()})
    r = d[d.real].groupby(by, sort=False)
    t["score > 0"] = r.hit.sum()
    t["share of run"] = (t["score > 0"] / t["run"]).astype(float)
    t["score > 512"] = r.score.apply(lambda x: (x > 512).sum())
    t["distinct pictures"] = r["hash"].nunique()
    t["distinct, score > 0"] = d[d.hit].groupby(by, sort=False)["hash"].nunique()
    return t.fillna(0)


def main():
    d = A.load()
    d["scr"] = d.screen.map(X.SCREENS)
    d["cls"] = d.line.map(lambda l: f"{l} {X.LINES[l]}")
    r = d[d.real]
    h = r[r.hit]
    p("## Totals\n")
    p(f"- candidates {len(d):,}; unrealisable {int((~d.real).sum()):,}; run {len(r):,}; status {r.status.value_counts().to_dict()}")
    p(f"- score > 0: {len(h):,} ({len(h) / len(r):.1%} of those run)")
    p(f"- distinct pictures {r['hash'].nunique():,}; with score > 0 {h['hash'].nunique():,}; distinct coarse maps (screen, register, map) {len(h.drop_duplicates(['screen', 'reg', 'map'])):,}")
    s = r[r.same]
    p(f"- control, value already there: {len(s):,} writes, {int(s.hit.sum())} with a score, {s['hash'].nunique()} distinct pictures (4 base screens)")
    n = r[(r["hash3"] != "")]
    p(f"- pictures that differ between the two captured frames: {len(n):,}")
    p(f"- extra stolen cycles different from 0: {int((r.stolen != 0).sum()):,}, of these without a surprise {int(((r.stolen != 0) & ~r.hit).sum()):,}\n")
    p("## By register\n"); table(rates(d, "reg").rename(index=lambda x: "$" + x.upper()), ["Register"])
    p("## By line class\n"); table(rates(d, "cls"), ["Line"])
    p("## By screen\n"); table(rates(d, "scr"), ["Screen"])
    p("## By register and screen: candidates with score > 0\n")
    t = h.pivot_table(index="reg", columns="scr", values="key", aggfunc="count", fill_value=0)[list(X.SCREENS.values())]
    table(t.rename(index=lambda x: "$" + x.upper()), ["Register"])
    p("## By cycle: candidates with score > 0, and share of those run\n")
    p("`$D011` apart, because it hides everything else.\n")
    t = pd.DataFrame({"run": r[r.reg == "d011"].groupby("cycle").size(), "$D011": h[h.reg == "d011"].groupby("cycle").size()})
    t["share"] = (t["$D011"] / t["run"]).astype(float)
    others = ["d016", "d018", "dd00", "d015", "d017", "d01b", "d01c", "d01d", "d000", "d001"]
    for g in others:
        t["$" + g.upper()] = h[h.reg == g].groupby("cycle").size()
    table(t.fillna(0), ["Cycle"])
    p("## Size of the surprise\n")
    cut = pd.cut(h.score, A.SIZE, right=False, labels=A.SIZE_NAMES)
    t = pd.crosstab(cut, h.reg)[["d011"] + [x for x in others if x in set(h.reg)]]
    t["all"] = t.sum(axis=1)
    table(t.rename(columns=lambda x: x if x == "all" else "$" + x.upper()), ["Pixels"])
    p("## $D011 by the bits that change\n")
    q = r[r.reg == "d011"].copy()
    x = q.value ^ q.base
    q["bits"] = ["+".join(k for k, m in (("mode", 0x60), ("DEN", 0x10), ("RSEL", 8), ("YSCROLL", 7)) if v & m) or "nothing" for v in x]
    g = q.groupby("bits")
    t = pd.DataFrame({"run": g.size(), "score > 0": g.hit.sum()})
    t["share"] = (t["score > 0"] / t["run"]).astype(float)
    t["score > 512"] = g.score.apply(lambda v: (v > 512).sum())
    table(t.sort_values("share"), ["Bits changed"])
    a = A.archive(d[d.real])
    a["ctrl"] = A.controllability(d).reindex(a.index)
    cells = a.groupby(["size", "share", "steal", "period"])
    p("## Archive\n")
    p(f"{cells.ngroups} of 768 cells are occupied (8 sizes x 4 shares outside the window x 8 levels of extra stolen cycles x steady or not).\n")
    reps = a.sort_values(["ctrl", "score", "key"], ascending=[False, False, True]).groupby(["size", "share", "steal", "period"]).head(1)
    reps = reps.assign(members=cells["key"].transform("size").reindex(reps.index)).sort_values(["size", "share", "steal"], ascending=[False, False, True])
    reps.drop(columns=["scr", "cls", "real", "hit", "same"]).to_csv(os.path.join(A.RES, "level1-archive.csv"), index=False)
    with open(os.path.join(A.RES, "level1-tables.md"), "w") as f:
        f.write("\n".join(O) + "\n")
    print("\n".join(O))


if __name__ == "__main__":
    main()
