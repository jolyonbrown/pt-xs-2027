#!/usr/bin/env python3
"""Contact sheets of level 2. Every picture is produced again and compared with the hash of the run.

    sheets2.py archive     results/sheets/level2-REG_N.png        one archive per register, interaction > 0
    sheets2.py restore     results/sheets/level2-restore_N.png    class 2: surprising restore-alone frames, chosen by place of the surprise
    sheets2.py described   results/sheets/level2-described_N.png  the behaviours in the summary, with RC and VCBASE by line"""
import csv
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
import bus as B  # noqa: E402
import level2 as Q  # noqa: E402
import score as C  # noqa: E402
import score2 as C2  # noqa: E402
import sheets as Z  # noqa: E402
import space as X  # noqa: E402
import space2 as X2  # noqa: E402
import table2 as T2  # noqa: E402

DIR = os.path.join(Q.E.ROOT, "results", "sheets")
RES = os.path.join(Q.E.ROOT, "results")
PER = 24


def tile(title, sub, frame, mask, second, marks, note):
    """Picture, map of `mask` (orange) over `second` (dark red), crosses at the writes."""
    im = Image.new("RGB", (Z.TW, Z.TH), (24, 24, 28))
    im.paste(Image.fromarray(Z.LUT[np.frombuffer(frame, np.uint8).reshape(312, 504)]), (0, 36))
    small = lambda m: m.reshape(104, 3, 168, 3).any((1, 3))[:, :, None]  # noqa: E731
    mm = np.where(small(second), np.array([120, 40, 50], np.uint8), np.array([50, 50, 58], np.uint8))
    mm = np.where(small(mask), np.array([255, 170, 0], np.uint8), mm)
    im.paste(Image.fromarray(mm.astype(np.uint8)), (508, 36))
    dr = ImageDraw.Draw(im)
    dr.text((4, 2), title, font=Z.font(14), fill=(255, 255, 255))
    dr.text((4, 19), sub, font=Z.font(12), fill=(200, 200, 200))
    for t, col in marks:
        ln, c = B.where(t)
        y, x = 36 + min(311, ln), 8 * c + 1
        dr.line((max(0, x - 6), y, min(503, x + 6), y), fill=col)
        dr.line((x, max(36, y - 6), x, min(Z.TH - 1, y + 6)), fill=col)
    dr.text((508, 144), note, font=Z.font(11), fill=(200, 200, 200))
    return im


def opcode_marks():
    """{key: mark} of mark_opcode.py: does the interaction of a $D011 pair depend on the instruction after a write?"""
    path = os.path.join(RES, "level2-opcode.csv")
    short = {"unchanged": "opcode: no part", "partly": "opcode: PARTLY", "only because of the opcode": "ONLY THE OPCODE"}
    return {int(d["key"]): short[d["mark"]] for d in csv.DictReader(open(path, newline=""))} if os.path.exists(path) else {}


def pair_tile(R, d, tag, note):
    refs = Q.Refs(d["screen"], d["vi"], R.static((d["screen"], d["reg"], X.base(d["screen"])[d["reg"]], "S")))
    row, f, m, im = R.pair(d["screen"], d["pattern"], d["reg"], d["value"], d["gap"], d["cycle"], refs, keep=True)
    r = dict(zip(Q.FIELDS[1:], row))
    same = r["hash"] == d["hash"] and r["score"] == d["score"] and r["inter"] == d["inter"] and r["beyond"] == d["beyond"]
    name, ls, _ = X2.PATTERNS[d["pattern"]]
    marks = [x for ln in ls for x in ((B.T(ln, d["cycle"]), (255, 0, 255)), (B.T(ln, d["cycle"]) + d["gap"], (0, 255, 255)))]
    title = f"{tag} {X.SCREENS[d['screen']]} {name}: ${d['reg']:04X}=${d['value']:02X} cycle {d['cycle']} gap {d['gap']}"
    sub = f"interaction {r['inter']}  beyond A {r['beyond']}  surprise {r['score']}  stolen {r['stolen']:+d}"
    return tile(title, sub, f, im, m, marks, note), same, r


def write(name, title, tiles):
    for k in range(0, len(tiles), PER):
        n = k // PER + 1
        path = os.path.join(DIR, f"level2-{name}_{n}.png")
        Z.sheet([t for t, _ in tiles[k:k + PER]], path, f"{title}  ({n})")
    print(f"{name}: {len(tiles)} pictures, {sum(s for _, s in tiles)} with the hash and scores of the run", flush=True)


def read(path):
    out = []
    for d in csv.DictReader(open(path, newline="")):
        for k, v in d.items():
            if k not in ("hash", "status", "map", "smap", "perline", "state"):
                d[k] = int(v)
        out.append(d)
    return out


def archive():
    R = Q.Runner("sheets2")
    rows, marks = read(os.path.join(RES, "level2-archive.csv")), opcode_marks()
    for reg in dict.fromkeys(d["reg"] for d in rows):
        tl = []
        for i, d in enumerate(x for x in rows if x["reg"] == reg):
            t, same, _ = pair_tile(R, d, f"{reg & 255:02X}-{i + 1}", f"{d['members']} candidates\nin this cell\n{d['ctrl']} of 6 neighbours\nlike it\n{marks.get(d['key'], '')}")
            tl.append((t, same))
        write(f"{reg:04x}", f"Level 2, ${reg:04X}: one candidate per occupied cell, interaction > 0 (E0: x64sc 3.7.1)", tl)
    R.close()


def restore_tile(R, d, tag, note):
    s, reg, a = d["screen"], d["reg"], d["value"]
    b = R.restored(s, d["line"], reg, a, d["cycle"])
    f = R.parts(b)[0]
    first = {49: 48, 51: 50, 251: 250}.get(d["line"], d["line"])
    t = B.T(d["line"], d["cycle"])
    m = C2.held(np.frombuffer(f, np.uint8), R.static((s, reg, X.base(s)[reg], "S")), R.static(X2.held_static(s, first, reg, a)), t)
    title = f"{tag} {X.SCREENS[s]} line {d['line']}: ${reg:04X} held ${a:02X}, ${X2.base_value(s, first, reg):02X} in cycle {d['cycle']}"
    return tile(title, f"surprise {int(m.sum())} of this single write  lines {d['first']}-{d['last']}", f, m, m, [(t, (0, 255, 255))], note), C.digest(f) == d["hash"]


def restore():
    """Per register: the picture with the largest surprise, then greedily those whose place of surprise overlaps least with the chosen."""
    R = Q.Runner("sheets3")
    rows = read(os.path.join(RES, "level2-restore.csv"))
    most = {X.D011: 24, X.D016: 8}
    tl = []
    for reg in dict.fromkeys(d["reg"] for d in rows):
        x = [d for d in rows if d["reg"] == reg]
        maps = np.array([np.unpackbits(np.frombuffer(bytes.fromhex(d["map"]), np.uint8)).astype(bool) for d in x])
        w = np.log1p([d["score"] for d in x])
        chosen, dist = [0], np.full(len(x), 9.0)
        while len(chosen) < min(most.get(reg, 6), len(x)):
            last = maps[chosen[-1]]
            dist = np.minimum(dist, 1 - (maps & last).sum(1) / np.maximum((maps | last).sum(1), 1))
            i = int(np.argmax(dist * w))
            if dist[i] < 0.3:
                break
            chosen.append(i)
        for i in chosen:
            d = x[i]
            tl.append(restore_tile(R, d, f"R{len(tl) + 1}", f"{d['frames']} single writes\ngive this picture,\nin {d['pairs']} pairs\n({len(x)} pictures\nfor ${reg:04X})"))
    write("restore", "Level 2, class 2: explained by the restore ALONE, a single write from a frame that held A. Not part of the archives (E0: x64sc 3.7.1)", tl)
    R.close()


PICK = [  # tag, screen, pattern, reg, value, cycle, gap: chosen by hand after the run, from the tables, the sheets and the VCBASE rules
    ("P1a", 0, 2, 0xD011, 0x1C, 57, 21), ("P1b", 0, 2, 0xD011, 0x1C, 63, 21), ("P1c", 0, 2, 0xD011, 0x1C, 47, 45),
    ("P2a", 0, 0, 0xD011, 0x18, 53, 27), ("P2b", 0, 0, 0xD011, 0x18, 40, 27), ("P3", 0, 0, 0xD011, 0x18, 60, 8),
    ("P4a", 0, 2, 0xD011, 0x1A, 60, 27), ("P4b", 0, 2, 0xD011, 0x1A, 60, 45), ("P5", 0, 2, 0xD011, 0x1A, 8, 52),
    ("P6", 0, 7, 0xD011, 0x1F, 8, 52), ("P7", 0, 2, 0xD011, 0x18, 56, 63), ("P8", 0, 2, 0xD011, 0x18, 60, 63),
    ("P9", 0, 4, 0xD011, 0x50, 63, 63), ("P10a", 1, 5, 0xD016, 0x00, 56, 5), ("P10b", 0, 4, 0xD016, 0x00, 56, 4),
    ("P11a", 2, 3, 0xD017, 0xFF, 51, 27), ("P11b", 2, 3, 0xD017, 0xFF, 52, 27), ("P12", 2, 5, 0xD01D, 0xFF, 23, 4)]


def by_line(R):
    """{line: (RC, VCBASE)} at the first instruction of every line of the frame, for the candidate that R has just run."""
    m, out, v, ln = R.m, {}, R.mods["VIC-II"][0], 46
    while ln < 256:
        n = m.s.checkpoint(0, 0xFFFF, cond=f"RL >= ${ln:x} && RL < $12c")
        m.s.go()
        m.s.delete(n)
        b = m.dump()
        at = struct.unpack("<H", b[v + 73:v + 75])[0]
        if ln <= at < 300:
            out[at] = (b[v + 709], b[v + 701] + 256 * b[v + 702])
            ln = at + 1
    return out


def described():
    t = T2.Table()
    ctrl = np.load(os.path.join(T2.TAB, "ctrl2.npy"))
    rows = []
    for tag, s, p, reg, a, c, g in PICK:
        k = X2.key(s, p, X2.values(s).index((reg, a)), X2.GAP_LIST.index(g), c)
        rows.append({"tag": tag, **t.row(k), "ctrl": int(ctrl[k])})
    with open(os.path.join(RES, "level2-described.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    R, tl, lines = Q.Runner("sheets4"), [], {}
    marks = opcode_marks()
    for d in rows:
        s = bytes.fromhex(d["state"])
        note = f"VCBASE at the end\n{s[0] + 256 * s[1]} (normal 1000)\nstolen by line\n{d['perline'][:22] or '-'}\n{d['ctrl']} of 6 neighbours\nlike it\n{marks.get(d['key'], '')}"
        im, same, _ = pair_tile(R, d, d["tag"], note)
        tl.append((im, same))
        if d["reg"] == X.D011:
            lines[d["tag"]] = by_line(R)
    refs = [("P13", 0, 51, 0xD011, 0x10, 63), ("P14", 3, 130, 0xD016, 0x00, 17)]
    pics = {(d["screen"], d["hash"]): d for d in read(os.path.join(RES, "level2-restore.csv"))}
    for tag, s, ln, reg, a, c in refs:
        h = C.digest(R.parts(R.restored(s, ln, reg, a, c))[0])
        d = {**pics[s, h], "line": ln, "cycle": c, "reg": reg, "value": a}
        tl.append(restore_tile(R, d, tag, f"restore ALONE\n(class 2)\n{d['frames']} single writes,\nin {d['pairs']} pairs"))
    write("described", "Level 2: behaviours described in the summary, picked by hand after the run (E0: x64sc 3.7.1)", tl)
    with open(os.path.join(RES, "level2-lines.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["line"] + [f"{tag}_{x}" for tag in lines for x in ("RC", "VCBASE")])
        for ln in range(46, 256):
            w.writerow([ln] + [x for tag in lines for x in lines[tag].get(ln, ("", ""))])
    R.close()


def main():
    os.makedirs(DIR, exist_ok=True)
    globals()[sys.argv[1]]()


if __name__ == "__main__":
    main()
