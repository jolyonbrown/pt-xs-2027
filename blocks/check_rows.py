#!/usr/bin/env python3
"""ROW_MODES in blocks.h: is every picture what the modes of its 24 rows say? The expected picture is drawn here from memory and a
small model of the VIC's row buffer, and compared pixel by pixel. New random modes every frame.
Then the same with VICE's VSP bug emulation on: no memory may change, and VICE may not report a single risky write."""
import collections, os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'lab')); sys.path.insert(0, str(ROOT / 'blocks'))
import run, vice
from check_position import FONT
X0, X1, DROP = 136, 456, 0xff

def expected(vm, col, mode):
    pic = np.zeros((200, 320), np.uint8)
    buf, late = [], False                                  # late: the row above is partial and still has its last line to show
    def line(y, c):
        for x, (ch, co) in enumerate(buf):
            for b in range(8): pic[y, 8 * x + b] = co if FONT[ch * 8 + c] >> (7 - b) & 1 else 0
    for r in range(25):
        own = [(vm[40 * r + x], col[40 * r + x] & 15) for x in range(40)]
        y, m = 8 * r, mode[r]
        if m == 0:
            buf = own
            for c in range(8): line(y + c, c)
        elif m == DROP:
            line(y if late else y + 1, 7)
        else:                                             # characters $FF in black where the VIC reads before it has the bus
            buf = buf[:m] + [(0xff, 0)] * 3 + own[m + 3:]
            buf = buf[:40]
            line(y, 7)
            for c in range(7): line(y + 1 + c, c)
        late = m not in (0, DROP)
    return pic

def job(seed, frames, bug):
    out = ROOT / 'build/rows' / f'{seed}_{int(bug)}'
    prg, _, _ = run.compile_c(str(ROOT / 'blocks/rows.c'), str(out), defines=[f'SEED={seed}'])
    lab = run.labels(prg)
    s = vice.Session(prg, str(out), trace=None if bug else ['store d011 d011', vice.FRAME_MARK], seed=seed,
                     extra=['-VICIIvspbug' if bug else '+VICIIvspbug'])
    bad, seen, pairs, changed = [], [], set(), 0
    try:
        s.run_to(lab['main'])
        for _ in range(100): s.next_frame()
        ram, io = s.bank('ram'), s.bank('io')
        vm, col = s.mem(0x400, 1000, ram), s.mem(0xd800, 1000, io)
        before = s.mem(0x1000, 0xefff, ram)
        for f in range(frames):
            s.run_to_line(100)
            page = s.mem(lab['rows_i'], 1, ram)[0] & 32    # the set on show
            mode = [0, *s.mem(lab['shown'] + page + 1, 24, ram)]
            s.run_to_line(252)
            _, h, px = s.display()
            a = np.frombuffer(px, np.uint8).reshape(h, -1)[51:251, X0:X1]
            seen.append(tuple(mode)); pairs |= {(kind(p), kind(q)) for p, q in zip(mode, mode[1:])}
            e = expected(vm, col, mode)
            if not (a == e).all():
                rows = sorted(set(np.nonzero((a != e).any(1))[0] // 8))
                bad.append((f, [(int(r), mode[r - 1], mode[r]) for r in rows[:3]]))
                if len(bad) == 1: run.save_png(str(out / 'bad.png'), 504, h, px, s.palette())
        changed = sum(x != y for x, y in zip(before, s.mem(0x1000, 0xefff, ram)))
    finally:
        s.close()
    risky = open(s.log, errors='replace').read().count('VSP Bug: Line')
    return bad, seen, pairs, changed, risky

def kind(m): return 'normal' if m == 0 else 'drop' if m == DROP else 'partial'

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    jobs = [(s, n, b) for b in (False, True) for s in range(1, 9)]
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda j: job(*j), jobs))
    ok, pairs, modes = True, set(), collections.Counter()
    for (s, _, bug), (bad, seen, pr, changed, risky) in zip(jobs, res):
        good = not bad and changed == 0 and risky == 0 and len(set(seen)) > n * .3
        ok &= good; pairs |= pr; modes.update(m for x in seen for m in x[1:])
        print(f"{'ok ' if good else 'BAD'} seed {s}, VSP bug {'on ' if bug else 'off'}: {len(seen) - len(bad)} of {len(seen)} pictures exact, {changed} bytes changed, {risky} risky writes", bad[:3])
    print(f'modes seen: {len(modes)} of 38; pairs of neighbouring rows: {len(pairs)} of 9')
    ok &= len(modes) == 38 and len(pairs) == 9
    print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
