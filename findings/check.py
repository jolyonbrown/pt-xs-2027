#!/usr/bin/env python3
"""Status of each finding per compiler:  findings/check.py [oscar64 binary ...]"""
import os, re, resource, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
def listing(cc, *src, opt="2", flags=()):
    """(address, instruction) for every instruction in the listing"""
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([cc, f"-O{opt}", "-g", f"-o={d}/a.prg", *flags, *(os.path.join(HERE, s) for s in src)], capture_output=True, text=True,
                           timeout=60, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (3_000_000_000,) * 2))
        if "error 3035" in r.stdout + r.stderr: return None
        if not os.path.exists(f"{d}/a.asm"): raise SystemExit(f"{cc}: {r.stdout}{r.stderr}")
        return [(int(m[1], 16), " ".join(m[2].split())) for m in re.finditer(r"^([0-9a-f]{4}) : (?:[0-9a-f_]{2} ){3}([A-Z]{3}[^;\n]*)", open(f"{d}/a.asm").read(), re.M)]
def code(cc, *src): return [i for _, i in listing(cc, *src)]
def status(cc):
    f1 = code(cc, "f1_discarded_volatile_read.c")
    lost = [n for n, a in (("(void)*p", "$dc0d"), ("*p", "$dd0d"), ("s.a", "$d01e"), ("local", "$d01f")) if f"LDA {a}" not in f1]
    f2 = code(cc, "f2_hwinterrupt_wrong_register.c"); i = f2.index("LDX $dd04") if "LDX $dd04" in f2 else None
    f3 = code(cc, "f3_lost_indexed_volatile_read.c")
    f3b = code(cc, "f3b_lost_reads_one_index.c")
    f4 = code(cc, "f4_code_moved_between_volatiles.c"); e = f4.index("STA $dd0e")
    b = max(k for k in range(e) if f4[k][0] == "B")
    f11 = listing(cc, "f11_label_taken_by_function_a.c", "f11_label_taken_by_function_b.c")
    at, jump = next((a, i) for a, i in f11 if i.startswith("JMP $"))
    f11 = "ok" if int(jump[5:9], 16) == at + 6 else "JUMPS TO THE FUNCTION"     # JMP and STA are 3 bytes each, then the label
    f12 = code(cc, "f12_volatile_writes_swapped.c")
    f13, jump = (listing(cc, "f13_call_through_pointer_in_interrupt.c", flags=x) for x in ((), ("-dJUMP",)))
    f14 = code(cc, "f14_char_index_does_not_wrap.c"); wrap = any(i[:3] in ("TAX", "TAY") for i in f14[f14.index("ADC #$07"):][:2]) and f14[f14.index("ADC #$07") + 2].startswith("LDA $")
    f15 = code(cc, "f15_volatile_never_written.c")
    return {"F1 dropped": lost or "none", "F2": "n/a" if i is None else "ok" if "TXA" in f2[i - 4:i] else "WRONG REGISTER SAVED",
            "F3": "ok" if any(x.startswith("LDA $1000") for x in f3) else "READ LOST",
            "F3 with one index": f"{sum(x.startswith('LDA $10f') for x in f3b)} of 4 reads left", "F4 between loop and store": f4[b + 1:e], "F11": f11, "F12": "ok" if f12.index("STA $d016") < min(k for k, i in enumerate(f12) if i[0:2] == "ST" and "$d011" in i) else "WRITES SWAPPED",
            "F13": ("refused" if f13 is None else "ok") + (", the jump works" if jump else ", THE JUMP TOO"), "F14": "ok" if wrap else "INDEX DOES NOT WRAP", "F15": "READ AS A CONSTANT" if "LDA #$05" in f15 else "ok"}
for cc in sys.argv[1:] or ["oscar64", "oscar64-plain"]:
    print(cc); [print("  ", k, "->", v) for k, v in status(cc).items()]
