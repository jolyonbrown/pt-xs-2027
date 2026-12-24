#!/usr/bin/env python3
"""Calibration 2: opened side borders. Sweeps the CSEL write over all 63 cycles of a line and
looks at the picture: for which cycles does the right border stay away?

Prediction from Bauer (3.9 and the X coordinates of 3.6), before looking at any picture:
X=335 is in cycle 55 (X 332-339) and X=344 in cycle 56 (X 340-347); a CPU write takes effect
after its cycle's first half, so only a write in cycle 56 avoids both comparisons."""
import concurrent.futures as cf
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lab"))
import numpy as np  # noqa: E402
import run  # noqa: E402

SRC = os.path.join(run.ROOT, "calib", "side_border.c")
BORDER, BACK = 14, 2
X0 = 112          # picture column of sprite X coordinate 0 (display window: column 136 = X 24)


def one(phase, frames=2):
    out = os.path.join(run.ROOT, "build", "side_border_sweep", f"p{phase}")
    prg, _, _ = run.compile_c(SRC, out, defines=(f"PHASE={phase}",))
    raw, _, rows = run.capture(prg, out, frames, skip=6, png=False)
    writes = {t["bauer"] for t in rows if t["addr"] == 0xD016 and t["value"] == 0 and 55 <= t["bline"] <= 245}
    a = np.frombuffer(raw[-1], np.uint8).reshape(312, 504)[60:241]
    right = a[:, X0 + 344:X0 + 380]             # right border, visible part
    left = a[:, X0 - 24:X0 + 24]                # left border of the same lines
    return writes, float((right != BORDER).mean()), float((left != BORDER).mean()), len(set(raw))


def main():
    with cf.ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, range(20, 83)))
    seen, table = set(), {}
    for writes, right, left, n in res:
        assert len(writes) == 1, f"write not in one fixed cycle: {writes}"
        c = writes.pop()
        table[c] = (right, left, n)
    missing = set(range(1, 64)) - set(table)
    opened = [c for c in sorted(table) if table[c][0] == 1.0]
    partly = [c for c in sorted(table) if 0 < table[c][0] < 1.0]
    print("cycles covered:", 63 - len(missing), "of 63")
    print("right border fully open for a write in cycle:", opened, " partly:", partly)
    print("left border open at those cycles:", [table[c][1] for c in opened])
    print("distinct frames in each run:", {t[2] for t in table.values()})
    ok = opened == [56] and not missing
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
