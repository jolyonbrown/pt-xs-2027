#!/usr/bin/env python3
"""Which of the level 2 effects disturb memory when VICE emulates the VSP bug? (It is off by default.)
Runs calib/two_writes.c for 100 frames after its set-up and compares all of RAM. With the option on, damage depends on chance
(VICE draws the unsafe alignments from its seed), so eight seeds are used."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'lab'))
import run as R, vice

CASES = {'normal picture': dict(AVAL='0x1b'),
         'P1 shift right, 6 characters': dict(AVAL='0x1c', WAIT=98, GAP=27),
         'P2 shift left, 14 characters': dict(AVAL='0x18', IRQLINE=46, WAIT=82, GAP=27),
         'P3 text one row up': dict(AVAL='0x18', IRQLINE=46, WAIT=102, GAP=15),
         'P4 partial row': dict(AVAL='0x1a', WAIT=102, GAP=27),
         'P8 row removed': dict(AVAL='0x18', WAIT=102, GAP=63)}

def one(job):
    name, bug, seed = job
    out = ROOT / 'build/vsp_bug' / f'{name.split()[0]}_{int(bug)}_{seed}'
    out.mkdir(parents=True, exist_ok=True)
    prg, _, _ = R.compile_c(str(ROOT / 'calib/two_writes.c'), str(out), ['-O2', '-g'], [f'{k}={v}' for k, v in CASES[name].items()])
    s = vice.Session(prg, str(out), seed=seed, extra=['-VICIIvspbug' if bug else '+VICIIvspbug'])
    try:
        s.run_to(R.labels(prg)['main'])
        ram = s.bank('ram')
        for _ in range(40): s.next_frame()          # the set-up takes many frames
        a = s.mem(0, 0xffff, ram)
        for _ in range(100): s.next_frame()
        b = s.mem(0, 0xffff, ram)
        return [i for i in range(0x200, 0xffff) if a[i] != b[i]]
    except vice.ViceError as e:
        return str(e)[:60]
    finally:
        s.close()

jobs = [(n, True, s) for n in CASES for s in range(1, 9)] + [(n, False, 1) for n in CASES]
with ThreadPoolExecutor(6) as ex:
    res = dict(zip(jobs, ex.map(one, jobs)))
ok = True
for n in CASES:
    r = [res[n, True, s] for s in range(1, 9)]
    bad = [x for x in r if x]
    lists = [x for x in bad if isinstance(x, list)]
    print(f"{n:29} option off: {len(res[n, False, 1])} bytes changed; on: damage in {len(bad)} of 8 runs, bytes changed {[len(x) if isinstance(x, list) else 'CRASH' for x in r]}",
          f"low 3 bits of the addresses {sorted({i & 7 for x in lists for i in x})}" if lists else '')
    ok &= res[n, False, 1] == [] and bool(bad) == (n[:2] in ('P1', 'P2'))    # the two that start a bad line from idle in cycles 15-53
print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
