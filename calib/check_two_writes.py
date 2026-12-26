#!/usr/bin/env python3
"""Six level 2 behaviours of the search, again in C, against predictions made from an undisturbed frame.
Picture: window lines 51-250, columns 136-455, characters 8 pixels wide."""
import csv, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent
X0, X1 = 136, 456

def run(name, **d):
    out = ROOT / 'build/two_writes' / name
    args = [a for k, v in d.items() for a in ('-d', f'{k}={v}')]
    p = subprocess.run([ROOT / 'lab/run.py', ROOT / 'calib/two_writes.c', '--frames', '3', '--out', out, *args], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    w = [(int(r['line']), int(r['cycle']), r['value']) for r in csv.DictReader(open(out / 'trace.csv'))
         if r['addr'] == 'd011' and int(r['frame']) == 1]
    f = [np.array(Image.open(out / f'frame_00{i}.png').convert('RGB')).astype(int) for i in (1, 2)]
    assert (f[0] == f[1]).all(), name + ': not steady'
    return w, f[1]

# (name, defines, expected writes)
jobs = {'normal': dict(AVAL='0x1b')}
for r in range(15, 54):                               # restore in cycle r of line 131, YSCROLL=4 from line 130
    g = 27 if r <= 26 else 45 if r <= 44 else 54
    jobs[f'shift{r}'] = dict(AVAL='0x1c', WAIT=r + 63 - g + 42, GAP=g)
for r in (16, 20, 24, 33, 42, 50):                    # YSCROLL=2 from line 130 cycle 60, back in cycle r of line 131
    jobs[f'part{r}'] = dict(AVAL='0x1a', WAIT=102, GAP=r + 3)
for c in range(31, 54, 2):                            # YSCROLL=0 in cycle c of line 48
    jobs[f'left{c}'] = dict(AVAL='0x18', IRQLINE=46, WAIT=c + 42, GAP=27)
for c in (58, 60, 62):
    jobs[f'skip{c}'] = dict(AVAL='0x18', WAIT=c + 42, GAP=63)
    jobs[f'rowup{c}'] = dict(AVAL='0x18', IRQLINE=46, WAIT=c + 42, GAP=15)
# RSEL=0 and YSCROLL=0 held (YSCROLL=3 would make line 51 a bad line and delay the write). Bauer 3.9 rule 3: the top is line 51 with
# RSEL=1 and 55 with RSEL=0, so a change to 1 after line 51 has been compared and before line 55 has been misses both.
closed = {(51, 62): False, (51, 63): True, (52, 1): True, (54, 30): True, (56, 1): False}
for (l, c) in closed:
    i = l - 2 if c > 1 else l - 3
    jobs[f'closed{l}_{c}'] = dict(AVAL='0x10', HOLD=1, IRQLINE=i, WAIT=(l - i - 1) * 63 + c - 21)
with ThreadPoolExecutor(6) as ex:
    res = dict(zip(jobs, ex.map(lambda j: run(j[0], **j[1]), jobs.items())))
N = res['normal'][1]
border = N[20, 60]
ok = True
def say(good, text):
    global ok
    ok &= bool(good); print('ok  ' if good else 'BAD ', text)

good = []
for r in range(15, 54):
    w, f = res[f'shift{r}']; s = 8 * (r - 14)
    good.append((131, r, '1b') in w and (f[139:251, X0 + s:X1] == N[139:251, X0:X1 - s]).all() and (f[:131] == N[:131]).all())
say(all(good), f'P1: restore in cycle r of line 131: lines 139-250 are r-14 characters to the right, for {sum(good)} of {len(good)} r (15-53)')
good = []
for r in (16, 20, 24, 33, 42, 50):
    w, f = res[f'part{r}']; j = X0 + 8 * (r - 14)     # the join; three characters of $FF after it
    good.append((131, r, '1b') in w and (f[139:251] == N[139:251]).all() and (f[132:139, X0:j] == N[123:130, X0:j]).all()
                and (f[132:139, j + 24:X1] == N[131:138, j + 24:X1]).all())
say(all(good), f'P4: restore in cycle r of line 131: that row has the previous row in its first r-14 columns, its own after 3 more, one line late; '
    f'rows below unchanged, for {sum(good)} of {len(good)} r')
good = []
for c in range(31, 54, 2):
    w, f = res[f'left{c}']; s = 8 * (54 - c)
    good.append((48, c, '18') in w and (f[51:251, X0:X1 - s] == N[51:251, X0 + s:X1]).all())
say(all(good), f'P2: YSCROLL=0 in cycle c of line 48: whole text 54-c characters to the left, for {sum(good)} of {len(good)} c (31-53)')
for c in (58, 60, 62):
    w, f = res[f'skip{c}']
    rows = np.nonzero((f != N).any((1, 2)))[0]
    say((131, c, '1b') in w and rows.min() >= 131 and rows.max() <= 138, f'P8: restore in cycle {c} of line 131: only lines {rows.min()}-{rows.max()} differ from normal')
    w, f = res[f'rowup{c}']
    say((48, c, '18') in w and (f[51:243] == N[59:251]).all(), f'P3: YSCROLL=0 in cycle {c} of line 48: whole text one row higher')
for (l, c), want in closed.items():
    w, f = res[f'closed{l}_{c}']
    shut = (f[51:251, X0:X1] == border).all()
    say((l, c, '1b') in w and shut == want, f'P13: RSEL=0 held, back to 1 in line {l} cycle {c}: window all border: {shut} (expected {want})')
print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
