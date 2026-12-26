// Test program for POSITION in blocks.h: new pseudo-random parameters every frame, over a main program that keeps
// the interrupt entry jittering. -dCHANNEL=n fixes the channel, -dROWS, -dCHARS, -dFINE fix the others.
#include <c64/cia.h>
#include "blocks.h"

#ifndef CHANNEL
#define CHANNEL 7
#endif
__export volatile char rows, chars, fine, frames, shown_rows, shown_chars, shown_fine;
char work[256];

__hwinterrupt void irq(void)
{
	STABILISE(41);
	POSITION();
	shown_rows = rows; shown_chars = chars; shown_fine = fine;
	frames++;
	vic.intr_ctrl = 0xff;
}

#ifndef SEED
#define SEED 1
#endif
unsigned seed = SEED;
char rnd(void) { seed = seed * 25173 + 13849; return seed >> 8; }

void next(void)
{
#ifdef ROWS
	rows = ROWS;
#else
	rows = rnd() % 25;
#endif
#ifdef CHARS
	chars = CHARS;
#else
	chars = rnd() % 40;
#endif
#ifdef FINE_
	fine = FINE_;
#else
	fine = rnd() & 7;
#endif
	position_set(rows, chars, fine, CHANNEL);
}

int main(void)
{
	*(vbyte *)0xdc0d = 0x7f;
	*(vbyte *)0xdd0d = 0x7f;
	READ(0xdc0d); READ(0xdd0d);
	vic.ctrl1 = 0x0b;
	vic.spr_enable = 0;
	vic.color_back = 0;
	vic.color_border = 6;
	*(vbyte *)0x3fff = 0;                 // shown while the VIC is idle
	for (unsigned i = 0; i < 1024; i++) { // solid-ish characters, no two rows alike
		((char *)0x0400)[i] = 0x81 + (rnd() & 15);
		((char *)0xd800)[i] = 1 + (rnd() & 3);
	}
#ifdef FILL                               // for check_channels.py: bytes that differ within every page
	for (char * q = (char *)0x4000; q != (char *)0x8000; q++) *q = (unsigned)q >> 3;
#endif
	next();
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;
	*(vbyte *)0xdd04 = 62;
	*(vbyte *)0xdd05 = 0;
	sync_timer();
	*(vbyte *)0x01 = 0x35;
	*(void **)0xfffe = irq;
	vic.raster = POS_LINE;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	char last = frames, i = 0;
	for (;;) {
		i += 3;
		work[i]++;                        // 2 to 7 cycles, data-dependent path: a jittering entry
		if (work[i] & i) work[(char)(i ^ 0x55)] += i;
		if (frames != last) { last = frames; next(); }
	}
	return 0;
}
