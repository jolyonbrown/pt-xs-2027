#!/usr/bin/env python3
"""Does the proposed "surprise" score work? Tried on data whose answer is already known.

Null model: a register write changes how pixels look from that moment on and does nothing else.
Under it, every pixel of the real frame equals the same pixel of a *static* frame, one captured
with the register held at a value that was in force around that moment. Pixels that no such
value explains are the score: they need hidden state inside the VIC-II.

The scorer knows nothing about borders. Expected beforehand:
  colour register writes   0 at every cycle (negative control)
  CSEL writes              large at cycle 56 (the calibrated side border), and nothing is claimed
                           about the other cycles"""
import concurrent.futures as cf
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lab"))
import numpy as np  # noqa: E402
import run  # noqa: E402

SRC = os.path.join(run.ROOT, "calib", "side_border.c")
TOL = 8           # pixels either side of a write where the old or the new value may show
SPAN = slice(51, 249)
REGS = {"csel": (0xD016, 0x00, 0x08), "colour": (0xD021, 0x05, 0x02)}


def frame(kind, phase, static=None):
    reg, v0, v1 = REGS[kind]
    if static is not None:
        v0 = v1 = static
    tag = f"{kind}_{phase}" if static is None else f"{kind}_static{static}"
    out = os.path.join(run.ROOT, "build", "surprise", tag)
    prg, _, _ = run.compile_c(SRC, out, defines=(f"PHASE={phase}", f"REG={reg}", f"V0={v0}", f"V1={v1}"))
    raw, _, rows = run.capture(prg, out, 1, skip=6, png=False)
    return np.frombuffer(raw[0], np.uint8).reshape(312, 504), [t for t in rows if t["addr"] == reg]


def column(cycle):
    """Picture column at the CPU's half of a cycle: cycle 1 starts at X=404, column = X + 112."""
    return (404 + 8 * (cycle - 1) + 112) % 504 + 4 + 504 * (cycle == 63)


def surprise(actual, statics, writes, initial):
    """Boolean picture: True where no static frame with a value in force explains the pixel."""
    pos = np.arange(312 * 504)
    allowed = {v: np.zeros(312 * 504, bool) for v in statics}
    ev = [(0, initial)] + [(t["bline"] * 504 + column(t["bauer"]), t["value"]) for t in writes]
    for (start, v), nxt in zip(ev, ev[1:] + [(312 * 504, None)]):
        allowed[v][max(0, start - TOL):nxt[0] + TOL] = True
    ok = np.zeros(312 * 504, bool)
    for v, s in statics.items():
        ok |= allowed[v] & (s.ravel() == actual.ravel())
    return ~ok.reshape(312, 504)


def main():
    with cf.ThreadPoolExecutor(6) as ex:
        stat = {k: {v: ex.submit(frame, k, 31, v) for v in REGS[k][1:]} for k in REGS}
        dyn = {(k, p): ex.submit(frame, k, p) for k in REGS for p in range(20, 83)}
        stat = {k: {v: f.result()[0] for v, f in d.items()} for k, d in stat.items()}
        dyn = {k: f.result() for k, f in dyn.items()}
    score = {k: {} for k in REGS}
    for (k, p), (pic, writes) in dyn.items():
        c, = {t["bauer"] for t in writes if t["value"] == REGS[k][1] and 60 < t["bline"] < 240}
        score[k][c] = int(surprise(pic, stat[k], writes, REGS[k][2])[SPAN].sum())
    for k in REGS:
        print(k, "cycles scored:", len(score[k]), " non-zero:", {c: s for c, s in sorted(score[k].items()) if s})
    ok = not any(score["colour"].values()) and score["csel"][56] > 10000 and all(len(v) == 63 for v in score.values())
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
