"""The level 2 search space: write A, put the base value back after a gap, in one of 8 line patterns, 4 screens.

One candidate = screen, pattern, register, value A, gap, cycle. In every line of the pattern the register gets A in
raster cycle `cycle` and its base value again `gap` raster cycles later. Fixed before the run; reasons in results/level2-space.md.
Section numbers refer to build/blind/vic-ii-hardware.txt."""
import space as X
from space import D011
from stream import NOBAD

CYCLES = range(1, 64)

# Gaps in raster cycles. Lower limit: two STAs are 4 cycles apart, whatever register they use. Upper part: distances between
# the cycles in which the hardware text says something is checked: 12 14 15 16 17 | 54 55 56 57 58 63.
GAPS = {
    4: "shortest: STA directly after STA",
    5: "STA abs,X", 6: "one LDA # between: the calibrated pair", 7: "one cycle more",
    8: "the checks of 14-17 and of 55-58 lie 1 to 3 cycles apart: gaps 4 to 8 take them in every grouping",
    11: "from cycle 58 to 63 and into the next line's first cycles",
    15: "over the line change: includes 63 and 14, not both 63 and 17",
    18: "63 to 17 (3.9: last vertical and first left comparison), 58 to 12",
    21: "58 to 14 (3.7.2: RC check to the next RC reset), 55 to 12 (sprite DMA on to its first use)",
    27: "54 to 17: everything that happens around the line change",
    38: "17 to 54: the whole window part of a line, none of the checks",
    45: "14 to 58 (RC reset to RC check), 12 to 54 (all c-accesses, 3.7.2 rule 3)",
    52: "12 to 63: every check of one line once",
    63: "exactly one line: every cycle once, restored in the same cycle of the next line",
}

PATTERNS = [
    ("line30", (48,), "$30: DEN is looked at, and YSCROLL = 0 makes a bad line (3.5, 3.10)"),
    ("top", (50,), "the line before the top comparison and the first bad line, 51 (3.9 rules 3, 5); long gaps reach into 51"),
    ("rowend", (130,), "RC = 7, the line before a bad line: row change (3.7.2 rule 5); long gaps reach into the bad line"),
    ("midrow", (135,), "RC = 4, inside the sprites (3.7.2, 3.8.1)"),
    ("bottom", (250,), "the line before the bottom comparison, 251 (3.9 rules 2, 4); RC = 7 of the last row"),
    ("each", tuple(range(132, 139)), "every line of a text row except its bad line, where the CPU stops: effects that add up per line"),
    ("second", (132, 134, 136, 138), "every second line: the sprites' expansion flip-flop has period 2 (3.8.1 rule 2)"),
    ("rows", (135, 143, 151, 159), "the same line of four successive text rows: effects that add up per row (3.7.2)"),
]
NP = len(PATTERNS)
IRQ = {48: 40, 50: 40, 130: 124, 132: 124, 135: 124, 250: 244}


def values(screen):
    """[(register, value)], 134 per screen: as level 1, but of the 64 $D011 values with DEN clear only one per YSCROLL,
    with the other bits as in the base value."""
    b = X.base(screen)[D011]
    keep = {(b & 0x68) | y for y in range(8)}
    return [(r, v) for r, v in X.values(screen) if r != D011 or v & 0x10 or v in keep]


NV, NG = 134, len(GAPS)
GAP_LIST = list(GAPS)
TOTAL = 4 * NP * NV * NG * 63


def key(screen, p, vi, gi, cycle):
    return (((screen * NP + p) * NV + vi) * NG + gi) * 63 + cycle - 1


def base_value(screen, line, reg):
    """The value in force before the pair, and the one the restore writes."""
    return X.in_force(screen, line, reg)


def held_static(screen, line, reg, value):
    """Static frame of a register that holds A (as in level 1)."""
    return X.static_id(screen, line, reg, value)


for _s in X.SCREENS:
    assert len(values(_s)) == NV
assert NG == 14 and NP == 8 and TOTAL == 3_782_016
assert NOBAD == 3
