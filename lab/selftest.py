#!/usr/bin/env python3
"""Checks the lab itself. Every check here exists because the lab once got it wrong or could
have without anyone noticing (see NOTEBOOK.md)."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import run  # noqa: E402
import vice  # noqa: E402

OUT = os.path.join(run.ROOT, "build", "selftest")


def build(name, *defines):
    return run.compile_c(os.path.join(run.ROOT, "calib", name + ".c"), OUT, defines=defines)[0]


def check(label, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + label + (f": {detail}" if detail else ""))
    return ok


def main():
    ok = True
    prg = build("every_frame")
    raw, info, rows = run.capture(prg, OUT, 40, png=False)
    # border colour of a line above the change (line 100) must step by one every frame
    cols = [px[100 * 504] for px in raw]
    ok &= check("every frame is drawn (none stale or skipped)",
                all((b - a) % 16 == 1 for a, b in zip(cols, cols[1:])), str(cols[:20]))
    want = [t["value"] for t in rows if t["addr"] == 0xD020]
    ok &= check("trace and picture agree frame by frame",
                [t["frame"] for t in rows if t["addr"] == 0xD020] == list(range(40))
                and [px[-504 * 20] for px in raw] == [v & 15 for v in want])
    raw2, _, rows2 = run.capture(prg, OUT, 40, png=False)
    ok &= check("two runs are identical (pixels and clock values)",
                raw == raw2 and rows == rows2)

    prg = build("smoke")
    raw, info, rows = run.capture(prg, OUT, 1, png=False)
    a = np.frombuffer(raw[0], np.uint8).reshape(312, 504)
    ref = os.path.join(OUT, "exit.png")
    subprocess.run(["x64sc", "-console", *vice.MACHINE, "-seed", "1", "-limitcycles", "3400000",
                    "-exitscreenshot", ref, prg], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    im = np.array(Image.open(ref).convert("RGB"))
    # one RGB per colour number and the other way round: the pictures are the same up to palette
    pairs = {(int(i), tuple(int(v) for v in c)) for i, c in zip(a.ravel(), im.reshape(-1, 3))}
    ok &= check("captured frame equals VICE's exit screenshot",
                len(pairs) == len({p[0] for p in pairs}) == len({p[1] for p in pairs}), str(sorted(pairs)))
    ok &= check("chip is a 6569R3", vice.EXPECT_CHIP == "MOS6569R3")  # Session.close() raises if not
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
