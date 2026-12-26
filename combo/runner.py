"""Runs the frames of scenes.py in x64sc and says where every write landed."""
import json
import os
import re
import select
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "search"))
import numpy as np  # noqa: E402
import engine as E  # noqa: E402
import pair as P  # noqa: E402
import sched as K  # noqa: E402
import score as C  # noqa: E402
import vice  # noqa: E402
import run  # noqa: E402
import stream as S  # noqa: E402

E.PRG = os.path.join(E.ROOT, "build", "combo", "harness.prg")
HIT = re.compile(r"\(Trace\s+store ([0-9a-f]{4})\)\s+(\d+)/\$[0-9a-f]+,\s+(\d+)/\$[0-9a-f]+\s*\n"
                 r"\.C:[0-9a-f]{4}\s+(.*?)\s+- A:([0-9A-F]{2}) X:([0-9A-F]{2}) Y:([0-9A-F]{2})")


def compile_harness():
    run.compile_c(os.path.join(HERE, "harness.c"), os.path.dirname(E.PRG))


class Buffered(P.TextSession):
    """VICE sends a message for every traced write. Taking them from the socket in one go instead of field by field halves the time."""
    rbuf, at = b"", 0

    def _exact(self, n):
        while len(self.rbuf) - self.at < n:
            ready, _, _ = select.select([self.sock, self.text], [], [], 8)
            if not ready:
                raise vice.ViceError("no answer from VICE for 8 s")
            for s in ready:
                chunk = s.recv(1 << 20)
                if not chunk:
                    raise vice.ViceError("VICE exited")
                if s is self.text:
                    self.tbuf += chunk
                else:
                    self.rbuf, self.at = self.rbuf[self.at:] + chunk, 0
        self.at += n
        return self.rbuf[self.at - n:self.at]


class Runner:
    """One emulator, put back to the same saved state before every frame; sprites and held registers are poked into it."""

    def __init__(self, tag, back=11, idle=0xB1):
        self.tag, self.back, self.idle, self.m, self.mods = tag, back, idle, None, None

    def machine(self, sprites, sy):
        """The machine in the wanted set-up. The set-up lives in registers, so one emulator serves all: they are poked."""
        if self.m is None:
            m = P.Machine(self.tag)
            m.s.__class__ = Buffered
            m.s.run_to(m.lab["main"])
            for n, v in (("cfg_back", self.back), ("cfg_idle", self.idle), ("cfg_sprites", 0), ("cfg_y", 0)):
                m.poke(m.lab[n], bytes([v]))
            m.s.run_to(m.lab["irq"])
            for a, b in K.assemble(*plain())[0]:
                m.poke(a, b)
            m.s.checkpoint(S.MARK)
            m.frames(8)
            self.base = os.path.join(m.dir, "base.vsf")
            m.dump(self.base)
            self.io = m.s.bank("io")
            rb = [m.s.cmd(P.CP_SET, struct.pack("<HHBBBB", a, b, 0, 0, vice.STORE, 0)) for a, b in ((0xD011, 0xD021), (0xDD00, 0xDD00))]
            self.cps = [struct.unpack("<I", r[:4])[0] for r in rb]
            self.m = m
        self.m.undump(self.base)
        if sprites:
            self.pokeio(0xD001, bytes(sum(([sy, x] for x in SX[1:]), [])) + bytes([sy]))
            self.pokeio(0xD015, bytes([sprites]))
        return self.m

    def pokeio(self, addr, data):
        self.m.s.cmd(E.MEM_SET, struct.pack("<BHHBH", 0, addr, addr + len(data) - 1, 0, self.io) + data)

    def go(self, b, sprites=0, sy=0, settle=2, trace=True, held=None):
        """Run one built frame. held: (register, value) in force all the time. Returns dict(frame, stable, state, bad): bad = first write that did not land as planned, or None."""
        for attempt in (1, 2):
            try:
                return self._go(b, sprites, sy, settle, trace, held)
            except (vice.ViceError, OSError) as err:
                self.fail()
                print("failure", attempt, repr(err), flush=True)
                if attempt == 2:
                    raise

    def _go(self, b, sprites, sy, settle, trace, held):
        m = self.machine(sprites, sy)
        if held:
            self.pokeio(held[0], bytes([held[1]]))
        for a, code in b["code"]:
            m.poke(a, code)
        for c in self.cps:
            m.toggle(c, 0)
        m.s.tbuf = b""
        m.frames(settle)
        m.frames(1)
        d3 = m.dump()
        for c in self.cps:
            m.toggle(c, trace)
        m.frames(1)
        d4 = m.dump()
        if self.mods is None:
            self.mods = E.modules(d4)
        v, r = self.mods["VIC-II"][0], self.mods["C64MEM"][0] + 4
        f3, f4 = (np.frombuffer(d, np.uint8, E.FRAME_LEN, v + E.FRAME_OFF) for d in (d3, d4))
        want = [(e.reg, t, e.val) for e, t, _, _ in b["plan"]]
        bad = None
        timer = d4[r + K.RES], d4[r + K.RES + 1]
        if trace:
            got = self.traced(len(want))
            if got != want:
                k = next((i for i, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))
                bad = (k, got[k] if k < len(got) else None, want[k] if k < len(want) else None)
        return dict(frame=f4, stable=bool((f3 == f4).all()), state=bytes(d4[v + i] for i in C.STATE), bad=bad, timer=timer, dump=d4)

    def traced(self, n):
        end = time.time() + 0.2
        s = self.m.s
        while True:
            rows = [h for h in HIT.findall(s.tbuf.decode("latin1")) if h[0] != "d019"]
            left = end - time.time()
            if len(rows) >= n or left <= 0:
                break
            if select.select([s.text], [], [], left)[0]:
                s.tbuf += s.text.recv(1 << 20)
        s.tbuf = b""
        out = []
        for a, line, cyc, text, ra, rx, ry in rows:
            line, cyc = int(line), int(cyc)
            t = K.T(line, cyc) if cyc else K.T((line - 1) % 312, 63)
            op = text[:3] if text[:3] in ("STA", "STX", "INC", "DEC", "ASL", "LSR") else next((o for o in ("STA", "STX", "INC", "DEC", "ASL", "LSR") if o in text), "?")
            out.append((int(a, 16), t, op, int(ra, 16), int(rx, 16)))
        return resolve(out)

    def fail(self):
        m, self.m = self.m, None
        if m:
            m.s.proc.kill()
            m.s.proc.wait()

    def close(self):
        if self.m:
            self.m.close()
            self.m = None


def resolve(rows):
    """The value of each traced store: from A or X, or by doing what the read-modify-write instruction does."""
    cur, out = dict(K.BASE), []
    for reg, t, op, a, x in rows:
        if op in K.RMW:
            v = S.rmw_result(op, cur.get(reg, 0) | K.READ_ONES.get(reg, 0)) & K.CARE.get(reg, 0xFF)
        else:
            v = x if op == "STX" else a
        cur[reg] = v
        out.append((reg, t, v))
    return out


SX = [8, 60, 110, 160, 210, 4, 54, 94]


def plain():
    ev = K.close([])
    bus = K.Bus(ev)
    return K.schedule(ev, bus), bus
