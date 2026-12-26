"""Places a frame's register writes around the cycles the VIC takes, and turns them into 6510 code.

An event is a register, a value and a window of raster cycles in which the write may land; T = 63 * line + cycle, cycle 1..63.
The CPU is modelled by one rule (Bauer 2.4.3): it stops at its next read while BA is low, writes go on. So the reads between
two writes have to fit exactly into the free cycles between them. Forms of a write, by CPU reads since the last one:

    STA    5 or more reads     LDA #, STA abs (6: STA abs,Y)
    tight  3 or 4 reads        the value was loaded before the previous write, which then uses X
    RMW    4, or 6 and more    INC, DEC, ASL or LSR, if one of them turns the present value into the new one. It writes in two
                               successive cycles, so it can finish one cycle later than STA when the VIC takes the bus

Registers: Y is 0 throughout. Delay loops use X and leave it at 0."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "search"))
import numpy as np  # noqa: E402
import stream as S  # noqa: E402

T = lambda line, cycle: 63 * line + cycle  # noqa: E731
where = lambda t: ((t - 1) // 63, (t - 1) % 63 + 1)  # noqa: E731
LAST = 312 * 63
START = T(39, 18)                          # first cycle of the stream, measured; checked by combo/check.py
D011, D016, D018, D021, DD00 = 0xD011, 0xD016, 0xD018, 0xD021, 0xDD00
BASE = {D011: 0x1B, D016: 0x08, D018: 0x34, D021: 11, DD00: 0x06}
END = T(296, 1)                            # from here on the registers go back to their base values
READ_ONES = {D016: 0xC0, D018: 0x01, D021: 0xF0}
CARE = {D011: 0xFF, D016: 0x3F, D018: 0xFE, D021: 0x0F}
RMW = {"INC": 0xEE, "DEC": 0xCE, "ASL": 0x0E, "LSR": 0x4E}
SEG = [(0x8400, 0x8BF0), (0x9000, 0x9FF0)]  # RAM that no VIC setting of the search can show
RES = S.RES


class Ev:
    __slots__ = "lo hi reg val black opt pair".split()

    def __init__(self, lo, hi, reg, val, black=False, opt=False, pair=None):
        """black: the next opcode has the low nibble 0, so that the three columns the VIC reads without the bus are black.
        opt: may be left out (then its `pair`, the write that takes it back, is left out too)."""
        self.lo, self.hi, self.reg, self.val, self.black, self.opt, self.pair = lo, hi, reg, val, black, opt, pair


class Bus:
    def __init__(self, events, sprites=0, y=0):
        """BA for a frame whose $D011 writes are `events` (at the start of their windows) and whose sprites `sprites` start in line y."""
        low = np.zeros(LAST + 200, bool)
        d = sorted((e.lo, e.val) for e in events if e.reg == D011)
        times, vals = [0] + [t for t, _ in d], [BASE[D011]] + [v for _, v in d]
        i = 0
        for line in range(48, 248):         # 3.5: a bad line needs YSCROLL = line & 7 in cycles 12-54
            a, b = T(line, 12), T(line, 54)
            while i + 1 < len(times) and times[i + 1] < a:
                i += 1
            j = i
            while True:
                s, e = max(a, times[j] + 1), min(b, times[j + 1] if j + 1 < len(times) else b)
                if vals[j] & 7 == line & 7 and s <= e:
                    low[s:e + 1] = True
                if j + 1 >= len(times) or times[j + 1] >= b:
                    break
                j += 1
        for n in range(8):                  # 3.6.3, 3.8.1: p-access in cycle 58 + 2n, BA low three cycles before, for five cycles
            if sprites >> n & 1:
                for line in range(y, y + 21):
                    low[T(line, 55 + 2 * n):T(line, 60 + 2 * n)] = True
        self.low = low.tolist()
        self.free = np.cumsum(~low).tolist()   # free cycles up to and including t


class NoFit(Exception):
    pass


def rmw_for(reg, old, new, t):
    if reg not in CARE or (reg == D011 and t >= T(256, 1)):
        return None
    old |= READ_ONES.get(reg, 0)
    for op in RMW:
        if (S.rmw_result(op, old) ^ new) & CARE[reg] == 0:
            return op
    return None


def place(e, t0, owed, prev, cur, bus):
    """[(t, form, reads)]: first cycle of the window for the first form that works."""
    low, free = bus.low, bus.free
    for t in range(max(e.lo, t0 + 4), e.hi + 1):
        if not low[t - 1]:
            n = free[t - 1] - free[t0] - owed
            if n >= 5:
                return t, "STA", n
            if n in (3, 4) and prev and prev[1] == "STA" and prev[2] >= 7 and prev[2] != 8 and not owed:
                return t, "tight", n
        if not low[t - 2] and t - 1 > t0:
            n = free[t - 2] - free[t0] - owed
            if n == 4 or n >= 6:
                op = rmw_for(e.reg, cur.get(e.reg, BASE[e.reg]), e.val, t)
                if op:
                    return t, op, n
    return None


def schedule(events, bus, budget=20000):
    """[(event, t, form, reads)] or raises NoFit. Tries the event whose window closes first, then others whose window is open;
    leaves out optional ones only if it must. Every event goes to the first possible cycle of its window."""
    ev = sorted(events, key=lambda e: (e.lo, e.hi))
    n = len(ev)
    done = bytearray(n)
    out, stack = [], []                     # stack: [choices left], state restored from `out`
    first, t0, owed, cur, worst, left = 0, START - 1, 7, {}, None, budget
    index = {id(e): i for i, e in enumerate(ev)}

    def choices():
        """indices worth trying now, best first; negative: leave out"""
        c, close, i = [], LAST, first
        while i < n and ev[i].lo <= close:
            if not done[i]:
                c.append(i)
                close = min(close, ev[i].hi)
            i += 1
        c = [i for i in c if ev[i].lo <= close]
        c.sort(key=lambda i: (ev[i].hi, ev[i].lo))
        return c[:3] + [-1 - i for i in c[:3] if ev[i].opt and i == c[0]]

    stack.append((choices(), first, t0, owed, dict(cur), len(out), []))
    while True:
        while first < n and done[first]:
            first += 1
        if first == n:
            return out
        ch, f0, t00, ow0, cur0, lo, marked = stack[-1]
        moved = False
        while ch:
            i = ch.pop(0)
            left -= 1
            if left < 0:
                raise NoFit(worst)
            if i < 0:                       # leave out an optional write and its restore
                j = -1 - i
                m = [j] + ([index[id(ev[j].pair)]] if ev[j].pair is not None else [])
            else:
                j, m = i, [i]
                prev = out[-1] if out else None
                r = place(ev[i], t00, ow0, prev and (prev[1], prev[2], prev[3]), cur0, bus)
                if r is None:
                    if worst is None or ev[i].lo > worst[0]:
                        worst = (ev[i].lo, ev[i].reg)
                    continue
            for k in m:
                done[k] = 1
            marked[:] = m
            first, t0, owed, cur = f0, t00, ow0, dict(cur0)
            if i >= 0:
                t, form, reads = r
                if form == "tight":
                    e0, tp, _, rp = out[-1]
                    out[-1] = (e0, tp, "STX", rp)
                    out.append((ev[i], t, "tight", reads))
                else:
                    out.append((ev[i], t, form, reads))
                t0, owed = t, 2 if ev[i].black else 0
                cur[ev[i].reg] = ev[i].val
            stack.append((None, first, t0, owed, cur, len(out), []))
            moved = True
            break
        if moved:
            while first < n and done[first]:
                first += 1
            stack[-1] = (choices() if first < n else [], first, t0, owed, cur, len(out), [])
            continue
        stack.pop()                         # nothing worked here: undo the choice that led here
        if not stack:
            raise NoFit(worst)
        ch, f0, t00, ow0, cur0, lo, marked = stack[-1]
        for k in marked:
            done[k] = 0
        del out[lo:]
        if out and out[-1][2] == "STX":     # its follower was taken back
            out[-1] = (*out[-1][:2], "STA", out[-1][3])
        first, t0, owed, cur = f0, t00, ow0, dict(cur0)


class Code(S.Asm):
    """Assembler over the two pieces of memory in SEG."""

    def __init__(self):
        self.seg, self.done = 0, []
        super().__init__(SEG[0][0])

    def delay(self, n):
        while n > 1200:
            self.delay(1000)
            n -= 1000
        if self.seg == 0 and self.pc > SEG[0][1] - 0x40 and (n == 3 or n >= 5):
            self.abs(0x4C, SEG[1][0])
            self.done.append((self.org, bytes(self.b)))
            self.org, self.b, self.seg = SEG[1][0], bytearray(), 1
            n -= 3
        k = (n - 1) // 5
        while n >= 13 and k <= 255 and (self.pc + 2) >> 8 != (self.pc + 5) >> 8:
            self.op(0xEA)
            n -= 2
        super().delay(n)

    def finish(self):
        assert self.pc <= SEG[self.seg][1], hex(self.pc)
        return self.done + [(self.org, bytes(self.b))]


def assemble(plan, bus):
    """([(address, bytes)], raster cycle in which the timer is read at the end)"""
    a, owed = Code(), 0
    a.op(0xA0, 0)
    a.op(0xA2, 0)
    for k, (e, t, form, n) in enumerate(plan):
        lo, hi = e.reg & 255, e.reg >> 8
        if form == "STA":
            if n == 6:
                a.lda(e.val)
                a.abs(0x99, e.reg)
            else:
                a.delay(n - 5)
                a.lda(e.val)
                a.sta(e.reg)
        elif form == "STX":
            a.delay(n - 7)
            a.lda(plan[k + 1][0].val)
            a.op(0xA2, e.val)
            a.op(0x8E, lo, hi)
        elif form == "tight":
            a.op(0x99 if n == 4 else 0x8D, lo, hi)
        else:
            a.delay(n - 4)
            a.op(RMW[form], lo, hi)
        if e.black:
            a.op(0xA0, 0)
    a.abs(0xAD, 0xDD04)
    a.sta(RES)
    a.abs(0xAD, 0xD012)
    a.sta(RES + 1)
    a.abs(0x4C, S.MARK)
    t, left = plan[-1][1], 4
    while left:
        t += 1
        left -= not bus.low[t]
    return [(0xC400, bytes([0x4C, SEG[0][0] & 255, SEG[0][0] >> 8])), (S.MARK, b"\xEA\x60")] + a.finish(), t


def close(events):
    """The events plus the writes that put the base values back at the end of the frame."""
    regs = sorted({e.reg for e in events})
    return events + [Ev(END + 30 * i, END + 30 * i + 25, r, BASE[r]) for i, r in enumerate(regs or [D011])]
