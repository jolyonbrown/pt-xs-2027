#!/usr/bin/env python3
"""Supplement to level 2. Changes no frozen file and no row of the run.

If a register value with YSCROLL=4 is held from line 300 on, line 124 (or 244), in which my interrupt starts, is a bad line, and the
start of the timed program can slip by one or two cycles. Some restore-alone frames could then not be landed and were noted as
"unrealisable" although the CPU can do them. Rows that needed one have the status noref. Here the missing frames are made with a few more
instructions after the write (that moves the start), and the noref rows are scored again with the same scorer.

    complete_refs.py control   frames that exist, made this way: must be the same picture
    complete_refs.py run       results in build/level2/noref.csv.gz (rows) and build/level2/refs_extra.csv.gz (frames)"""
import collections
import csv
import gzip
import multiprocessing as mp
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import bus as B  # noqa: E402
import check_opcode as K  # noqa: E402  (FORCE: instructions put after a single write)
import level2 as Q  # noqa: E402
import pair as P  # noqa: E402
import score as C  # noqa: E402
import score2 as C2  # noqa: E402
import space as X  # noqa: E402
import space2 as X2  # noqa: E402
import table2 as T2  # noqa: E402

# the first opcode keeps the low nibble $D of the other reference frames; 4 to 17 cycles in all
VARIANTS = [b"\xcd\x02\x00" + x + b"\xea" * n for n in range(6) for x in (b"", b"\x24\x02")]


def make(R, s, ln, reg, a, c, order=VARIANTS):
    for v in order:
        K.FORCE[0] = v
        try:
            b = R.restored(s, ln, reg, a, c)
        finally:
            K.FORCE[0] = None
        if b is not None:
            return b
    return None


def possible(s, ln, reg, a, c):
    return P.held_bus(s, reg, a, Q.late(ln)).can_read(B.T(ln, c) - 1)


def control_one(j, R=[None]):
    R[0] = R[0] or Q.Runner(f"q{os.getpid()}")
    (s, ln, reg, a, c), want, i = j
    b = make(R[0], s, ln, reg, a, c, VARIANTS[i % 12:] + VARIANTS[:i % 12])
    return None if b is None else C.digest(R[0].parts(b)[0]) == want


def control():
    have = [((r[0], r[2], int(r[4], 16), r[5], r[3]), r[7]) for _, r in T2.ref_rows() if r[1] == "R" and r[6] == "ok"]
    r = random.Random(31)
    four = [x for x in have if x[0][2] == X.D011 and x[0][3] & 7 == 4 and x[0][1] >= 130]
    jobs = [(*x, i) for i, x in enumerate(r.sample(four, 2000) + r.sample(have, 1000))]
    with mp.Pool(6, maxtasksperchild=400) as p:
        res = p.map(control_one, jobs, chunksize=20)
    n = collections.Counter((("YSCROLL=4" if i < 2000 else "any"), x) for i, x in enumerate(res))
    print("frames that exist, made again with other instructions after the write:", dict(n), f"{len({x[1] for x in jobs})} distinct pictures")
    ok = not any(k[1] is False for k in n) and sum(v for k, v in n.items() if k[1]) > 2500
    print("PASS" if ok else "FAIL")
    return ok


class More(Q.Refs):
    extra = {}

    def restored(self, t):
        x = super().restored(t)
        return x if x is not None else self.extra.get(t)


def work(job, R=[None]):
    if R[0] is None:
        R[0] = Q.Runner(f"q{os.getpid()}")
    q = R[0]
    (s, vi), rows = job
    reg, a = X2.values(s)[vi]
    s_base = q.static((s, reg, X.base(s)[reg], "S"))
    refs = More(s, vi, s_base)
    refs.extra = {}
    frames, out = [], []
    for k, p, g, c, old in rows:
        for ln0 in X2.PATTERNS[p][1]:
            t = B.T(ln0, c) + g
            ln, cy = B.where(t)
            if t in refs.extra or Q.Refs.restored(refs, t) is not None:
                continue
            can = possible(s, ln, reg, a, cy)
            b = make(q, s, ln, reg, a, cy) if can else None
            refs.extra[t] = None
            line = [s, "R", ln, cy, f"{reg:04x}", a]
            if b is None:
                frames.append(line + ["cpu" if not can else "not landed"] + [""] * 9)
                continue
            f, _, _, state = q.parts(b)
            act = np.frombuffer(f, np.uint8)
            refs.extra[t] = act
            first = {49: 48, 51: 50, 251: 250}.get(ln, ln)
            m = C2.held(act, s_base, q.static(X2.held_static(s, first, reg, a)), t)
            frames.append(line + ["ok", C.digest(f), *C.features(m), state.hex()])
        d = dict(zip(Q.FIELDS[1:], q.pair(s, p, reg, a, g, c, refs)))
        assert d["hash"] == old, (k, "another picture")
        out.append([k, d["status"], d["score"], d["beyond"], d["inter"]])
    return frames, out


def main():
    t = T2.Table()
    jobs = collections.defaultdict(list)
    for k in np.flatnonzero(t.status == 1):
        d = t.row(k)
        jobs[d["screen"], d["vi"]].append((d["key"], d["pattern"], d["gap"], d["cycle"], d["hash"]))
    jobs = sorted(((k, v[i:i + 300]) for k, v in jobs.items() for i in range(0, len(v), 300)), key=lambda x: -len(x[1]))
    frames, rows = {}, []
    with mp.Pool(6, maxtasksperchild=20) as p:
        for f, r in p.imap_unordered(work, jobs):
            frames.update({tuple(x[:6]): x for x in f})
            rows += r
    with gzip.open(os.path.join(Q.DIR, "refs_extra.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(Q.REF_FIELDS)
        w.writerows(sorted(frames.values(), key=str))
    with gzip.open(os.path.join(Q.DIR, "noref.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "status", "score", "beyond", "inter"])
        w.writerows(sorted(rows))
    print("missing restore-alone frames:", dict(collections.Counter(x[6] for x in frames.values())))
    inter = np.asarray(t.inter)
    new = {r[0]: r for r in rows}
    print(f"{len(rows)} noref rows scored again: status", dict(collections.Counter(r[1] for r in rows)))
    c = collections.Counter()
    for k, r in new.items():
        old, now = int(inter[k]), int(r[4])
        c["interaction stays" if old == now else "interaction becomes 0" if now == 0 else "interaction becomes less" if now < old else "MORE"] += 1
    print(dict(c))
    return c["MORE"] == 0 and len(rows) == int((t.status == 1).sum())


if __name__ == "__main__":
    good = {"control": control, "run": main}[sys.argv[1]]()
    sys.exit(not good)
