#!/usr/bin/env python3
"""POSITION and ROW_MODES in one picture (blocks/both.c): is every picture what the settings of both say? The expected picture is drawn here
from memory and a small model of the VIC's row buffer, and compared pixel by pixel. New random settings all the time.
    check_both.py [frames a seed] [workers]"""
import collections, os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'lab')); sys.path.insert(0, str(ROOT / 'blocks'))
import run, vice
from check_position import FONT
from check_rows import DROP, kind
X0, X1 = 136, 456

def expected(vm, col, first, top, mode):
    """Text from character `first` on, its first row in line `top`; mode: one entry a row, further rows are normal."""
    pic = np.zeros((200, 320), np.uint8)
    buf, late = [], False
    def line(y, c):
        if y > 250: return
        for x, (ch, co) in enumerate(buf):
            for b in range(8): pic[y - 51, 8 * x + b] = co if FONT[ch * 8 + c] >> (7 - b) & 1 else 0
    r = 0
    while top + 8 * r <= 247:                              # the last line that can be a bad line
        own = [(vm[(first + 40 * r + x) % 1024], col[(first + 40 * r + x) % 1024] & 15) for x in range(40)]
        y, m = top + 8 * r, mode[r] if r < len(mode) else 0
        if m == 0:
            buf = own
            for c in range(8): line(y + c, c)
        elif m == DROP:
            line(y if late else y + 1, 7)
        else:
            buf = (buf[:m] + [(0xff, 0)] * 3 + own[m + 3:])[:40]
            line(y, 7)
            for c in range(7): line(y + 1 + c, c)
        late = m not in (0, DROP)
        r += 1
    if late: line(y + 8, 7)                                # a partial last row still has its last line to show
    return pic

def job(seed, frames):
    out = ROOT / 'build/both' / str(seed)
    prg, _, _ = run.compile_c(str(ROOT / 'blocks/both.c'), str(out), defines=[f'SEED={seed}', 'POS_RSEL=8'])
    lab = run.labels(prg)
    s = vice.Session(prg, str(out), trace=['store d011 d011', vice.FRAME_MARK], seed=seed)
    bad, seen, pairs = [], [], set()
    try:
        s.run_to(lab['main'])
        for _ in range(100): s.next_frame()
        ram, io = s.bank('ram'), s.bank('io')
        vm, col = s.mem(0x400, 1024, ram), s.mem(0xd800, 1024, io)
        for f in range(frames):
            s.run_to(lab['pos_take'])                     # new settings go on show: judge every one once
            s.run_to_line(110)
            rows, chars, fine = s.mem(lab['pos'] + 32, 3, ram)
            page = s.mem(lab['rows_i'], 1, ram)[0] & 32
            shown = s.mem(lab['shown'] + page, 32, ram)
            mode = [0, *shown[1:shown[0]]]
            s.run_to_line(2)
            _, h, px = s.display()
            a = np.frombuffer(px, np.uint8).reshape(h, -1)[51:251, X0:X1]
            e = expected(vm, col, 40 * rows + chars, 74 + fine, mode)
            seen.append((rows, chars, fine, *mode)); pairs |= {(kind(p), kind(q)) for p, q in zip(mode, mode[1:])}
            if not (a == e).all():
                bad.append((f, (rows, chars, fine), int((a != e).sum()), sorted({int(y) + 51 for y in np.nonzero((a != e).any(1))[0]})[:6]))
                if len(bad) == 1: run.save_png(str(out / 'bad.png'), 504, h, px, s.palette())
    finally:
        s.close()
    t = [x for x in vice.parse_trace(s.monlog) if x['op'] == 'store']
    end = max(x['fid'] for x in t)
    at = collections.Counter(run.bauer(x['line'], x['cycle'])[1] for x in t if end - frames < x['fid'] < end and 48 <= run.bauer(x['line'], x['cycle'])[0] <= 71)
    return bad, seen, pairs, set(at)

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 6) as ex:
        res = list(ex.map(lambda s: job(s, n), range(1, 9)))
    ok, pairs, sets, total = True, set(), set(), 0
    for i, (bad, seen, pr, crunch) in enumerate(res):
        good = not bad and crunch == {60}
        ok &= good; pairs |= pr; sets |= set(seen); total += len(seen)
        print(f"{'ok ' if good else 'BAD'} seed {i + 1}: {len(seen) - len(bad)} of {len(seen)} pictures exact; crunch writes in cycle(s) {sorted(crunch)}", bad[:3])
    cover = [len({x[k] for x in sets}) for k in range(3)]
    modes = {m for x in sets for m in x[3:]}
    print(f'{len(sets)} different settings; rows {cover[0]} of 25, chars {cover[1]} of 40, fine {cover[2]} of 8, row modes {len(modes)} of 38, neighbours {len(pairs)} of 9')
    ok &= len(sets) > total * .1 and cover[1] >= 36 and cover[2] == 8 and len(modes) == 38 and len(pairs) == 9
    print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
