#!/usr/bin/env python3
"""Do candidate writes to the real registers land on the intended line and cycle? Read from VICE's trace.

For every screen and line class: every cycle next to one the CPU cannot write in, every read-modify-write cycle, and random
ones; registers and values at random. Second part: a read-modify-write must have the same effect as STA in the
same cycle (tested where both are possible), pictures compared."""
import collections
import concurrent.futures as cf
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
import level1 as L  # noqa: E402
import run  # noqa: E402
import space as X  # noqa: E402
import stream as S  # noqa: E402
import vice  # noqa: E402


def pick(screen, line, r):
    t = L.landing()[str(screen)][str(line)]
    have = [c for c in X.CYCLES if str(c) in t]
    edge = [c for c in have if (c > 1 and c - 1 not in have) or (c < 63 and c + 1 not in have)]
    rmw = [c for c in have if "STA" not in t[str(c)]]
    out = []
    for c in edge * 2 + rmw * 4 + [1, 63] + r.sample(have, min(6, len(have))):
        if c not in have:
            continue
        while True:
            reg, v = r.choice(X.values(screen)) if r.random() < .5 else r.choice(X.values(screen)[128:])
            if L.plan(screen, line, reg, v, c):
                break
        out.append((screen, line, reg, v, c))
    return out


def traced(screen):
    r = random.Random(screen)
    cands = [c for ln in X.LINES for c in pick(screen, ln, r)]
    R = L.Runner(f"trace{screen}", trace=["store d000 d02e", "store dd00 dd00"])
    for c in cands:
        op, e = L.plan(*c)
        s, ln, reg, v, cy = c
        R.execute(s, S.SETUP_IRQ[ln], S.build(s, ln, reg, v, X.restore_value(s, reg), e["delay"], e["rounds"], op))
    R.m.s.close()
    rows = [t for t in vice.parse_trace(R.m.s.monlog) if S.PAGE_A <= t["pc"] < S.MARK + 256]
    for t in rows:
        t["pos"] = run.bauer(t["line"], t["cycle"])
    bad, stopped, i = [], 0, 0
    for c in cands:
        s, ln, reg, v, cy = c
        op, _ = L.plan(*c)
        while rows[i]["pos"][0] == 300:     # the base schedule's DEN write after the previous restore
            i += 1
        for frame in range(4):
            seen = []
            while True:
                t = rows[i]
                i += 1
                if t["addr"] == reg:
                    if t["pos"][0] == 300:
                        break
                    seen.append((t["pos"], re.search(r"\b[A-Z]{3}\b", t["text"])[0], run.store_value(t)))
            # on the screen without bad lines $D011 is also written in line 49, by the base schedule
            seen = [x for x in seen if not (s == S.NOBAD and reg == X.D011 and x[0][0] == 49)]
            if seen != [((ln, cy), op[:3], v if op == "STA" else None)]:
                bad.append((c, op, frame, seen))
        stopped += (ln, s) in STOPS
    return len(cands), stopped, bad, collections.Counter(L.plan(*c)[0] for c in cands)


STOPS = {(ln, s) for s in range(4) for ln in X.LINES if len(L.landing()[str(s)][str(ln)]) < 63}


def same_as_sta():
    """Read-modify-write against STA at cycles where both can write."""
    R, n, diff, pics = L.Runner("rmw"), 0, [], set()
    r = random.Random(5)
    for s in X.SCREENS:
        for ln in (48, 135, 250):
            for reg, v in X.values(s):
                op = X.rmw_for(s, ln, reg, v)
                if not op:
                    continue
                t = L.landing()[str(s)][str(ln)]
                c = r.choice([c for c in X.CYCLES if {"STA", "INC"} <= set(t.get(str(c), {}))])
                got = []
                for o in ("STA", op):
                    e = t[str(c)]["STA" if o == "STA" else "INC"]
                    b = R.execute(s, S.SETUP_IRQ[ln], S.build(s, ln, reg, v, X.restore_value(s, reg), e["delay"], e["rounds"], o))
                    got.append(R.parts(b[1])[0])
                n += 1
                pics.add(got[0])
                if got[0] != got[1]:
                    diff.append((s, ln, hex(reg), v, c, op))
    R.close()
    return n, len(pics), diff


def main():
    ok = True
    with cf.ThreadPoolExecutor(4) as ex:
        for s, (n, st, bad, ops) in zip(X.SCREENS, ex.map(traced, X.SCREENS)):
            print(f"screen {X.SCREENS[s]:10}: {n} candidates x 4 frames traced, {st} on lines where the CPU is stopped, "
                  f"{dict(ops)}; landed elsewhere: {len(bad)} {bad[:3]}")
            ok &= not bad
    n, k, diff = same_as_sta()
    print(f"read-modify-write against STA in the same cycle: {n} pairs, {k} distinct pictures, {len(diff)} differ {diff[:5]}")
    ok &= not diff
    print("PASS" if ok else "FAIL")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
