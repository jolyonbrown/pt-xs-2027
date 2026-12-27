#!/usr/bin/env python3
"""How much CPU time is left for the main program? It only counts (COUNT=1); the cost of one round is measured with interrupts and screen off (COUNT=2).
What the VIC takes from the main program is therefore already gone from the numbers.   cpu_time.py [workers]"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'lab'))
import run, vice
FRAME = 312 * 63
RUNS = [('nothing: screen off, no interrupt', 'blocks/both.c', 2), ('POSITION alone', 'blocks/position.c', 1), ('ROW_MODES alone, one interrupt a row', 'blocks/rows.c', 1),
        ('both blocks', 'blocks/both.c', 1), ('all: both blocks, side borders, sprites', 'frame/full.c', 1), ('baseline of full.c', 'frame/full.c', 2), ('prepare() of full.c', 'frame/full.c', 3)]

def rounds(src, count, seed, frames=20):          # 20 pictures are at most 43,680 rounds: the counter has 16 bits
    out = ROOT / 'build/cpu' / f'{Path(src).stem}_{count}_{seed}'
    prg, _, _ = run.compile_c(str(ROOT / src), str(out), defines=[f'COUNT={count}', f'SEED={seed}', 'POS_RSEL=8'] if 'full' not in src else [f'COUNT={count}', f'SEED={seed}'])
    lab, s = run.labels(prg), vice.Session(prg, str(out), trace=[vice.FRAME_MARK], seed=1)
    try:
        s.run_to(lab['main'])
        for _ in range(150): s.next_frame()
        ram = s.bank('ram'); read = lambda: int.from_bytes(s.mem(lab['idle'], 2, ram), 'little')  # noqa: E731
        a = read()
        for _ in range(frames): s.next_frame()
        return ((read() - a) & 0xffff) / frames
    finally: s.close()

if __name__ == '__main__':
    jobs = [(src, c, seed) for _, src, c in RUNS for seed in ((1, 2, 3) if c != 2 else (1,))]
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as ex: got = dict(zip(jobs, ex.map(lambda j: rounds(*j), jobs)))
    cost = {src: FRAME / got[src, 2, 1] for src in ('blocks/both.c', 'frame/full.c')}
    print('cycles a round:', cost)
    for name, src, c in RUNS:
        v = [got[src, c, s] for s in ((1, 2, 3) if c != 2 else (1,))]
        if c == 3: print(f'{name}: {FRAME / max(v):.0f} to {FRAME / min(v):.0f} cycles a picture'); continue
        k = cost.get(src, cost['blocks/both.c'])
        free = [x * k for x in v]
        print(f'{name}: {min(free):.0f} to {max(free):.0f} cycles free of {FRAME} ({min(free) / FRAME:.0%})')
