#!/usr/bin/env python3
"""Status of each finding per compiler:  findings/check.py [oscar64 binary ...]"""
import os, re, resource, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
def code(cc, src, opt="2"):
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([cc, f"-O{opt}", "-g", f"-o={d}/a.prg", os.path.join(HERE, src)], capture_output=True, text=True,
                           timeout=60, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (3_000_000_000,) * 2))
        if not os.path.exists(f"{d}/a.asm"): raise SystemExit(f"{cc}: {r.stdout}{r.stderr}")
        return [" ".join(m[1].split()) for m in re.finditer(r"^[0-9a-f]{4} : (?:[0-9a-f_]{2} ){3}([A-Z]{3}[^;\n]*)", open(f"{d}/a.asm").read(), re.M)]
def status(cc):
    f1 = code(cc, "f1_discarded_volatile_read.c")
    lost = [n for n, a in (("(void)*p", "$dc0d"), ("*p", "$dd0d"), ("s.a", "$d01e"), ("local", "$d01f")) if f"LDA {a}" not in f1]
    f2 = code(cc, "f2_hwinterrupt_wrong_register.c"); i = f2.index("LDX $dd04") if "LDX $dd04" in f2 else None
    f3 = code(cc, "f3_lost_indexed_volatile_read.c")
    f3b = code(cc, "f3b_lost_reads_one_index.c")
    f4 = code(cc, "f4_code_moved_between_volatiles.c"); e = f4.index("STA $dd0e")
    b = max(k for k in range(e) if f4[k][0] == "B")
    return {"F1 dropped": lost or "none", "F2": "n/a" if i is None else "ok" if "TXA" in f2[i - 4:i] else "WRONG REGISTER SAVED",
            "F3": "ok" if any(x.startswith("LDA $1000") for x in f3) else "READ LOST",
            "F3 with one index": f"{sum(x.startswith('LDA $10f') for x in f3b)} of 4 reads left", "F4 between loop and store": f4[b + 1:e]}
for cc in sys.argv[1:] or ["oscar64", "oscar64-plain"]:
    print(cc); [print("  ", k, "->", v) for k, v in status(cc).items()]
