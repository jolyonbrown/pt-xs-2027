#!/usr/bin/env python3
"""How many sprites fit beside a side border that stays open through a bad line? The sources say four or six.

combo/fits.py loads the value before every write. Here A holds 0 and X holds 8 all the time, so a write costs 3 reads: STA $D016 in cycle 56
(opens), STX $D016 (takes it back) before cycle 55 of the next line. Lines 129 to 136, bad line 131; the sprites are fetched in all of them.
All 256 sets by counting free cycles, then every set that fits is run, traced and compared with the border closed and open."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner as R  # noqa: E402
import numpy as np  # noqa: E402
import scenes as Z  # noqa: E402
import sched as K  # noqa: E402

LINES, Y = range(129, 137), 126
T = K.T


def timing(bus):
    """[(t, value, reads)] or None. The restore goes to the first cycle that leaves room for the next opening."""
    out, t0 = [], None
    reads = lambda a, b: bus.free[b - 1] - bus.free[a]  # noqa: E731
    for ln in LINES:
        t = T(ln, 56)
        if bus.low[t - 1]:
            return None
        if t0 is not None:                  # put the restore between t0 and t
            for r in range(t0 + 4, t - 1):
                if not bus.low[r - 1] and reads(t0, r) in (3, *range(5, 90)) and reads(r, t) >= 3:
                    out += [(r, 8, reads(t0, r)), (t, 0, reads(r, t))]
                    break
            else:
                return None
        else:
            out.append((t, 0, 0))
        t0 = t
    r = next(r for r in range(t0 + 4, t0 + 60) if not bus.low[r - 1] and reads(t0, r) >= 5)
    return out + [(r, 8, reads(t0, r))]


def fill(a, n):
    assert n != 1
    if n & 1:
        a.op(0x24, 0x02)
        n -= 3
    for _ in range(n // 2):
        a.op(0xEA)


def build(sprites):
    bus = K.Bus([], sprites, Y)
    w = timing(bus)
    if w is None:
        return None
    a = K.Code()
    a.op(0xA0, 0)
    a.delay(bus.free[w[0][0] - 1] - bus.free[K.START - 1] - 3 - 2 - 4 - 3)
    a.op(0xA9, 0)
    a.op(0xA2, 8)
    plan = []
    for i, (t, v, n) in enumerate(w):
        if i and n == 4:
            a.abs(0x99, 0xD016)             # STA abs,Y
        else:
            if i:
                fill(a, n - 3)
            a.abs(0x8E if v else 0x8D, 0xD016)
        plan.append((K.Ev(t, t, 0xD016, v), t, "", n))
    end = T(296, 1)                         # the base values, as everywhere
    a.delay(bus.free[end - 1] - bus.free[w[-1][0]] - 5)
    a.lda(0x1B)
    a.sta(0xD011)
    plan.append((K.Ev(end, end, 0xD011, 0x1B), end, "", 0))
    a.abs(0xAD, 0xDD04); a.sta(K.RES); a.abs(0xAD, 0xD012); a.sta(K.RES + 1)  # noqa: E702
    a.abs(0x4C, R.S.MARK)
    return dict(code=[(0xC400, bytes([0x4C, 0x00, 0x84])), (R.S.MARK, b"\xEA\x60")] + a.finish(), plan=plan, end=end + 4)


if __name__ == "__main__":
    fit = {s: b for s in range(256) if (b := build(s))}
    r, bad, closed = R.Runner("sideborder"), 0, 0
    for s, b in sorted(fit.items()):
        o = r.go(b, s, Y)
        f = o["frame"].reshape(312, 504)
        bad += o["bad"] is not None or not o["stable"]
        closed += not all((f[ln, 480:] != 6).all() and (f[ln + 1, :50] != 6).all() for ln in LINES)   # the border's colour is 6
        if s == max(fit, key=lambda x: (bin(x).count("1"), x)):
            R.run.save_png(os.path.join(R.E.ROOT, "build", "combo", "sideborder.png"), 504, 312, o["frame"].tobytes(), r.m.s.palette())
    r.close()
    most = max(bin(s).count("1") for s in fit)
    print(f"{len(fit)} of 256 sets fit; most sprites: {most}, sets {' '.join(f'{s:02x}' for s in fit if bin(s).count('1') == most)}")
    print(f"run: {len(fit)}, not as planned: {bad}, border not open in every line: {closed}")
    ok = not bad and not closed
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
