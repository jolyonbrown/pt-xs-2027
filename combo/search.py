#!/usr/bin/env python3
"""The combination search (docs/combination-plan.md). Resumable; one result file per job in build/combo/run/.

    search.py layers [workers]    question 2: every layer set on every block setting
    search.py writes [workers]    question 3: one extra write in each of the 8 scenes
    search.py merge               results/combination-layers.csv.gz, results/combination-writes.csv.gz"""
import csv
import gzip
import io
import json
import multiprocessing as mp
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner as R  # noqa: E402
import numpy as np  # noqa: E402
import combos as X  # noqa: E402
import scenes as Z  # noqa: E402
import sched as K  # noqa: E402
import score as C  # noqa: E402
import score2 as C2  # noqa: E402

DIR = os.path.join(R.E.ROOT, "build", "combo", "run")
PLAIN = (None, ())
LAYER_FIELDS = "config kind position rows sprites sy side updown status opened masked score lines first last side_px outside_px map runs hash state".split()
WRITE_FIELDS = "scene line cycle reg value length status score lines first last side_px outside_px map runs hash state".split()


def runs(mask, actual, expected, limit=12):
    """The places of a mask, short: line:x0-x1:actual>expected colours, for the first `limit` lines that have any; x in pixels of the
    frame (window 136-455)."""
    m = mask.reshape(312, 504)
    out = []
    for ln in np.flatnonzero(m.any(1))[:limit]:
        x = np.flatnonzero(m[ln])
        a = "".join("%x" % v for v in sorted(set(actual[ln * 504 + x].tolist())))
        e = "".join("%x" % v for v in sorted(set(expected[ln * 504 + x].tolist())))
        out.append(f"{ln}:{x[0]}-{x[-1]}:{a}>{e}")
    return " ".join(out)


class Worker:
    """An emulator with the reference frames it has already made."""

    def __init__(self):
        self.r, self.refs = R.Runner(f"cs{os.getpid()}"), {}

    def layer_ref(self, sprites, sy, lines, ud):
        """(picture of the layers alone, lines whose side border is open there)"""
        k = (sprites, sy, lines, ud)
        if k not in self.refs:
            if len(self.refs) > 400:
                self.refs.clear()
            b = Z.build(PLAIN, sprites, sy, open_ud=ud, lines=lines)
            o = self.r.go(b, sprites, sy)
            assert o["bad"] is None and o["stable"], (k, o["bad"])
            self.refs[k] = (o["frame"].copy(), b["opened"])
        return self.refs[k]


W = [None]


def worker():
    if W[0] is None:
        W[0] = Worker()
    return W[0]


def save(name, fields, rows):
    path = os.path.join(DIR, name)
    with gzip.open(path + ".tmp", "wt", newline="", compresslevel=5) as f:
        w = csv.writer(f)
        w.writerow(fields)
        w.writerows(rows)
    os.replace(path + ".tmp", path)


def layer_row(w, cfg, lay, alone, keep=False):
    """[status ...] of one combination; `alone`: picture of the blocks without layers."""
    m, sy, sd, ud = lay
    try:
        b = Z.build(cfg, *lay)
    except K.NoFit as e:
        t = e.args[0]
        return ["nofit"] + [""] * 9 + ["%d:%d" % K.where(t[0]) if t else "budget"] + [""] * 2
    o = w.r.go(b, m, sy)
    status = "ok" if o["bad"] is None else "timing"
    if not o["stable"]:
        status += " unstable"
    layer, have = w.layer_ref(m, sy, b["opened"], ud)
    plain, _ = w.layer_ref(0, 0, (), False)
    exp = np.where(layer != plain, layer, alone)
    mask = (o["frame"] != exp).reshape(312, 504)
    miss = sorted(set(b["opened"]) - set(have))
    for ln in miss:                         # no reference for these lines: do not judge them
        mask[ln:ln + 2] = False
    mask = mask.ravel()
    ft = C.features(mask)
    row = [status, len(b["opened"]), len(miss), *ft, runs(mask, o["frame"], exp), C.digest(o["frame"].tobytes()), o["state"].hex()]
    return (row, o, exp, mask, b) if keep else row


def layers(i):
    w, (kind, cfg) = worker(), X.configs()[i]
    alone = w.r.go(Z.build(cfg))
    assert alone["bad"] is None, (cfg, alone["bad"])
    alone = alone["frame"].copy()
    head = [i, kind, json.dumps(cfg[0]) if cfg[0] else "", " ".join(map(str, cfg[1]))]
    save("layers_%03d.csv.gz" % i, LAYER_FIELDS, [head + [f"{m:02x}", y, int(s), int(u)] + layer_row(w, cfg, (m, y, s, u), alone) for m, y, s, u in X.LAYERS])
    return len(X.LAYERS)


def write_jobs():
    """D016 only where the side borders do not use it."""
    return [(s, k) for s, sc in enumerate(X.SCENES) for k, (reg, _) in enumerate(X.WRITES) if not (reg == K.D016 and sc[2][2])]


def write_row(w, scene, k, line, cycle, length, base, held, opened, keep=False):
    _, cfg, lay, _ = X.SCENES[scene]
    reg, val = X.WRITES[k]
    t = K.T(line, cycle)
    ev = [K.Ev(t, t, reg, val)] + ([K.Ev(t + length, t + length, reg, K.BASE[reg])] if length else [])
    try:
        b = Z.build(cfg, *lay, extra=ev, opened=opened)
    except K.NoFit:
        return ["nofit"] + [""] * 10
    o = w.r.go(b, *lay[:2])
    status = ("ok" if o["bad"] is None else "timing") + ("" if o["stable"] else " unstable")
    mask = C2.unexplained(o["frame"], base, held, [(t, t + length if length else None)])
    row = [status, *C.features(mask), runs(mask, o["frame"], held), C.digest(o["frame"].tobytes()), o["state"].hex()]
    return (row, o, held, mask, b) if keep else row


def scene_refs(w, scene, k):
    _, cfg, lay, _ = X.SCENES[scene]
    b = Z.build(cfg, *lay)
    base = w.r.go(b, *lay[:2])["frame"].copy()
    return base, w.r.go(b, *lay[:2], held=X.WRITES[k])["frame"].copy(), b["opened"]


def writes(job):
    w, (scene, k) = worker(), job
    refs, (reg, val) = scene_refs(w, scene, k), X.WRITES[k]
    rows = [[scene, ln, c, f"{reg:04x}", val, g] + write_row(w, scene, k, ln, c, g, *refs) for ln in X.SCENES[scene][3] for c in range(1, 64) for g in (0, 8)]
    save("writes_%d_%02d.csv.gz" % job, WRITE_FIELDS, rows)
    return len(rows)


def merge():
    for what, fields in (("layers", LAYER_FIELDS), ("writes", WRITE_FIELDS)):
        names = sorted(n for n in os.listdir(DIR) if n.startswith(what) and n.endswith(".gz"))
        buf, n = io.StringIO(), 0
        wr = csv.writer(buf)
        wr.writerow(fields)
        for f in names:
            for r in list(csv.reader(gzip.open(os.path.join(DIR, f), "rt", newline="")))[1:]:
                wr.writerow(r)
                n += 1
        with open(os.path.join(R.E.ROOT, "results", f"combination-{what}.csv.gz"), "wb") as f:
            f.write(gzip.compress(buf.getvalue().encode(), 9, mtime=0))
        print(what, len(names), "files,", n, "rows")


if __name__ == "__main__":
    os.makedirs(DIR, exist_ok=True)
    cmd, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6
    if cmd == "merge":
        sys.exit(merge())
    if cmd == "layers":
        fn, todo, name = layers, list(range(941)), lambda i: "layers_%03d.csv.gz" % i
    else:
        fn, todo, name = writes, write_jobs(), lambda j: "writes_%d_%02d.csv.gz" % j
    todo = [j for j in todo if not os.path.exists(os.path.join(DIR, name(j)))]
    if len(sys.argv) > 3:                   # only so many jobs, spread over the list: a trial
        todo = todo[::max(1, len(todo) // int(sys.argv[3]))][:int(sys.argv[3])]
    t0, done = time.time(), 0
    with mp.Pool(n, maxtasksperchild=20) as p:   # a fresh emulator every 20 jobs: VICE's memory grows
        for i, k in enumerate(p.imap_unordered(fn, todo, chunksize=1)):
            done += k
            if i % 25 == 24 or i == len(todo) - 1:
                print(f"{time.strftime('%H:%M:%S')} {i + 1}/{len(todo)} jobs, {done} candidates, {done / (time.time() - t0):.0f}/s", flush=True)
