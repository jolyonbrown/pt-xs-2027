#!/usr/bin/env python3
"""Measure the offset between the monitor's cycle number and Bauer's (1-63).

Anchor: $D012 changes at the start of Bauer's cycle 1 (every line but 0). The smallest
monitor cycle at which a CPU read returns the new line is therefore Bauer's cycle 1."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lab"))
import run  # noqa: E402

out = os.path.join(run.ROOT, "build", "cycle_ref")
prg, _, _ = run.compile_c(os.path.join(run.ROOT, "calib", "cycle_ref.c"), out)
_, _, rows = run.capture(prg, out, 1, 2, png=False, trace=("load d012 d012", "store d000 d02e"))
seen = run.labels(prg)["seen"]
reads = [t for t in rows if t["op"] == "load" and "LDA $D012" in t["text"]]
# A is shown after the load, so it is the value read
res = {}
for t in reads:
    res.setdefault(t["cycle"], set()).add(t["a"] - (t["line"] & 255))
print(len(reads), "reads; monitor cycle -> value read minus monitor's line")
for c in sorted(res):
    print(c, sorted(res[c]), end="; ")
print()
