# The hardest frame, in C

`frame/full.c`, 2026-12-27. **x64sc 3.7.1 only (E0); not yet run on a real C64.** Plain test graphics, no design. It uses the DMA delay, which can corrupt memory on some machines.

![The frame in motion](../docs/img/full-frame.gif)

In every picture, all of it moving and with new settings each time:
text scrolled smoothly in both directions (linecrunch, DMA delay, XSCROLL), each of 20 or 21 rows ordinary, partial from any of 36 columns, or dropped, side borders open beside them, upper and
lower border open, and sprites 4-7 used nine times over: 36 sprites.

| Question | Answer |
|---|---|
| Can C do it in one frame? | **Yes.** No inline assembly except the empty statement of the blocks (F9). The bad line that needs both values in registers comes out as `STA $D016`, `STX $D016`, `STA $D00E,Y`: exactly what one would write by hand |
| Does it hold up in motion? | **Yes.** 180 of 180 pictures are as predicted in every pixel of 504 x 312, borders and sprites included; 174 of them different. All 28,477 border openings traced are in cycle 56 |
| How much CPU time is left? | **6,306 of 19,656 cycles (32%).** Preparing the next picture takes about 5,700 to 5,900 of them, so there is no room for music yet. 2 of the 180 pictures were not ready in time and repeated the one before |
| What does it cost to look at? | Black from line 44 to the first row; one line of border for every partial row; the first line of the text |

## CPU time

| In the frame | Free for the main program |
|---|---|
| POSITION alone | 16,434 to 16,769 (84%) |
| ROW_MODES alone, an interrupt for each row | 12,005 to 12,029 (61%) |
| both blocks | 10,745 to 10,835 (55%) |
| both blocks, side borders, 36 sprites | 6,306 (32%) |

Open side borders are what costs most, because the CPU has to be there in every line. About 70 cycles in each row are spent waiting and could do small jobs of fixed length, 1,500 a picture.

## How it works

- **Sprites 4-7 are fetched in every line from 73 to 261**, so every line loses the same 11 cycles. This is what makes fixed timing possible, and it has a price: **the sprites move freely sideways, but not up and down.** Each has 12 visible lines out of 21; in the other nine its
  position changes.
- **Each row is a unit of 504 cycles**, one C function for each kind, 38 in all. They are chained through a `JMP` kept as data.
- Sprites stay at X 0 to 382. Further right they show one line lower, and close to their own fetch in part or not at all (sprite 4 from 418, then 16 further for each sprite; measured here).

## How it is checked

- `frame/units.py` counts every unit's cycles from the listing, with the cycles the VIC takes. The compiler chose different registers for some of the 36 partial rows, so one being right says little about the next.
- `frame/check_full.py` draws the whole expected picture from the C64's memory. It found two mistakes of mine: a lower border that closed at some positions, and two lines with the scroll value of the picture before. As a control, starting the rows one cycle late is noticed.
- `frame/cpu_time.py` measures the time left.

## Not tested

A real C64; music; graphics other than text; sprites 0-3; sprites that move vertically among the rows.
