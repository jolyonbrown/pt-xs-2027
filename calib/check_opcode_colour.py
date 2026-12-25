#!/usr/bin/env python3
"""A write that starts a bad line in mid-line: do three characters take the next opcode's low nibble as colour?"""
import csv, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent
NAMES = {0: 'LDA abs', 1: 'LDA zp', 2: 'LDA #'}

def one(job):
    nxt, wait = job
    out = ROOT / f'build/opcode/{nxt}_{wait}'
    subprocess.run([ROOT / 'lab/run.py', ROOT / 'calib/opcode_colour.c', '--frames', '2', '--out', out,
                    '-d', f'NEXT={nxt}', '-d', f'WAIT={wait}'], check=True, capture_output=True)
    w = [(int(r['line']), int(r['cycle']), int(r['pc'], 16)) for r in csv.DictReader(open(out / 'trace.csv'))
         if r['addr'] == 'd011' and r['value'] == '1f'][0]
    prg = (out / 'opcode_colour.prg').read_bytes()
    op = prg[2 + w[2] + 3 - (prg[0] | prg[1] << 8)]          # the opcode after the write, from the program itself
    return nxt, wait, w[:2], op, np.array(Image.open(out / 'frame_001.png').convert('RGB')).astype(int)

waits = (69, 75, 82)
with ThreadPoolExecutor(6) as ex:
    res = {(n, w): r for r in ex.map(one, [(n, w) for n in NAMES for w in waits]) for n, w in [r[:2]]}
ok = True
for w in waits:
    f = [res[n, w][4] for n in NAMES]
    d = (f[0] != f[1]).any(2) | (f[0] != f[2]).any(2)
    y, x = np.nonzero(d)
    print(f'write at line,cycle {res[0, w][2]}: {d.sum()} pixels differ between the three programs, '
          f'lines {y.min()}-{y.max()}, columns {x.min()}-{x.max()}' if d.any() else f'wait {w}: no difference')
    ok &= bool(d.any()) and x.max() - x.min() < 24
    for n in NAMES:
        cols = {tuple(c) for c in res[n, w][4][d]}
        print(f'   next opcode ${res[n, w][3]:02X} ({NAMES[n]}): RGB there {sorted(cols)}')
        ok &= len(cols) == 1 and res[n, w][2] == res[0, w][2]
    ok &= len({res[n, w][3] & 15 for n in NAMES}) == 3
# the colour must depend on the nibble alone, whatever the cycle
for n in NAMES:
    ok &= len({tuple(c) for w in waits for c in res[n, w][4][(res[0, w][4] != res[1, w][4]).any(2)]}) == 1
print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
