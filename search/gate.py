#!/usr/bin/env python3
"""After the run: the gate, and the period of pictures that change from frame to frame.

 gate     runs candidates again from machines started with random power-on RAM (seed 3, search/controls.py). All candidates
          with a distinct surprising picture (one each) and a random sample of all others; the picture must be the same.
 period   every candidate whose two captured frames differed runs on for 40 frames.
Writes results/level1-gate.json."""
import json
import multiprocessing as mp
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyse as A  # noqa: E402
import engine as E  # noqa: E402
import level1 as L  # noqa: E402
import space as X  # noqa: E402
import stream as S  # noqa: E402


def again(job, R=[None]):
    """Pictures from the other machine; the same candidate list order in every worker is not needed."""
    if R[0] is None:
        R[0] = L.Runner(f"gate{os.getpid()}")
        L.snapshot = lambda s, irq: os.path.join(L.DIR, "seeds", f"{s}_{irq}_3.vsf")
    c, want = job
    row = R[0].candidate(*c)
    return c, row[7] == want, row[6]


def frames(c, R=[None]):
    if R[0] is None:
        R[0] = L.Runner(f"period{os.getpid()}")
    s, ln, reg, v, cy = c
    op, e = L.plan(*c)
    st = S.build(s, ln, reg, v, X.restore_value(s, reg), e["delay"], e["rounds"], op)
    out = [L.C.digest(R[0].parts(b)[0]) for b in R[0].execute(s, S.SETUP_IRQ[ln], st, settle=2, capture=40)]
    tail = out[8:]
    per = next((p for p in range(1, 17) if all(a == b for a, b in zip(tail, tail[p:]))), 0)
    return c, per, len(set(out))


def cand(r):
    return (int(r.screen), int(r.line), int(r.reg, 16), int(r.value), int(r.cycle))


def main():
    d = A.load()
    ok = d[d.real & (d.status == "ok")]
    a = ok[ok.hit].drop_duplicates("hash")
    b = ok[~ok.key.isin(a.key)].sample(8000, random_state=1)
    jobs = [(cand(r), r.hash) for r in list(a.itertuples()) + list(b.itertuples())]
    jobs.sort()
    print(len(a), "surprising pictures and", len(b), "others", flush=True)
    with mp.Pool(6) as p:
        res = p.map(again, jobs, chunksize=50)
    lost = [r for r in res if not r[1]]
    print("depend on power-on memory:", len(lost), lost[:5], flush=True)
    per = d[d.real & (d.hash3 != "")]
    print("candidates whose captured frames differ:", len(per), flush=True)
    with mp.Pool(6) as p:
        pr = p.map(frames, [cand(r) for r in per.itertuples()], chunksize=20)
    out = {"checked_surprising": len(a), "checked_other": len(b), "memory": lost, "period": pr}
    with open(os.path.join(A.RES, "level1-gate.json"), "w") as f:
        json.dump(out, f)
    print("periods:", {k: sum(x[1] == k for x in pr) for k in sorted({x[1] for x in pr})}, "(0: none up to 16)")


if __name__ == "__main__":
    main()
