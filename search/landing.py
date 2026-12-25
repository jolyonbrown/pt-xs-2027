#!/usr/bin/env python3
"""Measures where writes land: for every base screen and line class, try every delay and every kind of
instruction, and read line and cycle of the write from VICE's trace. Nothing here is computed from
theory, so the VIC's stops are included as they are.

The write goes to $D020, which cannot change any timing. Writes build/landing.json:
    table[screen][line][cycle] = {"op": STA|RMW, "delay", "rounds", "pre": [line, timer], "end": [...]}
A cycle that no delay reaches is missing: the CPU cannot write there."""
import concurrent.futures as cf
import collections
import json
import os
import pickle
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
import run  # noqa: E402
import stream as S  # noqa: E402
import vice  # noqa: E402

OUT = os.path.join(E.ROOT, "build", "landing.json")
LINES = sorted(S.SETUP_IRQ)
EC = 14
RE_STORE = re.compile(r"\(Trace\s+store d020\)\s+(\d+)/\$\S+\s+(\d+)/\$")


def first_delay(screen, line):
    if screen == S.NOBAD and line == 51:
        return 8                       # the DEN write in line 49 comes first
    if line == 0:
        return 380
    irq = S.SETUP_IRQ[line]            # start about a line early, allowing for what the VIC takes
    bad = 0 if screen == S.NOBAD else sum(1 for y in range(irq, line) if y % 8 == 3 and 51 <= y <= 243)
    spr = 19 * max(0, line - 128) if screen == S.SPRITES else 0
    return max(8, (line - irq - 2) * 63 - 43 * bad - spr - 40)


def rounds_for(line):
    """Rounds of the 63-cycle log, so that it ends near line 268 (line 0: near line 230)."""
    return 180 if line == 0 else {48: 200, 51: 198}.get(line, 266 - line)


def measure(job):
    """measure_(), with its result kept on disk so that an interrupted measurement can go on."""
    f = os.path.join(E.ROOT, "build", "landing", "%d_%d_%s.pickle" % job)
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    try:
        r = measure_(job)
    except vice.ViceError:
        r = measure_(job)
    pickle.dump(r, open(f, "wb"))
    return r


def measure_(job):
    screen, line, op = job
    m = E.Machine(f"land{screen}_{line}_{op}", trace=["store d020 d020"])
    out, delay, log = {}, first_delay(screen, line), None
    size = 0
    try:
        rounds = rounds_for(line)
        m.start(screen, S.SETUP_IRQ[line], S.build(screen, line, 0xD020, 1, EC, delay, rounds, op), settle=3)
        while True:
            m.poke(S.PAGE_A, S.build(screen, line, 0xD020, 1, EC, delay, rounds, op))
            m.frames(1)
            seen = []
            for _ in range(2):
                m.frames(1)
                res = m.s.mem(S.RES, 5)
                logb = m.s.mem(S.LOG, rounds)
                seen.append((res, logb))
            assert seen[0] == seen[1], (job, delay, seen)
            out[delay] = seen[0]
            assert len(out) > 1 or line == 0 or seen[0][0][0] < line, (job, "starts too late", seen[0][0])
            if res[0] == (line + 1) % 256 and line or (line == 0 and res[0] == 1) or res[0] in (line + 2, line + 3):
                size += 1
                if size > 12:
                    break
            delay += 1
            assert delay < 3000, job
    finally:
        m.s.close()
    # trace: every frame has the same number of stores (write(s) and restore)
    rows = [(int(a), int(b)) for a, b in RE_STORE.findall(open(m.s.monlog, errors="replace").read())]
    shutil.rmtree(m.dir)
    return job, out, rows


def main():
    E.compile_harness()
    os.makedirs(os.path.join(E.ROOT, "build", "landing"), exist_ok=True)
    jobs = [(s, l, op) for s in range(4) for l in LINES for op in ("STA", "INC")]
    table = {s: {l: {} for l in LINES} for s in range(4)}
    with cf.ThreadPoolExecutor(6) as ex:
        for (screen, line, op), out, rows in ex.map(measure, jobs):
            per = 2                        # one write (VICE reports the final write of an RMW) and the restore
            # the log starts with the set-up's own writes to $D020: count back from the end
            n = len(out) * 3 * per
            rows = rows[-n:]
            for i, (delay, (res, logb)) in enumerate(out.items()):
                fr = [rows[(3 * i + k) * per:(3 * i + k + 1) * per] for k in (1, 2)]
                assert fr[0] == fr[1], (screen, line, op, delay, fr)
                hits = [run.bauer(*x) for x in fr[1] if x[0] < 296 or x[0] > 303]
                l, c = hits[-1]
                if l == line:
                    e = dict(op=op, delay=delay, rounds=len(logb), pre=[res[0], res[1]],
                             end=[res[3] + 256 * (res[4] >> 7), res[2]])
                    table[screen][line].setdefault(c, {}).setdefault(op, e)
    for s in range(4):
        for l in LINES:
            t = table[s][l]
            sta = [c for c in range(1, 64) if "STA" in t.get(c, {})]
            inc = [c for c in range(1, 64) if c in t and "STA" not in t[c]]
            no = [c for c in range(1, 64) if c not in t]
            ends = sorted({e["end"][0] for d in t.values() for e in d.values()})
            print(f"screen {s} line {l:3}: STA {len(sta)}, only read-modify-write {inc}, unreachable {spans(no)}; log ends {ends}")
    with open(OUT, "w") as f:
        json.dump(table, f)


def spans(v):
    out = []
    for c in v:
        if out and out[-1][1] == c - 1:
            out[-1][1] = c
        else:
            out.append([c, c])
    return ",".join(f"{a}-{b}" if a != b else str(a) for a, b in out) or "none"


if __name__ == "__main__":
    main()
