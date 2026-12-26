# What the search found, compared with the known tricks

Written 2026-12-26, after levels 1 and 2 were frozen and the picks were made (P1, P4 and P8, proposed by Claude, confirmed by Jolyon).
Only then was the catalogue opened. **A search agent that has to stay blind must not read this file.**

**Result: nothing here is new.** Every behaviour we described is a known trick, a small variation of one, or a known detail of the chip.
All evidence is from x64sc 3.7.1; nothing has run on a real C64. "Known" means that a source we read describes it.

## The three picks

| | Verdict | What it is | Closest source |
|---|---|---|---|
| P1 | **Known** | DMA delay, also called VSP or HSP: a bad line that starts in cycles 15-53 while the VIC is idle | Bauer 3.14.6; Codebase64 |
| P4 | **Variation** | "Partial rescan": a bad line that starts late while a row is being displayed. The columns to the left keep the old row. New to us is only how the display is switched on, by a write in cycles 58-62 of the line before; we did not find that schedule in the sources checked | Bumbershoot Software, "Partial Badlines" (2015) |
| P8 | **Known** | Linecrunch, done once | Codebase64 "Linecrunch"; VICE test `fldscroll` |

**P1 can crash a real C64.** On some machines it corrupts memory (Linus Åkesson, "Safe VSP"). VICE leaves that out by default. With it switched on
(`calib/check_vsp_bug.py`, 100 frames, 8 random seeds):

| | Runs with damaged memory |
|---|---|
| normal picture, P3, P4, P8 | 0 of 8 each |
| P1 | 5 of 8, four of them crashed |
| P2 | 4 of 8, one of them crashed |

So P4 and P8 are safe *in VICE's model of the fault*. That is not a test on hardware. P1 needs one of the published workarounds, or testing on every machine it
is meant to run on.

**Later the same day:** the workaround is built in and tested in VICE's model (`blocks/check_channels.py`, eight emulated machines). The fault depends on which bits of YSCROLL
the triggering write changes, the "channel" of Akesson's VSP Lab. With a safe channel 0 of 25 runs were damaged, with an unsafe one 31 of 31. Which channels are safe has to be found out
on each real machine, and VICE's model also has machines with hardly any (one of the eight had only one).

**The combination search** (`results/combination-summary.md`) found nothing new either. P4 with a `$D018` write before it gives rows made of two screens; that is known too
(Bumbershoot, same article).

## Everything else

Numbers in the last column are catalogue entries (branch `catalogue`, not published).

| Found | Verdict | Known as | Entry |
|---|---|---|---|
| B1, P2 | known | DMA delay, triggered in line 48 | 2.8 |
| B1 at cycle 14 | known | DMA delay with offset 0, "false linecrunch" | 2.16 |
| B2, B4, P3 | known | linecrunch at the first row | 2.6 |
| B3 | known | an extra bad line, no visible effect | 2.3 |
| B5, P5, P6 | known | a row restarted before it is finished | 2.18 |
| B6 | known | partial rescan with the three FLI bug columns | 2.9, 6.7 |
| P7 | known | repeated text line | 2.7 |
| B7, P9 | known | open upper and lower border, idle pattern visible | 1.1, 6.1 |
| B8 | known | DEN cleared after line 48 does nothing in that frame | 5.10 |
| B10, B11, P10 | known | open side border | 1.2, 1.5 |
| P13 | known | window never opens, whole screen in border colour | 1.7 |
| P14 | known | one line in border colour, write in cycle 17 | 1.3 |
| B12 | known | character set or bank changed inside a row | 5.1, 7.6 |
| B13, B14, B17 | known | when sprites are switched on; the same sprite used twice | 4.1, 4.2 |
| B15, P11 from r=16 | known | sprite expansion and stretching | 4.6 |
| P11 at r=15 | known | sprite crunch. Our two counter values (21 stays 21, 42 becomes 45) are what the VICE team's formula gives | 4.7 |
| B16 | known area, exact case not found | `$D017` written near cycle 56 | 4.22 |
| B18, P12, B19 | known | registers changed in the middle of a sprite or character | 4.16, 3.8 |
| B9 | chip detail, not an effect | see below | - |

**B9**, the vertical border comparison at the start of a line, still differs from Bauer's text, also in the 2024 revision. VICE has a test program for exactly this
moment (`testprogs/VICII/border/vborder`), so its authors have looked at this moment closely. We found no text that describes it. It remains worth checking on hardware.

## Did the search find what it should have?

Counted: catalogue entries that one write, or a write and its restore, can produce with our registers, values, lines and screens, and that x64sc shows. Which entries belong here is my
judgement, made afterwards.

| | Entries | Number |
|---|---|---|
| **Found** | 1.1, 1.2, 1.3, 1.6, 1.7, 2.1, 2.3, 2.6, 2.7, 2.8, 2.9, 2.16, 2.18, 2.19, 3.8, 4.1, 4.2, 4.6, 4.7, 4.16, 5.1, 5.10, 6.1, 6.7, 7.3, 7.6 | **26 of 32** |
| In the data, but the score cannot see them | 1.4, 4.5, 4.14, 5.2, 5.5 | 5 |
| Not seen | 2.10 | 1 |
| Not judged | 4.22, 5.4, 7.4, 11.4 | (4) |

- **The blind spot is real.** Borders of unequal width (1.4) score exactly 0, because each edge looks like an ordinary picture. A skipped sprite line
  (4.14) scores at most 9 pixels. For 4.5, 5.2 and 5.5 this follows from the definition of the score; I did not check them one by one.
- **Found is not the same as noticed.** The side border opened on a bad line (1.6: line 51, cycle 56, score 191) and the row delayed as a whole (2.1) were in the data with a score,
  and nobody picked them out before the catalogue was opened. Sprite crunch was reported as a contradiction, not as an effect.
- The search agent was kept from the sources, but the model behind it may have seen them in training. The exhaustive levels do not depend on that; the descriptions might.

## Corrections to the catalogue that our data give

1. **The cycles of VICE's `fldscroll` test.** It prints a number per write position, and the catalogue had to guess which cycle that is. Printed value = cycle + 33 (modulo
   63) fits our data in every window we can compare: 12-14 one to three wrong characters at the left, 15-54 sideways shift, 55-57 repeated line, 58-62 linecrunch, 63-8 delayed rows. The catalogue's guess was 3 too high.
2. **Linecrunch has two forms.** The catalogue gives Bauer's (take the bad line back before cycle 14). The Codebase64 routine and `fldscroll` use the other: one write in cycles 58-62, no characters read at all.
   It is the one that frees 43 cycles.
3. **Whole window closed (1.7):** in x64sc the write works from line 51 cycle 63 on, not only in lines 52-54.

## Not done

- Pictures were not compared with VICE's reference images, and nobody from the scene has been asked. Both were planned before calling anything new. Nothing is
  called new, but "not found" for P4's exact schedule rests on the sources we read only.
- The catalogue is thin on several timed writes in one line, video-only material and German sources.
