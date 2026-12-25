#!/usr/bin/env python3
"""At which cycle does clearing RSEL stop the window from opening at line 51 / closing at line 251?"""
import csv, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent

def one(job):
    line, wait, restore = job
    out = ROOT / f'build/vborder/{line}_{wait}'
    subprocess.run([ROOT / 'lab/run.py', ROOT / 'calib/vborder.c', '--frames', '2', '--out', out,
                    '-d', f'LINE={line}', '-d', f'WAIT={wait}', '-d', f'RESTORE={restore}'],
                   check=True, capture_output=True)
    w = {(int(r['line']), int(r['cycle'])) for r in csv.DictReader(open(out / 'trace.csv'))
         if r['addr'].lower().endswith('d011') and int(r['value'], 0 if 'x' in r['value'] else 16) == 0x14}
    a = np.array(Image.open(out / 'frame_001.png').convert('RGB')).astype(int)
    border = a[150, 60]                    # left side border, never opened here
    opened = [y for y in range(312) if (a[y, 140:450] != border).any()]
    return line, sorted(w), (opened[0], opened[-1], len(opened)) if opened else None

jobs = [(51, w, 100) for w in range(34, 58)] + [(251, w, 30) for w in range(34, 58)]
with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(one, jobs))
res = sorted(res, key=lambda r: (r[0], r[1]))
for line, w, o in res:
    print(f'aimed at {line}: write at line,cycle {w}  non-border lines (first, last, count) {o}')
# expected from level 1: RSEL counts up to cycle 63 of the line before, and no longer from cycle 1 on
want = lambda line, w: ((55, 250, 196) if w[0] < 51 else (51, 250, 200)) if line == 51 else \
                       ((0, 311, 312) if w[0] < 251 else (51, 250, 200))
ok = all(len(w) == 1 and o == want(line, w[0]) for line, w, o in res)
seen = {w[0] for _, w, _ in res}
ok &= {(50, 63), (51, 1), (250, 63), (251, 1)} <= seen
print('PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
