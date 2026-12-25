"""Builds and runs schedules of timed writes: pairs (level 2) and the single writes they are compared with.

A schedule is a list of events (T, register, source). T = 63 * line + cycle is the raster cycle the write must land in. The
delays are computed from the bus model of the base screen (bus.py). Then the program runs, and VICE's trace says where the
writes landed. If A itself changes when the VIC takes the bus, they land elsewhere: then the delay in front of the first wrong write
is corrected by the difference and the program runs again. If no delay puts it on its cycle, the candidate is unrealisable.
So every single result comes from writes that were seen to land where intended.

Memory: $C400 entry (jump), $C500 mark and the part after it (as in stream.py), $C600-$C8FF the program."""
import select
import struct
import time

import bus as B
import engine as E
import space as X
import stream as S
import vice
from bus import T

CODE = 0xC600
START = {40: T(41, 25), 124: T(125, 25), 244: T(245, 25)}    # first cycle of the stream, measured (bus.check_bus)
CP_SET, CP_DEL, CP_TOGGLE = 0x12, 0x13, 0x15
KEEP_A, BASE_V = "A", "B"                                     # sources: Y holds A, the accumulator the base value
LOG_END = T(266, 1)
VISIBLE_END = T(296, 1)


class Unrealisable(Exception):
    pass


class Asm(S.Asm):
    """Like stream.Asm, but a delay loop that would cross a page is moved by NOPs."""

    def delay(self, n):
        k = (n - 1) // 5
        while n >= 13 and k <= 255 and (self.pc + 2) >> 8 != (self.pc + 5) >> 8:
            self.op(0xEA)
            n -= 2
        super().delay(n)

    def delay_after(self, n):
        """The same, but the first opcode has the low nibble $D if n allows it (not for 2, 3 and 5).

        A write that starts a bad line in the middle of a line makes the VIC read three characters while the CPU still has the bus: they get
        the low nibble of the next opcode as colour (measured: check_opcode.py). The reference frames go on with LDA abs ($AD), so a pair has to go on
        with the same nibble, or those characters look like an effect of the pair."""
        if n == 4 or n >= 6:
            self.b += b"\xcd\x02\x00"                 # CMP $0002, 4 cycles
            n -= 4
        self.delay(n)


def program(screen, reg, events, reads, a_val, b_val, rest, den_b, log):
    """`reads[i]`: CPU reads between event i-1 (or the start) and event i. Returns (bytes for $C400-$C8FF, reads from
    the last write to the first timer reading, rounds)."""
    a = Asm(CODE)
    spent = 3 + 6                                     # JMP; LDA #, LDY #, LDX #
    wait = a.delay
    a.lda(b_val)
    a.op(0xA0, a_val)
    a.op(0xA2, 0)
    for (t, where, src), n in zip(events, reads):
        n -= spent
        spent = 0
        if isinstance(src, int):                      # a write of the base schedule, with room around it
            wait(n - 5)
            wait = a.delay
            a.lda(src)
            a.sta(where)
            a.lda(b_val)
            spent = 2
        elif src == KEEP_A:
            if n < 3 or n == 4:
                raise Unrealisable("gap")
            wait(n - 3)
            a.abs(0x8C, reg)                          # STY
            wait = a.delay_after
        else:
            if n < 3:
                raise Unrealisable("gap")
            if n == 4:
                a.abs(0x9D, reg)                      # STA abs,X with X = 0: always 5 cycles
            else:
                wait(n - 3)
                a.sta(reg)
            wait = a.delay_after
    lead = 0
    if log:
        a.abs(0xAD, 0xD012)                           # the same opcode as after a single write
        a.op(0xA0, 0)
        lead = 6 + spent
        while a.pc >> 8 != (a.pc + 30) >> 8:
            a.op(0xEA)
            lead += 2
        t = a.pc
        a.abs(0xAD, 0xDD04)                           # 63 cycles a round, one of them a write
        a.abs(0x99, S.LOG)
        a.op(0xC8)
        a.delay(47)
        a.op(0xC0, log)
        a.branch(0xD0, t)
        a.abs(0xAD, 0xDD04)
        a.sta(S.RES + 2)
        a.abs(0xAD, 0xD012)
        a.sta(S.RES + 3)
    if a.pc >> 8 != (a.pc + 7) >> 8:                  # wait_line has a loop as well
        while a.pc & 255:
            a.op(0xEA)
    a.wait_line(S.RESTORE_LINE)
    a.delay(20)
    a.lda(rest)
    a.sta(reg)
    if screen == S.NOBAD and reg != X.D011:
        a.lda(0x0B)
        a.sta(0xD011)
    a.abs(0x4C, S.MARK)
    b = Asm(S.MARK)
    b.op(0xEA)
    if den_b is not None:
        S.den_on(b, dict(den_value=den_b))
    b.op(0x60)
    assert len(a.b) <= 768 and len(b.b) <= 256, len(a.b)
    head = bytes([0x4C, CODE & 255, CODE >> 8])
    return head.ljust(256, b"\0") + bytes(b.b).ljust(256, b"\0") + bytes(a.b), lead


def held_bus(screen, reg, a, late):
    """First guess of the bus while a register holds A from line 300 on. Wrong guesses only cost a second run."""
    ys, spr = (None if screen == S.NOBAD else 3), ((128, 149) if screen == S.SPRITES else None)
    if reg == X.D011:
        ys = a & 7 if a & 0x10 and (screen != S.NOBAD or not late) else None
    elif reg == X.D015:
        spr = (128, 149) if a else None
    elif reg == X.D017 and a and spr:
        spr = (128, 170)
    k = (ys, spr)
    if k not in _buses:
        _buses[k] = B.Bus(ys, spr)
    return _buses[k]


_buses = {}


def pair_events(screen, lines, reg, cycle, gap):
    """Events of a pair, or None when the pattern itself makes it impossible (A again before or at the restore)."""
    ev = []
    for ln in lines:
        t = T(ln, cycle)
        if ev and t - ev[-1][0] < 4:
            return None
        ev += [(t, reg, KEEP_A), (t + gap, reg, BASE_V)]
    return with_den(screen, lines[0], reg, ev, 0x1B)


def with_den(screen, first, reg, ev, den):
    """Screen without bad lines, writes in lines 48-51: DEN goes on in line 49, or in 50 when line 48 is the subject."""
    if screen == S.NOBAD and den is not None:
        if first == 48:
            ev = ev + [(T(50, 40), X.D011, den)]
        elif first == 50 or first in (49, 51):
            ev = [(T(49, 20), X.D011, den)] + ev
    return ev


class Machine(E.Machine):
    """An emulator whose trace is read from the text monitor's connection instead of being thrown away."""

    def __init__(self, tag, **kw):
        super().__init__(tag, **kw)
        self.s.__class__ = TextSession
        self.s.tbuf = b""
        self.cp = {}

    def trace_on(self, reg):
        """A tracing checkpoint on stores to `reg`, switched off; returns its number."""
        if reg not in self.cp:
            rb = self.s.cmd(CP_SET, struct.pack("<HHBBBB", reg, reg, 0, 0, vice.STORE, 0))
            self.cp[reg] = struct.unpack("<I", rb[:4])[0]
        return self.cp[reg]

    def toggle(self, num, on):
        self.s.cmd(CP_TOGGLE, struct.pack("<IB", num, on))


class TextSession(vice.Session):
    def _exact(self, n):
        buf = bytearray()
        while len(buf) < n:
            ready, _, _ = select.select([self.sock, self.text], [], [], 8)
            if not ready:
                raise vice.ViceError("no answer from VICE for 8 s")
            if self.text in ready:
                self.tbuf += self.text.recv(1 << 20)
            if self.sock not in ready:
                continue
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise vice.ViceError("VICE exited")
            buf += chunk
        return bytes(buf)

    def traced(self, expect):
        """[(T, value)] of the stores traced since the last call; waits a little if there are fewer than expected."""
        end = time.time() + 0.05
        while True:
            rows = vice.TRACE_RE.findall(self.tbuf.decode("latin1"))
            left = end - time.time()
            if len(rows) >= expect or left <= 0:
                break
            if select.select([self.text], [], [], left)[0]:
                self.tbuf += self.text.recv(1 << 20)
        self.tbuf = b""
        out = []
        for m in rows:
            line, cyc = int(m[2]), int(m[3])
            t = T(line, cyc) if cyc else T((line - 1) % 312, 63)
            text = m[5]
            v = m[6] if "STA" in text else m[8] if "STY" in text else m[7] if "STX" in text else "00"
            out.append((t, int(v, 16)))
        return out
