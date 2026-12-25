#!/usr/bin/env python3
"""The reference files that were kept when the generator changed (SEARCHLOG 18) must not depend on that change: 2,000 of them are
made again with the program as it is now, at least one for every screen, line and register, and compared byte for byte.
Also compares the 268 files that had to be made again with their old version."""
import collections
import multiprocessing as mp
import os
import random
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level2 as Q  # noqa: E402
import space2 as X2  # noqa: E402

KEPT = Q.REFS
TMP = os.path.join(Q.DIR, "remake")
OLD = os.path.join(Q.DIR, "before_opcode_fix", "refs")


def work(job):
    Q.REFS = TMP
    n = Q.make_ref(job)
    new = Q.ref_file(*job[:3])
    a, b = (open(p, "rb").read() for p in (new, os.path.join(KEPT, os.path.basename(new))))
    ha, hb = (Q.read_ref_head(p)[0]["rows"] for p in (new, os.path.join(KEPT, os.path.basename(new))))
    os.remove(new)
    return job, n, a == b, sum(x != y for x, y in zip(ha, hb)) + abs(len(ha) - len(hb))


def main():
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP)
    old = set(os.listdir(OLD))
    kept = [j for j in Q.ref_jobs() if os.path.basename(Q.ref_file(*j[:3])) not in old]
    r = random.Random(20261225)
    r.shuffle(kept)
    group = lambda j: (j[0], j[1], X2.values(j[0])[j[2]][0])  # noqa: E731
    first = {}
    for j in kept:
        first.setdefault(group(j), j)
    pick = list(first.values())
    chosen = {j[:3] for j in pick}
    pick += [j for j in kept if j[:3] not in chosen][:max(0, 2000 - len(pick))]
    r.shuffle(pick)
    with mp.Pool(6, maxtasksperchild=20) as p:
        res = list(p.imap_unordered(work, pick))
    bad = [x for x in res if not x[2]]
    print(f"{len(res)} of {len(kept)} kept files made again ({len(first)} combinations of screen, line and register, all covered), "
          f"{sum(x[1] for x in res)} single writes: {len(bad)} files differ {[x[0][:3] for x in bad[:5]]}")
    c = collections.Counter()
    for f in sorted(old):
        a, b = (Q.read_ref_head(os.path.join(d, f))[0]["rows"] for d in (OLD, KEPT))
        c["rows"] += len(a)
        c["rows that differ"] += sum(x != y for x, y in zip(a, b))
    print("the files that had to be made again, old against new version:", dict(c))
    shutil.rmtree(TMP)
    print("PASS" if not bad and len(res) >= 2000 else "FAIL")
    sys.exit(bool(bad) or len(res) < 2000)


if __name__ == "__main__":
    main()
