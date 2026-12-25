"""One emulator process that runs many candidates: undump, poke the stream, run, dump."""
import os
import re
import shutil
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lab"))
import run  # noqa: E402
import vice  # noqa: E402
from stream import MARK, PAGE_A, SETUP_IRQ, build  # noqa: E402

DUMP, UNDUMP, MEM_SET = 0x41, 0x42, 0x02
ROOT = run.ROOT
PRG = os.path.join(ROOT, "build", "harness", "harness.prg")
SHM = f"/dev/shm/vicsearch-{os.getuid()}"
FRAME_OFF, FRAME_LEN = 3079, 504 * 312


def compile_harness():
    prg, _, _ = run.compile_c(os.path.join(ROOT, "search", "harness.c"), os.path.dirname(PRG))
    return prg


def modules(b):
    """{name: (data offset, data length)} of a VICE snapshot."""
    # file header: "VICE Snapshot File\032", major, minor, machine name[16]; since 2.4 a version block
    out, p = {}, b.index(b"MAINCPU")
    while p + 22 <= len(b):
        name = b[p:p + 16].split(b"\0")[0].decode("latin1")
        size, = struct.unpack("<I", b[p + 18:p + 22])
        if size < 22:
            raise vice.ViceError(f"bad snapshot module at {p}")
        out.setdefault(name, (p + 22, size - 22))
        p += size
    return out


class Machine:
    def __init__(self, tag, trace=None, seed=1, extra=(), limit=2_000_000_000):
        self.dir = os.path.join(SHM, tag)
        for attempt in range(4):           # now and then an emulator does not answer when it starts
            shutil.rmtree(self.dir, ignore_errors=True)
            os.makedirs(self.dir)
            self.s = vice.Session.__new__(vice.Session)
            try:
                self.s.__init__(PRG, self.dir, trace=trace, seed=seed, limit_cycles=limit, extra=extra)
                break
            except (vice.ViceError, OSError):
                self.s.proc.kill()
                self.s.proc.wait()
                if attempt == 3:
                    raise
        self.lab = run.labels(PRG)
        self.file = os.path.join(self.dir, "cand.vsf")
        self.layout = None

    def poke(self, addr, data):
        self.s.cmd(MEM_SET, struct.pack("<BHHBH", 0, addr, addr + len(data) - 1, 0, 0) + data)

    def start(self, screen, irq, stream, settle=6):
        """Boot (the machine must be fresh), configure, run the stream until the picture is settled."""
        self.s.run_to(self.lab["main"])
        self.poke(self.lab["cfg_screen"], bytes([screen]))
        self.poke(self.lab["cfg_irq"], bytes([irq]))
        self.s.run_to(self.lab["irq"])
        self.poke(PAGE_A, stream)
        self.s.checkpoint(MARK)
        self.frames(settle)

    def frames(self, n):
        for _ in range(n):
            self.s.go()

    def dump(self, path=None):
        path = path or self.file
        self.s.cmd(DUMP, struct.pack("<BBB", 0, 0, len(path)) + path.encode())
        with open(path, "rb") as f:
            return f.read()

    def undump(self, path):
        self.s.cmd(UNDUMP, struct.pack("<B", len(path)) + path.encode())

    def close(self):
        self.s.close()
        shutil.rmtree(self.dir, ignore_errors=True)


def frame_of(b, mods):
    p = mods["VIC-II"][0] + FRAME_OFF
    return b[p:p + FRAME_LEN]


def ram_of(b, mods):
    """64K RAM inside C64MEM: after pport data, dir, exrom, game (4 bytes)."""
    return mods["C64MEM"][0] + 4
