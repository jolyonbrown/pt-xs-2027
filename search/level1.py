#!/usr/bin/env python3
"""Level 1: every single write (search/space.py), run in the emulator and scored (search/score.py).

    level1.py prepare            snapshots of the base screens, static frames, reference timer logs
    level1.py run [workers]      all chunks that have no result file yet (resumable)
    level1.py merge              results/level1.csv.gz

Every candidate starts from the same saved machine state of its base screen, runs four frames, and the third and
fourth are captured. Build products are in build/level1/."""
import csv
import gzip
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import engine as E  # noqa: E402
import score as C  # noqa: E402
import space as X  # noqa: E402
import stream as S  # noqa: E402
import vice  # noqa: E402

DIR = os.path.join(E.ROOT, "build", "level1")
CHUNKS = os.path.join(DIR, "chunks")
PER_CHUNK = 19                              # register values per chunk: 10 chunks per screen and line
FIELDS = ("key screen line reg value cycle op status hash hash3 score lines first last side topbottom map "
          "stolen log state").split()
_landing = None


def landing():
    global _landing
    if _landing is None:
        with open(os.path.join(E.ROOT, "build", "landing.json")) as f:
            _landing = json.load(f)
    return _landing


def snapshot(screen, irq):
    return os.path.join(DIR, f"base_{screen}_{irq}.vsf")


def plan(screen, line, reg, value, cycle):
    """(op, landing entry), or None when no instruction can write there."""
    t = landing()[str(screen)][str(line)].get(str(cycle), {})
    if "STA" in t:
        return "STA", t["STA"]
    if "INC" in t:                          # any read-modify-write instruction has the same timing
        op = X.rmw_for(screen, line, reg, value)
        if op:
            return op, t["INC"]
    return None


class Runner:
    """An emulator plus everything needed to run candidates; restarts itself after a failure."""

    def __init__(self, tag, **kw):
        self.tag, self.kw, self.m = tag, kw, None
        self.index = {tuple(k): i for i, k in enumerate(json.load(open(os.path.join(DIR, "statics.json"))))} \
            if os.path.exists(os.path.join(DIR, "statics.json")) else {}
        self.frames = np.load(os.path.join(DIR, "statics.npy"), mmap_mode="r") if self.index else None
        p = os.path.join(DIR, "nulls.json")
        self.nulls = json.load(open(p)) if os.path.exists(p) else {}

    def machine(self):
        if self.m is None:
            self.m = E.Machine(self.tag, **self.kw)
            self.m.s.run_to(self.m.lab["main"])
            self.m.s.checkpoint(S.MARK)
            self.mods = None
        return self.m

    def close(self):
        if self.m:
            self.m.close()
            self.m = None

    def fail(self):
        m, self.m = self.m, None
        if m:
            m.s.proc.kill()
            m.s.proc.wait()

    def execute(self, screen, irq, stream, settle=2, capture=2):
        """The last `capture` snapshots, taken at the mark of successive frames."""
        m = self.machine()
        m.undump(snapshot(screen, irq))
        m.poke(S.PAGE_A, stream)
        m.frames(settle)
        out = []
        for _ in range(capture):
            m.frames(1)
            out.append(m.dump())
        if self.mods is None:
            self.mods = E.modules(out[0])
        return out

    def parts(self, b):
        """(frame, RES, LOG, state bytes)"""
        v, r = self.mods["VIC-II"][0], self.mods["C64MEM"][0] + 4
        return (b[v + E.FRAME_OFF:v + E.FRAME_OFF + E.FRAME_LEN], b[r + S.RES:r + S.RES + 5],
                b[r + S.LOG:r + S.LOG + 256], bytes(b[v + i] for i in C.STATE))

    def candidate(self, screen, line, reg, value, cycle, keep=False):
        """Result row (without key), and the two pictures if `keep`."""
        head = [screen, line, f"{reg:04x}", value, cycle]
        pl = plan(screen, line, reg, value, cycle)
        if pl is None:
            return head + ["", "unrealisable"] + [""] * 12
        op, e = pl
        st = S.build(screen, line, reg, value, X.restore_value(screen, reg), e["delay"], e["rounds"], op)
        for attempt in (1, 2):              # twice, to tell a bad candidate from an emulator that hung
            try:
                d3, d4 = self.execute(screen, S.SETUP_IRQ[line], st)
                break
            except (vice.ViceError, OSError) as err:
                self.fail()
                print("failure", attempt, head, err, flush=True)
                if attempt == 2:
                    return head + [op, "jam" if "JAM" in str(err) else "failed"] + [""] * 12
        f3, r3, l3, s3 = self.parts(d3)
        f4, res, log, state = self.parts(d4)
        end = res[3] + 256 * (res[4] >> 7)
        status = "ok"
        if [res[0], res[1]] != e["pre"] or [r3[0], r3[1]] != e["pre"]:
            status = "moved"                # the write did not happen where it was meant to
        elif not 100 <= end < (300 if line else 254):
            status = "late"                 # still busy when the register should have been restored
        a = np.frombuffer(f4, np.uint8)
        # before the write the base screen is in force; its static frame includes the DEN schedule
        old = self.frames[self.index[(screen, reg, X.base(screen)[reg], "S")]]
        new = self.frames[self.index[X.static_id(screen, line, reg, value)]]
        mask = C.unexplained(a, old, new, C.position(line, cycle))
        lg = log[:e["rounds"]]
        early = screen == S.NOBAD and line < 49 and reg == X.D011
        np_, nl = self.nulls[f"{screen}_{line}_{cycle}_{'d011' if early else 'any'}"]
        h4, h3 = C.digest(f4), C.digest(f3)
        row = head + [op, status, h4, h3 if h3 != h4 else ""] + C.features(mask) + [
            C.stolen(res[1], lg, np_, bytes.fromhex(nl)), C.digest(lg), state.hex()]
        return (row, f3, f4, mask) if keep else row


# --- preparation -------------------------------------------------------------------------------------
def make_snapshot(job):
    screen, irq = job
    line = {255: 0, 40: 48, 124: 135, 244: 250}[irq]
    m = E.Machine(f"snap{screen}_{irq}")
    e = landing()[str(screen)][str(line)]["30"]["STA"]
    m.start(screen, irq, S.build(screen, line, 0xD020, 14, 14, e["delay"], e["rounds"]), settle=12)
    m.dump(snapshot(screen, irq))
    m.close()


def static_stream(sid, line=135):
    screen, reg, value, kind = sid
    if kind == "T":
        line = 48                           # a stream without the DEN write in line 49
    e = landing()[str(screen)][str(line)]["30"]["STA"]
    rest = value & 0xEF if (screen == S.NOBAD and reg == X.D011 and kind == "S") else value
    return line, S.build(screen, line, reg, value, rest, e["delay"], e["rounds"], den_value=value if reg == X.D011 else 0x1B)


def static_frame(sid, line=135, runner=[None]):
    if runner[0] is None:
        runner[0] = Runner(f"static{os.getpid()}")
    line, st = static_stream(sid, line)
    out = [runner[0].parts(b)[0] for b in runner[0].execute(sid[0], S.SETUP_IRQ[line], st, settle=6)]
    return sid, out[1], out[0] == out[1]


def null_logs(job, runner=[None]):
    if runner[0] is None:
        runner[0] = Runner(f"null{os.getpid()}")
    screen, line = job
    out = {}
    for c in X.CYCLES:
        t = landing()[str(screen)][str(line)].get(str(c), {})
        kinds = [("any", 0xD020, 14, 14)]
        if screen == S.NOBAD and line < 49:
            kinds.append(("d011", X.D011, X.DEN_OFF, X.DEN_OFF))
        for name, reg, v, r in kinds:
            op = "STA" if "STA" in t else "INC" if "INC" in t else None
            if op is None:
                continue
            e = t[op]
            b = runner[0].execute(screen, S.SETUP_IRQ[line], S.build(screen, line, reg, v, r, e["delay"], e["rounds"], op))
            _, res, log, _ = runner[0].parts(b[1])
            assert [res[0], res[1]] == e["pre"], (job, c, res[:2], e)
            out[f"{screen}_{line}_{c}_{name}"] = [res[1], log[:e["rounds"]].hex()]
    return out


def statics_wanted():
    out = []
    for s in X.SCREENS:
        out += [(s, r, v, "S") for r, v in [*X.values(s), *X.base(s).items()]]
    out += [(S.NOBAD, X.D011, v, "T") for v in range(128)]
    return list(dict.fromkeys(out))


def prepare():
    os.makedirs(CHUNKS, exist_ok=True)
    for f in ("statics.json", "statics.npy", "nulls.json"):
        if os.path.exists(os.path.join(DIR, f)):
            os.remove(os.path.join(DIR, f))
    with mp.Pool(6) as p:
        p.map(make_snapshot, [(s, i) for s in X.SCREENS for i in (255, 40, 124, 244)], chunksize=1)
    with mp.Pool(6) as p:
        want = statics_wanted()
        arr = np.zeros((len(want), C.N), np.uint8)
        unstable = []
        for i, (sid, f, same) in enumerate(p.imap(static_frame, want, chunksize=8)):
            arr[i] = np.frombuffer(f, np.uint8)
            if not same:
                unstable.append(sid)
    np.save(os.path.join(DIR, "statics.npy"), arr)
    with open(os.path.join(DIR, "statics.json"), "w") as f:
        json.dump(want, f)
    print(len(want), "static frames,", len({a.tobytes() for a in arr}), "distinct; not steady:", unstable)
    nulls = {}
    with mp.Pool(6) as p:
        for d in p.imap_unordered(null_logs, [(s, l) for s in X.SCREENS for l in X.LINES], chunksize=1):
            nulls.update(d)
    with open(os.path.join(DIR, "nulls.json"), "w") as f:
        json.dump(nulls, f)
    print(len(nulls), "reference logs")


# --- the run -----------------------------------------------------------------------------------------
def chunk_list():
    return [(s, l, k) for s in X.SCREENS for l in X.LINES for k in range(190 // PER_CHUNK)]


def chunk_file(c):
    return os.path.join(CHUNKS, "%d_%03d_%02d.csv" % c)


def do_chunk(c, runner=[None]):
    if runner[0] is None:
        runner[0] = Runner(f"w{os.getpid()}")
    screen, line, k = c
    vals = X.values(screen)
    rows, t0 = [], time.time()
    for vi in range(k * PER_CHUNK, (k + 1) * PER_CHUNK):
        for cy in X.CYCLES:
            rows.append([X.key(screen, line, vi, cy)] + runner[0].candidate(screen, line, *vals[vi], cy))
    tmp = chunk_file(c) + ".tmp"
    with open(tmp, "w", newline="") as f:
        csv.writer(f).writerows(rows)
    os.replace(tmp, chunk_file(c))
    return c, len(rows), time.time() - t0


def main_run(workers=6):
    todo = [c for c in chunk_list() if not os.path.exists(chunk_file(c))]
    print(len(todo), "chunks to do", flush=True)
    t0, n = time.time(), 0
    with mp.Pool(workers) as p:
        for i, (c, k, dt) in enumerate(p.imap_unordered(do_chunk, todo, chunksize=1)):
            n += k
            if i % 6 == 5 or i == len(todo) - 1:
                print(f"{time.strftime('%H:%M:%S')} {i + 1}/{len(todo)} chunks, {n} candidates, {n / (time.time() - t0):.0f}/s", flush=True)


def merge():
    n = 0
    os.makedirs(os.path.join(E.ROOT, "results"), exist_ok=True)
    with gzip.open(os.path.join(E.ROOT, "results", "level1.csv.gz"), "wt", newline="", compresslevel=6) as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for c in chunk_list():
            with open(chunk_file(c), newline="") as g:
                for row in csv.reader(g):
                    assert int(row[0]) == n, (row[0], n)
                    w.writerow(row)
                    n += 1
    print(n, "rows")


if __name__ == "__main__":
    {"prepare": prepare, "run": lambda: main_run(*map(int, sys.argv[2:])), "merge": merge}[sys.argv[1]]()
