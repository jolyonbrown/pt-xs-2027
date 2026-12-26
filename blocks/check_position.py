#!/usr/bin/env python3
"""POSITION in blocks.h: is every picture exactly the text from character 40 * rows + chars on?
The expected picture is drawn here from the C64's memory and compared pixel by pixel. New parameters every frame."""
import collections, os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'lab'))
import run, vice
X0, X1 = 136, 456

def expected(vm, col, font, rows, chars, fine, rsel=0):
    pic = np.zeros((200, 320), np.uint8)                  # window lines 51-250; the background is black
    for y in range(74 + fine, 251):
        r, c = divmod(y - 74 - fine, 8)
        for x in range(40):
            i = (40 * rows + chars + 40 * r + x) % 1024
            bits = font[vm[i] * 8 + c]
            if y - c > 247: continue                      # line 247 is the last bad line (Bauer 3.5): blank from there on
            pic[y - 51, 8 * x:8 * x + 8] = [col[i] & 15 if bits >> (7 - b) & 1 else 0 for b in range(8)]
    if not rsel: pic[:4] = pic[196:] = 6                  # 24 rows: border in lines 51-54 and 247-250
    return pic

def job(name, frames, seed, defs, rsel):
    out = ROOT / 'build/position' / name
    prg, _, _ = run.compile_c(str(ROOT / 'blocks/position.c'), str(out), defines=defs)
    lab = run.labels(prg)
    s = vice.Session(prg, str(out), trace=['store d011 d011', vice.FRAME_MARK], seed=seed)
    bad, seen, first = [], [], None
    try:
        s.run_to(lab['main'])
        for _ in range(100): s.next_frame()
        ram, io, rom = s.bank('ram'), s.bank('io'), s.bank('rom')
        vm, col = s.mem(0x400, 1024, ram), s.mem(0xd800, 1024, io)
        for f in range(frames):
            s.run_to_line(60)                             # inside the interrupt: `pos` is the set on show
            p = tuple(s.mem(lab['pos'] + 32, 3, ram))
            s.run_to_line(0)
            w, h, px = s.display()
            a = np.frombuffer(px, np.uint8).reshape(h, w)
            e = expected(vm, col, FONT, *p, rsel)
            seen.append(p)
            if not (a[51:251, X0:X1] == e).all():
                bad.append((f, p, int((a[51:251, X0:X1] != e).sum())))
                if first is None: first = px; run.save_png(str(out / 'bad.png'), w, h, px, s.palette())
    finally:
        s.close()
    rows = vice.parse_trace(s.monlog)
    end = max(t['fid'] for t in rows)
    rows = [t for t in rows if t['op'] == 'store' and end - frames <= t['fid'] < end]     # not the set-up
    at = collections.Counter(run.bauer(t['line'], t['cycle']) for t in rows)
    trig = {c for (l, c) in at if l == 73}
    return dict(bad=bad, seen=seen, crunch={c for (l, c) in at if 48 <= l <= 71}, line73=trig)

rom = next(p for p in ('/usr/share/vice/C64/chargen-901225-01.bin', '/usr/share/vice/C64/chargen') if os.path.exists(p))
FONT = open(rom, 'rb').read()[:2048]

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    jobs = [(f'random{ch}_{rs}', n, ch, [f'CHANNEL={ch}', f'SEED={ch * 77 + rs}', f'POS_RSEL={rs}'], rs) for rs in (0, 8) for ch in range(1, 8)]
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda j: job(*j), jobs))
    ok, total = True, 0
    for j, r in zip(jobs, res):
        p = r['seen']; total += len(p)
        good = not r['bad'] and r['crunch'] == {60} and len(set(p)) > n * .9
        ok &= good
        print(f"{'ok ' if good else 'BAD'} channel {j[2]}, {'25' if j[4] else '24'} rows: {len(p) - len(r['bad'])} of {len(p)} pictures exactly as predicted; crunch writes in cycle(s) {sorted(r['crunch'])}", r['bad'][:4])
    p = [x for r in res for x in r['seen']]
    cover = [len({x[i] for x in p}) for i in range(3)]
    ok &= cover == [25, 40, 8]
    print(f'values seen: rows {cover[0]} of 25, chars {cover[1]} of 40, fine {cover[2]} of 8')
    print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
