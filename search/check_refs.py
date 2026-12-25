#!/usr/bin/env python3
"""The "A left" frames of level 2 are level 1 candidates, made by another program with another harness build: in the five lines
both levels use (48, 130, 132, 135, 250) every picture and every score must be the same. Reads results/level1.csv.gz."""
import collections
import csv
import gzip
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level2 as Q  # noqa: E402
import table2 as T2  # noqa: E402


def main():
    new = {}
    st = collections.Counter()
    for _, r in T2.ref_rows():
        st[r[1], r[6]] += 1
        if r[1] == "L" and r[6] == "ok" and r[2] in (48, 130, 132, 135, 250):
            new[r[0], r[2], r[4], r[5], r[3]] = (r[7], r[8])
    print("reference frames:", dict(st))
    n = bad = 0
    pics = set()
    with gzip.open(os.path.join(Q.E.ROOT, "results", "level1.csv.gz"), "rt", newline="") as f:
        for d in csv.DictReader(f):
            if d["status"] not in ("ok", "late"):
                continue
            k = (int(d["screen"]), int(d["line"]), d["reg"], int(d["value"]), int(d["cycle"]))
            if k in new:
                n += 1
                pics.add(d["hash"])
                if (d["hash"], int(d["score"])) != new[k]:
                    bad += 1
                    if bad < 6:
                        print("differs", k, d["hash"], d["score"], new[k])
    print(f"level 1 candidates among the A-left frames: {n} of {len(new)}, {len(pics)} distinct pictures, {bad} differ in picture or score")
    print("PASS" if not bad and n == len(new) else "FAIL")
    sys.exit(bool(bad) or n != len(new))


if __name__ == "__main__":
    main()
