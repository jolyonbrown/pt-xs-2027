# The combination search

Plan, written before the run: [`docs/combination-plan.md`](../docs/combination-plan.md). Run on 2026-12-26. **All of it is x64sc 3.7.1 (E0); nothing has run on a
real C64.** This search was *not* blind: I had read the catalogue of known tricks and chose the scenes.

![Four results](../docs/img/combination.png)

## In short

1. **Nothing new.** Everything that happened follows from simple rules, and each rule has a source.
2. **The parts add up.** 71,516 combinations were tried and 44,732 fit. Where no border is open, not one pixel differs from the sum of its parts. Where a
   border is open, 26,743 combinations differ, and two rules explain every pixel of all of them.
3. **The limit is the CPU, not the picture.** 26,784 combinations do not fit, because sprites or a late bad line take the cycle a write needs.
4. **Both C blocks run in one frame of one C program**: 160 random settings, every pixel as predicted (`blocks/both.c`, `blocks/check_both.py`). No inline assembly
   beyond the one empty statement of the blocks.

## What fits

"Sprites" means sprites fetched in the very lines where the trick works. Elsewhere on the screen there is no limit.
Found by a scheduler that knows when the VIC stops the CPU; the largest set for each trick was run and traced (`combo/fits.py`, `combo/sideborder.py`).

| Trick | Most sprites | Which |
|---|---|---|
| linecrunch, any number of rows | 6 | not 1, and not 0 and 2 together |
| DMA delay, all 40 columns | 4 | 3-6 or 4-7 |
| DMA delay, some columns only | 6 | |
| partial row, any of columns 1-36 | 6 | 1-6; 0 with 3-7; 2-7 |
| dropped row | 6 | as linecrunch |
| side border, lines without a bad line | 8 | only with `DEC $D016`; 7 with `STA` |
| side border kept open through a bad line | 4 | 1-4, 2-5, 3-6 or 4-7; only with both values held in registers |

Sprites 4-7 fit with **every** block setting tried, at all three heights. Sprites 3-7 fit with 97% or more.

**Side borders beside the blocks.** Two sorts of line can never be open, because the CPU is stopped until cycle 55 and the write is due in 56:
the line of the DMA delay (0 of 1,440) and the first line of a partial row (0 of 9,732). Every partial row therefore leaves one line of border. Dropped rows leave none.

"Does not fit" means: not with `STA`, `STX`, `INC`, `DEC`, `ASL` and `LSR` as this scheduler uses them. It is not a proof.

## What does not add up

| Rule | Seen in | Verdict |
|---|---|---|
| **Dark lines.** `POSITION` hides its work in an invalid mode, which is black. In an open border the mode counts too: background and idle pattern turn black | every setting with POSITION and an open border | known: catalogue 1.11, 5.2; Bauer 3.7.3 |
| **Tail.** A row that starts in lines 244-247, or a partial row in 243, ends below the window. With the lower border open its last lines show | open lower border | known: catalogue 1.10 |

For the demo this means: with POSITION and open borders, either everything in lines 44 to 73 is black across the whole width, or something has to cover it.

## One extra write in a frame that already runs the blocks

100,685 runs, one write to `$D016`, `$D018`, `$DD00` or `$D021` in 8 scenes. 6,051 score in a scene and not on the ordinary screen. What they are:

- **`$D018`, `$DD00`.** A model with one rule predicts the picture: a row's characters are fetched once, from the screen in force at that moment, and a partial row
  fetches only its right part. All 8,311 different pictures (from
  59,788 runs) are exactly what it says, apart from the lines in which the register was written, which were left out.
- **`$D016`.** In every scene two write cycles score more than 14 pixels: 56, and 9 with the restore in 17. Both are the calibrated border effects. The rest is
  pieces of characters at the switch, 14 pixels at most. The one gain: on a partial row's first line the CPU is still free in cycle 17; on an ordinary bad line it is not.
- **`$D021`.** Nothing.

**A row made of two screens.** Change `$D018` before a partial row, and its left part stays from the old screen while its right part comes from the new one, with the
split at any of 36 columns, a different one in every row. It is the most useful thing in this part, and it is **known**: Bumbershoot Software's "Partial Badlines" (2015) combines the two
writes in the same way. We found no picture of many rows with moving splits in the sources read; that would be a use of a known trick, not a new one.

**A surprise that is only funny:** in VIC bank 3 the idle pattern is byte `$FFFF`, the high byte of the interrupt vector. The screen shows a piece of the program's address.

## Compared with what the sources say

| Claim | Source | Here |
|---|---|---|
| DMA delay and an open side border in one line: impossible | CSDB thread 175522 | agrees |
| Sprites beside a side border open through bad lines | four: CSDB thread 121048; six: an older article (CH6) | four fit, with the same `STY`/`STA` idea as the thread. No way found for five |
| All eight sprites with open side borders need a read-modify-write instruction | CSDB thread 116772 | agrees |

## What this did not test

- **A bank change of the character set in the middle of a row**: all four banks of the harness hold the same shapes, so `$DD00` could only show changes of the screen memory.
- Extra `$D011` writes, extra writes to sprite registers, bitmap and multicolour screens, effects that change from frame to frame.
- Memory faults of the DMA delay (VICE's emulation of them was off). Combinations do not remove that risk.
- Scenes, extra writes and layers were chosen with known tricks in mind. A stranger combination may have been left out for that reason.

## Can it be trusted?

- Before the run: 240 pictures equal to the C blocks' predictions; writes without effect score 0; a block write moved by one cycle does not.
- During it: every frame was traced. All 145,417 frames had every write in its planned cycle and were stable from frame to frame.
- After it: every combination with interaction was run a second time and gave the same picture.

Data: `combination-layers.csv.gz`, `combination-writes.csv.gz`, `combination-fits.csv`. Code: `combo/`.
