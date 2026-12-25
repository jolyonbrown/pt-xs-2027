#!/usr/bin/env python3
"""How much $D011 interaction belongs to the instruction after a write and not to the schedule (SEARCHLOG 18)?

    mark_opcode.py lists     every $D011 pair in results/level2-*.csv: unchanged / partly / only because of the opcode -> results/level2-opcode.csv
    mark_opcode.py share     the same for a random sample of all $D011 pairs with interaction: the false share of the totals

Only pairs with all their reference frames (status ok): for the others the test would also make frames that were missing (SEARCHLOG 22)."""
import collections
import csv
import json
import multiprocessing as mp
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import check_opcode as K  # noqa: E402
import level2 as Q  # noqa: E402
import space as X  # noqa: E402
import space2 as X2  # noqa: E402
import table2 as T2  # noqa: E402

RES = os.path.join(Q.E.ROOT, "results")
OUT = os.path.join(RES, "level2-opcode.csv")
LISTS = ["level2-archive.csv", "level2-top.csv", "level2-described.csv"]


def mark(inter, left):
    return "unchanged" if left == inter else "partly" if left else "only because of the opcode"


def test(cands):
    with mp.Pool(6, maxtasksperchild=20) as p:
        res = p.map(K.effect_one, cands, chunksize=20)
    assert all(res), "a listed pair has no interaction when made again"
    return {c: (i, n) for c, i, n in res}


def lists():
    want = {}
    for f in LISTS:
        path = os.path.join(RES, f)
        if os.path.exists(path):
            for d in csv.DictReader(open(path, newline="")):
                if int(d["reg"]) == X.D011 and int(d["inter"]) and d["status"] == "ok":
                    c = tuple(int(d[k]) for k in ("screen", "pattern", "vi", "gap", "cycle"))
                    want.setdefault(c, (int(d["key"]), int(d["inter"]), set()))[2].add(f)
    res = test(sorted(want))
    n = collections.Counter()
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "interaction", "interaction_with_same_opcode", "mark", "lists"])
        for c, (key, inter, fs) in sorted(want.items()):
            assert res[c][0] == inter, (c, res[c], inter)
            n[mark(*res[c])] += 1
            w.writerow([key, inter, res[c][1], mark(*res[c]), " ".join(sorted(fs))])
    print(len(want), "listed $D011 pairs:", dict(n))


def share(n=12000):
    t = T2.Table()
    idx = np.flatnonzero((t.ri == t.regs.index(X.D011)) & (t.inter > 0) & (t.status == 0))
    pick = random.Random(20261227).sample(idx.tolist(), n)
    rows = [t.row(k) for k in pick]
    cands = [tuple(d[k] for k in ("screen", "pattern", "vi", "gap", "cycle")) for d in rows]
    res = test(cands)
    c = collections.Counter(mark(*res[x]) for x in cands)
    big = [x for x in cands if res[x][0] > 512]
    cb = collections.Counter(mark(*res[x]) for x in big)
    out = dict(d011_with_interaction=len(idx), sample=n, all=dict(c), over_512=len(big), over_512_marks=dict(cb),
               false_share=c["only because of the opcode"] / n, partly_share=c["partly"] / n)
    out["by_gap"] = {str(g): [sum(x[3] == g for x in cands), sum(x[3] == g and not res[x][1] for x in cands)] for g in X2.GAP_LIST}
    with open(os.path.join(Q.DIR, "opcode_share.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "interaction", "interaction_with_same_opcode"])
        w.writerows([d["key"], *res[x]] for d, x in zip(rows, cands))
    json.dump(out, open(os.path.join(Q.DIR, "opcode_share.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"lists": lists, "share": share}[sys.argv[1]]()
