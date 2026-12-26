"""Headless x64sc session: control over VICE's binary monitor, pictures over its text monitor.

Pictures do not come from the binary monitor's Display Get: in VICE 3.7.1 it returns zeros
with -VICIIborders 2 and a cropped, shifted picture in the other border modes. The text
monitor's `screenshot` gives the whole frame; lab/selftest.py checks it against the exit
screenshot.

One Session = one emulator process, console mode (no X server needed), pinned to a PAL
6569R3 machine. The caller steps it frame by frame and reads the complete, uncropped
frame as palette indices.
"""
import ctypes
import os
import re
import secrets
import select
import shutil
import signal
import socket
import struct
import subprocess
import time

CYCLES_PER_LINE = 63
LINES = 312
CYCLES_PER_FRAME = CYCLES_PER_LINE * LINES  # 19656

# VICE's own default for x64sc 3.7.1 is an 8565, so the model is never left implicit.
MACHINE = [
    "-default",              # ignore the user's vicerc
    "-model", "c64",         # PAL breadbin: 6569R3, old CIAs
    "-VICIIborders", "2",    # "debug" borders: every raster line and cycle
    "-VICIIfilter", "0",
    "-sounddev", "dummy", "+sound",
    "-warp",
    "-autostartprgmode", "1",  # inject the .prg into RAM, no drive involved
    "-jamaction", "5",       # a JAMmed CPU quits the emulator instead of asking
]
LIBC = ctypes.CDLL(None)
EXPECT_CHIP = "MOS6569R3"

MEM_GET, CP_SET, CP_DEL, CP_TOGGLE, COND_SET = 0x01, 0x12, 0x13, 0x15, 0x22
REGS_GET, REGS_AVAIL, BANKS, DISPLAY, PALETTE = 0x31, 0x83, 0x82, 0x84, 0x91
RES_GET, EXIT, QUIT = 0x51, 0xAA, 0xBB
EV_STOPPED, EV_JAM = 0x62, 0x61
EVENT_ID = 0xFFFFFFFF
LOAD, STORE, EXEC = 1, 2, 4


def die_with_parent():
    """In the child: no emulator outlives the process that started it (Linux, PR_SET_PDEATHSIG)."""
    LIBC.prctl(1, signal.SIGKILL)


class ViceError(Exception):
    pass


def free_port():
    """A random port that is free right now. Random rather than counted: forked workers would
    share the counter. A clash is still possible, so Session checks whose emulator answered.
    Below the range Linux uses for outgoing connections: see _connect."""
    with open("/proc/sys/net/ipv4/ip_local_port_range") as f:
        top = min(60000, int(f.read().split()[0]))
    while True:
        port = 20000 + secrets.randbelow(top - 20000)
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                pass


class Session:
    def __init__(self, prg, workdir, trace=None, seed=1, limit_cycles=200_000_000, extra=()):
        """trace: monitor trace expressions, e.g. "store d000 d02e"; each hit is logged with
        raster line, cycle and clock (see parse_trace)."""
        exe = shutil.which("x64sc")
        if not exe:
            raise ViceError("x64sc not found")
        self.workdir = workdir = os.path.abspath(workdir)
        self.monlog = os.path.join(workdir, "monitor.log")
        self.log = os.path.join(workdir, "vice.log")
        for f in (self.monlog, self.log):
            if os.path.exists(f):
                os.remove(f)
        port, tport = free_port(), free_port()
        args = [exe, "-console", *MACHINE, "-seed", str(seed),
                "-limitcycles", str(limit_cycles),
                "-binarymonitor", "-binarymonitoraddress", f"ip4://127.0.0.1:{port}",
                "-remotemonitor", "-remotemonitoraddress", f"ip4://127.0.0.1:{tport}"]
        if trace:
            cmds = os.path.join(workdir, "monitor.cmd")
            with open(cmds, "w") as f:
                f.write("".join(f"trace {t}\n" for t in trace) + "x\n")
            args += ["-moncommands", cmds, "-monlog"]
        args += ["-monlogname", self.monlog]   # also this session's identity, see below
        args += [*extra, os.path.abspath(prg)]
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        self.logf = open(self.log, "wb")
        self.proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=self.logf,
                                     stderr=subprocess.STDOUT, env=env, cwd=workdir,
                                     preexec_fn=die_with_parent)
        self.reqid = 0
        self.stopped = False
        self._regnames = None
        self.text = None
        self.sock = self._connect(port)
        self.text = self._connect(tport)
        self.text.settimeout(5)
        self.ntext = 0
        name = b"MonitorLogFileName"
        rb = self.cmd(RES_GET, bytes([len(name)]) + name)
        if self.monlog.encode() not in rb or self.monlog not in self.text_cmd('resget "MonitorLogFileName"'):
            self.proc.kill()
            raise ViceError("a monitor port belongs to another emulator")
        self.shot = os.path.join(workdir, "shot.bmp")
    def _connect(self, port):
        deadline = time.time() + 20
        while True:
            try:
                sock = socket.create_connection(("127.0.0.1", port), timeout=1)
                if sock.getsockname() == sock.getpeername():
                    # Before VICE listens, Linux may give our end the very port we are calling,
                    # and the socket is then connected to itself.
                    sock.close()
                    raise OSError("connected to itself")
                sock.settimeout(8)
                return sock
            except OSError:
                if self.proc.poll() is not None or time.time() > deadline:
                    self.proc.kill()
                    raise ViceError(f"x64sc did not open its monitor; see {self.log}")
                time.sleep(0.005)

    # --- protocol ---
    def _exact(self, n):
        buf = bytearray()
        while len(buf) < n:
            # VICE copies the whole trace to the text monitor as well, and stops dead when
            # nobody reads it: keep emptying that connection while waiting on this one.
            ready, _, _ = select.select([s for s in (self.sock, self.text) if s], [], [], 8)
            if not ready:
                raise ViceError("no answer from VICE for 8 s")
            if self.text in ready and not self.text.recv(1 << 20):
                self.text.close()          # VICE is gone: do not spin on a closed connection
                self.text = None
                raise ViceError("VICE exited (cycle limit reached, or CPU JAM); see vice.log")
            if self.sock not in ready:
                continue
            try:
                chunk = self.sock.recv(n - len(buf))
            except ConnectionError as e:
                raise ViceError(f"monitor connection lost: {e!r}")
            if not chunk:
                raise ViceError("VICE exited (cycle limit reached, or CPU JAM); see vice.log")
            buf += chunk
        return bytes(buf)

    def _read(self):
        h = self._exact(12)
        length, rtype, err, rid = struct.unpack("<IBBI", h[2:12])
        body = self._exact(length)
        if rid == EVENT_ID:
            if rtype == EV_STOPPED:
                self.stopped = True
            elif rtype == EV_JAM:
                raise ViceError("CPU JAM")
        return rtype, err, rid, body

    def cmd(self, ctype, body=b""):
        self.reqid += 1
        if ctype == EXIT:
            self.stopped = False
        self.sock.sendall(struct.pack("<BBIIB", 2, 2, len(body), self.reqid, ctype) + body)
        while True:
            rtype, err, rid, rbody = self._read()
            if rid == self.reqid:
                if err:
                    raise ViceError(f"monitor command {ctype:#x} failed: error {err:#x}")
                return rbody

    # --- control ---
    def checkpoint(self, start, end=None, op=EXEC, cond=None, stop=True):
        end = start if end is None else end
        rb = self.cmd(CP_SET, struct.pack("<HHBBBB", start, end, stop, 1, op, 0))
        num = struct.unpack("<I", rb[:4])[0]
        if cond:
            self.condition(num, cond)
        return num

    def condition(self, num, cond):
        c = cond.encode()
        self.cmd(COND_SET, struct.pack("<IB", num, len(c)) + c)

    def delete(self, num):
        self.cmd(CP_DEL, struct.pack("<I", num))

    def go(self):
        """Resume, and return when a checkpoint stops the machine."""
        self.cmd(EXIT)
        while not self.stopped:
            self._read()

    def run_to(self, addr):
        n = self.checkpoint(addr)
        self.go()
        self.delete(n)

    def run_to_line(self, line):
        """Stop at the first instruction that starts on raster line `line`."""
        n = self.checkpoint(0x0000, 0xFFFF, cond=f"RL == ${line:x}")
        self.go()
        self.delete(n)

    def next_frame(self):
        """Advance to raster line 0: the display then holds one complete frame."""
        self.run_to_line(156)
        self.run_to_line(0)

    # --- state ---
    def mem(self, start, length, bank=0):
        rb = self.cmd(MEM_GET, struct.pack("<BHHBH", 0, start, start + length - 1, 0, bank))
        return rb[2:]

    def bank(self, name):
        rb = self.cmd(BANKS)
        p = 2
        for _ in range(struct.unpack("<H", rb[:2])[0]):
            size, bid, nlen = struct.unpack("<BHB", rb[p:p + 4])
            if rb[p + 4:p + 4 + nlen].decode() == name:
                return bid
            p += size + 1
        raise ViceError(f"no bank {name}")

    def registers(self):
        if self._regnames is None:
            rb, p, self._regnames = self.cmd(REGS_AVAIL, b"\0"), 2, {}
            for _ in range(struct.unpack("<H", rb[:2])[0]):
                size, rid, _bits, nlen = rb[p:p + 4]
                self._regnames[rid] = rb[p + 4:p + 4 + nlen].decode()
                p += size + 1
        rb, p, out = self.cmd(REGS_GET, b"\0"), 2, {}
        for _ in range(struct.unpack("<H", rb[:2])[0]):
            size, rid, val = struct.unpack("<BBH", rb[p:p + 4])
            out[self._regnames.get(rid, str(rid))] = val
            p += size + 1
        return out

    def _text_until(self, pattern):
        buf = b""
        while not re.search(pattern, buf):
            try:
                chunk = self.text.recv(65536)
            except socket.timeout:
                raise ViceError(f"text monitor silent; got {buf[-200:]!r}")
            if not chunk:
                raise ViceError("text monitor closed")
            buf += chunk
        return buf.decode(errors="replace")

    def text_cmd(self, line):
        """One text-monitor command, machine already stopped; returns its output.

        The text monitor also reports every stop, each with a prompt, so a numbered `print`
        first clears whatever is pending; the next prompt is then this command's own. One
        line per exchange: VICE drops the second of two lines sent together."""
        self.ntext += 1
        token = 1_000_000 + self.ntext
        self.text.sendall(f"print +{token}\n".encode())
        self._text_until(rb"\t%d\n\(C:\$[0-9a-f]{4}\) $" % token)
        self.text.sendall(line.encode() + b"\n")
        return self._text_until(rb"\(C:\$[0-9a-f]{4}\) $")

    def display(self):
        """(width, height, bytes): the uncropped frame, one palette index per pixel."""
        if os.path.exists(self.shot):
            os.remove(self.shot)
        out = self.text_cmd(f'screenshot "{self.shot}" 0')
        if not os.path.exists(self.shot):
            raise ViceError(f"screenshot failed: {out}")
        return read_bmp(self.shot)

    def palette(self):
        rb, p, pal = self.cmd(PALETTE, b"\1"), 2, []
        for _ in range(struct.unpack("<H", rb[:2])[0]):
            pal.append(tuple(rb[p + 1:p + 4]))
            p += rb[p] + 1
        return pal

    def close(self):
        try:
            self.cmd(QUIT)
        except (ViceError, OSError):
            pass
        self.sock.close()
        if self.text:
            self.text.close()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.logf.close()
        with open(self.log, errors="replace") as f:
            log = f.read()
        # the last chip-model line before the machine starts must be ours
        chips = re.findall(r'Initializing chip model "(\w+)"', log)
        if not chips or chips[-1] != EXPECT_CHIP:
            raise ViceError(f"wrong VIC-II model: {chips}")


def read_bmp(path):
    """VICE's 4-bit BMP as (width, height, one C64 colour number per byte, top row first)."""
    with open(path, "rb") as f:
        b = f.read()
    off, = struct.unpack("<I", b[10:14])
    w, h, _planes, bpp, comp = struct.unpack("<iiHHI", b[18:34])
    if b[:2] != b"BM" or bpp != 4 or comp or w % 2:
        raise ViceError(f"unexpected BMP: {w}x{h}, {bpp} bpp, compression {comp}")
    stride = (w // 2 + 3) & ~3
    out = bytearray(w * h)
    for y in range(h):
        row = b[off + (h - 1 - y) * stride:][:w // 2]
        out[y * w:(y + 1) * w:2] = row.translate(HIGH)
        out[y * w + 1:(y + 1) * w:2] = row.translate(LOW)
    return w, h, bytes(out)


HIGH = bytes(i >> 4 for i in range(256))
LOW = bytes(i & 15 for i in range(256))

# First instruction(s) of raster line 0: frame boundaries in the trace log.
FRAME_MARK = "exec 0000 ffff if RL == $0"

TRACE_RE = re.compile(
    r"#\d+ \(Trace\s+(store|load|exec) ([0-9a-f]{4})\)\s+(\d+)/\$[0-9a-f]+,\s+(\d+)/\$[0-9a-f]+\s*\n"
    r"\.C:([0-9a-f]{4})\s+(.*?)\s+- A:([0-9A-F]{2}) X:([0-9A-F]{2}) Y:([0-9A-F]{2}) SP:\w+ \S+\s+(\d+)")


def parse_trace(path):
    """Trace hits as dicts: op, addr, line, cycle (VICE's numbering), pc, text, a, x, y, clock,
    fid (absolute frame number: frames are 19656 cycles from raster line 0 to line 0)."""
    with open(path, errors="replace") as f:
        text = f.read()
    out = [dict(op=m[1], addr=int(m[2], 16), line=int(m[3]), cycle=int(m[4]), pc=int(m[5], 16),
                text=" ".join(m[6].split()), a=int(m[7], 16), x=int(m[8], 16), y=int(m[9], 16),
                clock=int(m[10])) for m in TRACE_RE.finditer(text)]
    hits = len(re.findall(r"^#\d+ \(Trace", text, re.M))
    if len(out) != hits:
        raise ViceError(f"parsed {len(out)} of {hits} trace records in {path}")
    for t in out:
        t["fid"] = (t["clock"] - t["line"] * CYCLES_PER_LINE - t["cycle"]) // CYCLES_PER_FRAME
    return out
