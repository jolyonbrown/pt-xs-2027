#!/usr/bin/env python3
"""Controls that must hold before level 2 runs. Predictions are written here before the first run of this script.

    check_level2.py csel | rows | null | cpu | pilot"""
import collections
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
import stream as S  # noqa: E402

NAMES = [p[0] for p in X2.PATTERNS]


def need_refs(jobs):
    """Makes the reference files of (screen, register value index)."""
    todo = [j for j in Q.ref_jobs() if (j[0], j[2]) in jobs and not os.path.exists(Q.ref_file(*j[:3]))]
    os.makedirs(Q.REFS, exist_ok=True)
    with mp.Pool(6) as p:
        return sum(p.imap_unordered(Q.make_ref, todo, chunksize=1))


def work(c, R=[None]):
    R[0] = R[0] or Q.Runner(f"k{os.getpid()}")
    s, p, vi, g, cy = c
    reg, a = X2.values(s)[vi]
    refs = Q.Refs(s, vi, R[0].static((s, reg, X.base(s)[reg], "S")))
    return c, dict(zip(Q.FIELDS[1:], R[0].pair(s, p, reg, a, g, cy, refs)))


def run_all(cands):
    with mp.Pool(6) as p:
        return dict(p.imap_unordered(work, cands, chunksize=16))


def csel_expected(p, g):
    """Write cycles that must score, from 3.9, for A = CSEL 0 over CSEL 1. (left border missed, right border missed)

    Left: A in force at X=24, restored in cycle 17, before X=31: write cycle 17-g in the same line, or 80-g when the restore is in
    the next line. Right: write cycle 56, for every gap. The line concerned must lie in the window (51-250): in others
    the vertical border keeps the main border on, so there is nothing to miss."""
    lines = X2.PATTERNS[p][1]
    c = 17 - g if g < 17 else 80 - g
    where = [ln + (g >= 17) for ln in lines]
    return ({c} if any(51 <= x <= 250 for x in where) else set()), ({56} if any(51 <= x <= 250 for x in lines) else set())


def csel():
    jobs = {(s, [i for i, x in enumerate(X2.values(s)) if x == (X.D016, X.base(s)[X.D016] & ~8)][0]) for s in X.SCREENS}
    need_refs(jobs)
    res = run_all([(s, p, vi, g, c) for s, vi in jobs for p in range(8) for g in X2.GAPS for c in X2.CYCLES])
    bad, n = [], collections.Counter()
    for s, vi in sorted(jobs):
        for p in range(8):
            shown = []
            for g in X2.GAPS:
                rows = {c: res[s, p, vi, g, c] for c in X2.CYCLES}
                ran = {c for c in rows if rows[c]["status"] in ("ok", "noref")}
                left, right = csel_expected(p, g)
                got = {c for c in ran if rows[c]["score"]}
                if got != (left | right) & ran:
                    bad.append((X.SCREENS[s], NAMES[p], g, sorted(got), sorted((left | right) & ran)))
                for c in left & ran:
                    n["left"] += 1
                    if not (rows[c]["beyond"] > 0 and rows[c]["inter"] == 0):
                        bad.append((X.SCREENS[s], NAMES[p], g, c, "left", rows[c]["beyond"], rows[c]["inter"]))
                    shown.append(f"{g}:{c}")
                for c in right & ran:
                    n["right"] += 1
                    # Corrected after the first run (SEARCHLOG 16): the line left open in 250 closes in 251 at X=344 instead of 335
                    nine = 9 if NAMES[p] == "bottom" and g < 63 else 0
                    if (rows[c]["beyond"], rows[c]["inter"]) != (nine, nine):
                        bad.append((X.SCREENS[s], NAMES[p], g, c, "right", rows[c]["beyond"], rows[c]["inter"]))
                n["noref"] += sum(rows[c]["status"] == "noref" for c in ran)
                n["ran"] += len(ran)
            print(f"{X.SCREENS[s]:10} {NAMES[p]:7} left border missed at gap:cycle {' '.join(shown) or '-'}")
    print(dict(n), "against the prediction:", len(bad), *bad[:10], sep="\n")
    return not bad


def rows():
    """$D011 with YSCROLL=2 in line 130: only the pair repeats the row (SEARCHLOG 14)."""
    vi = X2.values(0).index((X.D011, 0x1A))
    need_refs({(0, vi)})
    res = run_all([(0, 2, vi, g, c) for g in X2.GAPS for c in X2.CYCLES])
    ok = True
    # in force in cycle 14, restored in line 130 after the bad line lets the CPU read three times (cycles 55-57, or some before 12).
    # The first version of this list forgot (45, 13); the rule in SEARCHLOG 14 includes it.
    want = {(52, c) for c in range(4, 12)} | {(45, 13)}
    late = lambda r: r["state"][:4] == "c003"  # noqa: E731   VCBASE 960 at the end of the frame
    got = {(g, c) for (_, _, _, g, c), r in res.items() if r["status"] == "ok" and late(r) and B.where(P.T(130, c) + g)[0] == 130}
    print("restored in line 130 and one row late at the end (gap, cycle):", sorted(got))
    ok &= got == want
    for g, c in sorted(want):
        r = res[0, 2, vi, g, c]
        ok &= r["inter"] > 0
        if c in (4, 11):
            print("gap", g, "cycle", c, {k: r[k] for k in ("score", "beyond", "inter", "stolen", "perline")})
    head, _ = Q.read_ref_head(Q.ref_file(0, 130, vi))
    vcb = {(x[1], x[3]): int(x[15][2:4] + x[15][:2], 16) for x in head["rows"] if x[6] == "ok"}
    print("VCBASE at the end: A left", {c: vcb.get(("L", c)) for c in (4, 11)}, " restore alone", {c: vcb.get(("R", c)) for c in (56, 63)})
    return ok


def null():
    """Colour pairs and pairs that write the value already there."""
    r = random.Random(11)
    cands = []
    while len(cands) < 6000:
        s, p, g, c = r.randrange(4), r.randrange(8), r.choice(X2.GAP_LIST), r.randint(1, 63)
        reg = r.choice([0xD020, 0xD021, None])
        if reg is None:
            reg = r.choice([x for x in X.base(s)])
            cands.append((s, p, reg, X2.base_value(s, X2.PATTERNS[p][1][0], reg), g, c))
        else:
            cands.append((s, p, reg, {0xD020: 1, 0xD021: 0}[reg], g, c))
    with mp.Pool(6) as p:
        res = p.map(null_one, cands, chunksize=20)
    ok = True
    for kind in ("colour", "same value"):
        x = [r for r in res if r[0] == kind]
        ran = [r for r in x if r[1] == "ok"]
        print(f"{kind}: {len(x)} pairs drawn, {len(ran)} run, {len({r[2] for r in ran})} distinct pictures, "
              f"with surprise {sum(r[3] > 0 for r in ran)}, with extra stolen cycles {sum(r[4] != 0 for r in ran)}, "
              f"other results {collections.Counter(r[1] for r in x if r[1] != 'ok')}")
        ok &= not any(r[3] or r[4] for r in ran) and len(ran) > 500 and {r[1] for r in x} <= {"ok", "cpu", "pattern"}
    return ok


def null_one(c, R=[None], st={}):
    R[0] = R[0] or Q.Runner(f"n{os.getpid()}")
    s, p, reg, a, g, cy = c
    if reg in (0xD020, 0xD021):
        import controls
        old = {0xD020: 14, 0xD021: 6}[reg]
        for v in (old, a):
            if (s, reg, v, "S") not in R[0].index:
                if (s, reg, v) not in st:
                    st[s, reg, v] = np.frombuffer(controls.static(L_runner(), s, reg, v), np.uint8)
        X_base, X_static = X.base, X2.held_static
        R[0].static = lambda sid: st[s, reg, old if sid[2] == old else a]
        X.base = lambda q: {**X_base(q), 0xD020: 14, 0xD021: 6}
        try:
            row = R[0].pair(s, p, reg, a, g, cy, None)
        finally:
            X.base = X_base
            del R[0].static
        kind = "colour"
    else:
        vi = X2.values(s).index((reg, a)) if (reg, a) in X2.values(s) else None
        row = R[0].pair(s, p, reg, a, g, cy, Q.Refs(s, vi, None))
        kind = "same value"
    d = dict(zip(Q.FIELDS[1:], row))
    return kind, d["status"], d["hash"], d["score"], d["stolen"]


def L_runner(R=[None]):
    R[0] = R[0] or L.Runner(f"nl{os.getpid()}")
    return R[0]


def cpu():
    """Candidates called unrealisable without running them: try every delay near the restore and see that none hits."""
    r = random.Random(12)
    cands = []
    while len(cands) < 1200:
        s, p, g, c = r.randrange(4), r.choice([0, 1, 2, 3, 4]), r.choice(X2.GAP_LIST), r.randint(1, 63)
        reg, a = r.choice(X2.values(s))
        ev = P.pair_events(s, X2.PATTERNS[p][1], reg, c, g)
        i = [x[2] for x in ev].index("A")
        if B.BASE[s].can_read(ev[i][0] - 1):
            cands.append((s, p, reg, a, g, c))
    with mp.Pool(6) as p:
        res = [x for x in p.map(cpu_one, cands, chunksize=4) if x]
    wrong = [x for x in res if x[1]]
    print(f"{len(res)} pairs called unrealisable, every delay from 3 to gap+3 reads tried: {len(wrong)} can be done after all {wrong[:4]}")
    return not wrong and len(res) > 40


def cpu_one(c, R=[None]):
    R[0] = R[0] or Q.Runner(f"u{os.getpid()}")
    s, p, reg, a, g, cy = c
    if R[0].pair(s, p, reg, a, g, cy, Null)[6] not in ("cpu", "bus"):
        return None
    lines = X2.PATTERNS[p][1]
    irq, b = X2.IRQ[lines[0]], X2.base_value(s, lines[0], reg)
    ev = P.pair_events(s, lines, reg, cy, g)
    i = [x[2] for x in ev].index("B")
    reads, t0 = [], P.START[irq] - 1
    for t, _, _ in ev:
        reads.append(max(12, B.BASE[s].reads(t0, t)))
        t0 = t
    hits = []
    for n in range(3, g + 4):
        reads[i] = n
        _, got, _ = R[0].go(s, irq, reg, ev, reads, a, b, X.restore_value(s, reg), 0x1B if s == S.NOBAD and Q.late(lines[0]) else None, 0, 2, 1)
        if any(t == ev[i][0] and v == b for t, v in got) and any(t == ev[i - 1][0] and v == a for t, v in got):
            hits.append(n)
    return c, hits


class Null:
    left = restored = staticmethod(lambda *a: None)


def pilot(n=5000):
    """Random candidates, run twice in different orders by different emulators: every field of every row must be equal."""
    r = random.Random(13)
    cands = list({(s, p, vi, g, c) for s, p, vi, g, c in ((r.randrange(4), r.randrange(8), r.randrange(134), r.choice(X2.GAP_LIST), r.randint(1, 63))
                                                         for _ in range(n))})
    a = run_all(cands)
    r.shuffle(cands)
    b = run_all(cands)
    diff = [c for c in cands if a[c] != b[c]]
    st = collections.Counter(x["status"] for x in a.values())
    ran = [x for x in a.values() if x["hash"]]
    print(f"{len(cands)} candidates twice, {dict(st)}; {len({x['hash'] for x in ran})} distinct pictures; rows that differ: {len(diff)} {diff[:3]}")
    print("surprise > 0:", sum(x["score"] > 0 for x in ran), " beyond A alone > 0:", sum(x["beyond"] > 0 for x in ran),
          " interaction > 0:", sum(x["inter"] > 0 for x in ran), " not steady:", sum(x["hash3"] != "" for x in ran))
    return not diff and len({x["hash"] for x in ran}) > len(ran) // 10


if __name__ == "__main__":
    good = globals()[sys.argv[1]]()
    print("PASS" if good else "FAIL")
    sys.exit(not good)
