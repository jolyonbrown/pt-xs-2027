"""Pictures of single results: what the screen shows, what was expected, and where they differ (orange)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import search as Q  # noqa: E402
import numpy as np  # noqa: E402
import scenes as Z  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
import sheets as SH  # noqa: E402


def tile(title, frame, exp, mask):
    im = Image.new("RGB", (3 * 508, 312 + 20), (24, 24, 28))
    for i, a in enumerate((frame, exp)):
        im.paste(Image.fromarray(SH.LUT[np.asarray(a).reshape(312, 504)]), (508 * i, 20))
    m = np.where(mask.reshape(312, 504)[:, :, None], np.array([255, 170, 0], np.uint8), (SH.LUT[np.asarray(frame).reshape(312, 504)] // 4).astype(np.uint8))
    im.paste(Image.fromarray(m), (1016, 20))
    ImageDraw.Draw(im).text((4, 2), title, font=SH.font(13), fill=(255, 255, 255))
    return im


def layer(w, cfg, lay, title=None):
    alone = w.r.go(Z.build(cfg))["frame"].copy()
    r = Q.layer_row(w, cfg, lay, alone, keep=True)
    if isinstance(r, list):
        return None, r
    row, o, exp, mask, b = r
    t = title or f"{cfg} sprites {lay[0]:02x} from line {lay[1]}, side {int(lay[2])}, up/down {int(lay[3])}: {int(mask.sum())} pixels, {row[1]} lines open"
    return tile(t, o["frame"], exp, mask), row


def stack(tiles, path, cols=1):
    w, h = tiles[0].size
    n = (len(tiles) + cols - 1) // cols
    im = Image.new("RGB", (cols * w, n * h))
    for i, t in enumerate(tiles):
        im.paste(t, (i % cols * w, i // cols * h))
    im.save(path, optimize=True)
