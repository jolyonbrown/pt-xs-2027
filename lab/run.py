#!/usr/bin/env python3
"""Compile one Oscar64 C file, run it headless in x64sc (PAL 6569) and capture N frames.

    lab/run.py calib/stable_raster.c --frames 4

Writes build/<name>/:
    <name>.prg .asm .map .lbl   compiler output (read the .asm of anything timed)
    frame_NNN.png               complete 504x312 frames, border and blanking included
    trace.csv                   every CPU store to $D000-$D02E while capturing: raster line, cycle,
                                clock, PC, value
    run.json                    versions, flags, frame hashes, VIC-II registers per frame

Lines and cycles in trace.csv are those of the store's write access in Christian Bauer's
numbering (cycles 1-63); see bauer() for how that relates to what VICE's monitor prints.
Capture starts at the first raster line 0 after main() begins, plus --skip frames.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import resource
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLAGS = ["-O2", "-g"]


def cap_memory():  # some Oscar64 bugs grow without bound (NetHack port, compat #30)
    resource.setrlimit(resource.RLIMIT_AS, (3_000_000_000, 3_000_000_000))


def compile_c(src, outdir, flags=FLAGS, defines=(), allow_bad_irq=False, allow_page_cross=False):
    name = os.path.splitext(os.path.basename(src))[0]
    os.makedirs(outdir, exist_ok=True)
    prg = os.path.join(outdir, name + ".prg")
    if os.path.exists(prg):
        os.remove(prg)
    cmd = ["oscar64", *flags, *(f"-d{d}" for d in defines),
           f"-i={os.path.join(ROOT, 'lab', 'include')}", f"-o={prg}", os.path.abspath(src)]
    r = subprocess.run(cmd, capture_output=True, text=True, preexec_fn=cap_memory, timeout=120)
    if r.returncode or not os.path.exists(prg):
        raise SystemExit(f"compile failed ({r.returncode}): {' '.join(cmd)}\n{r.stdout}{r.stderr}")
    bad = lint_interrupts(prg)
    if bad and not allow_bad_irq:
        raise SystemExit("compiler bug F2: " + "; ".join(bad) + f" ({prg[:-4]}.asm)")
    wrong = lint_stabilise(prg)
    if wrong:                      # the source can leave it to us with STABILISE(ENTRY)
        if not any(d.startswith("ENTRY=") for d in defines):
            return compile_c(src, outdir, flags, [*defines, f"ENTRY={wrong[0][0]}"], allow_bad_irq, allow_page_cross)
        raise SystemExit("; ".join(w[1] for w in wrong) + f" ({prg[:-4]}.asm)")
    crossed = lint_pages(prg)
    if crossed and not allow_page_cross:
        raise SystemExit("branch across a page in timed code (F8): " + "; ".join(crossed))
    return prg, cmd, r.stdout + r.stderr


def lint_interrupts(prg):
    """Handlers (functions ending in RTI) that change X or Y without saving it.

    Oscar64 v1.32.273 swaps the two registers when it decides what to save (findings, F2)."""
    bad, name, ops = [], None, []
    with open(prg[:-4] + ".asm") as f:
        for line in list(f) + ["---"]:
            m = re.match(r"^([A-Za-z_]\w*): ; ", line)
            if m or line.startswith("---"):
                if "RTI" in ops:
                    head = ops[:6]
                    for reg, save in (("X", "TXA"), ("Y", "TYA")):
                        uses = {f"LD{reg}", f"TA{reg}", f"IN{reg}", f"DE{reg}"} & set(ops[:ops.index("RTI")])
                        if (uses or "JSR" in ops) and save not in head:
                            bad.append(f"{name} may change {reg} without saving it")
                name, ops = (m[1] if m else None), []
            m = re.match(r"^[0-9a-f]{4} : (?:[0-9a-f_]{2} ){3}([A-Z]{3})\b", line)
            if m:
                ops.append(m[1])
    return bad


def lint_stabilise(prg):
    """STABILISE(latest) in an interrupt handler: is `latest` right for the registers this handler saves first?

    The timer reads 54 - n at the latest possible entry when n cycles of saving come before it (41 with the usual 13)."""
    cost = {"PHA": 3, "TXA": 2, "TYA": 2, "LDA": 3}      # LDA zp: a zero-page byte to be saved
    bad, name, n = [], None, 0
    with open(prg[:-4] + ".asm") as f:
        lines = list(f)
    for i, line in enumerate(lines):
        m = re.match(r"^([A-Za-z_]\w*): ; ", line)
        if m:
            name, n = m[1], 0
        m = re.match(r"^[0-9a-f]{4} : (?:[0-9a-f_]{2} ){3}([A-Z]{3})\b *(\S*)", line)
        if not m or n is None:
            continue
        if m[1] == "LDA" and m[2] == "$dd04":
            k = re.search(r"SBC #\$([0-9a-f]{2})", "".join(lines[i:i + 12]))
            if k and int(k[1], 16) != 54 - n:
                bad.append((54 - n, f"{name}: STABILISE({int(k[1], 16)}) should be STABILISE({54 - n})"))
            n = None
        else:
            n = n + cost[m[1]] if m[1] in cost else None
    return bad


def lint_pages(prg):
    """Taken branches that cross a page in interrupt handlers and in what they call.

    Such a branch costs a cycle more, without a warning from the compiler (findings, F8)."""
    funcs, name = {}, None
    with open(prg[:-4] + ".asm") as f:
        for line in f:
            m = re.match(r"^([A-Za-z_]\w*): ; ", line)
            if m:
                name = m[1]
                funcs[name] = dict(rti=False, calls=[], cross=[])
            m = re.match(r"^([0-9a-f]{4}) : (?:[0-9a-f_]{2} ){3}([A-Z]{3})\b(?: \$([0-9a-f]{4}))?(?:.*; \((\w+))?", line)
            if m and name:
                fn, pc, op = funcs[name], int(m[1], 16), m[2]
                fn["rti"] |= op == "RTI"
                if op == "JSR" and m[4]:
                    fn["calls"].append(m[4])
                if op in ("BPL", "BMI", "BVC", "BVS", "BCC", "BCS", "BNE", "BEQ") and (pc + 2) >> 8 != int(m[3], 16) >> 8:
                    fn["cross"].append(f"{name}: {op} at ${pc:04x} to ${m[3]}")
    todo, seen = [n for n, v in funcs.items() if v["rti"]], set()
    while todo:
        n = todo.pop()
        if n in funcs and n not in seen:
            seen.add(n)
            todo += funcs[n]["calls"]
    return [c for n in sorted(seen) for c in funcs[n]["cross"]]


def labels(prg):
    out = {}
    with open(prg[:-4] + ".lbl") as f:
        for line in f:
            m = re.match(r"al\s+([0-9a-f]+)\s+\.(\S+)", line)
            if m:
                out.setdefault(m[2], int(m[1], 16))
    return out


def save_png(path, w, h, px, pal):
    from PIL import Image
    im = Image.frombytes("P", (w, h), px)
    im.putpalette([c for rgb in pal for c in rgb])
    im.save(path)


def store_value(t):
    m = re.search(r"\bST([AXY])\b", t["text"])
    return t[m[1].lower()] if m else None  # INC/ASL etc.: value not in a register


def capture(prg, outdir, frames, skip=0, seed=1, png=True, trace=("store d000 d02e",)):
    """Returns (list of raw frames, info dict, trace rows)."""
    s = vice.Session(prg, outdir, trace=[*trace, vice.FRAME_MARK], seed=seed)
    raw, info = [], {"frames": []}
    try:
        s.run_to(labels(prg)["main"])
        io = s.bank("io")
        for _ in range(skip + 1):
            s.next_frame()
        pal = s.palette()
        clock0 = None
        for i in range(frames):
            s.next_frame()
            w, h, px = s.display()
            raw.append(px)
            regs = s.mem(0xD000, 0x2F, io).hex()
            info["frames"].append({"md5": hashlib.md5(px).hexdigest(), "vic": regs})
            if png:
                save_png(os.path.join(outdir, f"frame_{i:03d}.png"), w, h, px, pal)
        info["geometry"] = {"width": w, "height": h}
    finally:
        s.close()
    rows = vice.parse_trace(s.monlog)
    # The run ends stopped at line 0 of the frame after the last captured one.
    end = max(t["fid"] for t in rows if t["op"] == "exec")
    out = [t for t in rows if t["op"] != "exec" and end - frames <= t["fid"] < end]
    for t in out:
        t["frame"] = t["fid"] - (end - frames)
        t["value"] = store_value(t)
        t["bline"], t["bauer"] = bauer(t["line"], t["cycle"])
    return raw, info, out


def bauer(line, cycle):
    """Monitor position of an access -> (line, cycle 1-63) in Bauer's numbering.

    Measured with calib/check_cycle_ref.py: the monitor reports the position just after the
    access, so its cycles 1-62 are Bauer's 1-62 and its 0 is cycle 63 of the line before."""
    return (line, cycle) if cycle else ((line - 1) % vice.LINES, 63)


def write_trace(path, rows):
    with open(path, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow("frame line cycle clock addr value pc instruction".split())
        for t in rows:
            wr.writerow([t["frame"], t["bline"], t["bauer"], t["clock"], f"{t['addr']:04x}",
                         "" if t["value"] is None else f"{t['value']:02x}", f"{t['pc']:04x}", t["text"]])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--frames", type=int, default=2)
    ap.add_argument("--skip", type=int, default=30, help="frames to let pass before capturing (set-up)")
    ap.add_argument("--out", help="output directory (default build/<name>)")
    ap.add_argument("-d", dest="defines", action="append", default=[], help="NAME=VALUE for the compiler")
    ap.add_argument("-O", dest="opt", default="2", help="Oscar64 -O level (default 2)")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    name = os.path.splitext(os.path.basename(a.source))[0]
    outdir = os.path.abspath(a.out or os.path.join(ROOT, "build", name))
    prg, cmd, msgs = compile_c(a.source, outdir, ["-O" + a.opt, "-g"], a.defines)
    if msgs.strip():
        print(msgs.strip())
    raw, info, rows = capture(prg, outdir, a.frames, a.skip, a.seed)
    write_trace(os.path.join(outdir, "trace.csv"), rows)
    info.update(command=cmd, chip=vice.EXPECT_CHIP, seed=a.seed, trace_rows=len(rows))
    with open(os.path.join(outdir, "run.json"), "w") as f:
        json.dump(info, f, indent=1)
    hashes = [f["md5"][:8] for f in info["frames"]]
    print(f"{len(raw)} frames, {len(set(hashes))} distinct {hashes}; {len(rows)} VIC-II stores -> {outdir}")


if __name__ == "__main__":
    main()
