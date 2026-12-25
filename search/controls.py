#!/usr/bin/env python3
"""Controls that must hold before level 1 means anything.

 colour   $D020 and $D021 written at every reachable cycle of every line class and screen, scored exactly like
          level 1: must be 0 everywhere, although the pictures change
 memory   machines started with very different power-on RAM (other seed, inverted and random patterns) must
          reach the same saved states: then no candidate can depend on power-on memory. Positive control: the RAM
          at the moment main() starts does differ
 statics  static frames made from another line class and after more frames must be the same"""
import json
import multiprocessing as mp
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import engine as E  # noqa: E402
import level1 as L  # noqa: E402
import score as C  # noqa: E402
import space as X  # noqa: E402
import stream as S  # noqa: E402

COLOURS = {0xD020: (14, 1), 0xD021: (6, 0)}
OTHER_RAM = [("seed 2", 2, ()),
             ("random", 3, ("-raminitstartrandom", "256", "-raminitrepeatrandom", "256", "-raminitrandomchance", "2048")),
             ("inverted", 4, ("-raminitstartvalue", "0", "-raminitpatterninvertvalue", "255", "-raminitvalueoffset", "3"))]


def colour(job, R=[None]):
    R[0] = R[0] or L.Runner(f"col{os.getpid()}")
    s, ln, reg = job
    old, new = COLOURS[reg]
    stat = [np.frombuffer(static(R[0], s, reg, v), np.uint8) for v in (old, new)]
    n, hits, pics = 0, [], set()
    for c in X.CYCLES:
        t = L.landing()[str(s)][str(ln)].get(str(c), {})
        if "STA" not in t:
            continue
        e = t["STA"]
        b = R[0].execute(s, S.SETUP_IRQ[ln], S.build(s, ln, reg, new, old, e["delay"], e["rounds"]))
        f = R[0].parts(b[1])[0]
        m = C.unexplained(np.frombuffer(f, np.uint8), stat[0], stat[1], C.position(ln, c))
        n += 1
        pics.add(f)
        if m.any():
            hits.append((s, ln, hex(reg), c, int(m.sum())))
    return n, hits, len(pics)


def static(R, s, reg, v, line=135, settle=6):
    e = L.landing()[str(s)][str(line)]["30"]["STA"]
    return R.parts(R.execute(s, S.SETUP_IRQ[line], S.build(s, line, reg, v, v, e["delay"], e["rounds"]), settle=settle)[1])[0]


def boot(job):
    s, irq, seed, extra, path = job
    m = E.Machine(f"boot{s}_{irq}_{seed}", seed=seed, extra=extra)
    m.s.run_to(m.lab["main"])
    b = m.dump()
    r = E.modules(b)["C64MEM"][0] + 4
    at_main = b[r:r + 65536]
    line = {255: 0, 40: 48, 124: 135, 244: 250}[irq]
    e = L.landing()[str(s)][str(line)]["30"]["STA"]
    m.poke(m.lab["cfg_screen"], bytes([s]))
    m.poke(m.lab["cfg_irq"], bytes([irq]))
    m.s.run_to(m.lab["irq"])
    m.poke(S.PAGE_A, S.build(s, line, 0xD020, 14, 14, e["delay"], e["rounds"]))
    m.s.checkpoint(S.MARK)
    m.frames(12)
    b = m.dump(path)
    m.close()
    return at_main, b


def memory():
    os.makedirs(os.path.join(L.DIR, "seeds"), exist_ok=True)
    jobs = [(s, irq, sd, ex, os.path.join(L.DIR, "seeds", f"{s}_{irq}_{sd}.vsf"))
            for s in X.SCREENS for irq in (255, 40, 124, 244) for sd, ex in [(1, ())] + [o[1:] for o in OTHER_RAM]]
    with mp.Pool(6) as p:
        res = dict(zip(jobs, p.map(boot, jobs, chunksize=1)))
    ok, seen = True, {}
    for name, seed, ex in OTHER_RAM:
        dmain, dram, dvic = [], set(), set()
        for s in X.SCREENS:
            for irq in (255, 40, 124, 244):
                a = [v for k, v in res.items() if k[:3] == (s, irq, 1)][0]
                b = [v for k, v in res.items() if k[:3] == (s, irq, seed)][0]
                dmain.append(sum(x != y for x, y in zip(a[0], b[0])))
                ma, mb = E.modules(a[1]), E.modules(b[1])
                ra, rb = (x[1][m["C64MEM"][0] + 4:][:65536] for x, m in ((a, ma), (b, mb)))
                dram |= {i for i in range(65536) if ra[i] != rb[i]}
                va, vb = (x[1][m["VIC-II"][0]:][:m["VIC-II"][1]] for x, m in ((a, ma), (b, mb)))
                dvic |= {i for i in range(len(va)) if va[i] != vb[i]}
        # What the VIC can fetch after one write: bank 1 entirely; in the other banks the sprite shapes and
        # everything from offset $0c00, except that banks 0 and 2 have the character ROM at $1000-$1fff (2.4.2).
        visible = {i for i in dram if 0x4000 <= i < 0x8000
                   or ((i & 0x3FFF) >= 0x0C00 or 0x200 <= (i & 0x3FFF) < 0x400)
                   and not (i & 0x7000 == 0x1000)}
        print(f"power-on RAM '{name}': {min(dmain)}-{max(dmain)} bytes differ when main() starts; in the saved states "
              f"{len(dram)} RAM bytes differ {spans(sorted(dram))}, of these visible to the VIC: {spans(sorted(visible))}; "
              f"VIC-II module offsets that differ: {spans(sorted(dvic))}")
        seen[name] = (len(dram), len(visible))
        ok &= min(dmain) > 100 and not visible
    return ok


def spans(v):
    from landing import spans as f
    return f(v)[:300]


def gate_can_fail():
    """Two writes, which level 1 never does: bank 0 and screen address 0 put zero page and stack on the picture."""
    R, pics = L.Runner("gate"), []
    t = L.landing()["0"]["135"]["30"]["STA"]
    for sd in (1, 3):
        R.machine().undump(os.path.join(L.DIR, "seeds", f"0_124_{sd}.vsf"))
        R.m.poke(0xD018, bytes([0x04]))
        R.m.poke(S.PAGE_A, S.build(0, 135, X.DD00, 7, 7, t["delay"], t["rounds"]))
        R.m.frames(4)
        b = R.m.dump()
        R.mods = E.modules(b)
        pics.append(np.frombuffer(R.parts(b)[0], np.uint8))
    R.close()
    n = int((pics[0] != pics[1]).sum())
    print(f"positive control for the memory gate (screen moved to address 0 of bank 0): {n} pixels depend on power-on RAM")
    return n > 0


def statics(R=None):
    R = L.Runner("stat2")
    r = random.Random(3)
    bad = []
    pick = r.sample(list(R.index), 150)
    for sid in pick:
        s, reg, v, kind = sid
        line, st = L.static_stream(sid, r.choice((128, 137, 250)))
        got = R.parts(R.execute(s, S.SETUP_IRQ[line], st, settle=r.choice((3, 12, 25)))[1])[0]
        if got != R.frames[R.index[sid]].tobytes():
            bad.append(sid)
    R.close()
    print(f"statics: {len(pick)} made again from another line class and at another time, {len(bad)} differ {bad[:5]}")
    return not bad


def main():
    ok = True
    with mp.Pool(6) as p:
        res = p.map(colour, [(s, l, r) for s in X.SCREENS for l in X.LINES for r in COLOURS], chunksize=1)
    hits = [h for r in res for h in r[1]]
    print(f"colour: {sum(r[0] for r in res)} writes, {len(hits)} with a score {hits[:6]}; "
          f"{sum(r[2] for r in res)} pictures distinct within their line")
    ok &= not hits
    ok &= statics()
    ok &= memory()
    ok &= gate_can_fail()
    print("PASS" if ok else "FAIL")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
