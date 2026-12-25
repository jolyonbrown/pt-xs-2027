#!/usr/bin/env python3
"""results/sheets/described_N.png: the behaviours described in results/level1-summary.md, chosen by hand AFTER the run (from the
tables, the kinds sheets and the recorded chip state), because writes that clear DEN hide the rest of $D011 in the archive."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyse as A  # noqa: E402
import make_sheets as M  # noqa: E402
import sheets as Z  # noqa: E402

PICK = [("B1", 0, 48, 0xD011, 0x18, 20), ("B1", 0, 48, 0xD011, 0x18, 34), ("B1", 0, 48, 0xD011, 0x18, 53),
        ("B2", 0, 48, 0xD011, 0x18, 60), ("B3", 0, 51, 0xD011, 0x1C, 60), ("B4", 0, 51, 0xD011, 0x1A, 5),
        ("B5", 0, 135, 0xD011, 0x1A, 20), ("B6", 0, 135, 0xD011, 0x1F, 14), ("B6", 0, 135, 0xD011, 0x1F, 34),
        ("B7", 0, 250, 0xD011, 0x13, 20), ("B7", 2, 250, 0xD011, 0x33, 20), ("B8", 0, 128, 0xD011, 0x0B, 20),
        ("B9", 0, 51, 0xD011, 0x13, 5), ("B10", 0, 135, 0xD016, 0x00, 56), ("B11", 0, 250, 0xD016, 0x00, 56),
        ("B12", 0, 135, 0xD018, 0x74, 5), ("B12", 0, 132, 0xDD00, 0x04, 5), ("B13", 0, 135, 0xD015, 0xFF, 20),
        ("B14", 0, 128, 0xD015, 0xFF, 56), ("B15", 2, 137, 0xD017, 0xFF, 20), ("B16", 2, 128, 0xD017, 0xFF, 56),
        ("B17", 2, 135, 0xD001, 149, 20), ("B18", 2, 132, 0xD01D, 0xFF, 24), ("B19", 0, 130, 0xD016, 0x17, 36)]


def main():
    d = A.load().set_index(["screen", "line", "reg", "value", "cycle"], drop=False)
    rows = []
    for tag, *k in PICK:
        k[2] = f"{k[2]:04x}"
        r = d.loc[tuple(k)].to_dict()
        s = bytes.fromhex(r["state"])
        r["tag"] = tag
        r["note"] = f"at line 300:\nVCBASE {s[0] + 256 * s[1]}\nvert. border {'off' if not s[9] else 'on'}"
        rows.append(r)
        print(tag, k, int(r["score"]), "stolen", int(r["stolen"]), "lines", int(r["first"]), int(r["last"]), "VCBASE", s[0] + 256 * s[1])
    R = Z.L.Runner("described")
    M.write("described", "Level 1, behaviours described in the summary; picked by hand after the run (E0: x64sc 3.7.1 only)", rows, R)
    R.close()


if __name__ == "__main__":
    main()
