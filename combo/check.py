#!/usr/bin/env python3
"""What must hold before the combination search may run (docs/combination-plan.md, section 6, points 1 to 4)."""
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner as R  # noqa: E402
import numpy as np  # noqa: E402
import scenes as Z  # noqa: E402
import sched as K  # noqa: E402
import score2 as C2  # noqa: E402
import combos as X  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "..", "blocks"))
import check_position as CP  # noqa: E402
import check_rows as CR  # noqa: E402



def predicted(job):
    """1: the stream's pictures against the predictions of the C checks (black background, no idle pattern, as there)."""
    k, cfgs = job
    r, bad = R.Runner(f"chk{k}", back=0, idle=0), []
    for kind, cfg in cfgs:
        o = r.go(Z.build(cfg))
        m = o["dump"]
        ram, io = r.mods["C64MEM"][0] + 4, r.m.s.mem(0xD800, 1024, r.io)
        vm, col = m[ram + 0x4C00:ram + 0x5000], bytes(c & 15 for c in io)
        pic = o["frame"].reshape(312, 504)[51:251, 136:456]
        if cfg[0] is None:
            e = CR.expected(vm, col, [*cfg[1], *[0] * (25 - len(cfg[1]))])
        else:
            e = CP.expected(vm, col, CP.FONT, *cfg[0], rsel=8)
        if o["bad"] or not o["stable"] or not (pic == e).all():
            bad.append((kind, cfg, o["bad"], int((pic != e).sum())))
    r.close()
    return len(cfgs), bad


def landing(job):
    """2: every write where it was planned; what does not fit is not run."""
    k, todo = job
    r, bad, ran, none = R.Runner(f"land{k}"), [], 0, 0
    for cfg, lay in todo:
        try:
            b = Z.build(cfg, *lay)
        except K.NoFit:
            none += 1
            continue
        o = r.go(b, lay[0], lay[1])
        ran += 1
        if o["bad"] or not o["stable"] or (b["end"] + o["timer"][0]) % 63 != 10:
            bad.append((cfg, lay, o["bad"], o["stable"]))
    r.close()
    return ran, none, bad


def controls(scene):
    """3 and 4: writes without effect and colour changes score 0; a block write moved by one cycle does not."""
    name, cfg, lay, lines = X.SCENES[scene]
    r, rnd, out = R.Runner(f"ctl{scene}"), random.Random(scene), []
    b = Z.build(cfg, *lay)
    s = r.go(b, *lay[:2])["frame"].copy()
    for value in (11, 10):                  # its own value; another colour
        held = s if value == 11 else r.go(b, *lay[:2], held=(K.D021, value))["frame"].copy()
        n = worst = 0
        for _ in range(40):
            t = K.T(rnd.choice(list(lines)), rnd.randint(1, 63))
            try:
                c = Z.build(cfg, *lay, extra=[K.Ev(t, t, K.D021, value)], opened=b["opened"])
            except K.NoFit:
                continue
            a = r.go(c, *lay[:2])
            assert a["bad"] is None, (name, a["bad"])
            worst = max(worst, int(C2.unexplained(a["frame"], s, held, [(t, None)]).sum()))
            n += 1
        out.append((name, "own value" if value == 11 else "colour", n, worst))
    moved = 0
    if cfg[1] and not any(m not in (0, X.DROP) for m in cfg[1]):

        def early(ev):                      # the first dropped row: display back on in cycle 57 instead of 58 to 62
            ev[1].lo = ev[1].hi = ev[1].lo - 1
        moved = int((r.go(Z.build(cfg, *lay, edit=early), *lay[:2])["frame"] != s).sum())
    elif cfg[1]:                            # the partial rows one column further
        c2 = (cfg[0], tuple(m + 1 if m not in (0, X.DROP) else m for m in cfg[1]))
        moved = int((r.go(Z.build(c2, *lay), *lay[:2])["frame"] != s).sum())
    elif cfg[0]:
        moved = int((r.go(Z.build(((cfg[0][0], cfg[0][1] + 1, cfg[0][2]), ()), *lay), *lay[:2])["frame"] != s).sum())
    r.close()
    return out, moved


if __name__ == "__main__":
    R.compile_harness()
    rnd, cfgs = random.Random(1), X.configs()
    exact = [c for c in cfgs if c[0].startswith("rows") or c[0] == "position"]
    exact = rnd.sample(exact, 240)
    todo = [(rnd.choice(cfgs)[1], rnd.choice(X.LAYERS)) for _ in range(1200)]
    ok = True
    with ProcessPoolExecutor(6) as ex:
        a = list(ex.map(predicted, [(k, exact[k::6]) for k in range(6)]))
        n, bad = sum(x[0] for x in a), [y for x in a for y in x[1]]
        ok &= not bad
        print(f"1 predicted pictures: {n - len(bad)} of {n} exact", bad[:3])
        a = list(ex.map(landing, [(k, todo[k::6]) for k in range(6)]))
        n, bad = sum(x[0] for x in a), [y for x in a for y in x[2]]
        ok &= not bad and n > 400
        print(f"2 landing: {n - len(bad)} of {n} frames with every write as planned ({sum(x[1] for x in a)} more do not fit)", bad[:3])
        for (rows, moved), sc in zip(ex.map(controls, range(8)), X.SCENES):
            z = all(w == 0 and n > 10 for _, _, n, w in rows)
            good = z and (moved > 0 or sc[0] == "ordinary")
            ok &= good
            print(f"3+4 {'ok ' if good else 'BAD'} {sc[0]}:", "; ".join(f"{k}: {n} runs, highest score {w}" for _, k, n, w in rows), f"; moved by one: {moved} pixels")
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
