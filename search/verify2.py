#!/usr/bin/env python3
"""After the run: a random sample of rows made again, in random order, half of them on a machine whose power-on RAM was random
(the saved states of controls.py). Every field must be equal, also for candidates that were called unrealisable."""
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
import space as X  # noqa: E402
import space2 as X2  # noqa: E402

ORIG = L.snapshot


def other_ram(screen, irq):
    return os.path.join(L.DIR, "seeds", f"{screen}_{irq}_3.vsf")


def work(job, R=[None]):
    k, ram = job
    R[0] = R[0] or Q.Runner(f"v{os.getpid()}")
    k, cy = divmod(k, 63)
    k, gi = divmod(k, X2.NG)
    k, vi = divmod(k, X2.NV)
    s, p = divmod(k, X2.NP)
    reg, a = X2.values(s)[vi]
    L.snapshot = other_ram if ram else ORIG
    refs = Q.Refs(s, vi, R[0].static((s, reg, X.base(s)[reg], "S")))
    row = [job[0]] + R[0].pair(s, p, reg, a, X2.GAP_LIST[gi], cy + 1, refs)
    with gzip.open(Q.chunk_file((s, p, vi)), "rt", newline="") as f:
        old = next(r for i, r in enumerate(csv.reader(f)) if i == gi * 63 + cy)
    return job, [str(x) for x in row] == old, old[7], old[8]


def main():
    n, seed = int(sys.argv[1]), int(sys.argv[2])
    r = random.Random(seed)
    jobs = [(k, i % 2) for i, k in enumerate(r.sample(range(X2.TOTAL), n))]
    with mp.Pool(6) as p:
        res = p.map(work, jobs, chunksize=20)
    st = collections.Counter(x[2] for x in res)
    print(f"{n} random rows made again (seed {seed}): {dict(st)}, {len({x[3] for x in res if x[3]})} distinct pictures")
    for ram, name in ((0, "same saved state"), (1, "random power-on RAM")):
        x = [y for y in res if y[0][1] == ram]
        print(f"  {name}: {len(x)} rows, {sum(not y[1] for y in x)} differ {[y[0][0] for y in x if not y[1]][:5]}")
    ok = all(x[1] for x in res)
    print("PASS" if ok else "FAIL")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
