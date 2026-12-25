#!/usr/bin/env python3
"""Which bytes of VICE's VIC-II snapshot module hold the chip's counters and flip-flops? By experiment.

Stops an undisturbed text screen at the first instruction in every raster line, dumps, and compares the course
of every byte over the frame with the course the hardware text predicts for each counter. Prints the bytes that
match, and whether the match could be accidental."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import engine as E  # noqa: E402
import stream as S  # noqa: E402
import space as X  # noqa: E402


def sample(screen, lines, reg=0xD020, value=14, line=250):
    """{raster line: (cycle, first 3079 bytes of the module)}"""
    m = E.Machine(f"state{screen}_{reg:x}_{value}")
    m.start(screen, S.SETUP_IRQ[line], S.build(screen, line, reg, value,
            X.restore_value(screen, reg) if reg in X.base(screen) else 14, 320, 10))
    out = {}
    try:
        for ln in lines:
            m.s.run_to_line(ln)
            while m.s.registers()["LIN"] != ln:     # the mark's own checkpoint stops too
                m.s.run_to_line(ln)
            r = m.s.registers()
            b = m.dump()
            p = E.modules(b)["VIC-II"][0]
            out[ln] = (r["CYC"], np.frombuffer(b[p:p + E.FRAME_OFF], np.uint8), b[p + E.FRAME_OFF + E.FRAME_LEN:p + E.modules(b)["VIC-II"][1]])
    finally:
        m.close()
    return out


def match(M, want, mask=None):
    ok = np.ones(len(want), bool) if mask is None else mask
    return [int(i) for i in np.where((M[ok] == np.array(want)[ok][:, None]).all(0))[0]]


def main():
    lines = list(range(1, 311))
    s = sample(S.TEXT, lines)
    L = np.array(lines)
    M = np.stack([s[l][1] for l in lines])
    cyc = np.array([s[l][0] for l in lines])
    print("stops at cycles", cyc.min(), "to", cyc.max())
    var = np.where((M != M[0]).any(0))[0]
    print("bytes that change during a frame:", len(var), E_spans(var))
    print("raster line low byte:", match(M, L & 255), " bit 8:", match(M, L >> 8))
    vis = (L >= 52) & (L <= 250)
    # at the start of a line (before cycle 14) in a text row: RC was advanced in cycle 58 of the line before
    rc = np.where(vis, (L - 51) & 7, 0)
    inrow = vis & (rc != 0) & (cyc < 14)
    print("RC as in 3.7.2 (lines within a row, stop before cycle 14):", match(M, rc, inrow))
    vcb = np.where(vis, ((L - 52) >> 3) * 40, 0)        # VCBASE takes VC when RC = 7, cycle 58
    print("VCBASE low byte, same lines:", match(M, vcb & 255, inrow), " high byte:", match(M, vcb >> 8, inrow))
    vc = np.where(vis, ((L - 52) >> 3) * 40 + 40, 0)    # still the end of the line before
    print("VC low byte, same lines:", match(M, vc & 255, inrow), " high byte:", match(M, vc >> 8, inrow))
    inside = (L >= 52) & (L <= 250)
    print("1 within the window, 0 outside (display state?):", match(M, inside.astype(int), (cyc < 14)))
    print("0 within the window, 1 outside (vertical border?):", match(M, 1 - inside.astype(int), (cyc < 14)))
    np.savez_compressed(os.path.join(E.ROOT, "build", "state_text.npz"), M=M, L=L, cyc=cyc)
    for i in var:
        if i < 84 or i > 2900 or 124 <= i < 300:
            col = M[:, i]
            print(i, "changes", int((col[1:] != col[:-1]).sum()), "lines 48..62:", col[47:62].tolist(), "245..255:", col[244:255].tolist())


def E_spans(v):
    from landing import spans
    return spans([int(x) for x in v])


if __name__ == "__main__":
    main()
