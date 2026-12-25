"""Builds the 6510 instruction stream of one candidate, for search/harness.c.

A stream lives in two pages. The interrupt calls $C400 once a frame. Address $C500 is the *mark*: the
one place where the lab stops the machine, always reached after the registers have been restored
in raster line 300, so that every frame is judged from line 300 to line 300 and every snapshot is taken with the
base values back in the registers.

    lines 1..251   irq -> delay -> [read $D012, read $DD04] WRITE -> log -> line 300: restore -> mark
    line 0         irq in line 255 -> line 300: restore -> mark -> delay -> WRITE -> log

"log" is a loop of exactly 63 CPU cycles that stores the raster-locked timer: when the VIC takes n
cycles from the CPU during one round, the next reading is n lower (modulo 63).
"""
TEXT, BITMAP, SPRITES, NOBAD, CAL_NOBAD, CAL_TEXT = range(6)
PAGE_A, MARK = 0xC400, 0xC500
LOG, RES = 0x0600, 0x0700          # timer log; pre_line, pre_timer, end_timer, end_line, end_d011
RESTORE_LINE = 300
DEN_LINE = 49                      # screen NOBAD: DEN goes on here, just after line $30
SETUP_IRQ = {0: 255, 48: 40, 51: 40, 128: 124, 130: 124, 131: 124, 132: 124, 135: 124, 137: 124,
             149: 124, 250: 244, 251: 244}
RMW = {"INC": 0xEE, "DEC": 0xCE, "ASL": 0x0E, "LSR": 0x4E, "ROL0": 0x2E, "ROL1": 0x2E,
       "ROR0": 0x6E, "ROR1": 0x6E}


def rmw_result(op, v):
    """What a read-modify-write instruction leaves in an 8-bit register that holds v."""
    c = op[-1] == "1"
    return {"INC": v + 1, "DEC": v - 1, "ASL": v << 1, "LSR": v >> 1, "ROL": v << 1 | c,
            "ROR": v >> 1 | c << 7}[op[:3]] & 255


class Asm:
    def __init__(self, org):
        self.org, self.b = org, bytearray()

    @property
    def pc(self):
        return self.org + len(self.b)

    def op(self, code, *args):
        self.b += bytes([code, *args])

    def abs(self, code, addr):
        self.b += bytes([code, addr & 255, addr >> 8])

    def branch(self, code, target):
        """A taken branch must stay within its page, or it costs a cycle more."""
        after = self.pc + 2
        assert after >> 8 == target >> 8, "branch crosses a page"
        assert -128 <= target - after < 128
        self.op(code, (target - after) & 255)

    def delay(self, n):
        """Exactly n CPU cycles, n = 0 or n >= 2. Clobbers X only."""
        assert n == 0 or n >= 2, n
        while n > 1270:
            self._loop(255)
            n -= 1276
        if n >= 13:
            k = (n - 1) // 5
            if n - (5 * k + 1) == 1:       # one cycle cannot be waited for
                k -= 1
            self._loop(k)
            n -= 5 * k + 1
        if n & 1:
            self.op(0x24, 0x02)            # BIT $02, 3 cycles
            n -= 3
        self.b += b"\xea" * (n // 2)       # NOP

    def _loop(self, k):                    # 5k + 1 cycles
        self.op(0xA2, k)
        t = self.pc
        self.op(0xCA)
        self.branch(0xD0, t)

    def lda(self, v):
        self.op(0xA9, v)

    def sta(self, a):
        self.abs(0x8D, a)

    def wait_line(self, line):
        """Leave within 9 cycles of the start of `line` (only its low byte is compared)."""
        t = self.pc
        self.abs(0xAD, 0xD012)
        self.op(0xC9, line & 255)
        self.branch(0xD0, t)


def restore(a, w):
    a.wait_line(RESTORE_LINE)
    a.delay(20)
    a.lda(w["restore"])
    a.sta(w["reg"])
    if w["screen"] == NOBAD:
        if w["reg"] != 0xD011:
            a.lda(0x0B)
            a.sta(0xD011)
        else:
            a.delay(6)                     # the same length: on line 0 the write comes after this


def den_on(a, w, polled=True):
    if polled:
        t = a.pc
        a.abs(0x2C, 0xD011)                # BIT $D011 / BMI: until line 0
        a.branch(0x30, t)
        a.wait_line(DEN_LINE)
    a.lda(w["den_value"])
    a.sta(0xD011)


def write_and_log(a, w):
    if w["op"] == "STA":
        a.lda(w["value"])
    else:
        a.op(0x38 if w["op"].endswith("1") else 0x18)
    a.delay(w["delay"])
    a.abs(0xAE, 0xD012)                    # LDX: line, just before the write
    a.abs(0xAC, 0xDD04)                    # LDY: raster-locked timer
    a.abs(0x8D if w["op"] == "STA" else RMW[w["op"]], w["reg"])
    a.abs(0x8E, RES)
    a.abs(0x8C, RES + 1)
    if w["screen"] == NOBAD and w["line"] < DEN_LINE and w["reg"] != 0xD011:
        den_on(a, w)
    a.op(0xA0, 0)
    t = a.pc
    a.abs(0xAD, 0xDD04)                    # 4
    a.abs(0x99, LOG)                       # 5
    a.op(0xC8)                             # 2
    a.delay(47)
    a.op(0xC0, w["rounds"])                # 2
    a.branch(0xD0, t)                      # 3
    a.abs(0xAD, 0xDD04); a.sta(RES + 2)
    a.abs(0xAD, 0xD012); a.sta(RES + 3)
    a.abs(0xAD, 0xD011); a.sta(RES + 4)


def build(screen, line, reg, value, restore_value, delay, rounds, op="STA", den_value=0x1B):
    """Returns the bytes from $C400 up to the end of the second part. RTS ends the second part."""
    w = dict(screen=screen, line=line, reg=reg, value=value, restore=restore_value, delay=delay,
             rounds=rounds, op=op, den_value=den_value)
    a, b = Asm(PAGE_A), Asm(MARK)
    b.op(0xEA)
    if line == 0:
        restore(a, w)
        write_and_log(b, w)
    else:
        if screen == NOBAD and line > DEN_LINE and line < 124:
            a.delay(520)                   # irq in line 40: this lands in line 49
            den_on(a, w, polled=False)
        write_and_log(a, w)
        restore(a, w)
        if screen == NOBAD and line > 123:
            den_on(b, w)
    a.abs(0x4C, MARK)
    b.op(0x60)
    assert len(a.b) <= 256 and len(b.b) <= 256
    return bytes(a.b).ljust(256, b"\0") + bytes(b.b)
