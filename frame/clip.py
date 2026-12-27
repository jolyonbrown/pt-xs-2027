#!/usr/bin/env python3
"""docs/img/full-frame.gif and .png from frame/full.c: every second picture of 200, at the speed of the C64."""
import sys
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'lab'))
import run
out = ROOT / 'build/full/clip'
prg, _, _ = run.compile_c(str(ROOT / 'frame/full.c'), str(out))
run.capture(prg, str(out), 200, skip=150)
ims = [Image.open(out / f'frame_{i:03d}.png').crop((60, 16, 500, 300)) for i in range(0, 200, 2)]
ims[0].save(ROOT / 'docs/img/full-frame.gif', save_all=True, append_images=ims[1:], duration=40, loop=0, optimize=True)
Image.open(out / 'frame_060.png').resize((1008, 624), 0).save(ROOT / 'docs/img/full-frame.png', optimize=True)
