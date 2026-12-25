#!/usr/bin/env python3
"""Why the picture of a write can depend on the instruction after it, and how much interaction that fakes.

    check_opcode.py cause     vary only the opcode after the write; explain every pixel that differs from level 1
    check_opcode.py effect    $D011 pairs with interaction: does it survive when the single writes are followed by the pair's own opcodes?"""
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
import level1 as L  # noqa: E402
import level2 as Q  # noqa: E402
import pair as P  # noqa: E402
import score2 as C2  # noqa: E402
import space as X  # noqa: E402
import space2 as X2  # noqa: E402
import table2 as T2  # noqa: E402

NEW = L.snapshot
OLD = lambda s, i: os.path.join(Q.E.ROOT, "build", "level1_frozen", f"base_{s}_{i}.vsf")  # noqa: E731
FORCE = [None]                                       # bytes of an instruction to put right after the single write
wait_line = P.Asm.wait_line


def forced(self, line):
    if FORCE[0]:
        self.b += FORCE[0]
    wait_line(self, line)


P.Asm.wait_line = forced
# harmless instructions, one per low nibble that a pair can have after a write
BY_NIBBLE = {0xA: b"\xea", 0x4: b"\x24\x02", 0x2: b"\xa2\x00", 0x0: b"\xc0\x00", 0xD: b"\xad\x12\xd0", 0xC: b"\x2c\x12\xd0".replace(b"\x2c", b"\xcc"),
             0x9: b"\xc9\x00", 0xE: b"\xae\x12\xd0"}


def px(R, b):
    return np.frombuffer(R.parts(b)[0], np.uint8)


def cause():
    R = Q.Runner("op")
    ok = True
    for k in ((0, 135, X.D011, 0x1F, 30), (0, 48, X.D011, 0x10, 20), (2, 135, X.D011, 0x1F, 30)):
        s, ln, reg, a, c = k
        out = []
        for n, ins in BY_NIBBLE.items():
            FORCE[0] = ins
            out.append((n, px(R, R.left(s, ln, reg, a, c)).reshape(312, 504)))
        FORCE[0] = None
        ref = out[0][1]
        y, x = np.nonzero(np.any([f != ref for _, f in out], axis=0))
        colours = {f"{n:X}": sorted({int(v) for v in f[y, x]}) for n, f in out}
        print(k, f"{len(y)} pixels depend on the opcode: lines {y.min()}-{y.max()}, columns {x.min()}-{x.max()}; opcode nibble -> colour {colours}")
        ok &= all(v == [int(n, 16)] for n, v in colours.items())
    R.close()
    new = {(r[0], r[2], r[4], r[5], r[3]): r[7] for _, r in T2.ref_rows() if r[1] == "L" and r[6] == "ok" and r[2] in (48, 130, 132, 135, 250)}
    diff = []
    with gzip.open(os.path.join(Q.E.ROOT, "results", "level1.csv.gz"), "rt", newline="") as f:
        for d in csv.DictReader(f):
            k = (int(d["screen"]), int(d["line"]), d["reg"], int(d["value"]), int(d["cycle"]))
            if d["hash"] and k in new and d["hash"] != new[k]:
                diff.append((k, d["hash"]))
    with mp.Pool(3) as p:                            # two emulators each
        res = collections.Counter(p.imap_unordered(explain, diff, chunksize=20))
    print(len(diff), "candidates that differ from level 1, by where the pixels are:", dict(res))
    return ok and not any(str(k).startswith("other") for k in res)


def explain(c, R=[None]):
    """On the saved states of level 1: level 2's program with level 1's next opcode (LDX abs, $AE), against level 1's hash."""
    (s, ln, reg, a, cy), want = c
    if R[0] is None:
        R[0] = Q.Runner(f"x{os.getpid()}"), L.Runner(f"y{os.getpid()}")
    L.snapshot = OLD
    q, one = R[0]
    old = [x for x in one.candidate(s, ln, int(reg, 16), a, cy, keep=True) if isinstance(x, (bytes, bytearray)) and len(x) == 504 * 312]
    f1 = np.frombuffer(old[0], np.uint8).reshape(312, 504)
    FORCE[0] = b""
    f2 = px(q, q.left(s, ln, int(reg, 16), a, cy)).reshape(312, 504)
    FORCE[0] = b"\xae\x12\xd0"
    f3 = px(q, q.left(s, ln, int(reg, 16), a, cy)).reshape(312, 504)
    FORCE[0] = None
    d2, d3 = f1 != f2, f1 != f3
    if not d2.any():
        return "none: memory of the other harness build"
    if not d3.any():
        return "next opcode"
    if not (np.delete(d3, 300, 0)).any():
        return "line 300 (restore)" if (d3 == d2).all() else "next opcode + line 300 (restore)"
    return f"other {ln} {reg} {a:02x}"


def next_ops(R, s, p, reg, a, g, cy):
    """Low nibbles of the opcodes after A and after the restore in the program that was run."""
    seen = []
    prog = P.program

    def spy(*args, **kw):
        out = prog(*args, **kw)
        seen.append(out[0])
        return out
    P.program = spy
    return prog, seen


def effect():
    # Seed 21 was used while the generator was changed; the limit was set before the first run with this seed
    r = random.Random(20261226)
    d11 = [i for i, v in enumerate(X2.values(0)) if v[0] == X.D011]
    jobs = [(r.randrange(4), r.randrange(8), r.choice(d11), r.choice(X2.GAP_LIST), r.randint(1, 63)) for _ in range(6000)]
    with mp.Pool(6) as p:
        res = [x for x in p.imap_unordered(effect_one, jobs, chunksize=20) if x]
    n = len(res)
    fake = [x for x in res if x[2] == 0]
    less = [x for x in res if 0 < x[2] < x[1]]
    print(f"{len(jobs)} random $D011 pairs, {n} with interaction. With the pair's own opcodes after the single writes: {len(fake)} have none left, "
          f"{len(less)} have less, {n - len(fake) - len(less)} are unchanged")
    print("interaction of those with none left:", collections.Counter(min(4096, 1 << int(x[1]).bit_length()) for x in fake), "(upper limits)")
    print("by gap", sorted(collections.Counter(x[0][3] for x in fake).items()), " by pattern", sorted(collections.Counter(x[0][1] for x in fake).items()))
    share = len(fake) / max(1, n)
    print(f"only because of the opcode: {share:.2%} of the interacting pairs (limit 3%)")
    return n >= 300 and share <= 0.03


def effect_one(c, R=[None]):
    R[0] = R[0] or Q.Runner(f"e{os.getpid()}")
    q = R[0]
    s, p, vi, g, cy = c
    reg, a = X2.values(s)[vi]
    refs = Q.Refs(s, vi, q.static((s, reg, X.base(s)[reg], "S")))
    prog, seen = next_ops(q, s, p, reg, a, g, cy)
    try:
        row, f, m, im = q.pair(s, p, reg, a, g, cy, refs, keep=True)
    finally:
        P.program = prog
    if not row[11]:                                  # interaction
        return None
    code = bytes(seen[-1])
    ops = {"A": set(), "B": set()}
    lo, hi = reg & 255, reg >> 8
    for i in range(len(code) - 3):
        if code[i + 1] == lo and code[i + 2] == hi:
            if code[i] == 0x8C:
                ops["A"].add(code[i + 3] & 15)
            elif code[i] in (0x8D, 0x9D):
                ops["B"].add(code[i + 3] & 15)
    act = np.frombuffer(f, np.uint8)
    left = im.copy()
    for ln in X2.PATTERNS[p][1]:
        ln2, c2 = B.where(B.T(ln, cy) + g)
        for kind, nibbles in ops.items():
            for n in nibbles - {0xD}:
                if n not in BY_NIBBLE:
                    continue
                FORCE[0] = BY_NIBBLE[n]
                try:
                    b = q.left(s, ln, reg, a, cy) if kind == "A" else q.restored(s, ln2, reg, a, c2)
                finally:
                    FORCE[0] = None
                if b is not None:
                    left &= px(q, b) != act
    return c, int(row[11]), int(left.sum())


if __name__ == "__main__":
    good = globals()[sys.argv[1]]()
    print("PASS" if good else "FAIL")
    sys.exit(not good)
