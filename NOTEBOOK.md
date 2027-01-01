# Lab notebook

Append only: entries are not rewritten when later ones prove them wrong; the correction gets its
own entry. "Emulator" always means VICE 3.7.1 `x64sc`, PAL, 6569R3. Nothing here has run on a real
C64 unless an entry says so.

## 2026-12-24 — Session 1: building the lab

### 1. What we started from
- Asked the NetHack C64 session first. Its answer: `nethack64/build/oscar64-lessons-for-demo-lab-2026-12-24.md`.
  Compiler here: Oscar64 v1.32.273 + the port's 131 patches (`oscar64`), and the plain release
  (`oscar64-plain`) to tell our bugs from upstream's.
- **Correction to the project brief:** the port's compiler fixes have *not* gone upstream. They are
  on hold by Jolyon's decision of 2026-11-15 (17 drafts in the fork, no PRs or issues at
  `drmortalwombat/oscar64`; the port session checked with `gh` today). Any write-up must say so.
- The port's advice was to write raster code in `__asm`, because volatile accesses are unreliable in
  native code. We are not following it: whether C can do this is the bet being tested.

### 2. Blindness between catalogue and search
- The catalogue of known tricks is written by a separate agent into `quarantine/`. The search agent
  must not read it. The session writing the search proposal has not read it either.
- Limit of this: every model involved has C64 literature in its training data. "Blind" here means
  "was not shown", not "does not know".

### 3. The emulator starts as the wrong chip
- `x64sc` 3.7.1 defaults to an **8565**. The lab forces `-model c64` (6569R3) and refuses a run whose
  log does not show that chip.
- `-console` needs no X server and gives the same exit screenshot, byte for byte, as Xvfb.

### 4. Dead end: Display Get gave believable, wrong data
- First version read frames with the binary monitor's Display Get. 60 frames, all hashes identical,
  two runs identical: it looked like a perfectly deterministic lab. It was returning **an all-black
  buffer**. What gave it away: two unrelated programs had the same hash.
- First guess (warp mode skips drawing; the manual says 1/10 refresh) was wrong: same without warp.
- Bisected: `-VICIIborders 2` makes Display Get return zeros. The other border modes return a cropped
  picture, shifted by a row in modes 0 and 1. It also sends 4 bytes fewer than it announces.
- Fix: the text monitor's `screenshot`, 4-bit BMP. 0 pixels differ from the exit screenshot, and every
  frame is drawn even in warp mode. About 4 ms per frame.
- Second trap on the way: the text monitor drops the second of two lines sent in one packet. That
  hung a test for its whole timeout.
- Lesson, now `lab/selftest.py`: a determinism check passes on garbage. Test with a program whose
  picture has to change.

### 5. Whose cycle numbers?
- VICE's monitor and Bauer's article do not obviously agree, so it was measured
  (`calib/check_cycle_ref.py`): read `$D012` at all 63 positions and see where the value changes.
- Monitor cycles 1-62 are Bauer's 1-62. Monitor cycle 0 is Bauer's cycle 63 **of the line before**.
  Traces are converted to Bauer's numbering.

### 6. Compiler findings (details in `docs/oscar64-findings.md`)
- F1: a volatile read whose value is discarded is deleted, at every level, release included.
- F2: `__hwinterrupt` can save the wrong index register, silently corrupting the interrupted code.
- Both were found by reading listings, not by the program visibly failing.

### 7. A control that did not jitter
- The unstabilised control for the stable raster showed no jitter at all over 60 frames. The main loop
  took 39 cycles, and 19656 = 39 x 504: it was locked to the frame by accident. A control has to be
  shown to fail before it means anything.

### 8. Correction to 6: why F2 happens
- First explanation, that later optimiser passes swap the registers after the save was decided, was a
  guess and wrong. The call simply passes `yreg, xreg` where the function expects `xreg, yreg`.
- Upstream main already has it right. So it is not a contribution, only a backport. F3 (a lost indexed
  volatile read) turned out the same way. Check main *before* calling something an upstream candidate.

### 9. Stable raster in C: three wrong versions first
- The usual double interrupt needs the stack pointer, which C cannot reach. Used a CIA timer with a
  period of one line instead, and a delay built from reads that do or do not cross a page.
- Wrong version 1: the sync loop took 48 cycles, not 62. I had miscounted. Wrong version 2: off by one
  in the line counter, so the loop left after one round. Wrong version 3 is entry 11.
- What showed it: the timer's value at interrupt entry differed between two builds of the same source.
  It must not. That is now part of the check, along with the measured loop period.
- **Result (emulator):** 1000 frames, first write always at line 101, cycle 21, one distinct picture.
  The control, same code with the correction disabled, wanders over cycles 13 to 19.

### 10. Side borders
- Prediction written down before any picture, from Bauer 3.9: only a CSEL write in cycle 56 can open the
  border. Swept all 63 cycles: 56 opens it, no other does. This also confirms the cycle numbering of entry
  5 by a second route.
- First attempt had a bad line it should not have had: DEN was switched on in line 48, which is `$30`, the
  one line where the VIC looks at it.
- **Result (emulator):** 200 of 200 lines open on both sides, without bad lines and with them, 60
  identical frames, all writes at cycle 56, no inline assembly.

### 11. The compiler moved code into the gap (F4)
- In the bad line version the interrupt was suddenly unstable again, with the same source for the
  interrupt. The cause was in `main()`: set-up for a new, unrelated loop had been moved between the end of
  the sync loop and the timer start. Adding harmless code somewhere else broke the timing. Legal C.

### 12. Two lab bugs that only showed in bulk
- Parallel runs hung. Two sessions could pick the same port and talk to each other's emulator. Besides
  hanging, that could have mixed up results silently. Ports are random now, and every session asks the
  emulator to prove it is the one it started. That check caught my first fix, which failed for forked
  workers.
- Long runs hung. VICE copies the trace to the text monitor too, and stops when nobody reads it.

### 13. The scoring idea works on known data
- Asked: can a scorer that knows nothing about borders point at the border effect? It flagged cycle 56,
  and also cycle 11, which nobody had told it about: there the *left* border never switches off. All
  other cycles, and all colour writes, scored exactly 0.
- Not a discovery. Both follow from Bauer 3.9.

### 14. Snapshots beat screenshots
- VICE's `dump` takes 0.5 ms against 1.8 ms for a screenshot, and its VIC-II module contains the exact
  frame and the chip's internal state. The search should capture that way. The layout is undocumented:
  so far only the raster line and the 40-entry line buffer are identified.

### 15. State at the end of the session
- Loop, calibration and search proposal are done; the search has not been started.
- `docs/img/calibration.png`: stable raster, side borders without bad lines, side borders with a text screen.
- The catalogue was still being written, with about 100 entries, when the proposal was finished. The proposal's
  author had not opened it.
- Not yet checked: whether the timer and page-crossing method of entry 9 is documented anywhere. No
  claim is made about it. Both calibrated effects are well known; they were chosen for that.

### 16. The catalogue is finished, and still unopened
- 135 entries by its author's count (at least 15 are cross-references), 123 fully sourced, 12 partly.
  "Sourced" means documented, not tested. We only have the author's report on coverage; nobody here has
  opened the file, and it stays closed until the search results are frozen.
- Not reachable: Lemon64, VICE's bug tracker, retrocomputing.stackexchange.com, a PDF on uni64.com,
  most of kodiak64.com, and the content of Fairlight's videos (their written guide is only an overview).
- Thinnest where it hurts most: several timed writes in one raster line, which is where levels 2 and 3 of
  the search look. A find missing from the catalogue is weak evidence there. The proposal now asks for two
  more checks before "apparently new".

### 17. Going ahead with level 1
- Jolyon approved the search proposal, and has a real C64 (model and VIC-II revision not known yet).
- The catalogue is committed on its own branch, `catalogue`. The search agent works in an exported copy
  of the lab without it. The export also leaves out `lab/blind_pack.py`: the filter that removes trick names
  from the reading pack lists those names.
- The two calibration programs were also run on VICE's 8565, in case the real machine has that chip: the
  side borders open on all 200 lines there too. Emulator only.

### 18. The NetHack session checked F2
- Reported by that session, not repeated here: it confirmed the swapped arguments, F2 passes with the fix in a
  scratch build, and its three NetHack programs come out byte-identical with and without it. Its longer
  tests were still running.
- Agreed: one shared compiler; the fix goes in only if Jolyon says so. Any change to the shared compiler means
  rerunning our calibration, because the timing constants depend on the exact code it generates.

### 19. Real hardware: later
- Jolyon has several PAL C64s in storage. Hardware runs wait until the machines and, first, their
  power supplies have been checked. Nothing in this project may push for powering one up sooner.
- Until then every result stays at E0 or E1, and the write-up may only say "in x64sc". Tests for real machines
  are collected as we go, so that one session can run them all.
- Several machines could mean several VIC-II revisions, which would be worth more than one machine.

## 2026-12-25

### 20. Level 1 of the search is done
- 574,560 candidates, 504,173 run, the rest cannot be done by any instruction. 216,335 score above zero. Recounted
  from the raw file here: same numbers, no row missing or double, frozen files unchanged.
- Blindness: the search agent's tool calls were scanned for the catalogue, the other branches, web access and the
  named sites. None. That does not show what the model knows from training.
- What it shows of the proposal: proposal, section 9. The catalogue is still closed.
- `results/level1-freeze.txt` gives the hash of `cyc.h` as it was during the run. It has changed since (entry 22).

### 21. The emulator and Bauer's text disagree about the top and bottom border
- Found by the search (B9): `$D011` RSEL cleared in cycle 1 of line 51 comes too late, although 3.9 as we read
  it still compares at the left edge of the window and in cycle 63.
- Repeated with an independent C program, `calib/vborder.c`, at 24 neighbouring cycles for each edge: up to
  cycle 63 of the line before, the write counts; from cycle 1 on it does not. Same for line 251.
- So either x64sc or our reading of the text is off. Which one, only a real C64 can say. Evidence level E0.

### 22. A page boundary broke the sync loop, and then our check
- The first version of that program had writes wandering by up to three cycles. Its sync loop straddled a page, the
  branch took a cycle more, and the round was 63 cycles: exactly one line, so the sampling point never moved.
  The same source had been right in every earlier program by luck of placement.
- Fixed with `#pragma align`. Then `check_stable.py` failed on a program that was right: it insisted on two rounds
  of 62, and the loop had legitimately finished after one. The check now also has to refuse a build with the fault.
- The results of level 1 are not affected: its landing check traced 1,824 writes, all where intended.
- The search harness now also runs from this repository. After the fix all 126 calibration pictures are again
  identical to the C programs, and the score again picks 11 and 56 only.

### 23. A yes-or-no question for a real C64
- `calib/vborder.c` with `-d LINE=251 -d WAIT=45 -d RESTORE=30` clears RSEL in line 251, cycle 3, after x64sc's
  comparison and before the ones in Bauer's text. x64sc shows a normal picture with borders above and below. If
  the text as we read it is right, those borders are missing. Kept for the hardware session, whenever that is.

### 24. Level 2 approved and started; first push
- Jolyon approved level 2 with three changes, fixed before the run: rank by what a pair does beyond its two single
  writes, keep one archive per register, and thin the 64 `$D011` values that clear DEN to 8. The last one is a
  known blind spot: combinations that need DEN clear and another changed bit are not tried.
- The first public push is branch `lab`. The catalogue is not pushed: nobody here has read it, so nobody has checked
  how closely it follows its sources. That has to happen before it is published.

### 25. A second wrong control, caught before the run
- I had asked level 2 to show that the cycle 11 effect needs both of its writes. The search agent measured it and
  objected: the restore alone, from a frame that already held CSEL=0, gives the same picture. It is right. At the
  first comparison CSEL is 0 and at the second it is 1 again (Bauer 3.9); how it became 0 does not matter.
- Replaced before the big run by a prediction from the bad line rules, checked by hand by both of us: a pair of
  YSCROLL writes in line 130 that starts one text row twice, which neither write does alone.
- A gap this exposed in level 1: it only tried single writes that *start from the base value*. A restore is a single
  write from another value, so "explained by the restore alone" does not mean "seen before". Level 2 lists those
  effects separately, so that the ranking cannot hide them.

### 26. A prediction for level 2 that failed, and why
- Predicted: a CSEL pair at cycle 56 shows nothing beyond its first write. True in every line pattern but one. In
  line 250 the search agent found 9 pixels more, in 52 of 56 cases.
- The scorer was right and the prediction incomplete. The open border runs on into line 251, which then closes at X=335
  with the first write left standing, but at X=344 after the restore. The 4 cases without the pixels are those where
  the restore comes after X=335. Bauer 3.9 gives all of these numbers; checked by hand here.
- The control was corrected after the fact, before the freeze, and is recorded as a failed prediction. The scorer was not
  changed.

### 27. The compiler was updated: F2 is fixed in our build
- Commit 132 of the shared Oscar64 build, approved by Jolyon. `findings/check.py` now says "ok" for F2; F1 and F3 are open.
- Seven timing programs, among them the search harness, come out byte-identical to those of the old compiler. All seven
  checks were run again anyway, next to the level 2 preparations, and pass with the same numbers.
- On the first try three of them ran into a time limit: five checks at once on two cores. Not a failure of the programs,
  but a check that is stopped has shown nothing, so they were run again one by one.
- The harness check caches pictures of C programs. Its key now includes the compiler, since a new compiler can mean new
  programs.

### 28. The screen shows which instruction comes next, and our ranking fell for it
- Before level 2, the search agent compared its new single-write frames with level 1. 8,908 of 161,202 were different.
  306 came from the rebuilt harness being visible on screen. The rest had one cause: when a `$D011` write starts a bad line in the
  middle of a line, three characters are coloured by the low four bits of the *next opcode*. Level 1 went on with `LDX abs`,
  level 2 with `LDA abs`.
- It mattered because pairs and the single writes they are compared with went on with different instructions. In a
  sample of 6,000 `$D011` pairs, 926 showed interaction, and 97 of those (10%) only for this reason.
- Fix, in the generator: the instruction after a write now has the same low four bits wherever one fits. In the same
  sample 10 of 844 false ones are left (1%), from waits of 2, 3 or 5 cycles. The scorer is unchanged. Approved here, not by
  Jolyon, since it changes neither the question nor the ranking rule. The limit for a fresh sample was set at 3% beforehand.
- Checked separately in C (`calib/check_opcode_colour.py`): `LDA abs`, `LDA zp` and `LDA #` give colours 13, 5 and 9, at three
  different cycles.
- Known, not new: Bauer 3.14.6 states it exactly. The search agent had to measure it because that section was withheld
  from it on purpose. I read that passage to check the claim; the catalogue is still unopened.
- My first C test wrote one line too early, showed no difference between the three programs, and would have "refuted"
  the finding. The trace gave it away.
- For the demo in C: here the picture depends on which instruction the compiler puts after a write. Cycle counts alone do not
  pin it down, so such effects have to be checked in the listing after every compiler change.
- Also found: VICE grew from 42 to 196 MB in 53 minutes under the search's load. Emulators are now replaced regularly.
- The check for the false share could not fail and always used the same sample. Both had to change before the run.

### 29. Level 2 finished
- 3,782,016 pairs of a write and its restore, 3,105,203 run. 286,200 (9.2%) show something that neither write shows alone,
  99.5% of them through `$D011`. Recounted here from the raw rows: same numbers. Frozen files unchanged, transcript of the
  search agent clean (no demoscene source, no catalogue).
- **Seven of the eleven registers never interact**, at the gaps and lines tried. That is a result too: for those, a pair
  does nothing its halves do not do.
- Nearly all the large effects are one mechanism: when the VIC decides that a line is a bad line. Eight formulas from Bauer's rules
  give the video counter for 39,040 rows without a miss. The search did not find a new mechanism here.
- The useful part is the *dials*: moving one write by one cycle moves the picture by one character. And two effects that
  give time back: a text row disappears and the CPU gains 43 cycles, everything else stays in place (P8).
- Repeated in C with predictions written into the check first: P1 for all 39 positions, P3, P8, P13.
- **My first P13 test failed because of the test:** the value I held made line 51 a bad line, which delayed the write by a whole
  line. While correcting it I saw that the report was wrong as well: "one cycle only" was the last cycle the search had tried.
  A limit of the search space had been written down as a property of the chip.
- **A gap found after the run:** 15,258 reference frames had been noted as impossible although the CPU can do them, so 54,412 pairs
  were compared without one frame. It showed because a test called a 24,628-pixel effect "only three characters".
  The frozen rows were kept, the missing frames made separately, and those rows scored again: 7,610 lost all their interaction, none gained.
  Both columns are in the summary. 6,416 rows still lack a frame.
- The opcode check passed at 2.77% with a limit of 3%, too close for comfort. On rows with complete references it is 0.9%.
- The run stopped once when another program filled the memory. The watcher noticed, but its own stop command was wrong: only its
  readings had been tested, never its stop.
- Still closed: the catalogue. Jolyon picks first, so that "known" or "new" does not influence the choice.

### 30. The catalogue is open: nothing new, 26 of 32 rediscovered
- Order of events: levels 1 and 2 frozen and pushed; I proposed P1, P4 and P8 as picks; Jolyon confirmed them; then the catalogue was opened. All in `docs/classification.md`.
- **P1 is DMA delay (VSP), P8 is a linecrunch, P4 is a variation of a partial rescan.** No find is new. An exhaustive search of one
  and two writes rediscovers the 1980s, which is what a working search should do first.
- **Recall 26 of 32**, by my own count. Five are invisible to the score, because it only sees pixels that no ordinary picture explains. Two known
  tricks were in the data with a score and nobody had noticed them.
- **P1 can corrupt memory on real machines, and I had recommended it without that warning.** With VICE's emulation of the fault on, 5 of 8 runs were damaged, 4 crashed.
  P3, P4 and P8: none. The proposal had asked for this rerun; it should have come before the recommendation.
- My first version of that memory check was wrong: even the normal picture "changed" 640 bytes, because the first snapshot was taken during
  set-up. The control showed it.
- Going back to the original sources paid off: the catalogue files linecrunch under a different timing than the one Codebase64's own
  routine uses, so by the catalogue alone P8 would have looked unlisted.
- Our data correct the catalogue in three places, among them the cycle numbers of a VICE test program.
- `docs/classification.md` names tricks. It must not be copied to a search agent that has to stay blind.

### 31. Building blocks: P1, P4 and P8 as reusable C
- Approved by Jolyon: blocks first, not a third search level. No artistic work; the pictures are random letters.
- **`POSITION`** (P8 repeated, then P1): the text starts at any of 25 x 40 characters and 8 pixel lines, new every frame. Known as AGSP.
  **`ROW_MODES`** (P4 and P8): each of 24 rows is normal, partial from any of 36 columns, or removed, new every frame. Both in `lab/include/blocks.h`.
- **Checked against predictions, not by eye:** the checks draw the expected picture from the C64's memory and compare every pixel. All pictures
  match, with an interrupted program that makes the entry jitter, all values and all nine pairs of neighbouring row kinds covered.
- **P4 and P8 turned out to be the same two writes** with other delays, and P1 has the same shape. One function serves all three.
- **The idea that made it cheap:** the first write may land anywhere in 5 cycles, and the shortest loop takes 5. So a slide of 0-4 cycles and a loop
  reach every column. The obvious way, one slow read per possible cycle, needs 156 cycles, more than two lines.
- **A gift from the chip:** the delay write stops the CPU, and it always comes back at cycle 55. So the code after P1 has the same timing for every column.
- **Cost:** `POSITION` 47 raster lines of CPU time a frame, `ROW_MODES` 35% of the CPU with all 24 rows. The first can be shortened: most of it is waiting.
- **The crash of P1 can be steered.** It depends on which YSCROLL bits the write changes (Akesson's VSP Lab; a note by Kodiak shows the extra write). In VICE's
  model of the fault: safe channel 0 of 25 runs damaged, unsafe 31 of 31. On hardware the safe ones have to be found per machine, by a
  test that itself damages memory. Akesson avoids every eighth byte for that; Oscar64 has no way to do so.
- *Untested idea for the hardware session:* Akesson explains the fault by the address changing from $FF to $07. In bitmap mode the low bits come from the
  video counter, so with a counter ending in 31 there might be no change and no fault. VICE cannot tell; its model does not look at the address.

What went wrong:
- **My channel check failed three times, and the block was never at fault.** VICE draws the safe channels anew at every reset, also after a crash, and I read
  the wrong line of its log. What gave it away: exactly 342 damaged bytes on "safe" and "unsafe" channels alike.
- **A prediction of mine was wrong:** a row that would begin in lines 248-250 stays blank, because line 247 is the last possible bad line. The block now uses the 24-row window.
- **The compiler dropped two reads** in the middle of the new delay (F3, now with a smaller repro that needs only one index). It showed as a shift of a few cycles that changed with the parameter.
- **The entry correction was wrong by 6 cycles** in one handler, because the compiler saved one byte more. After the next edit the two handlers had swapped constants. The build now
  takes the number from the listing (F10), and refuses loops across a page (F8). My first test of that refusal could not fail: the padding did not move the loop.
- **Changing parameters while they are on show** tore the picture as soon as the main program took longer than a frame. Both blocks now prepare the next set aside.
- **The lab itself had a rare hang.** Linux can connect a socket to itself when the port called is in the range used for outgoing connections and nobody listens yet. Ours were. One run
  hit it and then waited for ever. Ports now come from below that range, and a dead emulator is noticed.
- Seven check scripts could not be started as the README says: not executable. Until now they had always been run through `python3`.
- Added afterwards: upstream `main` (767a772) keeps all four reads of the new F3 repro at -O1, -O2 and -O3; the release and our build lose two at each. So F3 in both
  forms would be a backport, not a contribution. The NetHack port files the new form as repro r124.

### 32. The combination search
- Approved by Jolyon. Plan with limits, scenes and score committed before the run (`docs/combination-plan.md`). **Not blind:** the blocks come from the catalogue and I had read it.
- **145,417 frames, no surprise that lasted.** The parts add up exactly. Only open borders showed more, and two known rules explain every pixel of all 26,743 cases.
  A search that finds nothing is a result here because the alternative was tested: the explanation had to predict each picture, not just sound right.
- **What it did give: a table of what fits.** The limit is always the CPU's time, never the picture. Sprites 4-7 go with everything. A partial row and the DMA delay each cost one line of
  open side border, because the CPU is stopped until cycle 55 and the write is due in 56.
- **Both blocks now run in one frame of one C program**, right at the first attempt: 160 random settings, every pixel as predicted. It needed the blocks to be freed of YSCROLL 3 and one common moment
  at which both change.
- **The scheduler made it possible.** A write is a window of cycles, not a delay. A program that knows when the VIC stops the CPU places up to 500 writes a frame in 5 ms. All the frames it built
  landed exactly as planned. It may be useful for the demo itself.

What went wrong, and what surprised me:
- **"Seven sprites beside an open border on a bad line" was nearly a headline.** It was true for one line alone and useless. Asked properly, for eight lines running, my scheduler said three, by counting on paper
  I said five, and the test said four, as a CSDB thread had said in 2016. My count had forgotten that a write takes a cycle too.
- **The most useful picture, rows made of two screens, is known.** The article we already cite for P4 changes `$D018` too. My catalogue entry did not mention that; reading the page again did.
- **A bank switch seemed to act five characters too far to the right.** It did not act at all: all four banks held the same letters, and the score only saw that the other bank's picture had not come. So the test
  was blind for mid-row bank changes.
- **29 pictures did not fit the model, all in bank 3.** There the idle pattern is `$FFFF`: the high byte of my own interrupt vector was on the screen.
- **I overloaded the computer** by running old checks beside the search. Two failed, one with a clear timeout, one looking like a crashed C64, because that check took any error for a crash. It now tells
  them apart, and both pass on a quiet machine.
- One of my own controls could not fail: "move a write by one cycle" did nothing in the scene without partial rows. The check reported it.
- The entry lint from entry 31 caught a wrong constant I had copied from the old harness.

### 33. A label that turns into a function (F11, from the NetHack session)
- The NetHack session reported that `jmp done` in an `__asm` block went to NetHack's own `done()` and crashed the C64. Reproduced here, with two additions: the release sends *branches* to the wrong place too, and
  upstream main still does it, silently for a `jmp` alone, with an error if the block also branches to the label.
- We have no labels in `__asm`, so nothing here changes. For the demo: prefix every label.
- My first attempt did not show the fault, because my second file declared the function and the compiler then reports a duplicate label. The dangerous case is the function the file knows nothing about.

### 34. Everything in one frame, in C
- Jolyon asked for the test program: both blocks, open borders, moving sprites. It works, and every pixel of 180 pictures is as predicted (`results/full-frame.md`). The first bet holds for the hardest frame we know how to ask for, **in the emulator**.
- **The question I was most afraid of took one compile.** Whether the compiler can keep both values in registers through a bad line: it can, and it writes what a person would.
- **CPU time is the real limit now**: 32% left, nearly all of it used to prepare the next picture.
- The design decision that made it possible: fetch the sprites in *every* line. Then no line is special. The price is that they cannot move freely up and down.

What went wrong, and what surprised me:
- **Three more compiler faults (F12, F14, F15), all fixed on upstream main.** F14 is the worst so far: `w += 7; table[w]` does not wrap. The program ran 20 pictures and crashed, after an edit that only made it faster. The version before had the same loop
  over a different table and passed the check, because the check compared the picture with the values the program had really used.
- **Green chequers where there should have been black.** The three blank columns of a partial row take their colour from the next opcode. In the old block that was `RTS`, now it was `LDA`. I had written that rule down myself, the day before.
- I first wrote that a call through a pointer is refused in interrupts. The repro compiled. It is refused only one level down. Writing the repro is what corrected the claim.
- CPU time "247% free": a 16-bit counter had wrapped. Funny, on the same day as F14.
- Sprites near the left end of the line are cut off or missing, because the VIC fetches them there. My prediction did not know that. I moved the sprites instead of modelling it.

### 35. Which upstream commits fix F3, F12, F14 and F15
- The NetHack session asked. Titles were poor evidence: "fix wrapping byte index in addressing" does not fix F14, and "more volatile checks" fixes F3 as well as F12. Building the commit before and after each one settled it.
- Two small patches would repair F3, F12 and F15 in our build. F14, the worst one, needs a newer upstream or the workaround.
- `git apply --check --3way` said all four patches apply. Actually applying them said otherwise.
- My search script repeated one commit that does not compile until its time limit ran out: a loop without an exit for "no answer".

### 36. A wrong branch at -Os (F16): does it touch us?
- The NetHack session found it: a `BCC` that counts on a clear carry, after a loop that always sets it. Its small test program gives the wrong result at `-Os` and the right one at `-O0` to `-O3`, with our build and with the release (run here in Oscar64's own emulation).
- We build at `-O2`, so it should not touch us. Checked anyway: 506 programs, 359 different, 1,244 loops of this kind, none with the faulty branch. The control, the test program at `-Os`, is found.
- Scope of that check: it finds this one shape only, and it stops at the first jump or other branch after the loop (jumps are followed since entry 37). It says nothing about other carry mistakes.
- For later: `-Os` is tempting when memory gets tight. Any `-Os` build has to go through `findings/carry_scan.py`.

### 37. F16: the cause
- The NetHack session found it the same day: the pass that turns stores into a loop forgets to record the changed carry when something follows the loop. The source confirms it, and also that the pass only runs at `-Os`. So `-O2` is safe by design, not by luck.
- The scan now follows a `JMP` after the loop as well. Again none of our 359 different programs has the shape; a hand-made program with a `JMP` in between is found.

### 38. The shared compiler gets the F16 fix (commit 133): nothing changes for us
- Jolyon approved the fix for the shared compiler. The test program is now right at `-Os`; with the release it is still wrong.
- Same sources, old and new compiler: all 14 C programs give identical output at `-O1`, `-O2`, `-O3` and `-Os`.
- All demo checks were run again with the new compiler and pass: self test, calibrations, building blocks, and the full frame with 180 pictures and 38 counted units. They rebuilt 248 programs; 244 were identical to the old files.
- The other 4 were a false alarm: those files were older than their sources. Built again with the old compiler they are identical too. Comparing with files left in `build/` tests two things at once, the compiler and the age of the file.
- For later: `-Os` is now usable as far as F16 goes. None of our timed code has been tried at `-Os`.
