"""Blocks and layers of the combination search as lists of timed writes (lab/include/blocks.h; Bauer's cycles)."""
from sched import BASE, D011, D016, Bus, Ev, NoFit, T, assemble, close, schedule  # noqa: F401

DARK, TEXT = 0x78, 0x18                    # 25 rows; DARK is an invalid mode, black
DROP = 0xFF


def position(rows, chars, fine, channel=7):
    """POSITION: rows by linecrunch, characters by one DMA delay, text from line 74 + fine."""
    out = [Ev(T(44, 20), T(45, 40), D011, DARK | 4)]
    for i in range(24):
        out.append(Ev(T(48 + i, 58), T(48 + i, 62), D011, DARK | ((i if i < rows else i + 4) & 7)))
    trig = T(73, 15 + 39 - chars)
    out.append(Ev(T(72, 63), trig - 4, D011, DARK | (1 ^ channel)))
    out.append(Ev(trig, trig, D011, DARK | 1))
    for i in range(fine + 1):
        out.append(Ev(T(73 + i, 58), T(73 + i, 62), D011, (DARK if i < fine else TEXT) | ((2 + fine) & 7)))
    return out


def rows(mode, y=3, top=51):
    """ROW_MODES: mode[j] for the row that starts in line top + 8j: 0 normal, 1..39 partial from that column, DROP removed."""
    out, late = [], False
    for j, m in enumerate(mode):
        ln = top + 8 * j
        if m:
            f = Ev(T(ln - 1, 58), T(ln - 1, 62), D011, TEXT | ((y - 1 if m != DROP else y + 5) & 7))
            if m != DROP:
                s = Ev(T(ln, 14 + m), T(ln, 14 + m), D011, TEXT | y, black=True)
            elif late:
                s = Ev(T(ln + 1, 1), T(ln + 1, 50), D011, TEXT | y)
            else:
                s = Ev(T(ln, 58), T(ln, 62), D011, TEXT | y)
            out += [f, s]
        late = m not in (0, DROP)
    return out


def blocks(cfg):
    """cfg: (position or None, row modes or ()). Returns (events, YSCROLL of the text)."""
    pos, mode = cfg
    if pos is None:
        return rows(mode), 3
    y = (2 + pos[2]) & 7
    return position(*pos) + rows(mode, y, 74 + pos[2]), y


def side(lines, need=False, narrow=0):
    out = []
    for ln in lines:
        back = Ev(T(ln, 57), T(ln + 1, 54), D016, 0x08)
        out += [Ev(T(ln, 56), T(ln, 56), D016, narrow, opt=not need, pair=back), back]
    return out


def updown(y):
    return [Ev(T(249, 1), T(250, 50), D011, 0x10 | y), Ev(T(252, 1), T(255, 63), D011, 0x18 | y)]


def build(cfg, sprites=0, sy=0, open_side=False, open_ud=False, lines=None, extra=(), opened=None, edit=None, narrow=0):
    """The whole frame. lines: these lines have the side border open where possible (for the reference without blocks).
    narrow: the $D016 value that opens; 7 can be reached with DEC, which works one cycle later than STA in a stop.
    opened: exactly these, or it does not fit (for an extra write in a scene).
    Returns dict(code, plan, end, opened)."""
    ev, y = blocks(cfg)
    if edit:                                # for the controls only: changes the blocks' writes
        edit(ev)
    if open_ud:
        ev = ev + updown(y)
    bus = Bus(ev, sprites, sy)
    if lines is not None:
        ev = ev + side(lines)
    elif opened is not None:
        ev = ev + side(opened, need=True, narrow=narrow)
    elif open_side:
        ev = ev + side(range(51, 291 if open_ud else 251))
    ev = close(ev + list(extra))
    plan = schedule(ev, bus)
    code, end = assemble(plan, bus)
    opened = tuple((e.lo - 1) // 63 for e, *_ in plan if e.reg == D016 and e.lo == e.hi and e.val == 0 and e.pair is not None)
    return dict(code=code, plan=plan, end=end, opened=opened, bus=bus)
