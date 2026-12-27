#!/usr/bin/env python3
"""frame/full.c: is every whole picture (504 x 312, borders and sprites too) what the settings say? Both blocks, open borders, sprites 4-7 in nine
bands, all moving. The expected picture is drawn here from the C64's memory; every pixel is compared.
Also: every unit counted from the listing (units.py), every timed write traced over the whole run, and the CPU time left.
    check_full.py [pictures a seed] [workers]"""
import collections, os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / d) for d in ('lab', 'blocks', 'frame')]
import run, vice, units
from check_position import FONT
from check_rows import DROP, kind
BANDS, IMAGE = 9, 12

def SHIFT(c): return c >= 392                              # there the beam is already in the next line, so the picture comes a line later

def text(vm, col, first, top, mode, xs):
    """like check_both.expected, but over all lines: 504 wide, black where nothing is shown"""
    pic = np.zeros((312, 504), np.uint8)
    buf, late = [], False
    def line(y, c):
        for x, (ch, co) in enumerate(buf):
            for b in range(8):
                if FONT[ch * 8 + c] >> (7 - b) & 1: pic[y, 136 + xs + 8 * x + b] = co
    for r, m in enumerate(mode):
        own = [(vm[(first + 40 * r + x) % 1024], col[(first + 40 * r + x) % 1024] & 15) for x in range(40)]
        y = top + 8 * r
        if m == 0:
            buf = own
            for c in range(8): line(y + c, c)
        elif m == DROP: line(y if late else y + 1, 7)
        else:
            buf = (buf[:m] + [(0xff, 0)] * 3 + own[m + 3:])[:40]
            line(y, 7)
            for c in range(7): line(y + 1 + c, c)
        late = m not in (0, DROP)
    if late: line(top + 8 * len(mode), 7)
    return pic

def expected(vm, col, first, top, mode, xs, bands):
    pic = text(vm, col, first, top, mode, xs)
    for n in (7, 6, 5, 4):                                 # the lower number is in front
        for b in range(BANDS):
            x = bands[n - 4][b] | (bands[4][b] >> n & 1) << 8
            for i in range(24):
                c = (x + i) % 504
                for y in range(74 + 21 * b, 74 + 21 * b + IMAGE): pic[y + SHIFT(c), (c + 112) % 504] = 6 + n
    end = top + 8 * len(mode)                              # the line in which the end unit takes over
    shut = {top} | {top + 8 * r for r, m in enumerate(mode) if m not in (0, DROP)}      # bad line too late, or no time yet
    right = [y in shut or not top < y <= max(250, end) for y in range(312)]
    for y in range(312):
        if right[y]: pic[y, (447 if y in shut and y != top else 456):] = 6                # $D016 still says 38 columns there
        if right[y - 1]: pic[y, :136] = 6
    return pic

def job(seed, frames, defines=()):
    out = ROOT / 'build/full' / ('_'.join([str(seed), *defines]))
    prg, _, _ = run.compile_c(str(ROOT / 'frame/full.c'), str(out), defines=[f'SEED={seed}', *defines])
    lab, wrong = run.labels(prg), units.check(str(out / 'full.asm'))
    s = vice.Session(prg, str(out), trace=['store d011 d011', 'store d016 d016', vice.FRAME_MARK], seed=seed)
    bad, seen = [], []
    try:
        s.run_to(lab['main'])
        for _ in range(150): s.next_frame()
        ram, io = s.bank('ram'), s.bank('io')
        w16 = lambda n: int.from_bytes(s.mem(lab[n], 2, ram), 'little')  # noqa: E731
        vm, col = s.mem(0x400, 1024, ram), s.mem(0xd800, 1024, io)
        f0, l0 = w16('frames'), w16('late')
        for f in range(frames):
            s.run_to_line(110)
            rows, chars, fine = s.mem(lab['pos'] + 32, 3, ram)
            now, xs = s.mem(lab['set_now'], 1, ram)[0], s.mem(lab['v_open'], 1, ram)[0]
            shown = s.mem(lab['shown'] + now, 32, ram)
            mode = [0, *(DROP if m == 37 else m for m in shown[1:shown[0]])]
            b = s.mem(lab['bands'], 160, ram); b = [b[32 * k + now // 2:][:BANDS] for k in range(5)]
            s.run_to_line(2)
            _, h, px = s.display()
            a, e = np.frombuffer(px, np.uint8).reshape(h, -1), expected(vm, col, 40 * rows + chars, 74 + fine, mode, xs, b)
            seen.append((rows, chars, fine, xs, *mode))
            if os.environ.get('KEEP'): np.savez(out / f'p{f}.npz', a=a, e=e, b=np.array([list(x) for x in b]))
            if not (a == e).all():
                bad.append((f, (rows, chars, fine, xs), int((a != e).sum()), sorted({int(y) for y in np.nonzero((a != e).any(1))[0]})[:8], sorted({int(x) for x in np.nonzero((a != e).any(0))[0]})[:8]))
                if len(bad) == 1: np.save(out / 'bad.npy', np.array([a, e]))
        f1, l1 = w16('frames'), w16('late')
    finally: s.close()
    t = [x for x in vice.parse_trace(s.monlog) if x['op'] == 'store']
    end = max(x['fid'] for x in t)
    opens = collections.Counter(run.bauer(x['line'], x['cycle'])[1] for x in t if x['addr'] == 0xd016 and end - frames < x['fid'] < end and not run.store_value(x) & 8)
    return dict(bad=bad, seen=seen, wrong=wrong, opens=opens, frames=f1 - f0, late=l1 - l0)

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    seeds = range(1, 7)
    with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 6) as ex: res = list(ex.map(lambda s: job(s, n), seeds))
    ok = True
    for s, r in zip(seeds, res):
        good = not r['bad'] and not r['wrong'] and set(r['opens']) == {56}; ok &= good
        print(f"{'ok ' if good else 'BAD'} seed {s}: {n - len(r['bad'])} of {n} pictures exact; border openings by cycle {dict(r['opens'])}; {r['late']} of {r['frames']} frames repeated the settings before", r['bad'][:2], r['wrong'])
    sets = {x for r in res for x in r['seen']}
    modes = {m for x in sets for m in x[4:]}; pairs = {(kind(p), kind(q)) for x in sets for p, q in zip(x[4:], x[5:])}
    print(f'{len(sets)} different pictures; chars {len({x[1] for x in sets})} of 40, fine {len({x[2] for x in sets})} of 8, xscroll {len({x[3] for x in sets})} of 8, row modes {len(modes)} of 38, neighbours {len(pairs)} of 9')
    c = job(1, 12, ('ZERO_W=4',))                          # control: one cycle later into the rows where fine = 0
    print(f"control, rows one cycle late where fine = 0: {len(c['bad'])} of 12 pictures wrong, openings by cycle {dict(c['opens'])}"); ok &= bool(c['bad'])
    print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
