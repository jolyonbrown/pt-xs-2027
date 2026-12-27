// Test program for ROW_MODES in blocks.h: every frame another random choice for each of the 24 rows.
#include <c64/cia.h>
#include "blocks.h"

#ifndef SEED
#define SEED 1
#endif
__export char mode[25];
__export char shown[64];                  // the modes of both sets
char work[256];

__hwinterrupt void irq(void)
{
	STABILISE(ENTRY);
	ROW_MODES();
	vic.intr_ctrl = 0xff;
}

unsigned seed = SEED;
char rnd(void) { seed = seed * 25173 + 13849; return seed >> 8; }

void next(void)
{
	for (char r = 1; r < 25; r++) {
#ifdef MODE
		mode[r] = MODE;
#else
		char k = rnd() & 3;
		mode[r] = k == 0 ? ROW_NORMAL : k == 1 ? ROW_DROP : 1 + rnd() % 36;
#endif
	}
	while ((rows_i ^ rows_start) & 32) ;
	for (char r = 1; r < 25; r++) shown[(rows_start ^ 33) + r] = mode[r];
	rows_set(mode);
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
	*(vbyte *)0x3fff = 0;
	for (unsigned i = 0; i < 1000; i++) {
		((char *)0x0400)[i] = 0x81 + (rnd() & 15);
		((char *)0xd800)[i] = 1 + (rnd() & 3);
	}
	next();
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;
	*(vbyte *)0xdd04 = 62;
	*(vbyte *)0xdd05 = 0;
	sync_timer();
	*(vbyte *)0x01 = 0x35;
	*(void **)0xfffe = irq;
	rows_begin();
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	vic.ctrl1 = 0x1b;
	COUNT_IDLE();
	char i = 0;
	for (;;) {
		i += 3;
		work[i]++;
		if (work[i] & i) work[(char)(i ^ 0x55)] += i;
		if (!i && !((rows_i ^ rows_start) & 32)) next();
	}
	return 0;
}
