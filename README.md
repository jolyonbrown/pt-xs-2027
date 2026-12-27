# pt-xs-2027
An experimental commodore 64 demo

At this stage it is a laboratory: compile a C file with Oscar64, run it in VICE's cycle-exact
`x64sc` (PAL, 6569), and get back complete frames and the cycle of every VIC-II register write.

    lab/run.py calib/side_border.c -d BAD=1 --frames 4

Results land in `build/side_border/`: `frame_NNN.png` (504x312, borders and blanking included),
`trace.csv` (line, cycle, register, value), `run.json`, and the compiler's listing.

| | |
|---|---|
| `NOTEBOOK.md` | what was tried, what failed, what surprised us |
| `docs/search-proposal.md` | how to search VIC-II timing space |
| `results/level1-summary.md`, `SEARCHLOG.md` | the first search level: results, and the search agent's own log |
| `results/level2-summary.md` | the second search level: a write and its restore |
| `docs/combination-plan.md`, `results/combination-summary.md` | the combination search: which effects fit in one frame, and what they do to each other |
| `frame/`, `results/full-frame.md` | everything in one frame, in C: does it fit, does it hold up in motion, what CPU time is left |
| `docs/classification.md` | what the search found, compared with the known tricks |
| `search/` | the search harness, scorer and checks |
| `combo/` | the combination search: a scheduler that places a frame's writes around the cycles the VIC takes, its runner and checks |
| `docs/search-agent-brief.md` | rules for the agent that will run the search |
| `docs/oscar64-findings.md` | where C and the compiler got in the way |
| `lab/include/blocks.h`, `blocks/` | reusable effects in C with parameters that may change every frame, their test programs and checks |
| `lab/` | the runner, the VICE session driver, `cyc.h` (delays in C), the lab's self-test |
| `calib/` | the calibration programs and their checks |
| `findings/` | a small repro for each compiler defect, and a status check |
| branch `catalogue` (not published yet) | the catalogue of known tricks. **The search agent must not read it** |

Checks, each well under a minute:

    lab/selftest.py                  # is the lab telling the truth?
    calib/check_cycle_ref.py         # VICE's cycle numbers against Bauer's
    calib/check_stable.py            # stable raster, against a control that jitters
    calib/check_side_border.py       # side border, write swept over all 63 cycles
    calib/check_vborder.py           # when the top and bottom of the window are decided
    calib/check_opcode_colour.py     # a late bad line shows the next opcode as a colour
    calib/check_two_writes.py        # six level 2 results, repeated in C
    calib/check_vsp_bug.py           # which of them damage memory when VICE emulates the VSP bug
    calib/check_surprise.py          # the search's scoring idea, on known data
    blocks/check_position.py         # text from any character on: every pixel against a prediction
    blocks/check_rows.py             # each text row normal, partial or removed: the same
    blocks/check_both.py             # both blocks in one frame
    combo/check.py                   # is the combination search measuring what it says?
    combo/sideborder.py              # sprites beside a side border that stays open through a bad line
    frame/check_full.py              # the whole frame with everything in it, every pixel
    frame/cpu_time.py                # CPU time left
    blocks/check_channels.py         # does a safe VSP channel protect memory, in VICE's model of the fault?
    findings/check.py                # compiler defects

Needs `oscar64`, `x64sc` 3.7.1 with the C64 ROMs, and Python 3 with numpy and Pillow. No X server.
Everything here is verified in the emulator only, never yet on a real C64.

Calibration, from the emulator: a stable raster interrupt, side borders without bad lines, side borders with a text
screen.

![Three emulator frames](docs/img/calibration.png)

Building blocks, from the emulator: text from the start; the same text 5 rows and 13 characters further on, without moving a byte;
rows removed, and rows that keep their first columns from the row above.

![Three emulator frames of the building blocks](docs/img/blocks.png)

The search so far: one write per frame ([summary](results/level1-summary.md), [pictures](results/sheets/described_1.png)) and a
write with its restore ([summary](results/level2-summary.md), [pictures](results/sheets/level2-described_1.png)). Compared with the known tricks,
**nothing it found is new**; it rediscovered 26 of the 32 it could have found ([classification](docs/classification.md)).

The combination search put the blocks, sprites, open borders and extra register writes into one frame, 145,417 times
([summary](results/combination-summary.md)). They add up exactly, except in open borders, where two known rules explain every pixel. Nothing new again,
but a table of what fits together.

![Four frames of the combination search](docs/img/combination.png)

## Everything in one frame

Scrolling, partial and dropped rows, open borders and 36 sprites, all moving, in C ([results](results/full-frame.md)). Emulator only.

![The frame in motion](docs/img/full-frame.gif)
