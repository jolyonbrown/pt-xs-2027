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
struct Position { char crunch[POS_ROWS], tail[8], rows, chars, fine; };
__export struct Position pos, pos_new;     // on show; prepared by position_set()
struct Pair pos_new_p;
volatile bool pos_ready;
// The trigger stops the CPU until cycle 55, whatever cycle it was in. So the write after it is always in cycle 62.
PAIR(pos_delay, vic.ctrl1 = pos.tail[0])
#pragma align(pos_delay, 64)

// Fills pos_new. Not while pos_ready is set: the values set before are not on show yet.
void position_prepare(char rows, char chars, char fine, char channel)
{
	for (char i = 0; i < POS_ROWS; i++)   // written at the end of line 48 + i: is that line a bad line after all?
		pos_new.crunch[i] = POS_DARK | ((i < rows ? i : i + 4) & 7);
	char m = 39 - chars;                  // the trigger is in cycle 15 + m
	pos_new_p.d = m % 5;
	pos_new_p.k = m / 5 + 1;
	pos_new_p.first = POS_DARK | (1 ^ channel);
	pos_new_p.second = POS_DARK | 1;    // YSCROLL = 1: line 73 becomes a bad line
	for (char i = 0; i < 8; i++)          // written at the end of line 73 + i
		pos_new.tail[i] = (i < fine ? POS_DARK : POS_TEXT) | ((2 + fine) & 7);
	pos_new.rows = rows; pos_new.chars = chars; pos_new.fine = fine;    // for the caller and the checks
}

// Shown from the next picture on.
void position_set(char rows, char chars, char fine, char channel)
{
	while (pos_ready) ;
	position_prepare(rows, chars, fine, channel);
	pos_ready = true;
}

// One write a line, at the same cycle. A loop must not straddle a page (findings, F8); lab/run.py checks that.
__noinline void pos_crunch(void) { for (char i = 0; i < POS_ROWS; i++) { DELAY(63 - 15); vic.ctrl1 = pos.crunch[i]; } }
#pragma align(pos_crunch, 128)
#ifndef POS_STOLEN
#define POS_EARLY 0                       // with stolen cycles the write must come earlier in the loop
#define POS_STOLEN 0                      // cycles that sprites take from each line from 73 on (sprites 4-7: 11). None may be fetched in lines 44-72
#endif
// Ends in line 73 + fine, so that the next interrupt can come from line 77 + fine on.
__noinline void pos_tail(void) { for (char i = 0; i < pos.fine; i++) { DELAY(63 - 17 - POS_STOLEN - POS_EARLY); vic.ctrl1 = pos.tail[i + 1]; if (POS_EARLY) DELAY(POS_EARLY); } }
#pragma align(pos_tail, 128)

void pos_take(void)
{
	pos = pos_new;
	pos_delay_p.d = pos_new_p.d; pos_delay_p.k = pos_new_p.k;
	pos_delay_p.first = pos_new_p.first; pos_delay_p.second = pos_new_p.second;
	pos_ready = false;
}

// To be used right after STABILISE in an interrupt at line POS_LINE. Before the first one: position_set(), pos_take().
#define POSITION() do { POSITION_ONLY(); if (pos_ready) pos_take(); } while (0)
#define POSITION_ONLY() do { \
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

// ---------------------------------------------------------------------------------------------------------------
// ROW_MODES: each of the text rows 1-24 is shown normally, in part, or not at all (P4 and P8 of the search).
//   ROW_NORMAL
//   1..36       partial: the first n columns keep what the row above showed, three columns are blank, the rest is the
//               row's own. Shown one line lower than normal, with the last pixel line of the characters on top.
//   ROW_DROP    removed: only one pixel line of the row above is left. All other rows stay where they are.
// One interrupt per row, three lines before it starts. rows_set() is for the ordinary screen: YSCROLL 3, row r in line 51 + 8 * r. The three blank columns are characters $FF in the colour of the low
// four bits of the next opcode (Bauer 3.14.6). That is the RTS of the function, $60, so they are black: the background must be too.
// No DMA delay: the display is on, or the write comes too late in the line, so memory is not at risk (check_rows.py).
#define ROW_NORMAL 0
#define ROW_DROP   0xff
#define ROWS_LINE(r) (48 + 8 * (r))
PAIR(row_pair, )
#pragma align(row_pair, 64)
// Two sets of parameters, entries 0-31 and 32-63. One is on show while rows_set() fills the other.
struct Rows { char d[64], k[64], first[64], line[64]; };
__export struct Rows rows_p;
#pragma align(rows_p, 256)
__export volatile char rows_i = 1, rows_start = 1;   // the row whose interrupt comes next; where the next picture starts

// Fills the set that is not on show, for n rows of which the first starts in line `top`, and returns what rows_start has to become.
// Row 0 is always normal. YSCROLL is top & 7. Entry 0 of a set holds the second value of all its writes, line 0 ends it.
char rows_prepare(const char * mode, char top, char n)
{
	char page = rows_start ^ 33;          // 0 or 32
	bool after_partial = false;
	const char y = top & 7;
	for (char r = 1; r < n; r++) {
		char m = mode[r], d = 3, k = 11, first = 0x18 | y;
		if (m == ROW_DROP) {              // no bad line in the row's first line L, then display on at its end, too late to fetch
			first = 0x18 | ((y + 5) & 7);
			if (after_partial) k = 12;    // that row still has its last line to show: restore in line L + 1 instead
		} else if (m) {                   // display on at the end of line L - 1, bad line from cycle 14 + m of line L on
			d = (m + 12) % 5; k = (m + 12) / 5; first = 0x18 | ((y - 1) & 7);
		}
		after_partial = m && m != ROW_DROP;
		char i = page + r;
		rows_p.d[i] = d; rows_p.k[i] = k; rows_p.first[i] = first;
		rows_p.line[i] = top - 3 + 8 * r;
	}
	rows_p.first[page] = 0x18 | y;
	rows_p.line[page + n] = 0;
	return page + 1;
}

// 25 entries. Shown from the next picture on. Waits if the modes set before are not on show yet.
void rows_set(const char * mode)
{
	while ((rows_i ^ rows_start) & 32) ;
	rows_start = rows_prepare(mode, 51, 25);
}

// The next picture's rows start here.
void rows_rewind(void) { rows_i = rows_start; row_pair_p.second = rows_p.first[(char)(rows_start - 1)]; }

// Call once after the first rows_set(), with interrupts off.
void rows_begin(void) { rows_rewind(); vic.raster = ROWS_LINE(1); }

// To be used right after STABILISE in an interrupt at line ROWS_LINE(1). Sets the line of the next one.
#define ROW_MODES() do { \
	char i_ = rows_i; \
	row_pair_p.d = rows_p.d[i_]; row_pair_p.k = rows_p.k[i_]; row_pair_p.first = rows_p.first[i_]; \
	DELAY(ROWS_W); \
	row_pair(); \
	rows_i++; \
	if (!rows_p.line[rows_i]) rows_rewind(); \
	vic.raster = rows_p.line[rows_i]; } while (0)
#ifndef ROWS_W
#define ROWS_W 44                         // measured: the first write in line L - 1, cycle 58 + d
#endif

// ---------------------------------------------------------------------------------------------------------------
// Both in one picture: POSITION sets where the text starts, ROW_MODES works on the rows below its first. Two interrupt handlers take turns;
// the program defines them (blocks/both.c): POSITION_ONLY(); BOTH_TO_ROWS(rows); and ROW_MODES(); BOTH_TO_POSITION(position).
// position_prepare(), rows_next = rows_prepare(mode, BOTH_TOP(fine), BOTH_ROWS(fine)), then pos_ready = true: both change in the same picture.
#define BOTH_TOP(fine)   (74 + (fine))
#define BOTH_ROWS(fine)  ((char)(177 - (fine)) >> 3)       // the last row starts in line 243 or before
__export volatile char rows_next = 1;
#define BOTH_TO_ROWS(handler) do { *(void **)0xfffe = handler; vic.raster = rows_p.line[rows_i]; } while (0)
#define BOTH_TO_POSITION(handler) do { \
	if (rows_i == rows_start) { \
		if (pos_ready) { rows_start = rows_next; rows_rewind(); pos_take(); } \
		*(void **)0xfffe = handler; vic.raster = POS_LINE; } } while (0)


#endif
