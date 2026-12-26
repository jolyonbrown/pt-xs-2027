#!/usr/bin/env python3
"""Tables of the two runs, from results/combination-*.csv.gz.    table.py layers | writes"""
import collections
import csv
import gzip
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import combos as X  # noqa: E402

RES = os.path.join(HERE, "..", "results")


def read(what):
    return csv.DictReader(gzip.open(os.path.join(RES, f"combination-{what}.csv.gz"), "rt", newline=""))


def spans(v):
    out = []
    for c in sorted(v):
        if out and c == out[-1][1] + 1:
            out[-1][1] = c
        else:
            out.append([c, c])
    return ",".join(f"{a}-{b}" if a != b else str(a) for a, b in out)


def layers():
    c, fit = collections.Counter(), collections.defaultdict(lambda: [0, 0])
    inter = collections.defaultdict(lambda: [0, 0])
    for d in read("layers"):
        c[d["status"]] += 1
        ran = d["status"] != "nofit"
        f = fit[d["kind"], d["sprites"], d["sy"]]
        f[0] += ran
        f[1] += 1
        if ran:
            i = inter[d["kind"], "sprites" if d["sprites"] != "00" else "-", "side" if d["side"] == "1" else "-", "up/down" if d["updown"] == "1" else "-"]
            i[0] += d["score"] != "0"
            i[1] += 1
    print("status", dict(c))
    kinds = list(dict.fromkeys(k for k, _, _ in fit))
    cols = list(dict.fromkeys((s, y) for _, s, y in fit))
    print("\n| Blocks |", " | ".join(f"{s} line {y}" if s != "00" else "none" for s, y in cols), "|\n|---" * 1 + "|---" * len(cols) + "|")
    for k in kinds:
        print("|", k, "|", " | ".join(f"{100 * fit[k, s, y][0] / fit[k, s, y][1]:.0f}%" for s, y in cols), "|")
    print("\nwith interaction, of those run")
    for k, v in inter.items():
        print(" ", *k, f"{v[0]} of {v[1]}")


def writes():
    rows = list(read("writes"))
    print("status", dict(collections.Counter(d["status"] for d in rows)))
    key = lambda d: ((int(d["line"]) - 51) & 7, d["cycle"], d["reg"], d["value"], d["length"])  # noqa: E731
    plain = {key(d): d for d in rows if d["scene"] == "0"}
    n, only = collections.Counter(), collections.defaultdict(list)
    for d in rows:
        s = int(d["scene"])
        if d["status"] == "nofit":
            continue
        n[s, "run"] += 1
        if d["score"] == "0":
            continue
        n[s, "score"] += 1
        p = plain[key(d)]
        if s and (p["status"] == "nofit" or p["score"] == "0"):
            n[s, "only"] += 1
            only[s, int(d["line"]), d["reg"], int(d["length"])].append((int(d["cycle"]), int(d["value"]), int(d["score"]), p["status"], d["runs"]))
    for s, sc in enumerate(X.SCENES):
        print(f"{sc[0]}: {n[s, 'run']} run, {n[s, 'score']} score, {n[s, 'only']} of them not on the ordinary screen")
    for (s, ln, reg, g), v in only.items():
        print(f"{X.SCENES[s][0]} | line {ln} | {reg} | {'8 cycles' if g else 'left'} | cycles {spans({c for c, *_ in v})} | {len({x[1] for x in v})} values | "
              f"score {min(x[2] for x in v)}-{max(x[2] for x in v)} | no plain run {sum(x[3] == 'nofit' for x in v)} of {len(v)} | {v[len(v) // 2][4][:90]}")


if __name__ == "__main__":
    {"layers": layers, "writes": writes}[sys.argv[1]]()
