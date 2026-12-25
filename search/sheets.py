#!/usr/bin/env python3
"""Contact sheets: runs candidates again, checks that the picture has the hash of the big run, and draws
picture + map of the unexplained pixels, labelled with schedule and score."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import engine as E  # noqa: E402
import level1 as L  # noqa: E402
import score as C  # noqa: E402
import space as X  # noqa: E402

# VICE's palette as measured in calib/check_stable.py
PAL = [(0, 0, 0), (255, 255, 255), (129, 51, 56), (117, 206, 200), (142, 60, 151), (86, 172, 77), (46, 44, 155), (237, 241, 113),
       (142, 80, 41), (85, 56, 0), (196, 108, 113), (74, 74, 74), (123, 123, 123), (169, 255, 159), (112, 109, 235), (178, 178, 178)]
LUT = np.array(PAL, np.uint8)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
TW, TH, MW = 504 + 176, 312 + 36, 168


def font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def schedule(row):
    return (f"{X.SCREENS[row['screen']]}: line {row['line']} cycle {row['cycle']} ${row['reg'].upper()}="
            f"${row['value']:02X}" + (f" ({row['op']})" if row["op"] != "STA" else ""))


def tile(row, frame, mask, tag=""):
    im = Image.new("RGB", (TW, TH), (24, 24, 28))
    pic = LUT[np.frombuffer(frame, np.uint8).reshape(312, 504)]
    im.paste(Image.fromarray(pic), (0, 36))
    m = mask.reshape(312, 504)
    small = m.reshape(104, 3, 168, 3).any((1, 3))
    mm = np.where(small[:, :, None], np.array([255, 170, 0], np.uint8), np.array([50, 50, 58], np.uint8))
    im.paste(Image.fromarray(mm.astype(np.uint8)), (508, 36))
    dr = ImageDraw.Draw(im)
    dr.text((4, 2), f"{tag} {schedule(row)}", font=font(15), fill=(255, 255, 255))
    dr.text((4, 19), f"score {int(row['score'])}   stolen cycles {int(row['stolen']):+d}   lines {int(row['first'])}-{int(row['last'])}"
            + ("   PERIOD > 1" if row["hash3"] else ""), font=font(12), fill=(200, 200, 200))
    y = 36 + min(311, row["line"])                                  # where the write happens
    x = 8 * row["cycle"] + 1
    dr.line((max(0, x - 7), y, min(503, x + 7), y), fill=(255, 0, 255))
    dr.line((x, max(36, y - 7), x, min(TH - 1, y + 7)), fill=(255, 0, 255))
    dr.text((508, 146), row.get("note", ""), font=font(11), fill=(200, 200, 200))
    return im


def render(rows, runner=None):
    """[(tile, hash matches)]"""
    R = runner or L.Runner(f"sheet{os.getpid()}")
    out = []
    for i, r in enumerate(rows):
        res, _, f4, mask = R.candidate(r["screen"], r["line"], int(r["reg"], 16), r["value"], r["cycle"], keep=True)
        out.append((tile(r, f4, mask, r.get("tag", "")), res[7] == r["hash"] and res[9] == r["score"]))
    if runner is None:
        R.close()
    return out


def sheet(tiles, path, title, cols=3):
    n = len(tiles)
    h = (n + cols - 1) // cols
    im = Image.new("RGB", (cols * (TW + 8) + 8, h * (TH + 8) + 40), (0, 0, 0))
    ImageDraw.Draw(im).text((10, 8), title, font=font(18), fill=(255, 255, 255))
    for i, t in enumerate(tiles):
        im.paste(t, (8 + i % cols * (TW + 8), 36 + i // cols * (TH + 8)))
    im.save(path, optimize=True)
    return os.path.getsize(path)
