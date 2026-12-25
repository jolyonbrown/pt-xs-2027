# Level 2: a write and its restore

Every picture here is from x64sc 3.7.1 (PAL, 6569R3). Nothing has been run on hardware.
**E0** = it happens in x64sc. **E1** = it also follows from a rule in the hardware text (section given).
The exact space and all definitions, written before the run: `level2-space.md`. Diary, dead ends included: `../SEARCHLOG.md`, entries 12-23.

## Added after the import: checks and corrections by the coordinating session

- **Recount** from the raw rows with a separate script: the same totals, classes and picture count.
- **Repeated in C**, without the search code (`calib/check_two_writes.py`, 12 predictions, all hold): P1 for all 39 restore cycles, P3, P8 and P13.
- **P13 is not limited to one cycle.** Cycle 63 of line 51 was the last position the search tried. By 3.9 rule 3, any change from RSEL=0 to 1
  after the comparison in line 51 and before the one in line 55 misses both. Confirmed in C: closed for line 51 cycle 63, line 52 cycle 1 and line 54 cycle 30;
  open for line 51 cycle 62 and line 56 cycle 1.
- **P11, restore in cycle 15:** both counter values (21 stays 21, 42 goes on to 45) fit a formula for this case that I remember,
  `((a & b) & $2A) | ((a | b) & $15)`, with a = MCBASE and b = MC. So it is probably documented; a source still has to be found.
- **None of this is classified yet** as known, a variation or new. "E1" means that the documented rules give it, not that anyone has used it.
- The raw rows (49 MB) are not in the repository. Their hashes are in `level2-raw-sha256.txt`. The scripts can make them again.

## Result in short

| | |
|---|---|
| Candidates | 3,782,016 (134 register/value pairs x 14 gaps x 63 cycles x 8 line patterns x 4 screens) |
| Cannot be realised | 676,813 (the CPU is stopped: 643,045; A would come again too early: 33,768) |
| Run | 3,105,203; jams 0, failures 0 |
| Reference frames of the single writes | 1,198,496 planned, 1,084,902 made before the run, 12,124 added after it (below) |
| Distinct pictures | 230,455 |
| Interaction > 0 (**only the pair**) | **286,200 = 9.2%** of those run; more than 512 pixels: 76,033 |
| Of these `$D011` | 284,761 = 99.5% |

| Class | As frozen | With the added reference frames |
|---|---|---|
| 0: explained by the static frames | 1,903,218 | 1,903,218 |
| 1: explained by A left | 618,219 | 618,219 |
| 2: explained by the restore alone | 289,956 | 297,566 |
| 3: only by the pair | 293,810 | 286,200 |

**Why two columns.** With YSCROLL=4 held, the line in which my interrupt starts is a bad line. My search for the right delay then failed for 15,258
restore-alone frames that the CPU can do, and 54,412 rows had to be compared without them. I noticed this after the run. The frozen rows were not touched; 12,124 of the 13,738 missing frames that these
rows need were made afterwards by another route (control: 3,000 existing frames made the same way, 0 differ) and the rows scored again with the same scorer. 6,416 rows still lack a frame, 3,189 of
them with interaction, which may be too high. Archives, lists and sheets of pairs use complete rows only.

## What came out

- **Large interactions are almost all one mechanism**: `$D011` decides when a line becomes a bad line, and the restore decides it a second time. Eight rules read
  from 3.7.2 give VCBASE at the end of the frame for all 39,040 rows they apply to, and the stolen cycles wherever the rule gives them, without an exception (`search/check_vcbase.py`). I chose
  the groups after seeing results; the formulas have no free number.
- **Most small ones are fragments at the restore**: 138,011 `$D011` rows have 1-8 pixels. In a sample of 300, 99% of the pixels lie within one character of the restore.
- `$D016` interacts only with write cycle 56, `$D017` only across cycle 55, `$D01D` with 1-7 pixels. **`$D018`, `$DD00`, `$D015`, `$D01B`, `$D01C`, `$D000` and `$D001` have
  no interaction at all**: at these gaps and lines a pair does nothing that its two halves do not do.
- **Interaction is not a count of behaviours.** The same event in the chip can score 15,634 or 0, depending on whether the restore-alone frame of that YSCROLL happens to show the same
  text (P7 with `$18` and `$1C`). It ranks; it does not measure how unusual something is.

## Behaviours

Picked by hand after the run; pictures in `sheets/level2-described_1.png`, RC and VCBASE at the start of every line in `level2-lines.csv`. Pattern lines: line30 = 48, top = 50, rowend = 130, midrow = 135, bottom = 250,
rows = 135, 143, 151, 159. c = write cycle, g = gap, r = restore cycle in the next line (c+g-63). I = interaction, S = surprise. "Stolen" = change in CPU cycles taken by the VIC per frame.

| | Schedule | What the picture and the chip state show | I / S | Stolen | Neighbours: is there a dial? | Evidence |
|---|---|---|---|---|---|---|
| P1 | text, rowend, `$D011`=$1C, c 57 g 21 (r=15); c 63 g 21 (r=21); c 47 g 45 (r=29) | Line 131 is no bad line at its start and becomes one in cycle r. Everything below moves sideways: the rest of the screen starts r-14 characters earlier in memory. The row itself comes one line late | 21,118 / 25,530; 21,509 / 26,577; 12,230 / 26,949 | -(r-12): -3, -9, -17 | **Yes: one character per cycle**, 1 to 39. c and g count only through r. Any YSCROLL but 2 and 3; mode bits change only the part of the line under A | E1: 3.5, 3.7.2 rules 2-5 |
| P2 | text, line30, $18, c 53 g 27; c 40 g 27 | Line 48 is a bad line from cycle c on. The whole text starts 54-c characters later in memory | 30,074 / 43,588; 30,914 / 45,235 | +1; +14 (54-c for c 31-53) | **Yes: one character per cycle of c**, the other direction than P1. g does not matter once the bad line is over | E1: 3.7.2 rules 2-5 |
| P3 | text, line30, $18, c 60 g 8 | Bad line condition only after cycle 58 of line 48: no character is read, but VC runs through line 49. The whole text moves up one row (VCBASE 40 at the top) | 32,247 / 46,270 | **0** | No dial: the same for c 58-62 and for every gap | E1: 3.7.2 rules 4 and 5 |
| P4 | text, rowend, $1A, c 60 g 27 (r=24); g 45 (r=42) | The display runs on from line 130, the bad line in 131 comes in cycle r. Row 131-138 has the previous row's characters in its first r-14 columns and its own in the rest, one line late. All other rows stay in place (VCBASE 1000) | 621 / 1,015; 1,187 / 1,836 | -(r-12): -12, -30 | **Yes: one column per cycle of r** | E1: 3.7.2 rules 3-5 |
| P5 | text, rowend, $1A, c 8 g 52 | Line 130, the last of its row, is a bad line: RC goes to 0 and the row is shown again. Everything below is one row lower, the last row is lost | 8,050 / 28,708 | +43 | No dial: the same for c 4-11; at c 12 and 13 fewer cycles | E1: 3.7.2 rules 2 and 5 (predicted before the run, SEARCHLOG 14) |
| P6 | text, rows, $1F, c 8 g 52 | The same in the middle of four rows in a row: the first four lines of one text row are shown eight times (lines 131-162); everything below is four rows lower | 21,219 / 28,613 | +172 | No dial in c or g; the number of pattern lines sets the number of rows | E1: 3.7.2 rule 2 |
| P7 | text, rowend, $18, c 56 g 63 | Line 131 becomes a bad line only in cycle 55-57. No character is read; the previous row's characters are shown with VCBASE standing still. Everything below is one row lower | 15,634 / 28,357 | **-43** | No dial | E1: 3.7.2 rules 4 and 5 |
| P8 | text, rowend, $18, c 60 g 63 | The same 58-62: one line of the previous row's characters, then six lines without text. **All other rows stay where they are** | 309 / 2,076 | **-43** | No dial: the same for r 58-62 | E1: 3.7.2 rules 4 and 5 |
| P9 | text, bottom, $50, c 63 g 63 | The border above and below does not close; background graphics to line 300 and at the top. With A left it is open too: the pair adds only that the area shows text-mode idle graphics | 15,512 / 35,840 | 0 | One position only (c 63 g 63); larger gaps not tried | E1: 3.9 rules 2 and 3; 3.7.3 |
| P10 | mcbitmap, each, `$D016`=$00, c 56 g 5; text, bottom, c 56 g 4 | The right border does not close, and the side border of that line and the next is open. Interaction is only the colour there (MCM back on), or in line 251 the 9 pixels between the two closing positions | 1,036 / 1,316; 9 / 504 | 0 | Only c 56; g moves the point where the colour changes | E1: 3.9 rules 1 and 6 |
| P11 | sprites, midrow, `$D017`=$FF, c 51 g 27 (r=15); c 52 (r=16) | In force in cycle 55, all eight sprites repeat one line (MCBASE stays at 21 for two lines) and end one line later | 182 / 676; 182 / 674 | +18, +20 (line 150) | Threshold, no dial: nothing for r 12-14, one line more from r=16 on. **At r=15 it depends on the counter**: MCBASE 21 stays 21, but in pattern rows 42 goes on to 45 and the second line is not repeated | E1 for r from 16: 3.8.1 rules 1, 2, 7, 8. **r=15 only E0**: rules 7 and 8 would give 22 and 43 |
| P12 | sprites, each, `$D01D`=$FF, c 23 g 4 | A few sprite pixels at the restore | 7 / 74 | 0 | No | E0 |

### Class 2: what the restore does alone

A restore is one write, but it starts from a frame that held A, which level 1 did not have. This list is separate and is not in the archives: `level2-restore.csv` has 35,298 distinct pictures from
63,904 frames (`$D011` 19,112, `$D016` 15,771, `$D01D` 355, `$D018` 32, `$DD00` 18, `$D000` 10); 38 are on `sheets/level2-restore_1.png` and `_2.png`, chosen so that the places of surprise differ. The 12,124 frames added later are not in it.

| | Schedule | What it shows | S | Evidence |
|---|---|---|---|---|
| P13 | any screen, line 51, `$D011` held with DEN=1 and RSEL=0, base value back in cycle 63 | **The whole window stays border colour**, though DEN is set and the characters are read. With RSEL=0 the top is compared in line 55, with RSEL=1 in line 51; this write misses both. 32 values, one cycle | 61,590 | E1: 3.9 rule 3 |
| P14 | all screens, any line, `$D016` held with CSEL=0, CSEL=1 back in cycle 17 | The whole line is border colour: both left comparisons are missed. This is the CSEL effect at write cycle 17-gap | 313 | E1: 3.9 rule 6 |

## Counts

Full tables by register, pattern, gap, cycle and screen: `level2-tables.md` (as frozen). Interaction > 0 after the supplement:

| Pattern | line30 | top | rowend | midrow | bottom | each | second | rows |
|---|---|---|---|---|---|---|---|---|
| all | 11,214 | 20,208 | 61,903 | 39,016 | 53,866 | 5,504 | 43,124 | 51,365 |
| over 512 pixels | 11,214 | 18,857 | 26,417 | 192 | 96 | 3,583 | 15,066 | 608 |

| Gap | 4 | 5 | 6 | 7 | 8 | 11 | 15 | 18 | 21 | 27 | 38 | 45 | 52 | 63 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 16,033 | 16,043 | 16,059 | 16,201 | 16,351 | 16,507 | 17,393 | 18,089 | 18,727 | 20,779 | 24,314 | 26,933 | 30,158 | 32,613 |

By screen: text 104,886, mcbitmap 94,836, sprites 76,775, nobadlines 9,703. Occupied archive cells: `$D011` 40, `$D016` 3, `$D017` 3, `$D01D` 1, others 0.

### How much belongs to my program

If a write starts a bad line in the middle of a line, three characters take their colour from the low nibble of the next opcode (SEARCHLOG 18; x64sc, and documented according to the coordinating session). The generator avoids this except after waits of 2, 3 and 5 cycles.
In a random sample of 12,000 of the 259,586 `$D011` pairs with interaction and complete reference frames:

| | All | Over 512 pixels |
|---|---|---|
| Interaction unchanged with the pair's own opcodes | 11,609 | 2,939 |
| Partly from the opcode | 286 | 258 |
| **Only because of the opcode** | **105 = 0.9%** | 0 |

So about 2,300 of the 259,586 are false. Of the 91 listed `$D011` pairs 89 are unchanged and 2 are only because of the opcode (11-34 and 11-37 in the archive; marked on the sheet and in `level2-opcode.csv`).

## Controls

| Control | Result |
|---|---|
| Calibration, isolation and landing of the rebuilt harness | all passed |
| CSEL=0 pairs, left border missed | at write cycle 17-gap (80-gap) in 222 of 222 predicted cases, beyond A > 0, interaction 0; no other cycle scores in 24,030 pairs |
| CSEL=0 pairs, cycle 56 | both numbers 0; 9 in line 250 with gaps below 63 |
| Colour pairs, 3,396 | surprise 0, extra cycles 0, 1,916 distinct pictures |
| Pairs that write the value already there, 1,710 | surprise 0, extra cycles 0 |
| Interaction control: `$D011`=$1A, line 130 (P5) | row repeated for exactly the predicted (gap, cycle); 8,050 pixels |
| "A left" frames against level 1 | 161,202 candidates; the 8,908 that differ are explained (next opcode, line 300, visible harness memory) |
| Reference files kept when the generator changed | 2,000 of 11,524 made again (204,894 writes), 0 differ |
| Opcode check before the freeze, limit 3% | passed with 2.77% of 829 pairs. Part of that came from the missing reference frames; the better number is the 0.9% above |
| Pairs called impossible, 116 | every delay tried, none works |
| Pilot, 4,995 random pairs twice, other order, other emulators | 0 rows differ, 1,603 distinct pictures |
| After the run: 6,000 random rows again, 3,000 of them from machines with random power-on RAM | 0 differ, 1,909 distinct pictures |
| Sentences P1-P8 and P13 of this page against pixels and counters (`search/check_described.py`) | 14 of 14; a sentence about P11 was wrong and was replaced after measuring MCBASE |
| Pictures on the sheets | all 105 have the hash and scores of the run |
| Frozen files (`level2-freeze.txt`) | unchanged after the run |

**Expectations that failed before the run**, all corrected with scorer and definitions unchanged: CSEL cycle 56 in line 250 (9 pixels, not 0); my list for the P5 control lacked gap 45, cycle 13; the "A left" frames did not equal level 1
because of the next opcode, which led to a change of the generator, approved before the freeze. The control for cycle 11 was also changed before the run: as first ordered it contradicted the definition of interaction (SEARCHLOG 13).

## What this does not show

1. `$D011` with DEN clear: only 8 of 64 values, other bits at base. A pair that needs DEN clear together with another mode or RSEL is a **blind spot**.
2. Read-modify-write instructions were not used, so cycle 13 on bad lines and cycle 56 below sprites count as unrealisable.
3. Two single writes explain a pixel anywhere in the picture, by any line of the pattern. Interaction is therefore cautious, and can hide something that only looks the same.
4. The row counter by line is recorded only for the `$D011` pairs on the described sheet; it would need a stop in every line of every candidate. Stolen cycles by line are in all rows (up to one line late, differences of 1-2 cycles only in the total).
5. The memory gate was a sample (3,000 rows), not all distinct pictures as in level 1.
6. The run was stopped once, after 1,349 of 4,288 chunks, because another program used up the machine's memory, and went on after a check of the frozen files.

## Files

- `level2-archive.csv`, `sheets/level2-d011_1.png`, `_2.png`, `level2-d016_1.png`, `level2-d017_1.png`, `level2-d01d_1.png`: one archive per register, ranked by interaction
- `level2-top.csv`: the 40 largest interactions per register, one per picture; `level2-opcode.csv`: opcode marks
- `level2-restore.csv`, `sheets/level2-restore_1.png`, `_2.png`: class 2
- `level2-described.csv`, `level2-lines.csv`, `sheets/level2-described_1.png`
- `../build/level2/level2-SCREEN-PATTERN.csv.gz` (32 files, all rows), `refs.csv.gz`, `refs_extra.csv.gz`, `noref.csv.gz` (rows scored again): 49 MB in all, the largest file under 2 MB
