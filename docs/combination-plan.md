# Plan: the combination search

Written 2026-12-26, before anything below was run. Approved by Jolyon: both blocks in one frame, then sprites, open borders and
mid-row colour or character set changes. Changes made after the first run go in section 7, with the reason.

## 1. The questions

1. **What fits?** Every trick wants the CPU at an exact cycle, and sprites and bad lines take it away. Which combinations can one 6510 do at all?
2. **What adds up?** When two things fit, is the picture simply both of them, or does something else appear?
3. **What does an extra write do** in a frame whose counters are already in an unusual state (rows starting at any character, rows cut in half, rows missing)?
   Levels 1 and 2 only ever started from ordinary screens.

## 2. This search is not blind

Levels 1 and 2 were run by an agent that had not seen the catalogue of known tricks. Here that is impossible: the blocks were built after it was opened, and I
have read it. What protects the result instead: scenes, writes and score are fixed here first, everything listed is run, and nothing is chosen along the way.
**The choice of scenes is mine and is informed by known tricks.** "Nothing new" is therefore a weaker statement than at levels 1 and 2.

## 3. What is run

**Blocks.** Two sorts of schedule, as in `lab/include/blocks.h`, with all writes of a frame in one timed instruction stream that the lab generates:

| Blocks | Settings | Number |
|---|---|---|
| none | ordinary text screen | 1 |
| POSITION | 40 characters x fine 0, 1, 4, 7 x rows 0, 7 | 320 |
| ROW_MODES | partial from column 1-39 in one row, every second row, every row; dropped rows likewise; 100 random mixtures | 220 |
| both | POSITION, then partial and dropped rows below it; 400 random settings with a fixed seed | 400 |

**Layers** on top of each:

| Layer | Settings |
|---|---|
| sprites | none, or one of the sets 0-7, 1-7, 3-7, 4-7, 0-2, 7 at one of three heights: over the dark lines of POSITION, over its last write, in the middle of the text |
| side borders | closed, or open on every line where the CPU can do it |
| upper and lower border | closed or open |

19 x 2 x 2 = 76 layer sets on 941 block settings: 71,516 combinations.

**Extra writes** (question 3), on 8 scenes taken from the above: ordinary; POSITION; partial rows; dropped rows; both; and three of these with side borders open or
sprites. One write to `$D016` (6 values), `$D018` (7), `$DD00` (3) or `$D021` (2), in each of the 63 cycles of 8 lines, left until line 296 or taken back 8 cycles later:
145,152 at most. The 8 lines are chosen by role, not number: before, in and after the line of the late bad line, before, in and after a dropped row,
the last line of a row, and mid-row.

## 4. Limits

- At most **220,000 emulated candidates**, once. No breeding, no second round, no level 3.
- `$D011` is written by the blocks and the border layer only. Extra `$D011` writes would be a third level in disguise.
- Six emulators at most, as before.
- No artistic work: letters, stripes and the lab's colours.
- Emulator only. DMA delay stays dangerous on some real machines; combinations do not change that.

## 5. How it is judged

- **Fits:** a scheduler places all writes, knowing when the VIC takes the bus. Allowed: `STA`/`STX` and read-modify-write instructions. Every run is traced; it counts
  only if each write was seen in its planned cycle. "Does not fit" means *this scheduler with these instructions found no way*, not that nobody can.
- **Adds up:** three pictures are taken: blocks alone, layers alone (the same layer writes, no block writes), and both. Expected: the layer's pixel where the layer alone differs from the
  ordinary screen, otherwise the blocks' pixel. **Interaction = the number of pixels that differ from that.** To make this exact, sprites, text, border and background share no colours.
- **Extra writes:** the frozen surprise score of level 1, but against the scene with the register held at one value, not against an ordinary screen. The same write on the ordinary screen is run
  too. Interesting is what scores in a scene and not there.
- Results are grouped by where the pixels are (relative to the write and to the block's lines) and by the counters in the chip, and one of each group is looked at.
- **Then** each group is compared with the catalogue: known, variation, or not in our sources. The catalogue lists some combinations as impossible or
  disputed. If we seem to do one of those, the test is suspect first.

## 6. Must pass first

1. The generated stream with the C blocks' settings gives exactly the pictures that the C checks predict.
2. Every write of every frame lands where the scheduler says (sample of all sorts of schedule).
3. Must score 0: a layer with no effect (`$D021` rewritten with its own value); a single colour change on every scene.
4. Must score above 0: a block write moved by one cycle, compared with the unmoved reference.
5. The two C blocks run in one frame of one C program, checked pixel by pixel. A find counts for the demo only when it has been rebuilt in C.

If 1 to 4 fail, nothing is run.

## 7. Changes after the start

Nothing in sections 3 to 5 was changed once the run had begun. Around it:

1. **Before the run:** no `$D016` writes in the two scenes with open side borders, which need that register themselves. 133,056 extra writes instead of 145,152.
2. **After it, question 1:** the first version asked whether *one* bad line could be open beside sprites and answered seven. That line alone is of no use, so the question became
   "eight lines running". The scheduler then said three, because it loads a value before every write. `combo/sideborder.py` keeps both values in registers: four. `DEC $D016` was added for ordinary lines.
3. **After it, question 2:** the plan was to look at one combination of each group. Instead two rules were tested on all of them (`combo/explain.py`), with the 8 pixels of tolerance at a
   switch that the frozen score has.
4. **After it, question 3:** likewise a model of the row buffer for all `$D018` and `$DD00` writes (`combo/explain_writes.py`).
