#!/usr/bin/env python3
"""Level 2: every write-and-restore pair of search/space2.py, run in the emulator and scored (search/score2.py).

    level2.py prepare           saved states and static frames are those of level 1; checks that they are there
    level2.py refs [workers]    single writes used as references: A left, restore alone (resumable)
    level2.py run [workers]     the pairs (resumable, one file per chunk)

Every candidate starts from the saved state of its base screen, runs four frames, and the third and fourth are captured."""
import csv
import gzip
import json
import multiprocessing as mp
import os
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import bus as B  # noqa: E402
import engine as E  # noqa: E402
import level1 as L  # noqa: E402
import pair as P  # noqa: E402
import score as C  # noqa: E402
import score2 as C2  # noqa: E402
import space as X  # noqa: E402
import space2 as X2  # noqa: E402
import stream as S  # noqa: E402
import vice  # noqa: E402
from bus import T  # noqa: E402

DIR = os.path.join(E.ROOT, "build", "level2")
REFS, CHUNKS = os.path.join(DIR, "refs"), os.path.join(DIR, "chunks")
FIELDS = ("key screen pattern reg value gap cycle status hash hash3 score beyond inter "
          "slines sfirst slast smap lines first last side topbottom map stolen perline log state").split()
NF = len(FIELDS)
REF_FIELDS = "screen kind line cycle reg value status hash score lines first last side topbottom map state".split()


def late(line):
    """Pattern lines so far down that the screen without bad lines sets DEN by polling, not in the timed program."""
    return line > 60


class Runner(L.Runner):
    """Level 1's runner with the traced machine and the timed programs of pair.py."""

    def machine(self):
        if self.m is None:
            self.m = P.Machine(self.tag, **self.kw)
            self.m.s.run_to(self.m.lab["main"])
            self.m.s.checkpoint(S.MARK)
            self.mods = None
        return self.m

    def static(self, sid):
        return self.frames[self.index[sid]]

    def go(self, screen, irq, reg, events, reads, a, b, rest, den_b, log, settle, capture):
        """One attempt. (snapshots, traced writes [(T, value)] of the last frame, lead)"""
        m = self.machine()
        code, lead = P.program(screen, reg, events, reads, a, b, rest, den_b, log)
        num = m.trace_on(reg)
        m.undump(L.snapshot(screen, irq))
        m.poke(S.PAGE_A, code)
        m.frames(settle)
        out = []
        for k in range(capture):
            if k == capture - 1:
                m.toggle(num, 1)
            m.frames(1)
            out.append(m.dump())
        m.toggle(num, 0)
        if self.mods is None:
            self.mods = E.modules(out[0])
        want = sum(e[1] == reg for e in events)
        got = m.s.traced(want + 1)
        return out, got, lead

    def run(self, screen, irq, reg, events, reads, a, b, rest, den_b, log=0, settle=2, capture=2):
        """Runs until every write lands where intended. (snapshots, reads used, lead, runs) or raises Unrealisable."""
        mine = [i for i, e in enumerate(events) if e[1] == reg]
        want = [(events[i][0], {"A": a, "B": b}.get(events[i][2], events[i][2])) for i in mine]
        reads, tried = list(reads), set()
        while True:
            if tuple(reads) in tried or len(tried) > 3 * len(events) + 3:
                raise P.Unrealisable("bus", len(tried))
            tried.add(tuple(reads))
            for attempt in (1, 2):                    # an emulator that hung is not a property of the candidate
                try:
                    out, got, lead = self.go(screen, irq, reg, events, reads, a, b, rest, den_b, log, settle, capture)
                    break
                except (vice.ViceError, OSError) as err:
                    self.fail()
                    print("failure", attempt, hex(reg), a, events[:2], repr(err), flush=True)
                    if attempt == 2:
                        raise
            got = [g for g in got if g[0] < P.VISIBLE_END and not (den_b is not None and B.where(g[0])[0] == S.DEN_LINE)]
            if len(got) < len(want):
                raise vice.ViceError(f"trace: {got} instead of {want}")
            bad = [(i, g[0] - w[0]) for i, g, w in zip(mine, got, want) if g[0] != w[0]]
            if not bad:
                if [g[1] for g in got[:len(want)]] != [w[1] for w in want]:
                    raise vice.ViceError(f"values: {got} instead of {want}")
                return out, reads, lead, len(tried)
            i, e = bad[0]
            reads[i] -= e
            if reads[i] < 3:
                raise P.Unrealisable("bus", len(tried))

    # --- references -------------------------------------------------------------------------------
    def left(self, screen, line, reg, a, cycle):
        """L_j: A written once and left until line 300."""
        t, bus = T(line, cycle), B.BASE[screen]
        if not bus.can_read(t - 1):
            return None
        irq, b = X2.IRQ.get(line, 124), X2.base_value(screen, line, reg)
        ev = [(t, reg, P.KEEP_A)]
        if not (line == 48 and reg == X.D011):       # A stays: on the screen without bad lines no DEN write after it
            ev = P.with_den(screen, line, reg, ev, 0x1B)
        den_b = 0x1B if screen == S.NOBAD and late(line) else None
        return self.single(screen, irq, reg, ev, a, b, X.restore_value(screen, reg), den_b, bus)

    def restored(self, screen, line, reg, a, cycle):
        """R_j: A held from line 300, the base value written once."""
        first = {49: 48, 51: 50, 251: 250}.get(line, line)
        irq, b = X2.IRQ.get(first, 124), X2.base_value(screen, first, reg)
        bus = P.held_bus(screen, reg, a, late(line))
        t = T(line, cycle)
        if not bus.can_read(t - 1) and reg == X.D011:
            return None
        ev = [(t, reg, P.BASE_V)]
        nob = screen == S.NOBAD
        ev = P.with_den(screen, first, reg, ev, a if reg == X.D011 and first != 48 else 0x1B)
        den_b = (a if reg == X.D011 else 0x1B) if nob and late(line) else None
        rest = a & 0xEF if nob and reg == X.D011 and first != 48 else a
        return self.single(screen, irq, reg, ev, a, b, rest, den_b, bus)

    def single(self, screen, irq, reg, ev, a, b, rest, den_b, bus):
        reads, t0 = [], P.START[irq] - 1
        for t, _, _ in ev:
            reads.append(bus.reads(t0, t))
            t0 = t
        try:
            out, *_ = self.run(screen, irq, reg, ev, reads, a, b, rest, den_b, capture=1)
        except P.Unrealisable:
            return None
        return out[0]

    # --- a candidate ------------------------------------------------------------------------------
    def pair(self, screen, p, reg, a, gap, cycle, refs, keep=False):
        """Row without key. `refs`: object with left(line, cycle) and restored(t), see Refs."""
        lines = X2.PATTERNS[p][1]
        head = [screen, p, f"{reg:04x}", a, gap, cycle]

        def none(status):
            row = head + [status] + [""] * (NF - 8)
            return (row, None, None, None) if keep else row
        irq, b = X2.IRQ[lines[0]], X2.base_value(screen, lines[0], reg)
        ev = P.pair_events(screen, lines, reg, cycle, gap)
        if ev is None:
            return none("pattern")
        base = B.BASE[screen]
        inside = base
        if reg == X.D011:                             # A decides which lines are bad while it is in force (3.5)
            on = screen != S.NOBAD or (lines[0] == 48 and a & 0x10)
            inside = P._buses.setdefault(((a & 7) if on else None, screen == S.SPRITES),
                                         B.Bus((a & 7) if on else None, (128, 149) if screen == S.SPRITES else None))
        reads, t0 = [], P.START[irq] - 1
        for t, _, src in ev:
            bus = inside if src == P.BASE_V else base
            if not bus.can_read(t - 1):
                return none("cpu")
            reads.append(bus.reads(t0, t))
            t0 = t
        last = ev[-1][0]
        rounds = (base.free[P.LOG_END] - base.free[last]) // 63
        den_b = 0x1B if screen == S.NOBAD and late(lines[0]) else None
        try:
            out, used, lead, runs = self.run(screen, irq, reg, ev, reads, a, b, X.restore_value(screen, reg), den_b, rounds)
        except P.Unrealisable as u:
            return none("cpu" if u.args[0] == "gap" else "bus")
        except (vice.ViceError, OSError) as err:
            return none("jam" if "JAM" in str(err) else "failed")
        f3, _, _, _ = self.parts(out[0])
        f4, res, log, state = self.parts(out[1])
        act = np.frombuffer(f4, np.uint8)
        s_base = self.static((screen, reg, X.base(screen)[reg], "S"))
        s_a = self.static(X2.held_static(screen, lines[0], reg, a))
        spans = [(ev[i][0], ev[i + 1][0]) for i in range(len(ev) - 1) if ev[i][2] == P.KEEP_A]
        mask = C2.unexplained(act, s_base, s_a, spans)
        beyond, im, status = 0, np.zeros(C.N, bool), "ok"
        if mask.any():
            le = [refs.left(ln, cycle) for ln in lines]
            re = [refs.restored(tr) for _, tr in spans]
            if any(x is None for x in le) or any(x is None for x in re):
                status = "noref"
            beyond, im = C2.classes(act, mask, [x for x in le if x is not None], [x for x in re if x is not None])
        sf, inf = C.features(mask), C.features(im)
        stolen, per, end = steal(screen, ev, used, reads_base(screen, ev), last, lead, log[:rounds], res[2], res[3])
        if end >= T(300, 1):
            status = "late"
        h4, h3 = C.digest(f4), C.digest(f3)
        row = head + [status, h4, h3 if h3 != h4 else "", sf[0], beyond, inf[0], sf[1], sf[2], sf[3], sf[6], *inf[1:],
                      stolen, per, C.digest(log[:rounds]), state.hex()]
        return (row, f4, mask, im) if keep else row


def reads_base(screen, ev):
    b = B.BASE[screen]
    return [None] + [b.reads(x[0], y[0]) for x, y in zip(ev, ev[1:])]


_null = {}
_free = {s: np.array(b.free) for s, b in B.BASE.items()}


def null_times(screen, last, lead, rounds):
    """Times of the timer readings of the log if the bus is that of the base screen."""
    k = (screen, last, lead, rounds)
    if k not in _null:
        b, t, out = B.BASE[screen], last, []
        t = b.after(t, lead + 4)                      # the read that fetches the timer
        out.append(t)
        for i in range(rounds):
            w = b.after(t, 4) + 1                     # STA LOG,Y: four reads and the write
            t = b.after(w, 2 + 47 + 2 + (3 if i < rounds - 1 else 2) + 4)   # the last BNE is not taken
            out.append(t)
        _null[k] = np.array(out)
    return _null[k]


def steal(screen, ev, used, base_reads, last, lead, log, final, line):
    """(extra cycles the VIC took from the CPU per frame, the same by line, end time of the log).

    The program does the same work whether or not A changes the bus, so extra = time it took - time it would take on the bus of the
    base screen. By line: [line:cycles, ...], from the timer readings 63 CPU cycles apart, so a stop may be listed one line late,
    and steps of 1 or 2 cycles (a store that falls into a stop) are left out. A timer reading is only known modulo 63, and eight
    sprites plus a bad line can take more than that from one round: such rounds are recognised by the stops of the base screen, and the
    total is made right with the line in which the log ended. What cannot be placed is listed as ?:cycles."""
    n = null_times(screen, last, lead, len(log))
    tm = np.frombuffer(bytes(log) + bytes([final]), np.uint8).astype(int)
    first = int(n[0]) + (TIMER - int(n[0]) - int(tm[0]) + 5) % 63 - 5   # a store in a stop may save up to 3 cycles
    need = np.full(len(tm) - 1, 63)
    need[-1] = 62                                     # CPU cycles between two readings
    loss = (tm[:-1] - tm[1:] - need + 1) % 63 - 1     # -1: the timer shows 62 for two cycles and never 0
    end = first + int((need + loss).sum())
    # the line was read 8 cycles after the last timer reading; lines 250 to 299
    missing = round((T(line + 256 * (line < 100), 32) - 8 - end) / 63) * 63
    free = _free[screen]
    if missing > 0:
        t = first
        for i in range(len(loss)):                    # rounds in which the base screen would stop for more than 62 cycles
            if missing and T(125, 1) < t < T(175, 1):
                u = t + int(need[i] + loss[i]) + 63
                if (u - t) - (free[u] - free[t]) >= loss[i] + 63 - 2:
                    loss[i] += 63
                    missing -= 63
            t += int(need[i] + loss[i])
    rt = first + np.concatenate([[0], np.cumsum(need + loss)])
    inside = sum(b - u for b, u in zip(base_reads[1:], used[1:]))   # stopped between the writes: fewer reads fitted in
    # base stops up to a raster time, as a CPU that only reads would feel them
    stop = lambda t: t - free[np.minimum(t, len(free) - 1)]  # noqa: E731
    work = np.concatenate([[0], np.cumsum(need)])
    x = (rt - first - work) - (stop(rt) - stop(first)) + (first - int(n[0])) + inside
    step = np.diff(np.concatenate([[inside], x]))
    per, carry = [f"p:{inside}"] if inside else [], 0
    for t, d in zip(rt, step):
        carry += int(d)
        if abs(carry) > 2:
            per.append(f"{(int(t) - 1) // 63}:{carry}")
            carry = 0
    if missing:
        per.append(f"?:{missing}")
    total = int(rt[-1] - n[-1]) + inside + missing
    if abs(total) == 1 and 62 in (tm[0], tm[-1]):
        total = 0
    return total, " ".join(per), int(rt[-1]) + missing


TIMER = 10                                            # (time + timer) modulo 63 in the reading cycle; measured, see check_level2.py


# --- references on disk ------------------------------------------------------------------------------
def ref_file(screen, line, vi):
    return os.path.join(REFS, "%d_%03d_%03d.bin" % (screen, line, vi))


def ref_jobs():
    """(screen, line, vi, cycles of L or [], cycles of R or [])"""
    lleft = sorted({ln for _, ls, _ in X2.PATTERNS for ln in ls})
    rest = set()
    for _, ls, _ in X2.PATTERNS:
        for ln in ls:
            for c in X2.CYCLES:
                for g in X2.GAPS:
                    rest.add(T(ln, c) + g)
    byline = {}
    for t in rest:
        ln, c = B.where(t)
        byline.setdefault(ln, []).append(c)
    return [(s, ln, vi, ln in lleft, sorted(byline.get(ln, []))) for s in X.SCREENS for ln in sorted(set(lleft) | set(byline))
            for vi in range(X2.NV)]


def make_ref(job, runner=[None]):
    screen, line, vi, want_left, rcyc = job
    path = ref_file(screen, line, vi)
    if os.path.exists(path):
        return 0
    if runner[0] is None:
        runner[0] = Runner(f"r{os.getpid()}")
    R = runner[0]
    reg, a = X2.values(screen)[vi]
    s_base = R.static((screen, reg, X.base(screen)[reg], "S"))
    first = {49: 48, 51: 50, 251: 250}.get(line, line)
    s_a = R.static(X2.held_static(screen, first, reg, a))
    rows, uniq, blobs, index = [], {}, [], {}
    for kind, cyc in (("L", X2.CYCLES if want_left else []), ("R", rcyc)):
        for c in cyc:
            b = (R.left if kind == "L" else R.restored)(screen, line, reg, a, c)
            head = [screen, kind, line, c, f"{reg:04x}", a]
            if b is None:
                rows.append(head + ["unrealisable"] + [""] * 9)
                continue
            f, _, _, state = R.parts(b)
            h = C.digest(f)
            act = np.frombuffer(f, np.uint8)
            t = T(line, c)
            m = C2.unexplained(act, s_base, s_a, [(t, None)]) if kind == "L" else C2.held(act, s_base, s_a, t)
            ft = C.features(m)
            rows.append(head + ["ok", h, *ft, state.hex()])
            if h not in uniq:
                uniq[h] = len(blobs)
                if not blobs:                         # the first frame is the key frame of the file
                    keyf = act
                    blobs.append(zlib.compress((act ^ s_base).tobytes(), 1))
                else:                                 # two pixels a byte, as the difference from it
                    d = act ^ keyf
                    blobs.append(zlib.compress((d[::2] << 4 | d[1::2]).tobytes(), 1))
            index[f"{kind}{c}"] = uniq[h]
    head = json.dumps(dict(index=index, sizes=[len(b) for b in blobs], rows=rows)).encode()
    head = zlib.compress(head, 6)
    with open(path + ".tmp", "wb") as f:
        f.write(len(head).to_bytes(4, "little") + head + b"".join(blobs))
    os.replace(path + ".tmp", path)
    return len(rows)


def read_ref_head(path):
    with open(path, "rb") as f:
        n = int.from_bytes(f.read(4), "little")
        return json.loads(zlib.decompress(f.read(n))), 4 + n


class Refs:
    """The reference frames of one register value on one screen."""

    def __init__(self, screen, vi, s_base):
        self.screen, self.vi, self.s_base, self.files = screen, vi, s_base, {}

    def _get(self, line, name):
        if line not in self.files:
            path = ref_file(self.screen, line, self.vi)
            head, off = read_ref_head(path)
            self.files[line] = (head["index"], np.cumsum([off, *head["sizes"]]), open(path, "rb").read(), {})
        index, offs, raw, cache = self.files[line]
        if name not in index:
            return None
        i = index[name]
        if 0 not in cache:
            cache[0] = np.frombuffer(zlib.decompress(raw[offs[0]:offs[1]]), np.uint8) ^ self.s_base
        if i not in cache:
            d = np.frombuffer(zlib.decompress(raw[offs[i]:offs[i + 1]]), np.uint8)
            cache[i] = np.stack([d >> 4, d & 15], 1).ravel() ^ cache[0]
        return cache[i]

    def left(self, line, cycle):
        return self._get(line, f"L{cycle}")

    def restored(self, t):
        line, c = B.where(t)
        return self._get(line, f"R{c}")


# --- the run -----------------------------------------------------------------------------------------
def chunk_list():
    return [(s, p, vi) for s in X.SCREENS for p in range(X2.NP) for vi in range(X2.NV)]


def chunk_file(c):
    return os.path.join(CHUNKS, "%d_%d_%03d.csv.gz" % c)


def do_chunk(c, runner=[None]):
    if runner[0] is None:
        runner[0] = Runner(f"w{os.getpid()}")
    R = runner[0]
    screen, p, vi = c
    reg, a = X2.values(screen)[vi]
    refs = Refs(screen, vi, R.static((screen, reg, X.base(screen)[reg], "S")))
    rows = [[X2.key(screen, p, vi, gi, cy)] + R.pair(screen, p, reg, a, g, cy, refs)
            for gi, g in enumerate(X2.GAP_LIST) for cy in X2.CYCLES]
    tmp = chunk_file(c) + ".tmp"
    with gzip.open(tmp, "wt", newline="", compresslevel=5) as f:
        csv.writer(f).writerows(rows)
    os.replace(tmp, chunk_file(c))
    return len(rows)


def progress(it, total, what, every):
    t0, n = time.time(), 0
    for i, k in enumerate(it):
        n += k
        if i % every == every - 1 or i == total - 1:
            print(f"{time.strftime('%H:%M:%S')} {i + 1}/{total} {what}, {n} rows, {n / (time.time() - t0):.0f}/s", flush=True)


def pool_run(fn, todo, workers, what, every):
    print(len(todo), what, "to do", flush=True)
    # VICE's memory grows by some 3 MB a minute under this use: a fresh worker, with a fresh emulator, every 20 jobs
    with mp.Pool(workers, maxtasksperchild=20) as p:
        progress(p.imap_unordered(fn, todo, chunksize=1), len(todo), what, every)


if __name__ == "__main__":
    cmd, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6
    os.makedirs(REFS, exist_ok=True)
    os.makedirs(CHUNKS, exist_ok=True)
    if cmd == "refs":
        pool_run(make_ref, [j for j in ref_jobs() if not os.path.exists(ref_file(*j[:3]))], n, "reference files", 100)
    elif cmd == "run":
        pool_run(do_chunk, [c for c in chunk_list() if not os.path.exists(chunk_file(c))], n, "chunks", 25)
