#!/usr/bin/env python3
"""Step 1 and 2 of the order of work: does the harness give the same pictures as the calibrated C programs,
and does the calibration sweep give the same scores through it?

 1. calib/side_border.c, all 63 write cycles, CSEL and colour: C program against harness, pixel by pixel.
 2. The same for the version with a text screen and bad lines, at its calibrated cycle.
 3. The surprise score over the sweep, from harness pictures only: CSEL at cycles 56 and 11, colour nowhere.
The comparison has to be able to fail: the number of distinct pictures in the sweep is printed."""
import concurrent.futures as cf
import hashlib
import os
import pickle
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
import stream as S  # noqa: E402
sys.path.insert(0, os.path.join(E.ROOT, "calib"))
import check_surprise as K  # noqa: E402
import numpy as np  # noqa: E402
import run  # noqa: E402
import vice  # noqa: E402

# The reference pictures (127 C programs) are the slow part. Cached under a hash of everything they are made from.
_src = b"".join(open(os.path.join(E.ROOT, f), "rb").read()
                for f in ("calib/side_border.c", "lab/include/cyc.h", "calib/check_surprise.py", "lab/run.py", "lab/vice.py"))
_src += open(os.path.realpath(shutil.which("oscar64")), "rb").read()      # a new compiler means new programs
CACHE = os.path.join(E.ROOT, "build", f"calib_c-{hashlib.sha256(_src).hexdigest()[:12]}.pickle")


def c_frames():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    with cf.ThreadPoolExecutor(6) as ex:
        sweep = {(k, p): ex.submit(K.frame, k, p) for k in K.REGS for p in range(20, 83)}
        bad = ex.submit(bad_c)
        out = {k: (f.result()[0], [(t["bline"], t["bauer"], t["value"]) for t in f.result()[1]]) for k, f in sweep.items()}
        out["bad"] = bad.result()
    pickle.dump(out, open(CACHE, "wb"))
    return out


def bad_c():
    out = os.path.join(E.ROOT, "build", "side_border_bad")
    prg, _, _ = run.compile_c(K.SRC, out, defines=("BAD=1",))
    raw, _, rows = run.capture(prg, out, 1, skip=40, png=False)  # its text appears slowly
    return (np.frombuffer(raw[0], np.uint8).reshape(312, 504),
            [(t["bline"], t["bauer"], t["value"]) for t in rows if t["addr"] == 0xD016])


def open_(a, reg, v0, v1):                      # 12 cycles, as OPEN() in side_border.c
    a.lda(v0); a.sta(reg); a.lda(v1); a.sta(reg)


def nobad_stream(reg, v0, v1, phase):
    a = S.Asm(S.PAGE_A)
    a.lda(0x1B); a.sta(0xD011)
    a.delay(phase)
    a.op(0xA0, 200)
    t = a.pc
    open_(a, reg, v0, v1)
    a.delay(63 - 12 - 5)
    a.op(0x88); a.branch(0xD0, t)
    a.lda(0x0B); a.sta(0xD011)
    a.abs(0x4C, S.MARK)
    return bytes(a.b).ljust(256, b"\0") + b"\xea\x60"


def bad_stream(phase):
    a, r = S.Asm(S.PAGE_A), (0xD016, 0x00, 0x08)

    def line(n):
        open_(a, *r); a.delay(n - 12)
    a.lda(0x1B); a.sta(0xD011)
    a.delay(phase)
    line(63)                                     # line 49
    open_(a, *r); a.delay(8)                     # line 50
    line(63 - 2)                                 # line 51, a bad line
    a.op(0xA0, 25)
    t = a.pc
    for _ in range(6):
        line(63)
    open_(a, *r); a.delay(8)
    line(63 - 7)
    a.op(0x88); a.op(0xF0, 3); a.abs(0x4C, t)
    a.abs(0x4C, S.MARK)
    return bytes(a.b).ljust(256, b"\0") + b"\xea\x60"


def sweep(screen, reg, streams):
    """{name: (picture, writes)} from one emulator."""
    m = E.Machine(f"cal{screen}_{reg:x}", trace=[f"store {reg:04x} {reg:04x}"])
    pics, first = {}, next(iter(streams.values()))
    m.start(screen, 48, first, settle=6)
    for name, st in streams.items():
        m.poke(S.PAGE_A, st)
        m.frames(4)
        b = m.dump()
        pics[name] = np.frombuffer(E.frame_of(b, E.modules(b)), np.uint8).reshape(312, 504)
    m.s.close()
    rows = [t for t in vice.parse_trace(m.s.monlog)]
    for t in rows:
        t["bline"], t["bauer"] = run.bauer(t["line"], t["cycle"])
        t["value"] = run.store_value(t)
    n = len(pics)
    per = 400 if screen == S.CAL_NOBAD else len(rows) // (6 + 4 * n) // 2 * 2 if screen != S.CAL_TEXT else 2 * 203
    out = {}
    for i, name in enumerate(pics):
        end = len(rows) - 4 * per * (n - 1 - i)
        out[name] = (pics[name], rows[end - per:end])
    return out


def main():
    E.compile_harness()
    ref = c_frames()
    ok = True
    with cf.ThreadPoolExecutor(3) as ex:
        jobs = {}
        for k, (reg, v0, v1) in K.REGS.items():
            st = {p: nobad_stream(reg, v0, v1, p) for p in range(100, 260)}
            st.update({f"static{v}": nobad_stream(reg, v, v, 150) for v in (v0, v1)})
            jobs[k] = ex.submit(sweep, S.CAL_NOBAD, reg, st)
        jobs["bad"] = ex.submit(sweep, S.CAL_TEXT, 0xD016, {p: bad_stream(p) for p in range(20, 60)})
        got = {k: f.result() for k, f in jobs.items()}
    for k, (reg, v0, v1) in K.REGS.items():
        byfirst = {(w[0]["bline"], w[0]["bauer"]): (pic, w) for name, (pic, w) in got[k].items() if isinstance(name, int)}
        diffs, pics, scores = [], set(), {}
        stat = {v: got[k][f"static{v}"][0] for v in (v0, v1)}
        for p in range(20, 83):
            cpic, cw = ref[k, p]
            pic, w = byfirst[cw[0][0], cw[0][1]]
            assert [(t["bline"], t["bauer"], t["value"]) for t in w] == cw, "the writes differ"
            diffs.append(int((pic != cpic).sum()))
            pics.add(pic.tobytes())
            scores[cw[0][1]] = int(K.surprise(pic, stat, w, v1)[K.SPAN].sum())
        nz = {c: s for c, s in sorted(scores.items()) if s}
        print(f"{k}: 63 cycles, C program against harness: {sum(d == 0 for d in diffs)} pictures identical, "
              f"{sum(d > 0 for d in diffs)} differ; {len(pics)} distinct pictures in the sweep")
        print(f"   surprise score from harness pictures, {len(scores)} cycles: non-zero {nz}")
        ok &= not any(diffs) and len(scores) == 63 and sorted(nz) == ([11, 56] if k == "csel" else []) and len(pics) >= 4
    cpic, cw = ref["bad"]
    hit = [pic for pic, w in got["bad"].values() if [(t["bline"], t["bauer"], t["value"]) for t in w] == cw]
    others = [int((pic != cpic).sum()) for pic, w in got["bad"].values()]
    print(f"with bad lines: {len(hit)} delay(s) give the same {len(cw)} writes; differing pixels "
          f"{[int((h != cpic).sum()) for h in hit]}; at other delays {min(d for d in others if d)}-{max(others)}")
    ok &= len(hit) == 1 and not (hit[0] != cpic).any()
    print("PASS" if ok else "FAIL")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
