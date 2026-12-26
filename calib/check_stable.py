#!/usr/bin/env python3
"""Calibration 1: is the raster interrupt stable? Compares it with an unstabilised control.

Passes only if the control visibly jitters: a stable result next to a control that does not
move would show nothing."""
import collections
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lab"))
import run  # noqa: E402

FRAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 200
TBASE = 41
SRC = os.path.join(run.ROOT, "calib", "stable_raster.c")


def go(name, *defines):
    out = os.path.join(run.ROOT, "build", name)
    prg, _, _ = run.compile_c(SRC, out, defines=defines)
    et = run.labels(prg)["entry_t"]
    raw, info, rows = run.capture(prg, out, FRAMES, skip=6, png=False,
                                  trace=("store d020 d021", f"store {et:04x} {et:04x}",
                                         "load d012", "store dd0e"))
    # the sync loop ran before the captured frames: find it in the whole log
    allrows = run.vice.parse_trace(os.path.join(out, "monitor.log"))
    start = [t for t in allrows if t["op"] == "store" and t["addr"] == 0xDD0E][-1]
    reads = [t for t in allrows if t["op"] == "load" and t["clock"] < start["clock"]][-4:]
    steps = [b["clock"] - a["clock"] for a, b in zip(reads, reads[1:])]
    print(f"{name}: sync loop period {steps}, last sample {run.bauer(reads[-1]['line'], reads[-1]['cycle'])},"
          f" timer started at {run.bauer(start['line'], start['cycle'])}")
    run.save_png(os.path.join(out, "frame_000.png"), 504, 312, raw[0], PAL)
    entry = collections.Counter(t["value"] for t in rows if t["addr"] == et)
    first = collections.Counter((t["bline"], t["bauer"]) for t in rows
                                if t["addr"] == 0xD020 and t["value"] == 1)
    edges = {tuple(px[y * 504:(y + 1) * 504]) for px in raw for y in (100,)}, \
            {bytes(px[100 * 504:103 * 504]) for px in raw}
    print(f"{name}: timer at entry {dict(sorted(entry.items()))}")
    print(f"  first border write (line, cycle): {dict(sorted(first.items()))}")
    print(f"  distinct pictures of lines 100-102 over {FRAMES} frames: {len(edges[1])}")
    global steps_ok
    # The loop may be done after a single round of 62 (the first sample comes 63 cycles after the
    # poll). A page crossing makes the round 63: then it never homes in (findings, F8).
    steps_ok = steps[-1] == 62 and run.bauer(reads[-1]["line"], reads[-1]["cycle"])[1] == 63
    return entry, first, len(edges[1])


PAL = [(0, 0, 0), (255, 255, 255), (129, 51, 56), (117, 206, 200), (142, 60, 151), (86, 172, 77),
       (46, 44, 155), (237, 241, 113), (142, 80, 41), (85, 56, 0), (196, 108, 113), (74, 74, 74),
       (123, 123, 123), (169, 255, 159), (112, 109, 235), (178, 178, 178)]
if __name__ == "__main__":
    # TBASE is the constant in stable_raster.c. The latest entries are rare, so a base taken from
    # what one run happens to show would be wrong now and then; the range below is the real test.
    # The check itself is checked first: a build whose sync loop straddles a page must be refused.
    fault = SRC
    SRC = os.path.join(run.ROOT, "calib", "vborder.c")
    go("stable_fault", "CYC_NOALIGN=1", "WAIT=40")
    caught = not steps_ok
    print("page-crossing fault caught:", caught)
    SRC = fault
    e0, f0, p0 = go("stable0", "STABLE=0")
    ok0 = steps_ok
    e1, f1, p1 = go("stable1", "STABLE=1")
    inside = min([*e0, *e1]) >= TBASE and max([*e0, *e1]) <= TBASE + 7
    ok = caught and ok0 and steps_ok and inside and len(f0) > 1 and p0 > 1 and len(f1) == 1 and p1 == 1
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
