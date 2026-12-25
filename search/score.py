"""The surprise score and the fingerprint. Frozen, together with the generator, before level 1 runs.

Null hypothesis (proposal, section 3): a register write changes how pixels look from that moment on and does
nothing else. Then every pixel equals the same pixel of a static frame, one with the register held at a value
that was in force within TOL pixels of the beam position. Score = number of pixels nothing explains."""
import hashlib

import numpy as np

W, H = 504, 312
N = W * H
TOL = 8
RESTORE = 300 * W                         # the register goes back to its base value somewhere in line 300

# Bytes of VICE's module "VIC-II", found by experiment (search/find_state.py)
STATE = ([701, 702, 705, 706, 709, 713]   # VCBASE lo hi, VC lo hi, RC, VMLI
         + [693, 697, 757, 758, 759]      # bad lines allowed, vertical border (3 copies), main border
         + [748, 752]                     # two bytes, one bit per sprite, on while sprites are displayed
         + [1789 + 12 * n + k for n in range(8) for k in (0, 1)])  # MC and MCBASE of each sprite


def position(line, cycle):
    """Beam position, in pixels from the top left of the picture, of a write in `cycle` (1-63)."""
    return line * W + 8 * cycle + 8       # = column() of calib/check_surprise.py


def unexplained(actual, old, new, p):
    """Boolean, one per pixel. `actual`, `old`, `new` are flat pictures; the write is at position p."""
    lo, hi = max(0, p - TOL), p + TOL
    r0, r1 = RESTORE - TOL, RESTORE + W + TOL
    not_old, not_new = actual != old, actual != new
    out = not_old & not_new
    out[:lo] = not_old[:lo]
    out[hi:r0] = not_new[hi:r0]
    out[r1:] = not_old[r1:]
    return out


def features(mask):
    """score, lines hit, first line, last line, pixels in the side borders, pixels above and below the
    window, coarse map (12 bands of 26 lines x 8 of 63 columns, 1 bit each, hexadecimal)"""
    score = int(np.count_nonzero(mask))
    if not score:
        return [0, 0, -1, -1, 0, 0, "0" * 24]
    m = mask.reshape(H, W)
    rows = np.flatnonzero(m.any(1))
    win = m[51:251]
    side = int(np.count_nonzero(win[:, :136]) + np.count_nonzero(win[:, 456:]))
    tb = score - int(np.count_nonzero(win))
    coarse = m.reshape(12, 26, 8, 63).any((1, 3)).ravel()
    bits = np.packbits(coarse).tobytes().hex()
    return [score, len(rows), int(rows[0]), int(rows[-1]), side, tb, bits]


def digest(b):
    return hashlib.blake2b(b, digest_size=8).hexdigest()


def stolen(pre, log, null_pre, null_log):
    """Cycles the VIC took from the CPU while the log ran, minus the same for a write that does nothing."""
    def total(first, lg):
        a = np.frombuffer(bytes([first]) + bytes(lg), np.uint8).astype(int)
        return int(((a[:-1] - a[1:]) % 63).sum())
    return total(pre, log) - total(null_pre, null_log)
