"""Scores of level 2. The surprise score is that of level 1 (score.py, untouched), written for two writes per line.

For a pair P (A in cycle c, base value back in cycle c+g, in every line of a pattern), with S_v the static frame that holds v:

  surprise   a pixel is surprising if no value in force within TOL = 8 pixels of the beam explains it: it equals neither
             S_base where the base value is in force, nor S_A where A is.
  L_j        "A left":          A written in cycle c of pattern line j, base value back only in raster line 300.
  R_j        "restore alone":   A held from raster line 300 on, base value written once, at the raster cycle where the pair restores
                                it in pattern line j, and A again in line 300.
  beyond A   surprising pixels that equal the same pixel of no L_j.
  interaction surprising pixels that equal the same pixel of no L_j and of no R_j.

Every L_j and R_j is ONE write besides the one in line 300. For patterns with several lines the restore is therefore not repeated in
one reference frame: between two restores A would have to be written again, and that frame would be the pair itself. Instead
each line of the pattern has its own two reference frames, and a pixel may be explained by any of them, anywhere in
the picture. So an effect that a single write has in one line does not become interaction by being repeated in many, and an
effect that goes on into later lines or the next frame stays explained. This makes interaction a cautious number: a chance
match with one of up to 14 frames also explains a pixel. What it leaves, no single write of the pair shows at that place.

Class of a candidate: 0 explained by static frames (surprise = 0); 1 by A left (beyond A = 0); 2 by the restore alone (interaction = 0,
beyond A > 0); 3 only by the pair (interaction > 0). Class 1 also needs no R_j; class 2 may need both kinds of frame."""
import numpy as np

from score import N, TOL, W


def pos(t):
    """Pixel position of a write at raster time t = 63 * line + cycle (score.position)."""
    line, cycle = (t - 1) // 63, (t - 1) % 63 + 1
    return line * W + 8 * cycle + 8


def unexplained(actual, s_base, s_a, spans):
    """Boolean per pixel. spans: [(time of A, time of the restore)], in order; restore None: line 300."""
    out = actual != s_base
    for ta, tr in spans:
        lo, hi = pos(ta), pos(tr) if tr else 300 * W
        a, b = max(0, lo - TOL), min(N, hi + TOL)
        na = actual[a:b] != s_a[a:b]
        nb = out[a:b].copy()
        i, j = lo + TOL - a, hi - TOL - a          # between them only A is in force
        if i < j:
            nb[i:j] = True
        out[a:b] = na & nb
    return out


def held(actual, s_base, s_a, t):
    """The same for R_j: A in force, base value from time t to line 300."""
    return unexplained(actual, s_a, s_base, [(t, None)])


def classes(actual, mask, left, restored):
    """(beyond A, interaction mask). left, restored: lists of flat reference frames."""
    idx = np.flatnonzero(mask)
    v = actual[idx]
    ex = np.zeros(len(idx), bool)
    for f in left:
        ex |= v == f[idx]
    beyond = int(len(idx) - np.count_nonzero(ex))
    if beyond:
        for f in restored:
            ex |= v == f[idx]
    out = np.zeros(N, bool)
    out[idx[~ex]] = True
    return beyond, out
