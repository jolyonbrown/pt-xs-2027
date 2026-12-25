#!/usr/bin/env python3
"""Does a candidate's result depend on anything but the candidate?

A sample of candidates, one from every screen, line class and register at random cycles and values, is run
  a) in order, b) shuffled, c) in reverse in another emulator, with other processes keeping the machine busy,
  d) a few of them alone, each in an emulator started for it,
  e) like (a) without going back to the saved state in between: only two ordinary frames.
Two pictures of a candidate must be equal; pictures of different candidates must mostly not be (otherwise the check
would pass on garbage). (e) shows whether undump is needed."""
import multiprocessing as mp
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
import level1 as L  # noqa: E402
import space as X  # noqa: E402
import stream as S  # noqa: E402


def sample(n_per=2, seed=7):
    r = random.Random(seed)
    out = []
    for s in X.SCREENS:
        vals = X.values(s)
        regs = list(dict.fromkeys(x for x, _ in vals))
        for ln in X.LINES:
            for reg in regs:
                for _ in range(n_per if reg not in (X.D011,) else 3 * n_per):
                    c = (s, ln, reg, r.choice([v for x, v in vals if x == reg]), r.randint(1, 63))
                    if L.plan(*c):
                        out.append(c)
    return list(dict.fromkeys(out))


def run_list(job):
    tag, cands = job
    r = L.Runner(tag)
    t = time.time()
    out = {c: r.candidate(*c)[6:] for c in cands}
    r.close()
    return out, time.time() - t


def alone(c):
    r = L.Runner(f"alone{os.getpid()}")
    out = r.candidate(*c)[6:]
    r.close()
    return c, out


def without_undump(cands):
    """Same candidates, same machine throughout: two plain frames between them instead of an undump."""
    r = L.Runner("noundump")
    out, last = {}, None
    m = r.machine()
    for c in cands:
        s, ln, reg, v, cy = c
        op, e = L.plan(*c)
        base = X.restore_value(s, reg)
        irq = S.SETUP_IRQ[ln]
        if (s, irq) != last:
            m.undump(L.snapshot(s, irq))
            last = (s, irq)
        m.poke(S.PAGE_A, S.build(s, ln, 0xD020, 14, 14, e["delay"], e["rounds"], "STA"))
        m.frames(2)
        m.poke(S.PAGE_A, S.build(s, ln, reg, v, base, e["delay"], e["rounds"], op))
        m.frames(3)
        m.dump()
        m.frames(1)
        b = m.dump()
        r.mods = r.mods or E.modules(b)
        out[c] = L.C.digest(r.parts(b)[0])
    r.close()
    return out


def burn(stop):
    while not stop.is_set():
        sum(range(10000))


def main():
    cands = sample()
    a, ta = run_list(("iso_a", cands))
    sh = cands[:]
    random.Random(1).shuffle(sh)
    b, tb = run_list(("iso_b", sh))
    stop = mp.Event()
    ps = [mp.Process(target=burn, args=(stop,)) for _ in range(8)]
    [p.start() for p in ps]
    c, tc = run_list(("iso_c", cands[::-1]))
    stop.set()
    [p.join() for p in ps]
    print(f"{len(cands)} candidates; {len({v[1] for v in a.values()})} distinct pictures; "
          f"statuses {sorted({v[0] for v in a.values()})}")
    print(f"in order {ta:.0f} s, shuffled {tb:.0f} s, reversed on a busy machine {tc:.0f} s")
    d1 = [k for k in cands if a[k] != b[k]]
    d2 = [k for k in cands if a[k] != c[k]]
    print("rows that differ: shuffled", len(d1), d1[:3], " reversed and busy", len(d2), d2[:3])
    with mp.Pool(6) as p:
        al = dict(p.imap(alone, random.Random(2).sample(cands, 48)))
    d3 = [k for k in al if al[k] != a[k]]
    print(f"run alone in a fresh emulator: {len(al)} candidates, {len(d3)} differ {d3[:3]}")
    nu = without_undump(cands)
    d4 = [k for k in cands if nu[k] != a[k][1]]
    print(f"without undump, two plain frames in between: {len(d4)} pictures differ {d4[:4]}")
    ok = not d1 and not d2 and not d3 and len({v[1] for v in a.values()}) > len(cands) // 4
    print("PASS" if ok else "FAIL")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
