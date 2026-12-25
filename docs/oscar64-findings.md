# What Oscar64 could and could not do for cycle-exact C

Compilers compared: the release v1.32.273 (`oscar64-plain`), the NetHack port's patched build
(`oscar64`, 132 commits on that release since 2026-12-25; the one we use), and upstream `main` at 767a772
(2026-12-24, built that day). Repros: `findings/*.c`. Status of all of them: `findings/check.py`.

## Verdict so far

Both calibrations are plain C with **no inline assembly**: a stable raster interrupt and side borders open
over 200 lines, including across bad lines. C was enough, but it was not *safe*: every step had to be
checked in the listing and the trace, because the compiler broke the timing without any warning.

## Compiler defects

| | What happens | Release | Our build | Upstream main | Workaround |
|---|---|---|---|---|---|
| F1 | A volatile read whose value is not used is deleted: `(void)*p;`, `*p;`, `s.a;` | all three | all three | `*p;` and `s.a;` still deleted, `(void)*p;` fixed | read into an unused local: `READ()` in `cyc.h` |
| F2 | `__hwinterrupt` saves Y when the handler uses X and the reverse, destroying the interrupted program's register | wrong | fixed (commit 132) | fixed | for the release: use both registers in the handler; `lab/run.py` refuses any listing with the fault |
| F3 | One of several indexed volatile reads through two live indices disappears | lost | lost | fixed | read the listing |

**F2, cause:** `CollectZeroPageSet()` is declared with `(..., xreg, yreg, ...)` and the interrupt code
passes `(..., yreg, xreg, ...)`. Swapping them back in a scratch build gave the right code for the repro.

**Candidates for upstream:** only what is left of F1. F2 and F3 are fixed there already. In our own
build F2 was backported on 2026-12-25 with Jolyon's approval. The programs here keep using both registers, so that
they also come out right with the release. One shared compiler, not a separate one for the demo.
Nothing has been sent, in line with the standing decision to hold upstream contributions.

The NetHack port tracks F1, F2 and F3 as compat rows 129 to 131 (repros r119 to r121). It reports that the
compiler with the F2 fix passes Oscar64's autotest, and that of its repros only the one for F2 changed status.

**Reported by that session, not reproduced here:** reading a function's own code bytes through
`(const unsigned char *)(unsigned)f` crashes the compiler (its row 132, repro r122). This matters if the demo ever
copies or patches its own code at run time. Its workaround is to take the address in `__asm`.

## Things C has no way to say

These are not bugs. They are what a cycle-exact dialect would need.

| | Missing | What it cost here |
|---|---|---|
| F4 | **"Nothing may be moved in here."** `volatile` orders accesses but says nothing about the time between them. The compiler moved 11 cycles of set-up for an unrelated loop between the raster sync and the timer start. Our build and main do this; the release does not | an interrupt that no longer corrected its jitter. Worked around by putting timed code in a `__noinline` function |
| F5 | **"This must take n cycles."** Nothing checks it, and the cost of a loop changes when its body grows: the loop-back took 7 cycles (branch and `JMP`) rather than 5 because the branch was out of range | constants such as `63 - 7` in the source, correct only for this compiler version |
| F6 | **Delays of 1, 2 or 5 cycles.** Volatile reads give 3 and 4 and their sums. There is no way to ask for a `NOP` | the code around has to absorb the difference |
| F7 | **The stack pointer.** The classic double-interrupt method for a stable raster needs it | none: a timer-based method did the job |
| F8 | **"This branch must not cross a page."** The compiler does not warn when it does, and a taken branch then costs a cycle more | a sync loop of 63 cycles instead of 62 in one new program, so it never found its position, while the same source was right in every program before. Solved without assembly: `#pragma align(sync_timer, 256)` in `cyc.h` |

The most useful feature to propose would be a timed block: no code moved in or out, and an error when it
does not take the stated number of cycles.

## Inline assembly used

None. (`grep -rn __asm calib lab` finds nothing.) Every future use gets a row here with its reason.
Oscar64's own start-up code is assembly, as in every program it builds.

## How the timing is expressed in C

- **Delays:** volatile reads from zero page (3 cycles) and from an absolute address (4).
- **A delay of 28 + t cycles:** seven reads `p_k[t]` whose base addresses end in `$FF - k`. Each takes one
  cycle more when the index crosses into the next page, that is, when t > k.
- **Finding the raster position without an interrupt:** sample `$D012` in a loop of 62 cycles. Each round
  samples one cycle earlier in the line, until the sample falls into the previous line's last cycle.
- **Bad lines:** start the `STA $D016` at cycle 10. The VIC stops it before its third cycle, and its write
  comes out at cycle 56.
