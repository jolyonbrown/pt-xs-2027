# Proposal: searching VIC-II timing space

Status: proposal, 2026-12-24. Nothing here has been run except the measurements marked *measured*.
Written before its author had seen `quarantine/known-tricks.md`.

## In short

- **Search over schedules of register writes** (which register, which value, which line pattern,
  which cycle), executed by real 6510 code. Not over random programs.
- **Generate systematically first, evolve second:** every single write, then every write-and-restore
  pair, then evolution seeded by whatever those found.
- **Score by surprise:** how much of the picture cannot be explained if register writes had no hidden
  side effects. The emulator supplies the prediction, so no knowledge of tricks goes in.
- Then remove duplicates, and rank what is left by stability, controllability and reach. A person
  looks at about 100 pictures, not at millions.
- **Use the catalogue as an exam.** After the results are frozen, count how many known tricks
  inside the space were rediscovered. Without that number, "we found nothing new" and "we found
  something new" are both empty statements.

## 1. The search space

A candidate is a base screen plus a schedule: a list of (line pattern, cycle, register, value).
All possible schedules are far too many, so the space is cut using the hardware description only.

**Registers.** Hidden behaviour needs hidden state: counters and flip-flops inside the VIC. Only
registers that feed those are searched:

| Register | What it can disturb | Values tried |
|---|---|---|
| `$D011` YSCROLL, RSEL, DEN, BMM, ECM | bad lines, row counter, vertical border | all 128 (bit 7 only concerns the raster interrupt) |
| `$D016` XSCROLL, CSEL, MCM | side border, pixel sequencer | all 32 |
| `$D018`, `$DD00` | where data is fetched from, mid-fetch | 8 and 4 |
| `$D015`, `$D017`, `$D01B`-`$D01D` | sprite DMA, sprite counters, expansion | all off / all on: 10 |
| sprite X, sprite Y | sprite start comparisons | small steps: 8 |

That is 190 (register, value) choices. Colours (`$D020`-`$D02E`) are fixed and all different, so
that every pixel says which source it came from. They are not searched: changing them mid-line is
useful in a demo, but involves no hidden state. `$D012`, the collision and light pen registers are
left out of the first pass (section 7).

**Cycles.** All 63. The CPU sets real limits: two stores are at least 4 cycles apart, except that
`INC`/`DEC`/`ASL` write twice in successive cycles; and while the VIC holds the bus the CPU can only
finish writes. Schedules are real instruction streams, so they obey this by construction.

**Lines.** Not all 312 but 12 classes the hardware description treats differently: line 0, `$30`,
the top and bottom comparison lines, a bad line, the lines before and after one, the last line of a
text row, mid-row, inside a sprite, sprite start and end.

**Base screens.** Four: text, multicolour bitmap, eight sprites over text, no bad lines at all.

| Level | Candidates | Count |
|---|---|---|
| 1 | one write per frame: 190 x 63 cycles x 12 lines, 4 screens | 575 k |
| 2 | write, restore after one of 14 gaps, in one of 8 line patterns, 4 screens | 5.4 M |
| 3 | three or more writes, patterns that change from line to line or frame to frame | open: needs a budget |

The rate is a projection. *Measured*: one frame takes 3.0 ms, a snapshot 0.5 ms, and six workers
together deliver 4.2 times one worker. At four frames per candidate that gives about 310 per second.

## 2. How a candidate runs

1. A harness in C, built from the calibrated code, locks to the raster and then jumps to a buffer.
2. The lab writes the candidate's instruction stream into that buffer. The emulator keeps running;
   starting it afresh costs 0.28 s, and compiling per candidate about as much again.
3. Let two frames pass, capture two.
4. Capture with VICE's `dump`, not screenshots. *Measured*: it is faster (0.5 ms against 1.8), and
   its VIC-II module holds the exact frame **plus the chip's internal state** (the raster line and
   the 40-entry character line buffer were identified; the counters should be there too).
5. The time the stream really took shows how many cycles the VIC stole. That reveals effects that
   leave no trace in the picture.

The generated streams are a measuring instrument, not demo code, so they do not break the "written
in C" rule. A find counts for the demo only after it has been rebuilt in C and gives the same picture.

## 3. How a candidate is scored

### Gate: discard broken runs
The CPU jams, or the picture depends on power-on memory contents (two seeds must agree).

### Main score: surprise
**Null hypothesis: a register write changes how pixels look from that moment on, and nothing else.**
If so, each pixel must match the same pixel in a *static* frame, one captured with the registers held
at the values in force there. Static frames come from the emulator and are cached. The score is the
number of pixels that no value in force within 8 pixels can explain: those need hidden state.

*Measured* on the calibration data (`calib/check_surprise.py`): 63 cycles of a `$D016` CSEL write and,
as a control, 63 cycles of a colour write.

| Sweep | Cycles with a non-zero score |
|---|---|
| colour | none |
| CSEL | **56** (36,296 pixels): the opened side border we had calibrated |
| | **11** (61,661 pixels): the border never switches *off*. The scorer was not told about this one |

Both follow from Bauer's section 3.9, and 61 other cycles scored exactly zero. This is encouraging, but
CSEL is an easy case. `$D011` will be harder: nearly every write that touches bad lines is
"surprising", so surprise alone will flag a large, mostly familiar region. Hence:

### Second score: surprise beyond the parts
At level 2 and above, a schedule is compared with what its single writes already did at level 1. Only
effects that need the combination keep a high score.

### Duplicates
Each candidate gets a fingerprint: a coarse map of the surprising pixels, how far each line moved,
stolen cycles per line, and the change in internal state. An archive keeps the best candidate for each
kind of behaviour (MAP-Elites: 8 sizes x 4 shares in the border x 8 levels of stolen cycles x 3 periods
= 768 cells). At level 3 new candidates are bred from the archive, which rewards being *different*,
not only scoring high.

### Ranking for the eye
Among survivors, in this order:
1. **Controllability.** Do neighbours (one cycle, line or value away) give related but different
   pictures? An effect with a dial can be animated; an isolated one is a glitch.
2. **Stability:** the same every frame, or repeating with a short period.
3. **Reach:** graphics where they normally cannot be, or more colours in a character cell than the mode
   allows.
4. **Structure:** neither flat nor noise, by compressed size against a shuffled copy.

These four are my guess at "striking", with no evidence yet. So every cell of the archive gets a
representative on the contact sheets, not only the top ranks, and your picks should reset the weights.

## 4. Knowing whether the search works

- **Must find:** cycles 56 and 11 above. If level 1 misses either, stop.
- **Must not find:** colour writes, and writes of the value already there, score 0.
- **Recall:** after the results are frozen, open the catalogue and count the known tricks that lie inside
  the space and were found. Low recall means fix the search, not celebrate the finds.

## 5. Claims

Two separate labels for every find; neither implies the other.

- **Novelty:** known, variation, or apparently new. Only after checking the catalogue, Codebase64 and
  Bauer; "apparently new" always means "not in the sources we list".
  The catalogue's author reports it is thin on several timed writes within one raster line, which is
  exactly what levels 2 and 3 search. So before any "apparently new" there: also compare with the
  reference images of VICE's test programs, and ask an experienced scener.
- **Evidence:**
  - E0: happens in x64sc 3.7.1
  - E1: also follows from the documented chip rules
  - E2: also happens in an independently written cycle-exact emulator
  - E3: seen on a real 6569

E0 alone may be a bug in VICE. Only E3 may be described as working on a C64. One known gap: by default
VICE reports "Emulation of memory corruption is disabled" for the VSP bug, so finds that disturb bad
line timing have to be rerun with `-VICIIvspbug` and carry a warning.

## 6. Keeping the search blind

- The search agent gets `docs/search-agent-brief.md`, the lab, and `build/blind/`: Bauer's article with
  the effects section and every reference to it removed (`lab/blind_pack.py`).
- It works in a separate clone of the `lab` branch only; the catalogue is on another branch, and its transcript is checked afterwards for
  forbidden sources.
- **This cannot be fully blind.** The model has read about these tricks in training, and so have I. The real
  protection is that levels 1 and 2 are exhaustive, with the generator and scorer fixed before they
  run: there is no choice left to bias. Level 3 has choices, so its finds deserve more suspicion.

## 7. Options rejected

| Option | Why not |
|---|---|
| Random or evolved 6502 programs | Almost all crash or do nothing. The interesting part is *when* a write lands, which random code hits rarely |
| Writing registers from the monitor at any cycle | Could produce schedules no CPU can execute, and the monitor only stops between instructions |
| Scoring by difference from a normal screen | Switching to bitmap mode changes every pixel and is not interesting |
| Scoring by entropy or detail | Noise wins |
| A vision model judging every frame | Too slow for millions, and it would favour what it has seen before, which is the opposite of the aim. Possibly useful for sorting the last 100 |
| Comparing with our own model of the VIC | It would mostly find bugs in our model. Worth having later, to explain finds |
| Patching VICE to export internal state | Snapshots already give it, without leaving the released emulator |
| Compiling every candidate from C | About 0.5 s each instead of 13 ms |
| Exhausting all pairs of independent writes | (190 x 63 x 312)^2 is about 10^13 |

**Blind spots we accept in the first pass:** effects made only of colour changes; light pen and
collision registers; effects that build up over many frames; anything needing music or data streaming to
be impressive.

## 8. Order of work, once approved

1. Build the harness and capture through snapshots. Check: the same pictures as the C versions.
2. Repeat the calibration sweeps through it. Check: 56 and 11, nothing else.
3. Level 1. Stop and look at the size of the "surprising" region before spending on level 2.
4. Level 2, freeze, contact sheets, your picks.
5. Open the catalogue, classify, compute recall. Done 2026-12-26: `docs/classification.md`.
6. Decide about level 3.

## 9. After level 1 (added 2026-12-25; sections 1 to 8 are unchanged)

Level 1 ran as planned; results in `results/level1-summary.md`. What it says about this proposal:

- **The stop rule in section 4 was wrong.** Cycle 11 needs a write *and* a restore in one line, so it cannot
  appear in level 1. The calibration sweep through the harness finds both cycles. The rule should read: the
  calibration sweeps find 11 and 56, level 1 finds 56, level 2 finds both.
- **Surprise is a poor filter for `$D011`.** 42.9% of all runs score, 83% of those are `$D011`, and more than
  half of all are one behaviour: DEN cleared after the window has opened, and nothing happens.
- **The archive hid the variety.** 38 of 768 cells filled, nearly all by `$D011`.

Proposed for level 2, to be decided before it runs:
1. Leave the surprise score alone. Teaching it the known causes of level 1 would be tuning after seeing the
   answers. Rank level 2 by the second score of section 3 instead: what the pair does beyond its two single
   writes.
2. Keep one archive per register, so that `$D011` cannot crowd out the rest.
3. For `$D011`, thin out the 64 values that clear DEN to 8, one per YSCROLL. These writes fill the score with
   one behaviour. Risk: a combination that needs DEN clear *and* a mode bit would be missed.
4. Record stolen cycles per line and the row counter per line, which level 1 did not.

**Fixed before the level 2 run:** "beyond its two single writes" means not explained by the static frames, by the first
write left standing, or by the restore alone from a frame that held the first value. Cycle 11 then has interaction 0, since the
restore alone produces it. Effects of that kind get a list of their own; level 1 could not see them, because all its
writes started from the base value.
