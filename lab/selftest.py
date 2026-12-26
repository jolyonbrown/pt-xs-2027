#!/usr/bin/env python3
"""Checks the lab itself. Every check here exists because the lab once got it wrong or could
have without anyone noticing (see NOTEBOOK.md)."""
import os
import re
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
    # the checks on compiled code must refuse what they are there for, and accept the rest
    src = os.path.join(OUT, "lint.c")
    refused, kept, wrong, waits = 0, 0, 0, range(8, 137, 16)
    for w in waits:                     # a handler that starts a page; longer delays push its loop across the end
        with open(src, "w") as f:
            f.write('#include "cyc.h"\n__hwinterrupt void irq(void) { STABILISE(ENTRY); DELAY(%d); DELAY(%d); '
                    'for (char i = 0; i < 9; i++) { *(vbyte *)0xd020 = i; DELAY(63); } }\n#pragma align(irq, 256)\n'
                    'int main(void) { *(void **)0xfffe = irq; return 0; }\n' % (w, w))
        prg = run.compile_c(src, OUT, allow_page_cross=True)[0]
        with open(prg[:-4] + ".asm") as f:     # independent of the lint: the pages of the closing branch and its target
            br = re.search(r"^([0-9a-f]{4}) : (?:[0-9a-f_]{2} ){3}BNE \$([0-9a-f]{4})", f.read().split("irq: ;")[1], re.M)
        crosses = (int(br[1], 16) + 2) >> 8 != int(br[2], 16) >> 8
        try:
            run.compile_c(src, OUT)
            kept += 1
            wrong += crosses
        except SystemExit as e:
            refused += "F8" in str(e)
            wrong += not crosses
    ok &= check("a page-crossing loop is refused, others are not", refused >= 1 and kept >= 1 and refused + kept == len(waits) and not wrong,
                f"{refused} refused, {kept} accepted")
    try:
        run.compile_c(src, OUT, defines=["ENTRY=40"], allow_page_cross=True)
        ok &= check("a wrong STABILISE constant is refused", False)
    except SystemExit as e:
        ok &= check("a wrong STABILISE constant is refused", "should be STABILISE(41)" in str(e))
    ok &= check("chip is a 6569R3", vice.EXPECT_CHIP == "MOS6569R3")  # Session.close() raises if not
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
