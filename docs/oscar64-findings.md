# What Oscar64 could and could not do for cycle-exact C

Compilers compared: the release v1.32.273 (`oscar64-plain`), the NetHack port's patched build
(`oscar64`, 132 commits on that release since 2026-12-25, 133 since 2027-01-01; the one we use), and upstream `main` at 767a772
(2026-12-24, built that day). Repros: `findings/*.c`. Status of all of them: `findings/check.py`.

## Verdict so far

Both calibrations are plain C with **no inline assembly**: a stable raster interrupt and side borders open
over 200 lines, including across bad lines. So are the building blocks (`lab/include/blocks.h`), except for one empty
`__asm` that holds no instruction (F9). C was enough, but it was not *safe*: every step had to be
checked in the listing and the trace, because the compiler broke the timing without any warning.

## Compiler defects

| | What happens | Release | Our build | Upstream main | Workaround |
|---|---|---|---|---|---|
| F1 | A volatile read whose value is not used is deleted: `(void)*p;`, `*p;`, `s.a;` | all three | all three | `*p;` and `s.a;` still deleted, `(void)*p;` fixed | read into an unused local: `READ()` in `cyc.h` |
| F2 | `__hwinterrupt` saves Y when the handler uses X and the reverse, destroying the interrupted program's register | wrong | fixed (commit 132) | fixed | for the release: use both registers in the handler; `lab/run.py` refuses any listing with the fault |
| F3 | One of several indexed volatile reads through two live indices disappears | lost | lost | fixed | read the listing |
| F3, second form | Four volatile reads through **one** index: the two in the middle disappear, if the index came from an ordinary variable (`findings/f3b_lost_reads_one_index.c`) | lost | lost | fixed | declare the variables volatile |
| F11 | In an `__asm` block, `jmp label` (or `jsr`) goes to a global **function** of the same name if a file compiled earlier defines one. No message (`findings/f11_label_taken_by_function_*.c`) | wrong; a branch to that label in the same block goes wrong too | wrong; branches are right | wrong and silent for a `jmp` alone; an error (3027) if the block also branches to the label | give labels a prefix no function has |
| F12 | Two volatile writes come out in the wrong order: `y = p; a = q; $D016 = a; $D011 = y;` writes `$D011` first (`findings/f12_volatile_writes_swapped.c`) | swapped | swapped | right | use the value as an index before the write, `KEEP()` in `frame/full.c`, which holds it in X or Y; and check the trace |
| F14 | **A `char` index does not wrap.** In a loop, `w += 7; x = table[w];` becomes `LDA table+7,x`: for w above 248 it reads behind the table (`findings/f14_char_index_does_not_wrap.c`). At `-O2`; `-O1` is right | wrong | wrong | right | read first, then add |
| F15 | A volatile variable **with an initial value** that the program itself never writes is read as a constant; without one it is read (condition found by the NetHack session) (`findings/f15_volatile_never_written.c`) | constant | constant | read | write it once |
| F16 | **A branch on a carry that a loop has changed** (found by the NetHack session). At `-Os`, a `switch` case that ends in a loop (`CPY #imm`, `BNE`) can rejoin the common code with a `BCC`, as if the carry were still clear. It is always set there, so the case runs into the next one. Only at `-Os`; `-O0` to `-O3` are right. We build at `-O2`, and `findings/carry_scan.py` finds the shape in none of our programs | wrong | fixed (commit 133) | wrong (c592e662, tested by the NetHack session) | for the release: do not use `-Os`, or scan every build |

**F14 is the dangerous one**: ordinary code, no message, and right until the index wraps. Here it put a wrong address into the jump to the next row after 20 pictures, and the C64 crashed. F12 matters to everybody who writes to
hardware registers. All three were found while writing `frame/full.c` on 2026-12-27.

**Which upstream commits fix them.** Found by building the commit before and the commit itself, on 2026-12-27, not from the titles:

| | Fixed by | On our build |
|---|---|---|
| F3 (both forms), F12 | `75837e1` (2026-09-25) | applies, apart from a debug line |
| F15 | `ea7248b` (2026-09-25) | applies, apart from a debug line |
| F14 | `bb28015` with `9f534c1`, which makes it compile on Linux (2026-10-10) | **does not apply:** about 900 lines that build on other upstream changes |

In a scratch copy of our build with the first two, F3, F12 and F15 are right and F14 is still wrong. That copy has not been through Oscar64's own tests, and the shared compiler is unchanged.

**F11** was found by the NetHack session (its row 134, repro r125) and reproduced here on 2026-12-26. Nothing in this repository is affected: the only `__asm`
is the empty one of F9. If the function is declared or defined earlier in the *same* file, all three compilers report a duplicate label (3023) instead.

**F2, cause:** `CollectZeroPageSet()` is declared with `(..., xreg, yreg, ...)` and the interrupt code
passes `(..., yreg, xreg, ...)`. Swapping them back in a scratch build gave the right code for the repro.

**F16, cause** (found by the NetHack session; the condition and the `-Os` gate checked in the source here): `NativeCodeBasicBlock::BlockSizeCopyReduction()`
turns a run of stores into a loop, but records the changed carry only if the loop is the last thing in its block. With one more instruction behind it, the
old "carry is clear" stays, and the closing jump is written as a `BCC`. The function only does this at `-Os`. That session's fix of 9 lines
is in our build since 2027-01-01 (commit 133, approved by Jolyon). Here the test program is right with it at `-Os`, and our own programs come out byte for byte the same as before.

**Candidates for upstream:** what is left of F1, F11, and F16. F2, F3, F12, F14 and F15 are fixed there already. In our own
build F2 was backported on 2026-12-25 with Jolyon's approval. The programs here keep using both registers, so that
they also come out right with the release. One shared compiler, not a separate one for the demo.
Nothing has been sent, in line with the standing decision to hold upstream contributions.

The NetHack port tracks F1, F2 and F3 as compat rows 129 to 131 (repros r119 to r121, and r124 for the second form of F3). It reports that the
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
| F9 | **A counting loop as a delay.** `do { } while (--k);` has no effect, so it is deleted, as C allows. It is the only way to 5 cycles a round | one empty `__asm volatile { }` in the loop, which leaves exactly `DEY`, `BNE` |
| F13 | **Calling one of several functions from an interrupt.** A call through a pointer is refused in a function that an interrupt calls (error 3035), all three compilers; in the interrupt itself it works, with a warning, and takes 29 cycles | none in the end: a `JMP` kept in a `char` array and called as a function, `((Fn)hop)()`, takes 15. Nobody saves the zero page for the target, so `units.py` checks that none is used |
| F10 | **How long the interrupt entry takes.** The handler saves only what it uses, sometimes a zero-page byte too (6 cycles more), and that can change with any edit | the correction constant was wrong by 6 in one block, and swapped between two after an edit. `lab/run.py` now reads it from the listing and sets it (`STABILISE(ENTRY)`) |

F8 is now also checked: `lab/run.py` refuses a program with a page-crossing branch in an interrupt handler or in a function it calls.

The most useful feature to propose would be a timed block: no code moved in or out, and an error when it
does not take the stated number of cycles.

## Inline assembly used

| Where | What | Why |
|---|---|---|
| `ROUNDS` in `lab/include/blocks.h` | `__asm volatile { }`, no instruction | Keeps a 5-cycle delay loop from being deleted (F9). A volatile read in its place would make the round 8 or 9 cycles, too coarse to reach every cycle |

Nothing else (`grep -rn __asm calib lab blocks`). Every future use gets a row here with its reason.
Oscar64's own start-up code is assembly, as in every program it builds.

## How the timing is expressed in C

- **Delays:** volatile reads from zero page (3 cycles) and from an absolute address (4).
- **A delay of 28 + t cycles:** seven reads `p_k[t]` whose base addresses end in `$FF - k`. Each takes one
  cycle more when the index crosses into the next page, that is, when t > k.
- **A delay chosen at run time, to the cycle:** many tricks need two writes, the first anywhere in 5 cycles, the second exact. A slide of 0-4
  cycles before the first and a 5-cycle loop between them reach every cycle.
- **Finding the raster position without an interrupt:** sample `$D012` in a loop of 62 cycles. Each round
  samples one cycle earlier in the line, until the sample falls into the previous line's last cycle.
- **Bad lines:** start the `STA $D016` at cycle 10. The VIC stops it before its third cycle, and its write
  comes out at cycle 56.
