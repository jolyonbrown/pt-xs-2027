"""The level 1 search space: every choice in it, and the rule of the hardware text it comes from.

One candidate = base screen, line class, register, value, cycle: the register gets the value in that
cycle of that line, once per frame, and gets its base value back in raster line 300.
Section numbers refer to build/blind/vic-ii-hardware.txt.
"""
from stream import BITMAP, NOBAD, SPRITES, TEXT, rmw_result

SCREENS = {TEXT: "text", BITMAP: "mcbitmap", SPRITES: "sprites", NOBAD: "nobadlines"}

# With YSCROLL = 3 the lines $33, $3b, ... $f3 are bad lines (3.5). The sprites have Y = 128: their DMA
# starts in line 128, cycle 55 (3.8.1 rule 3), and ends in line 149, cycle 16 (rule 8: 21 x 3 = 63).
# Lines 130-149 are therefore the same screen lines on all screens, but on "sprites" the VIC also stops
# the CPU for the sprites there. The "last line of a text row" is that of the last row, because every
# other one is also the line before a bad line.
LINES = {
    0: "line 0",                          # 3.7.2 rule 1: VCBASE is reset; 3.6.3: IRQ one cycle late
    48: "line $30",                       # 3.5, 3.10: DEN is looked at here
    51: "top comparison line",            # 3.9 rules 3 and 5, RSEL = 1 (also the first bad line)
    128: "sprite start",                  # 3.8.1 rules 1-4, cycles 55-58
    130: "before a bad line",
    131: "bad line",                      # 3.5; 3.7.2 rule 3
    132: "after a bad line",
    135: "mid-row",                       # RC = 4: half way
    137: "inside a sprite",               # MC running, 3.8.1 rules 5-8
    149: "sprite end",                    # 3.8.1 rule 8
    250: "last line of a text row",       # 3.7.2 rule 5: RC = 7 in cycle 58, then idle state
    251: "bottom comparison line",        # 3.9 rules 2 and 4
}
CYCLES = range(1, 64)

D011, D016, D018, DD00 = 0xD011, 0xD016, 0xD018, 0xDD00
D015, D017, D01B, D01C, D01D, D000, D001 = 0xD015, 0xD017, 0xD01B, 0xD01C, 0xD01D, 0xD000, 0xD001


def base(screen):
    """Register values in force before the write, and restored in line 300."""
    b = {D011: 0x1B, D016: 0x08, D018: 0x34, DD00: 0x06, D015: 0, D017: 0, D01B: 0, D01C: 0, D01D: 0,
         D000: 40, D001: 128}
    if screen == BITMAP:
        b.update({D011: 0x3B, D016: 0x18, D018: 0x38})
    if screen == SPRITES:
        b[D015] = 0xFF
    return b


# On "nobadlines" DEN is 0 from line 300 to line 49 and 1 from line 49 on, so no line is ever a bad line (3.5,
# 3.10), and the vertical border still opens in line 51. This DEN schedule belongs to the base screen.
DEN_OFF = 0x0B


def values(screen):
    """[(register, value)], 190 per screen."""
    b = base(screen)
    out = [(D011, v) for v in range(128)]                 # ECM BMM DEN RSEL YSCROLL; bit 7: interrupt only
    out += [(D016, v) for v in range(32)]                 # MCM CSEL XSCROLL; bit 5 has no function (3.2)
    out += [(D018, b[D018])] + [(D018, b[D018] ^ (1 << k)) for k in range(1, 8)]   # each address bit once
    out += [(DD00, 4 | k) for k in range(4)]              # all four VIC banks (2.4.2)
    out += [(r, v) for r in (D015, D017, D01B, D01C, D01D) for v in (0, 0xFF)]
    out += [(D000, b[D000] + d) for d in (-8, -1, 1, 8)]  # one pixel, one cycle: before and after the match
    # Y: one line either way, and the two later lines of the list where the comparison can match again
    out += [(D001, y) for y in (127, 129, 137, 149)]
    return out


def restore_value(screen, reg):
    return DEN_OFF if screen == NOBAD and reg == D011 else base(screen)[reg]


def in_force(screen, line, reg):
    """The value in the register just before the write."""
    if screen == NOBAD and reg == D011 and line < 49:
        return DEN_OFF
    return base(screen)[reg]


# Bits a register does not have, or reads differently: a read-modify-write instruction may change them.
CARE = {D011: 0xFF, D016: 0x3F, D018: 0xFE, DD00: 0x3F}
READ_ONES = {D016: 0xC0, D018: 0x01}          # unconnected bits read as 1 (3.2)
RMW_OPS = ("INC", "DEC", "ASL", "LSR", "ROL0", "ROL1", "ROR0", "ROR1")


def rmw_for(screen, line, reg, value):
    """A read-modify-write instruction that turns the value in force into `value`, or None.

    It writes the old value in the cycle before, which changes nothing."""
    old = in_force(screen, line, reg) | READ_ONES.get(reg, 0)
    care = CARE.get(reg, 0xFF)
    for op in RMW_OPS:
        if (rmw_result(op, old) ^ value) & care == 0:
            return op
    return None


def key(screen, line, vi, cycle):
    """Candidate number: 0 .. 574559."""
    return ((screen * 12 + list(LINES).index(line)) * 190 + vi) * 63 + cycle - 1


def static_id(screen, line, reg, value):
    """Which static frame shows `value` held in `reg`.

    "S": the base screen with the value in place of the base value. On "nobadlines" that includes the DEN
    schedule: a $D011 value has its DEN bit cleared from line 300 to line 49. "T": really always the same
    value. T is used when a $D011 write comes before line 49, because then nothing changes DEN again."""
    kind = "T" if screen == NOBAD and reg == D011 and line < 49 else "S"
    return (screen, reg, value, kind)


for _s in SCREENS:
    assert len(values(_s)) == 190 and len(LINES) == 12
