"""When can the CPU read? The VIC's bus stops as a table, so that delays can be computed instead of searched for.

Section 2.4.3: while BA is low the CPU stops at its next read; writes go on. Then the time a piece of code takes is the
number of cycles it needs, all of them reads except the last cycle of each store, spread over the free cycles.
Times are raster cycles: T = 63 * line + cycle, cycle 1..63. The table for the base screens is checked against the measured
landing table (check_bus() below); what a candidate does to the bus is not modelled but measured, see pair.py."""
import json
import os

import numpy as np

import stream as S

LAST = 312 * 63


def T(line, cycle):
    return 63 * line + cycle


def where(t):
    return (t - 1) // 63, (t - 1) % 63 + 1


class Bus:
    """`ys`: YSCROLL that makes bad lines, or None. `sprites`: first and last line with sprite DMA of all eight, or None."""

    def __init__(self, ys=None, sprites=None):
        low = np.zeros(LAST + 200, bool)
        if ys is not None:                       # 3.5; BA low from cycle 12 to 54
            for line in range(0x30, 0xF8):
                if line & 7 == ys:
                    low[T(line, 12):T(line, 54) + 1] = True
        if sprites:                              # 3.8.1 rules 3 and 5; 3.6.3: BA low 3 cycles before cycle 58
            for line in range(sprites[0], sprites[1]):
                low[T(line, 55):T(line + 1, 10) + 1] = True
        self.low = low
        self.free = np.cumsum(~low).tolist()     # free[t]: free cycles up to and including t
        self.time = np.flatnonzero(~low).tolist()  # time[k]: the free cycle with free[] == k + 1

    def can_read(self, t):
        return not self.low[t]

    def reads(self, t0, t1):
        """Reads a CPU does strictly between a write at t0 and a write at t1."""
        return self.free[t1 - 1] - self.free[t0]

    def after(self, t0, n):
        """Time of the n-th read after time t0."""
        return self.time[self.free[t0] + n - 1]


BASE = {S.TEXT: Bus(3), S.BITMAP: Bus(3), S.SPRITES: Bus(3, (128, 149)), S.NOBAD: Bus()}


def check_bus(verbose=True):
    """Start time of the stream, from every entry of the landing table: must be the same for all with the same irq line,
    and exactly the cycles in the table must be possible."""
    import engine as E
    with open(os.path.join(E.ROOT, "build", "landing.json")) as f:
        tab = json.load(f)
    start, bad, n = {}, 0, 0
    for s, d in tab.items():
        bus = BASE[int(s)]
        for line, cyc in d.items():
            for c in range(1, 64):
                t = T(int(line), c)
                e = cyc.get(str(c), {})
                n += 1
                bad += ("STA" in e) != bus.can_read(t - 1)
                if "STA" not in e or line == "0" or (s == "3" and line == "51"):
                    continue
                reads = 2 + e["STA"]["delay"] + 8 + 3       # LDA #, delay, LDX, LDY, STA
                k = bus.free[t - 1] - reads                 # free cycles before the stream's first read
                start.setdefault(S.SETUP_IRQ[int(line)], set()).add(bus.time[k])
    if verbose:
        print(n, "cycles compared; possible in one table and not in the other:", bad)
        print("first cycle of the stream (line, cycle) by irq line:", {k: [where(t) for t in v] for k, v in start.items()})
    ok = not bad and all(len(v) == 1 for v in start.values())
    return ok, {k: min(v) for k, v in start.items()}


if __name__ == "__main__":
    print("PASS" if check_bus()[0] else "FAIL")
