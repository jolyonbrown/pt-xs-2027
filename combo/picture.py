#!/usr/bin/env python3
"""docs/img/combination.png: four results of the combination search."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import search as Q  # noqa: E402
import scenes as Z  # noqa: E402
import sched as K  # noqa: E402
import sheets as SH  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

D = 0xFF
MIX = (0, 5, D, 20, 20, 0, D, D, 3, 0, 28, 28, 0, D, 9)
ALL = [
    ("both blocks, all borders open, sprites 4-7", dict(cfg=((7, 13, 1), MIX), sprites=0xF0, sy=150, open_side=True, open_ud=True)),
    ("the mode that hides POSITION's lines also blackens the open border", dict(cfg=((7, 13, 4), ()), open_side=True, open_ud=True)),
    ("rows from two screens: $D018 changed in line 98, partial rows after it", dict(cfg=(None, tuple(8 + 2 * j if j > 5 else 0 for j in range(16)) + (0,) * 9),
                                                                          extra=[K.Ev(K.T(98, 30), K.T(98, 40), K.D018, 0x24)])),
    ("eight sprites and POSITION: fits below line 73", dict(cfg=((7, 13, 1), ()), sprites=0xFF, sy=128)),
]
if __name__ == "__main__":
    r, im = Q.R.Runner("picture"), Image.new("RGB", (1016, 2 * 332), (24, 24, 28))
    for i, (t, a) in enumerate(ALL):
        o = r.go(Z.build(**a), a.get("sprites", 0), a.get("sy", 0))
        assert o["bad"] is None and o["stable"], (t, o["bad"])
        x, y = i % 2 * 512, i // 2 * 332
        im.paste(Image.fromarray(SH.LUT[o["frame"].reshape(312, 504)]), (x, y + 20))
        ImageDraw.Draw(im).text((x + 4, y + 3), t, font=SH.font(12), fill=(255, 255, 255))
    r.close()
    im.save(os.path.join(Q.R.E.ROOT, "docs", "img", "combination.png"), optimize=True)
