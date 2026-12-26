// Building blocks for raster effects with parameters that may change every frame. Plain C, no inline assembly.
// They run inside a stable interrupt (STABILISE in cyc.h) and rely on what Oscar64 generates, so every program that
// uses them is checked in the trace (blocks/check_*.py). Line and cycle numbers are Bauer's.
#ifndef BLOCKS_H
#define BLOCKS_H
#include <c64/vic.h>
#include "cyc.h"

// A delay chosen at run time, in two parts. FINE(d) takes 16 + d cycles, d = 0..4. ROUNDS(k) takes 5 cycles a round.
// Several tricks need two writes, the first anywhere in a window of 5 cycles, the second at an exact cycle. With
// FINE before the first write and ROUNDS between the two, the second reaches every cycle and the first stays in its window.
#define FINE(d)    do { SLIDE1(d,0); SLIDE1(d,1); SLIDE1(d,2); SLIDE1(d,3); } while (0)
// The empty __asm holds no instruction. It only keeps the loop: Oscar64 deletes an empty loop, as C allows (findings, F9).
#define ROUNDS(k)  do { __asm volatile { } } while (--(k))

// Two writes to $D011: `first` after a delay of d, `second` 5k + 7 cycles later.
// PAIR(name, then) defines the function name() and its parameters name_p; `then` is a statement to do right afterwards. These must be volatile: without it Oscar64 dropped
// two of the four reads of FINE (findings, F3) and moved the load of k behind the first write (F4).
struct Pair { char d, k, first, second; };
#define PAIR(name, then) \
	__export volatile struct Pair name##_p; \
	__noinline void name(void) { \
		char x_ = name##_p.d, y_ = name##_p.k; \
		FINE(x_); \
		vic.ctrl1 = name##_p.first; \
		ROUNDS(y_); \
		vic.ctrl1 = name##_p.second; \
		then; }

// ---------------------------------------------------------------------------------------------------------------
// POSITION: the text starts at any character of the screen memory (P8 and P1 of the search; together known as AGSP).
//   rows   0..24  whole rows skipped at the top, one linecrunch each, in lines 48-71
//   chars  0..39  then so many characters, by one DMA delay in line 73
//   fine   0..7   the first row begins in line 74 + fine
// Lines 51 to 73 + fine show nothing (invalid graphics mode, black), then text from character 40 * rows + chars on.
// Screen memory counts modulo 1024, so the 24 bytes after the text and the sprite pointers can come into view.
//
// WARNING: DMA DELAY CORRUPTS MEMORY ON SOME C64s. `channel` (1..7) says which bits of YSCROLL the triggering write
// changes. Which channels are safe differs between machines, and may between power-ups (Linus Akesson, VSP Lab), so
// it must be a setting, not a constant. chars = 0 still makes the triggering write, but too late to start a fetch.
#define POS_ROWS  24
#define POS_LINE  44                      // raster line of the interrupt
// With 25 rows, lines 248-250 stay blank when a row would begin there (fine = 0, 6, 7): line 247 is the last that can
// be a bad line. The window of 24 rows ends at line 246 and hides them.
#ifndef POS_RSEL
#define POS_RSEL  0                       // 0: 24 rows, 8: 25 rows
#endif
#define POS_DARK  (0x70 | POS_RSEL)       // DEN with ECM and BMM: an invalid mode, black
#define POS_TEXT  (0x10 | POS_RSEL)
struct Position { char crunch[POS_ROWS], tail[8]; };
__export struct Position pos;
// The trigger stops the CPU until cycle 55, whatever cycle it was in. So the write after it is always in cycle 62.
PAIR(pos_delay, vic.ctrl1 = pos.tail[0])
#pragma align(pos_delay, 64)

void position_set(char rows, char chars, char fine, char channel)
{
	for (char i = 0; i < POS_ROWS; i++)   // written at the end of line 48 + i: is that line a bad line after all?
		pos.crunch[i] = POS_DARK | ((i < rows ? i : i + 4) & 7);
	char m = 39 - chars;                  // the trigger is in cycle 15 + m
	pos_delay_p.d = m % 5;
	pos_delay_p.k = m / 5 + 1;
	pos_delay_p.first = POS_DARK | (1 ^ channel);
	pos_delay_p.second = POS_DARK | 1;    // YSCROLL = 1: line 73 becomes a bad line
	for (char i = 0; i < 8; i++)          // written at the end of line 73 + i
		pos.tail[i] = (i < fine ? POS_DARK : POS_TEXT) | ((2 + fine) & 7);
}

// One write a line, at the same cycle. A loop must not straddle a page (findings, F8); lab/run.py checks that.
__noinline void pos_crunch(void) { for (char i = 0; i < POS_ROWS; i++) { DELAY(63 - 15); vic.ctrl1 = pos.crunch[i]; } }
#pragma align(pos_crunch, 128)
__noinline void pos_tail(void) { for (char i = 1; i < 8; i++) { DELAY(63 - 15); vic.ctrl1 = pos.tail[i]; } }
#pragma align(pos_tail, 128)

// To be used right after STABILISE in an interrupt at line POS_LINE.
#define POSITION() do { \
	vic.ctrl1 = POS_DARK | 4; \
	DELAY(POS_W0); DELAY(POS_W0); \
	pos_crunch(); \
	DELAY(POS_W1); \
	pos_delay(); \
	pos_tail(); } while (0)
#ifndef POS_W0
#define POS_W0 84                         // measured: the first crunch write in line 48, cycle 60
#define POS_W1 19                         // measured: the write pair begins in line 73, cycles 3 to 7
#endif

#endif
