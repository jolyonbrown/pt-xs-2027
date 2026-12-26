# Level 1: one register write per frame

Every picture here is from x64sc 3.7.1 (PAL, 6569R3). Nothing has been run on hardware.
**E0** = it happens in x64sc. **E1** = it also follows from a rule in the hardware text (section given).

Compared with the known tricks on 2026-12-26: nothing is new, see `../docs/classification.md`.

## Result in short

| | |
|---|---|
| Candidates | 574,560 (190 register/value pairs x 63 cycles x 12 lines x 4 screens) |
| Cannot be realised (the CPU is stopped in that cycle) | 70,387 |
| Run | 504,173 |
| Failed the gate | 0 (jams 0, dependent on power-on memory 0) |
| Surprising (score > 0) | **216,335 = 42.9% of those run**; more than 512 pixels: 164,020 = 32.5% |
| Distinct pictures | 58,965, of which 48,977 surprising |
| Distinct coarse places of surprise (screen, register, 8x8 map) | 505 |
| Occupied archive cells | 38 of 768 |

**The surprise score is far too generous for `$D011`.** That register gives 83% of everything surprising. 120,337 of the 216,335 are
writes that clear DEN, most of them one behaviour (B8): the null model has no memory, so a window that stays open counts as
surprising down to its last line. The score was not changed after this was seen.

## Controls

| Control | Result |
|---|---|
| Calibration pictures, harness against the C programs | 126 of 126 identical; version with bad lines 0 pixels differ |
| CSEL sweep through the harness (two writes a line) | scores at cycles 11 (61,661) and 56 (36,296), nowhere else |
| Colour sweep through the harness | 0 at all 63 cycles, 47 distinct pictures |
| `$D020`/`$D021`, 5,304 positions over all lines and screens | score 0 everywhere, 2,810 distinct pictures |
| Writing the value that is already there, 23,934 writes | score 0 everywhere |
| Order: in sequence, shuffled, reversed next to 8 busy processes, 48 alone in fresh emulators | 1,099 candidates, 351 distinct pictures, 0 differ |
| Writes land where intended (VICE's trace) | 1,824 of 1,824, of which 168 candidates on lines where the CPU is stopped |
| Read-modify-write against STA in the same cycle | 318 pairs, 117 distinct pictures, 0 differ |
| Rerun from a machine with random power-on RAM | all 48,977 distinct surprising pictures and 8,000 other candidates, 0 differ |
| Positive control of that gate (screen moved to address 0) | 7,054 pixels depend on power-on RAM, so the test can fail |
| Generator, scorer, tables, saved states | SHA-256 unchanged after the run (`level1-freeze.txt`) |

**CSEL in level 1 itself.** Cycle 56 is there (B10). Cycle 11 is not, and cannot be: with CSEL=1 as base value one write cannot
make the beam miss both left comparisons (3.9). It needs a write and a restore in the same line, which is level 2. The proposal says to
stop if level 1 misses either; the sweep that does find both is the calibration sweep above. The proposal's test needs rewording.

## Behaviours

Chosen by hand after the run. Schedules are (screen, line, cycle, value); pictures in `sheets/described_1.png` under the same labels.
"Stolen" is the change in CPU cycles taken by the VIC per frame. E1 rests on reading the cited rule against the picture; the numbers were worked through by hand for B1, B5, B15 and B16 only.

| | Schedule | What the picture and the chip state show | Score | Stolen | Evidence |
|---|---|---|---|---|---|
| B1 | text, line 48, cycles 15-54, `$D011`=$18 | The whole text is shifted sideways, one character further for each later cycle, and wraps into the next row. VCBASE ends at 1000-(cycle-14) | 30,597-45,806 | -3 to -43 | E1: 3.7.2 rules 2-5, 3.5. 24 rows of 40 plus the 54-cycle characters counted in line 48 |
| B2 | text, line 48, cycles 58-62, same value | Normal rows, but the first row's place (lines 51-55) shows the idle pattern | 1,035 | -43 | E1: 3.7.2 rule 5, 3.7.1 |
| B3 | text, line 51, cycle 60, $1C | No surprising pixel, 43 more cycles taken. Example of 37,619 candidates that only change timing | 0 | +43 | E1: 3.5 |
| B4 | text, line 51, cycle 5, $1A | First row missing, idle pattern in its place | 1,446 | -43 | E1: 3.5, 3.7.1 |
| B5 | text, line 135, cycle 20, $1A | The current text row is started again; every later row is one lower and the last is lost (VCBASE 960) | 26,370 | 0 | E1: 3.7.2 rules 2 and 5 |
| B6 | text, line 135, cycle 14, $1F | The row goes on, but in the **three character columns after the write** its characters and colours are replaced by one fixed cell. The place moves one column per cycle (cycle 14: columns 0-2, cycle 20: 6-8, cycle 53: 39). Four idle lines follow | 1,542 | +40 | The late c-accesses and the idle lines: E1, 3.7.2 rules 3 and 5. **The three wrong columns: E0.** The bus take-over (2.4.3) also lasts three cycles, but the allowed text does not say what is read meanwhile |
| B7 | any screen, line 250, any cycle, RSEL cleared | The upper and lower borders are absent in the whole frame; the area shows the idle pattern | 35,840-36,160 | 0 | E1: 3.9 rules 2 and 4, neither bottom comparison is met; 3.7.3.9 |
| B8 | text, line 128, cycle 20, $0B | DEN is cleared and nothing happens: the text goes on to the end | 37,992 | 0 | E1: 3.10; 3.9 rules 2-5 |
| B9 | any screen, line 51, cycle 1 onwards, $13 | The window opens at line 51 although RSEL was cleared in cycle 1 | 948-1,280 | 0 | **E0, and different from the text as I read it**, see below |
| B10 | text, line 135, cycle 56, `$D016`=$00 | Both side borders absent for one line | 191 | 0 | E1: 3.9 rule 1 |
| B11 | text, line 250, cycle 56, `$D016`=$00 | As B10, and the open line continues into line 251 below the window | 495 | 0 | E1: 3.9 rules 1, 4, 6 |
| B12 | text, line 135, `$D018`=$74; line 132, `$DD00`=$04; cycle 5 | Until the next bad line the old character codes are drawn with the character shapes selected by the write | 558; 1,335 | 0 | E1: 3.7.2 rule 3 |
| B13 | text, line 135, cycle 20, `$D015`=$FF | Sprites switched on inside their area stay absent | 1,500 | 0 | E1: 3.8.1 rule 3 |
| B14 | text, line 128, cycle 56, `$D015`=$FF | Sprites switched on in cycle 55 of the line before them appear (score 4), in cycle 56 they are absent altogether | 2,052 | 0 | E1: 3.8.1 rule 3. A write lands in the second phase of its cycle, after the last check in the first phase of 56 |
| B15 | sprites, line 137, cycle 20, `$D017`=$FF | The sprites' remaining lines are drawn twice, so they end at line 161 instead of 149 | 2,602 | +165 | E1: 3.8.1 rules 1, 2, 7, 8 |
| B16 | sprites, line 128, cycle 56, `$D017`=$FF (DEC) | The first sprite line is drawn once, all others twice: the sprites end at line 169, against 170 when the write comes in cycle 55 | 909 | +254 | E1: 3.8.1 rules 1, 2, 3, 7; the write misses the inversion in cycle 55 and the check in 56 |
| B17 | sprites, line 135, cycle 20, `$D001`=149 | Sprite 0 goes on at its old place, then is drawn a second time in lines 150-170 | 143 | +105 | E1: 3.8.1 rules 3-8. The value 149 was chosen beforehand because of rule 3 |
| B18 | sprites, line 132, cycle 24, `$D01D`=$FF | One line of one sprite is wide only from the write on | 28 | 0 | E1 in outline: 3.8.1 rule 6 |
| B19 | text, line 130, cycle 36, `$D016`=$17 | A few pixels are wrong at the write itself, at most 11 | 11 | 0 | E0 |

**B9 in detail.** Rules 3 and 5 of 3.9 put the vertical comparison at cycle 63 and at the left comparison (after cycle 16). With RSEL
cleared in cycles 1 to 12 of line 51, line 51 should no longer match and the window should open at line 55. It opens at 51. The other end agrees with
this: RSEL cleared in cycle 63 of line 250 removes the lower border, cleared in cycle 1 of line 251 it does not. So x64sc acts as if
the comparison were made at the very start of the line. Either the emulator or my reading of the text is off. This is
the most useful single test for real hardware that level 1 produced.

**Special case.** On the screen without bad lines (DEN clear until line 49) one `$D011` write with DEN set in line 48 brings back the
bad lines of the whole frame: +1,030 to +1,075 stolen cycles (archive pictures A6, A13, A22). E1: 3.5, 3.10.

**No surprise at all:** lines 0 and 251 for every register; `$D01B` everywhere; `$D016` in cycles 1-16 and 57-63.

## Added after level 1: some pixels belong to our program, not to the write

Found while level 2 was being prepared; the level 1 files are unchanged. If a `$D011` write starts a bad line in the middle of a line, the next three
characters take their colour from the **low four bits of the opcode that follows the write**. In level 1 that was always
`LDX abs` ($AE), so colour 14. This is where the fixed cell in B6 comes from.

- **Evidence:** E0 and E1. `calib/check_opcode_colour.py` shows it in C, without the search code: 48 pixels, at write cycles 27, 33 and 40. The rule is in
  Bauer 3.14.6, a section the search agent was not given, so its table above says E0 only. **This is known behaviour.**
- **Effect on level 1:** the search agent compared 161,202 rows with frames whose next opcode was `LDA abs` ($AD). 1,278 of them get another score.
  The counts below therefore hold for our program, and are not exact for the write alone.

## Gate

- CPU jam: 0. Runs that never finished: 0. Pictures that differ between two successive frames: 0, so no periods to search for.
- Power-on memory: 0. This gate can hardly reject anything in level 1, since the harness fills all RAM that one write can make the VIC read.
- 17 candidates carry the status `late`. They are a **measuring error of the harness**, not failures. It reads the line's low byte
  and bit 8 with separate instructions; when the two reads fall on either side of line 255/256 it sees 511. All 17 are `$D015`=$FF on the
  screen without bad lines (line 48 cycles 57-63, line 51 cycles 14-23), all score 0, and they are counted as run.

## Deviations from the proposal

1. The fingerprint holds the extra stolen cycles per frame and a hash of the timer log, not the stolen cycles of each line, and not how far
   each picture line moved.
2. The row counters and border states are recorded at one point (line 300), not over time. The idle/display flag was not found in the snapshot.
3. The two frames are compared for steadiness; the search for longer periods never had to run.
4. Line classes 130 to 149 lie inside the sprites, so on the sprite screen they combine two kinds of CPU stops. "Last line of a text row" is line 250.
5. Values 137 and 149 of `$D001` were chosen from an expectation (3.8.1 rule 3), logged before the run.
6. The emulator is put back with a snapshot before each candidate. The harness also passes the order test without that.
7. The surprise score ignores surprises of the timing alone (B3); they are listed separately in the column `stolen`.

## Files

`level1.csv.gz` one row per candidate; `level1-space.md` exact lists and rules, written before the run; `level1-freeze.txt` hashes;
`level1-gate.json`; `level1-archive.csv` and `level1-kinds.csv` the candidates on the sheets; `sheets/archive_*.png` one picture per occupied archive
cell (38), `sheets/kinds_*.png` different places of surprise per register and screen (77), `sheets/described_1.png` the table above (24). All 139
were run again for the sheets and have the same hash and score as in the run. In each tile the cross marks the write, the small map the surprising pixels.

# Counts

## Totals

- candidates 574,560; unrealisable 70,387; run 504,173; status {'ok': 504156, 'late': 17}
- score > 0: 216,335 (42.9% of those run)
- distinct pictures 58,965; with score > 0 48,977; distinct coarse maps (screen, register, map) 505
- control, value already there: 23,934 writes, 0 with a score, 5 distinct pictures (4 base screens)
- pictures that differ between the two captured frames: 0
- extra stolen cycles different from 0: 81,743, of these without a surprise 37,619

## By register

| Register | candidates | unrealisable | run | score > 0 | share of run | score > 512 | distinct pictures | distinct, score > 0 |
|---|---|---|---|---|---|---|---|---|
| $D011 | 387,072 | 47,561 | 339,511 | 178,823 | 52.7% | 159,721 | 25,888 | 25,765 |
| $D016 | 96,768 | 11,864 | 84,904 | 26,351 | 31.0% | 0 | 29,653 | 22,103 |
| $D018 | 24,192 | 2,954 | 21,238 | 4,870 | 22.9% | 1,662 | 1,710 | 67 |
| $DD00 | 12,096 | 1,466 | 10,630 | 3,642 | 34.3% | 1,335 | 1,202 | 822 |
| $D015 | 6,048 | 722 | 5,326 | 1,263 | 23.7% | 1,067 | 9 | 7 |
| $D017 | 6,048 | 722 | 5,326 | 235 | 4.4% | 235 | 14 | 10 |
| $D01B | 6,048 | 722 | 5,326 | 0 | 0.0% | 0 | 136 | 0 |
| $D01C | 6,048 | 722 | 5,326 | 27 | 0.5% | 0 | 161 | 27 |
| $D01D | 6,048 | 722 | 5,326 | 180 | 3.4% | 0 | 167 | 158 |
| $D000 | 12,096 | 1,466 | 10,630 | 38 | 0.4% | 0 | 53 | 26 |
| $D001 | 12,096 | 1,466 | 10,630 | 906 | 8.5% | 0 | 13 | 6 |

## By line class

| Line | candidates | unrealisable | run | score > 0 | share of run | score > 512 | distinct pictures | distinct, score > 0 |
|---|---|---|---|---|---|---|---|---|
| 0 line 0 | 47,880 | 0 | 47,880 | 0 | 0.0% | 0 | 285 | 0 |
| 48 line $30 | 47,880 | 0 | 47,880 | 1,144 | 2.4% | 1,027 | 1,005 | 720 |
| 51 top comparison line | 47,880 | 24,431 | 23,449 | 14,035 | 59.9% | 12,943 | 1,427 | 1,035 |
| 128 sprite start | 47,880 | 1,493 | 46,387 | 28,073 | 60.5% | 21,678 | 8,826 | 7,808 |
| 130 before a bad line | 47,880 | 3,583 | 44,297 | 27,025 | 61.0% | 20,267 | 8,794 | 7,837 |
| 131 bad line | 47,880 | 28,041 | 19,839 | 9,242 | 46.6% | 8,156 | 1,295 | 950 |
| 132 after a bad line | 47,880 | 3,583 | 44,297 | 26,597 | 60.0% | 20,773 | 8,725 | 7,373 |
| 135 mid-row | 47,880 | 3,583 | 44,297 | 26,507 | 59.8% | 21,203 | 8,660 | 7,150 |
| 137 inside a sprite | 47,880 | 3,583 | 44,297 | 26,781 | 60.5% | 20,391 | 8,715 | 7,336 |
| 149 sprite end | 47,880 | 2,090 | 45,790 | 26,508 | 57.9% | 21,454 | 7,690 | 5,536 |
| 250 last line of a text row | 47,880 | 0 | 47,880 | 30,423 | 63.5% | 16,128 | 4,529 | 3,560 |
| 251 bottom comparison line | 47,880 | 0 | 47,880 | 0 | 0.0% | 0 | 4 | 0 |

## By screen

| Screen | candidates | unrealisable | run | score > 0 | share of run | score > 512 | distinct pictures | distinct, score > 0 |
|---|---|---|---|---|---|---|---|---|
| text | 143,640 | 16,286 | 127,354 | 61,510 | 48.3% | 47,726 | 18,172 | 15,324 |
| mcbitmap | 143,640 | 16,290 | 127,350 | 56,044 | 44.0% | 42,470 | 15,641 | 13,301 |
| sprites | 143,640 | 37,811 | 105,829 | 49,678 | 46.9% | 34,917 | 18,077 | 14,613 |
| nobadlines | 143,640 | 0 | 143,640 | 49,103 | 34.2% | 38,907 | 7,404 | 6,013 |

## By register and screen: candidates with score > 0

| Register | text | mcbitmap | sprites | nobadlines |
|---|---|---|---|---|
| $D000 | 0 | 0 | 38 | 0 |
| $D001 | 0 | 0 | 906 | 0 |
| $D011 | 52,222 | 45,828 | 40,397 | 40,376 |
| $D015 | 333 | 333 | 222 | 375 |
| $D016 | 5,911 | 6,810 | 5,278 | 8,352 |
| $D017 | 0 | 0 | 235 | 0 |
| $D018 | 1,743 | 1,756 | 1,371 | 0 |
| $D01C | 0 | 0 | 27 | 0 |
| $D01D | 0 | 0 | 180 | 0 |
| $DD00 | 1,301 | 1,317 | 1,024 | 0 |

## By cycle: candidates with score > 0, and share of those run

`$D011` apart, because it hides everything else.

| Cycle | run | $D011 | share | $D016 | $D018 | $DD00 | $D015 | $D017 | $D01B | $D01C | $D01D | $D000 | $D001 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 2 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 3 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 4 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 5 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 6 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 7 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 8 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 9 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 10 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 11 | 5,376 | 2,790 | 51.9% | 0 | 64 | 48 | 18 | 0 | 0 | 0 | 0 | 0 | 1 |
| 12 | 6,144 | 3,478 | 56.6% | 0 | 88 | 63 | 24 | 6 | 0 | 0 | 0 | 0 | 25 |
| 13 | 5,406 | 2,858 | 52.9% | 0 | 84 | 63 | 24 | 6 | 0 | 0 | 0 | 0 | 23 |
| 14 | 5,376 | 2,830 | 52.6% | 0 | 84 | 63 | 21 | 5 | 0 | 0 | 0 | 0 | 21 |
| 15 | 5,376 | 2,842 | 52.9% | 0 | 84 | 63 | 21 | 5 | 0 | 0 | 0 | 0 | 21 |
| 16 | 5,376 | 2,884 | 53.6% | 0 | 84 | 63 | 21 | 5 | 0 | 0 | 0 | 0 | 21 |
| 17 | 5,376 | 2,882 | 53.6% | 724 | 84 | 63 | 21 | 5 | 0 | 0 | 0 | 0 | 21 |
| 18 | 5,376 | 2,884 | 53.6% | 630 | 84 | 63 | 21 | 5 | 0 | 0 | 0 | 10 | 21 |
| 19 | 5,376 | 2,882 | 53.6% | 714 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 20 | 21 |
| 20 | 5,376 | 2,884 | 53.6% | 692 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 8 | 19 |
| 21 | 5,376 | 2,880 | 53.6% | 760 | 84 | 63 | 21 | 5 | 0 | 3 | 5 | 0 | 19 |
| 22 | 5,376 | 2,877 | 53.5% | 728 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 23 | 5,376 | 2,883 | 53.6% | 730 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 24 | 5,376 | 2,882 | 53.6% | 656 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 25 | 5,376 | 2,880 | 53.6% | 754 | 84 | 63 | 21 | 5 | 0 | 4 | 5 | 0 | 19 |
| 26 | 5,376 | 2,882 | 53.6% | 732 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 27 | 5,376 | 2,884 | 53.6% | 596 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 28 | 5,376 | 2,880 | 53.6% | 712 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 29 | 5,376 | 2,882 | 53.6% | 636 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 30 | 5,376 | 2,876 | 53.5% | 728 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 31 | 5,376 | 2,872 | 53.4% | 676 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 32 | 5,376 | 2,876 | 53.5% | 700 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 33 | 5,376 | 2,874 | 53.5% | 608 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 34 | 5,376 | 2,884 | 53.6% | 674 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 35 | 5,376 | 2,878 | 53.5% | 802 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 36 | 5,376 | 2,880 | 53.6% | 646 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 37 | 5,376 | 2,877 | 53.5% | 706 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 38 | 5,376 | 2,883 | 53.6% | 646 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 39 | 5,376 | 2,880 | 53.6% | 652 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 40 | 5,376 | 2,878 | 53.5% | 630 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 41 | 5,376 | 2,882 | 53.6% | 680 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 42 | 5,376 | 2,876 | 53.5% | 672 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 43 | 5,376 | 2,874 | 53.5% | 604 | 84 | 63 | 21 | 5 | 0 | 4 | 5 | 0 | 19 |
| 44 | 5,376 | 2,885 | 53.7% | 598 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 45 | 5,376 | 2,885 | 53.7% | 634 | 84 | 63 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 46 | 5,376 | 2,881 | 53.6% | 634 | 84 | 63 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 47 | 5,376 | 2,881 | 53.6% | 628 | 83 | 61 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 48 | 5,376 | 2,877 | 53.5% | 684 | 83 | 61 | 21 | 5 | 0 | 3 | 5 | 0 | 19 |
| 49 | 5,376 | 2,881 | 53.6% | 630 | 83 | 61 | 21 | 5 | 0 | 0 | 5 | 0 | 19 |
| 50 | 5,376 | 2,881 | 53.6% | 606 | 83 | 59 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 51 | 5,376 | 2,875 | 53.5% | 646 | 80 | 59 | 21 | 5 | 0 | 1 | 5 | 0 | 19 |
| 52 | 5,376 | 2,883 | 53.6% | 652 | 80 | 57 | 17 | 5 | 0 | 0 | 5 | 0 | 19 |
| 53 | 5,376 | 2,883 | 53.6% | 710 | 80 | 57 | 17 | 5 | 0 | 0 | 5 | 0 | 19 |
| 54 | 5,376 | 2,871 | 53.4% | 630 | 78 | 57 | 17 | 5 | 0 | 0 | 5 | 0 | 19 |
| 55 | 5,376 | 2,761 | 51.4% | 216 | 60 | 45 | 20 | 5 | 0 | 0 | 0 | 0 | 22 |
| 56 | 5,401 | 2,747 | 50.9% | 595 | 64 | 56 | 22 | 6 | 0 | 0 | 0 | 0 | 13 |
| 57 | 5,376 | 2,614 | 48.6% | 0 | 64 | 48 | 18 | 1 | 0 | 0 | 0 | 0 | 3 |
| 58 | 5,376 | 2,614 | 48.6% | 0 | 64 | 48 | 18 | 1 | 0 | 0 | 0 | 0 | 3 |
| 59 | 5,376 | 2,614 | 48.6% | 0 | 64 | 48 | 18 | 1 | 0 | 0 | 0 | 0 | 3 |
| 60 | 5,376 | 2,614 | 48.6% | 0 | 64 | 48 | 18 | 1 | 0 | 0 | 0 | 0 | 3 |
| 61 | 5,376 | 2,614 | 48.6% | 0 | 64 | 48 | 18 | 1 | 0 | 0 | 0 | 0 | 3 |
| 62 | 5,376 | 2,614 | 48.6% | 0 | 64 | 48 | 18 | 1 | 0 | 0 | 0 | 0 | 3 |
| 63 | 5,376 | 2,614 | 48.6% | 0 | 64 | 48 | 18 | 1 | 0 | 0 | 0 | 0 | 3 |

## Size of the surprise

| Pixels | $D011 | $D016 | $D018 | $DD00 | $D015 | $D017 | $D01C | $D01D | $D000 | $D001 | all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1-8 | 2,231 | 25,630 | 93 | 78 | 7 | 0 | 27 | 73 | 37 | 5 | 28,181 |
| 9-64 | 2,402 | 226 | 362 | 367 | 91 | 0 | 0 | 107 | 1 | 147 | 3,703 |
| 65-512 | 14,469 | 495 | 2,753 | 1,862 | 98 | 0 | 0 | 0 | 0 | 754 | 20,431 |
| 513-2048 | 18,936 | 0 | 1,662 | 1,335 | 1,020 | 48 | 0 | 0 | 0 | 0 | 23,001 |
| 2049-8192 | 163 | 0 | 0 | 0 | 47 | 187 | 0 | 0 | 0 | 0 | 397 |
| 20481-40960 | 130,807 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 130,807 |
| over 40960 | 9,815 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 9,815 |

## $D011 by the bits that change

| Bits changed | run | score > 0 | share | score > 512 |
|---|---|---|---|---|
| nothing | 2,652 | 0 | 0.0% | 0 |
| mode | 7,956 | 1,056 | 13.3% | 0 |
| RSEL | 2,652 | 375 | 14.1% | 375 |
| mode+RSEL | 7,956 | 2,105 | 26.5% | 1,125 |
| mode+YSCROLL | 55,694 | 14,991 | 26.9% | 10,887 |
| mode+RSEL+YSCROLL | 55,714 | 20,302 | 36.4% | 18,155 |
| YSCROLL | 18,586 | 9,134 | 49.1% | 6,687 |
| RSEL+YSCROLL | 18,564 | 10,211 | 55.0% | 8,923 |
| DEN | 2,652 | 1,860 | 70.1% | 1,644 |
| mode+DEN | 7,956 | 5,597 | 70.3% | 4,932 |
| DEN+YSCROLL | 18,573 | 13,081 | 70.4% | 11,566 |
| mode+DEN+YSCROLL | 55,692 | 39,283 | 70.5% | 34,623 |
| mode+DEN+RSEL | 7,956 | 5,688 | 71.5% | 5,688 |
| DEN+RSEL | 2,652 | 1,896 | 71.5% | 1,896 |
| mode+DEN+RSEL+YSCROLL | 55,692 | 39,920 | 71.7% | 39,904 |
| DEN+RSEL+YSCROLL | 18,564 | 13,324 | 71.8% | 13,316 |

## Archive

38 of 768 cells are occupied (8 sizes x 4 shares outside the window x 8 levels of extra stolen cycles x steady or not).

