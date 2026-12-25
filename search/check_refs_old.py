#!/usr/bin/env python3
"""Why some A-left frames of level 2 differ from the same candidate in level 1 (check_refs.py): the saved states of level 1 hold another build of
the harness, and some pictures show that memory. Test: the level 2 program on the saved states of level 1 must give level 1's
picture for every such candidate. As many candidates that did not differ are run too."""
import collections
import csv
import gzip
import multiprocessing as mp
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level1 as L  # noqa: E402
import level2 as Q  # noqa: E402
import score as C  # noqa: E402
import table2 as T2  # noqa: E402

OLD = os.path.join(Q.E.ROOT, "build", "level1_frozen")


def work(c, R=[None]):
    k, want = c
    if R[0] is None:
        L.snapshot = lambda s, i: os.path.join(OLD, f"base_{s}_{i}.vsf")
        R[0] = Q.Runner(f"o{os.getpid()}")
    b = R[0].left(k[0], k[1], int(k[2], 16), k[3], k[4])
    return k, b is not None and C.digest(R[0].parts(b)[0]) == want


def main():
    new = {(r[0], r[2], r[4], r[5], r[3]): r[7] for _, r in T2.ref_rows() if r[1] == "L" and r[6] == "ok" and r[2] in (48, 130, 132, 135, 250)}
    diff, same = [], []
    with gzip.open(os.path.join(Q.E.ROOT, "results", "level1.csv.gz"), "rt", newline="") as f:
        for d in csv.DictReader(f):
            k = (int(d["screen"]), int(d["line"]), d["reg"], int(d["value"]), int(d["cycle"]))
            if d["hash"] and k in new:
                (same if d["hash"] == new[k] else diff).append((k, d["hash"]))
    jobs = diff + random.Random(5).sample(same, 3000)
    with mp.Pool(6) as p:
        res = dict(p.imap_unordered(work, jobs, chunksize=20))
    bad = [k for k, _ in diff if not res[k]]
    bad2 = [k for k in res if not res[k] and k not in dict(diff)]
    print(f"{len(diff)} candidates with another picture than in level 1: on the saved states of level 1 {len(diff) - len(bad)} give level 1's picture, {len(bad)} do not "
          f"{collections.Counter((k[1], k[2]) for k in bad)} {bad[:3]}")
    print(f"3000 others, same test: {len(bad2)} differ {bad2[:3]}")
    print("PASS" if not bad and not bad2 else "FAIL")
    sys.exit(bool(bad or bad2))


if __name__ == "__main__":
    main()
