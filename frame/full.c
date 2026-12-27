// The hardest frame so far, in C: POSITION and all kinds of text row, side borders open beside them, lower and upper border open,
// sprites 4-7 in nine bands, everything moving, with new settings every frame. Plain test graphics.
//
// From line 73 to 261 sprites 4-7 are fetched in EVERY line, so every line loses the same 11 cycles (63 to 10) and timing can be fixed.
// One interrupt runs from line 44 to line 250. Each text row is a unit of 504 cycles, one C function for each kind, chained by a pointer.
// Cycles are Bauer's. No inline assembly apart from the empty statement in blocks.h.
#include <c64/cia.h>
#define POS_RSEL 8
#define POS_EARLY 11
#define POS_STOLEN 11                     // sprites 4-7
#define POS_W0 50                         // measured: 68 cycles less, for first_band()
#define POS_W1 19
#include "blocks.h"

#ifndef MODES
#define MODES 1                           // 0: ordinary rows only
#endif
#ifndef SEED
#define SEED 1
#endif
#define BY(a)    (*(vbyte *)(a))
#define BAND_Y   73                       // first line in which the sprites are fetched
#define BANDS    9
#define IMAGE    12                       // lines of a sprite with a picture; in the other nine its position may change

typedef void (*Unit)(void);

// ---- what the interrupt works from -----------------------------------------------------------------------------
__export volatile char v_open, v_shut, v_base, v_row, v_band, v_first, v_second, v_y, v_end;
__export volatile char v_eight;          // always 8, but the compiler must not know
// JMP to the next unit. A call through a pointer is refused in what an interrupt calls (findings, F13) and would take 14 cycles more. The compiler warns that it cannot
// see what the units use; they use no zero page, which check_full.py makes sure of.
__export volatile char hop[3];
__export volatile char v_more;
// Two sets of everything: entries 0-31 and 32-63 (rows), 0-15 and 16-31 (bands).
struct Rows2 { char lo[64], hi[64], band[64], y[64]; };
struct Vals  { char first[64], second[64]; };
struct Bands { char x4[32], x5[32], x6[32], x7[32], hi[32]; };
__export volatile struct Rows2 u;
#pragma align(u, 256)
__export volatile struct Vals uv;
#pragma align(uv, 256)
__export volatile struct Bands bands;
#pragma align(bands, 256)
__export volatile char set_now, set_new, base_new, open_new, end_new;      // prepared by the main program, taken with pos_ready
__export volatile unsigned frames, late;                 // pictures shown; pictures that had to repeat the settings before

// ---- one line: the border is opened in cycle 56; $D016 is put back in cycle 12 of the next line; 36 cycles are free ------
#define SHUT()   BY(0xd016) = v_shut
#define OPEN()   BY(0xd016) = v_open
#define KEEP(r)  do { char k_ = ((vbyte *)0x1000)[r]; } while (0)     // 4 cycles; holds r in an index register, or the writes are swapped (findings, F12)
#define KEEP5(r) do { char k_ = ((vbyte *)0x10ff)[r]; } while (0)     // the same, 5 cycles, for 1 <= r

// Lines 2 to 6 after a row's first line, the same for every kind: the sprites' next places, and what the next unit needs.
// Entry k+1 of the tables: `first` and `second` belong to unit k, the rest to unit k+1.
__noinline void common(void)
{
	vic.ctrl1 = v_base; v_row++; DELAY(16); OPEN();
	SHUT(); { char b = v_band; BY(0xd008) = bands.x4[b]; BY(0xd00a) = bands.x5[b]; BY(0xd00c) = bands.x6[b]; BY(0xd00e) = bands.x7[b]; } OPEN();
	SHUT(); { char b = v_band; BY(0xd010) = bands.hi[b]; char y = v_y; BY(0xd009) = y; BY(0xd00b) = y; BY(0xd00d) = y; BY(0xd00f) = y; } DELAY(4); OPEN();
	SHUT(); { char r = v_row; v_first = uv.first[r]; v_second = uv.second[r]; v_y = u.y[r]; } DELAY(8); OPEN();
	SHUT(); { char r = v_row; v_band = u.band[r]; hop[1] = u.lo[r]; hop[2] = u.hi[r]; } DELAY(8); OPEN();
	SHUT();
}
#define BEGIN() OPEN(); SHUT(); common()                  // line 1. The first unit has no time for more

// An ordinary row. In its first line the VIC leaves 8 cycles between two openings, so all three values have to be in registers.
__noinline void unit_normal(void)
{
	BEGIN();
	DELAY(22);
	{
		char x = v_shut, i = v_eight, a = v_open;
		BY(0xd016) = a;
		BY(0xd016) = x;
		((vbyte *)0xd00e)[i] = a;         // $D016 again, a cycle slower than STA $D016: the write is in 56, the first possible cycle
	}
	SHUT();
	DELAY(14);
}

// No bad line in the row's first line; the display goes on again at the end of it (or, after a partial row, is still on).
#define DROP() \
	BEGIN(); \
	vic.ctrl1 = v_first; DELAY(22); OPEN(); \
	SHUT(); \
	{ char y = v_second; KEEP(y); DELAY(28); OPEN(); vic.ctrl1 = y; SHUT(); }
__noinline void unit_drop(void) { DROP(); DELAY(10); }

// The first m columns keep the row above. The bad line begins in cycle 14 + m, too late for the border: this line stays shut.
// Three columns are characters $FF in the colour of the next opcode's low four bits (Bauer 3.14.6). late_m() ends with the write, so that is RTS, $60: black.
#define PART(m) __noinline void late_##m(void) { \
	char y = v_first; KEEP(y); char x = v_second; KEEP(x); DELAY(8); OPEN(); \
	vic.ctrl1 = y; \
	if (m == 3) KEEP5(x); else DELAY(m + 2); \
	vic.ctrl1 = x; } \
__noinline void part_##m(void) { BEGIN(); late_##m(); SHUT(); DELAY(10); }
PART(1) PART(2) PART(3) PART(4) PART(5) PART(6) PART(7) PART(8) PART(9) PART(10) PART(11) PART(12)
PART(13) PART(14) PART(15) PART(16) PART(17) PART(18) PART(19) PART(20) PART(21) PART(22) PART(23) PART(24)
PART(25) PART(26) PART(27) PART(28) PART(29) PART(30) PART(31) PART(32) PART(33) PART(34) PART(35) PART(36)

// After the last row: no more bad lines, borders open to line 250, and 24 rows (RSEL 0) before line 251 so that the lower border stays open.
__export volatile char endline[8];
#pragma align(endline, 8)
#ifndef END_W
#define END_W 20
#endif
__noinline void unit_end(void)
{
	DROP();
	v_more = 0;
	DELAY(END_W);
	for (char c = v_end; c; c--) { OPEN(); SHUT(); vic.ctrl1 = endline[c]; DELAY(23); }
}
#pragma align(unit_end, 256)

const Unit kinds[38] = { unit_normal,
part_1, part_2, part_3, part_4, part_5, part_6, part_7, part_8, part_9, part_10, part_11, part_12,
part_13, part_14, part_15, part_16, part_17, part_18, part_19, part_20, part_21, part_22, part_23, part_24,
part_25, part_26, part_27, part_28, part_29, part_30, part_31, part_32, part_33, part_34, part_35, part_36,
unit_drop };
#define DROPPED 37
char kind_lo[38], kind_hi[38];            // the same addresses as bytes: much quicker to look up

__noinline void rows(void)
{
	do ((Unit)hop)(); while (v_more);
}

void first_band(void)
{
	char b = set_now >> 1;
	BY(0xd008) = bands.x4[b]; BY(0xd00a) = bands.x5[b]; BY(0xd00c) = bands.x6[b]; BY(0xd00e) = bands.x7[b]; BY(0xd010) = bands.hi[b];
	SHUT();                               // this picture's XSCROLL
}

void take(void)
{
	if (pos_ready) { set_now = set_new; v_base = base_new; v_open = open_new; v_shut = open_new | 8; v_end = end_new; pos_take(); } else late++;
	char r = set_now + 1;
	v_row = r; v_band = u.band[r]; v_y = u.y[r]; hop[1] = u.lo[r]; hop[2] = u.hi[r];
	BY(0xd009) = BAND_Y; BY(0xd00b) = BAND_Y; BY(0xd00d) = BAND_Y; BY(0xd00f) = BAND_Y;
	v_more = 1;
	frames++;
}

#ifndef ZERO_W
#define ZERO_W 3
#endif
__hwinterrupt void irq(void)
{
	STABILISE(ENTRY);
	first_band();
	POSITION_ONLY();
	if (!pos.fine) DELAY(ZERO_W);         // so that both ways here take the same time
	rows();
	SHUT();
	take();
	vic.intr_ctrl = 0xff;
}

// ---- the main program: the next picture ------------------------------------------------------------------------
__export char mode[25], shown[64];        // shown: for the check
char static_band[8][24], static_y[8][24]; // for unit k at each fine position
char wave[256];                           // kind of row: partial 1..36, then dropped, then ordinary
char sine[256];                           // 0..255
char xlo[256], xhi[256];                  // sprite positions, 0..382. Above 392 a sprite shows a line lower, and near its own fetch (from 418 on) in part or not at all
unsigned t = SEED * 97;

void tables(void)
{
	for (char i = 0; i < 128; i++) {      // two parabolas are round enough
		unsigned q = (unsigned)i * (128 - i);        // 0..4096
		char v = q >> 5;                  // 0..128
		if (v > 127) v = 127;
		sine[i] = 128 + v; sine[i + 128] = 128 - v;
	}
	for (unsigned i = 0; i < 256; i++) { char m = MODES ? sine[i] >> 2 : 0; wave[i] = m > 48 ? 0 : m > 36 ? DROPPED : m; }
	for (unsigned i = 0; i < 256; i++) { unsigned x = sine[i] + (sine[i] >> 1); xlo[i] = x; xhi[i] = x >> 8; }
	for (char f = 0; f < 8; f++)
		for (char k = 1; k < 24; k++) {
			unsigned w = 74 + f + 8 * (k - 1) + 3;         // unit k writes X in line w, $D010 and Y in line w + 1
			char b = 0, a = 0;
			while (b < BANDS - 1 && w > 74 + 21 * b + IMAGE - 1) b++;
			while (a < BANDS && w + 1 >= 74 + 21 * (a + 1)) a++;
			static_band[f][k] = b;
			static_y[f][k] = a < BANDS - 1 ? BAND_Y + 21 * (a + 1) : BAND_Y;
		}
	for (char m = 0; m < 38; m++) { unsigned a = (unsigned)kinds[m]; kind_lo[m] = a; kind_hi[m] = a >> 8; }
	for (char c = 0; c < 8; c++) endline[c] = c <= 2 ? 0x13 : 0x1b;       // written in line 252 - c. YSCROLL 3: no line from 244 to 250 is a bad line
}

void prepare(void)
{
	char s = t, sx = sine[s], sy = sine[(char)(s * 2 + 64)];
	unsigned px = sx + (sx >> 2);         // 0..318
	char rows_ = sy >> 4, fine = 7 - ((sy >> 1) & 7), chars = px >> 3, xs = 7 - (px & 7);
	char set = set_new ^ 32, n = BOTH_ROWS(fine), y = BOTH_TOP(fine) & 7, l = 74 + fine + 8 * n;
	position_prepare(rows_, chars, fine, 7);
	base_new = 0x18 | y;
	open_new = xs;
	const char * sb = static_band[fine], * yy = static_y[fine];
	const char below = 0x18 | ((y - 1) & 7), none = 0x18 | ((y + 5) & 7);
	bool after = false;
	char i = set + 1, bs = set >> 1, w = s;
	shown[set] = n;
	for (char k = 1; k < n; k++, i++) {
		char m = wave[w];
		w += 7;                           // after the read: `w += 7; wave[w]` reads past the end of the table instead of wrapping (findings, F14)
		shown[i] = m;
		u.lo[i] = kind_lo[m]; u.hi[i] = kind_hi[m]; u.band[i] = bs + sb[k]; u.y[i] = yy[k];
		if (m == DROPPED) { uv.first[i + 1] = none; uv.second[i + 1] = after ? none : base_new; after = false; }
		else { uv.first[i + 1] = below; uv.second[i + 1] = base_new; after = m != 0; }
	}
	unsigned a = (unsigned)unit_end;
	u.lo[i] = a; u.hi[i] = a >> 8; u.band[i] = bs + sb[n]; u.y[i] = yy[n];
	uv.first[i + 1] = l == 251 ? none & 0xf7 : none; uv.second[i + 1] = l >= 248 ? 0x13 : 0x1b;
	end_new = l < 250 ? 250 - l : 0;
	char ph = s;
	for (char b = bs; b < bs + BANDS; b++, ph += 9) {
		char p5 = ph + 40, p6 = ph + s, p7 = p6 + 77, h = 0;
		if (xhi[ph]) h |= 0x10; if (xhi[p5]) h |= 0x20; if (xhi[p6]) h |= 0x40; if (xhi[p7]) h |= 0x80;
		bands.x4[b] = xlo[ph]; bands.x5[b] = xlo[p5]; bands.x6[b] = xlo[p6]; bands.x7[b] = xlo[p7]; bands.hi[b] = h;
	}
	set_new = set;
	t++;
	pos_ready = true;
}

int main(void)
{
	BY(0xdc0d) = 0x7f; BY(0xdd0d) = 0x7f;
	READ(0xdc0d); READ(0xdd0d);
	vic.ctrl1 = 0x0b;
	vic.spr_enable = 0;
	vic.color_back = 0; vic.color_border = 6;
	BY(0x3fff) = 0;
	unsigned r = SEED;
	for (unsigned i = 0; i < 1024; i++) {
		r = r * 25173 + 13849;
		((char *)0x0400)[i] = 0x81 + ((r >> 8) & 15); ((char *)0xd800)[i] = 1 + ((r >> 12) & 3);
	}
	for (char i = 0; i < 63; i++) ((char *)0x0340)[i] = i < 3 * IMAGE ? 0xff : 0;     // block 13
	for (char i = 0; i < 8; i++) ((char *)0x07f8)[i] = 13;
	BY(0xd017) = 0; BY(0xd01d) = 0; BY(0xd01b) = 0; BY(0xd01c) = 0;
	for (char i = 4; i < 8; i++) ((vbyte *)0xd027)[i] = 6 + i;
	v_eight = 8; hop[0] = 0x4c;            // written here, or the compiler takes a volatile variable for a constant (findings, F15)
	tables();
	prepare();
	take();
	late = 0;
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;
	BY(0xdd04) = 62; BY(0xdd05) = 0;
	sync_timer();
	BY(0x01) = 0x35;
	*(void **)0xfffe = irq;
	vic.spr_enable = 0xf0;
	vic.raster = POS_LINE;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
#if COUNT == 3                            // for cpu_time.py: how long does prepare() take?
	vic.intr_enable = 0; vic.ctrl1 = 0x0b; vic.spr_enable = 0;
	for (;;) { prepare(); idle++; }
#endif
	COUNT_IDLE();
	for (;;) {
		while (pos_ready) idle++;
		prepare();
	}
	return 0;
}
