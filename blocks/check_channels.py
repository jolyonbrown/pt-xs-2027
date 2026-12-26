#!/usr/bin/env python3
"""Does the choice of `channel` keep POSITION from damaging memory? VICE's emulation of the VSP bug picks a random set of safe
channels per run and names it in its log. Eight such machines, all seven channels on each, 60 pictures per run.
This tests the block against VICE's model of the fault (made after VSP Lab), not against real hardware."""
import os, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'lab'))
import run, vice

def job(a):
    seed, ch, bug = a
    out = ROOT / 'build/channels' / f'{seed}_{ch}_{int(bug)}'
    os.makedirs(out, exist_ok=True)
    s = vice.Session(PRG[ch], str(out), seed=seed, extra=['-VICIIvspbug' if bug else '+VICIIvspbug'])
    try:
        s.run_to(MAIN[ch])
        for _ in range(130): s.next_frame()               # damage may already happen here
        ram = s.bank('ram')
        for _ in range(60): s.next_frame()
        m = s.mem(0x4000, 0x4000, ram)
        res = sum(m[i] != ((0x4000 + i) >> 3) & 255 for i in range(0x4000))
    except vice.ViceError as e:
        if 'no answer' in str(e): raise                   # an overloaded computer, not a crashed C64
        res = 'CRASH'
    finally:
        s.close()
    log = open(s.log, errors='replace').read()
    safe = re.findall(r'safe channels are: (\d*)\.', log.split('VSP Bug: Line')[0])[-1]   # drawn again at every reset, also after a crash
    trig = re.findall(r'VSP Bug: Line: (\S+)\s+Cycle: +\d+  Channel: (\d)', log)
    # every trigger in line 73 and on the channel asked for, until the program's own code is damaged
    assert set(trig if res == 0 else trig[:1]) == {('1/73', str(ch))}, (a, trig)
    return res, str(ch) in safe, safe

def build(ch):
    prg, _, _ = run.compile_c(str(ROOT / 'blocks/position.c'), str(ROOT / f'build/channels/prg{ch}'), defines=[f'CHANNEL={ch}', 'FILL=1'])
    return prg, run.labels(prg)['main']

with ThreadPoolExecutor(6) as ex:
    b = dict(zip(range(1, 8), ex.map(build, range(1, 8))))
    PRG, MAIN = {c: v[0] for c, v in b.items()}, {c: v[1] for c, v in b.items()}
    jobs = [(s, c, True) for s in range(1, 9) for c in range(1, 8)] + [(1, c, False) for c in range(1, 8)]
    res = dict(zip(jobs, ex.map(job, jobs)))
off = [res[1, c, False][0] for c in range(1, 8)]
print('option off, bytes changed per channel:', off)
for s in range(1, 9):
    print(f'machine {s}: safe channels {res[s, 1, True][2] or "none":8}', ' '.join(f"{c}:{'safe' if res[s, c, True][1] else 'UNSAFE'}={res[s, c, True][0]}" for c in range(1, 8)))
on = [v for k, v in res.items() if k[2]]
safe, unsafe = [r for r, ok, _ in on if ok], [r for r, ok, _ in on if not ok]
print(f'safe channel chosen: damage in {sum(r != 0 for r in safe)} of {len(safe)} runs; unsafe channel: {sum(r != 0 for r in unsafe)} of {len(unsafe)}')
ok = not any(off) and not any(r != 0 for r in safe) and all(r != 0 for r in unsafe) and safe and unsafe
print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
