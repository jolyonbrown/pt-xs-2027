// Test program for both blocks in one picture: POSITION, then ROW_MODES on the rows below. Random settings, new whenever the
// main program is ready with them; the main program keeps the interrupt entry jittering.
#include <c64/cia.h>
#include "blocks.h"

#ifndef SEED
#define SEED 1
#endif
__export char mode[25];
__export char shown[64];                  // the modes of both sets; entry 0 and 32: how many rows
char work[256];

__hwinterrupt void rows_irq(void);

__hwinterrupt void pos_irq(void)
{
	STABILISE(ENTRY);
	POSITION_ONLY();
	BOTH_TO_ROWS(rows_irq);
	vic.intr_ctrl = 0xff;
}

__hwinterrupt void rows_irq(void)
{
	STABILISE(ENTRY);
	ROW_MODES();
	BOTH_TO_POSITION(pos_irq);
	vic.intr_ctrl = 0xff;
}

unsigned seed = SEED;
char rnd(void) { seed = seed * 25173 + 13849; return seed >> 8; }

void next(void)
{
	char fine = rnd() & 7, n = BOTH_ROWS(fine);
	for (char r = 1; r < 25; r++) {
		char k = rnd() & 3;
		mode[r] = k == 0 ? ROW_NORMAL : k == 1 ? ROW_DROP : 1 + rnd() % 36;
	}
	position_prepare(rnd() % 25, rnd() % 40, fine, 7);
	rows_next = rows_prepare(mode, BOTH_TOP(fine), n);
	for (char r = 1; r < 25; r++) shown[(char)(rows_next - 1) + r] = mode[r];
	shown[(char)(rows_next - 1)] = n;
	pos_ready = true;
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
	for (unsigned i = 0; i < 1024; i++) {
		((char *)0x0400)[i] = 0x81 + (rnd() & 15);
		((char *)0xd800)[i] = 1 + (rnd() & 3);
	}
	next();
	rows_start = rows_next; rows_rewind(); pos_take();
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;
	*(vbyte *)0xdd04 = 62;
	*(vbyte *)0xdd05 = 0;
	sync_timer();
	*(vbyte *)0x01 = 0x35;
	*(void **)0xfffe = pos_irq;
	vic.raster = POS_LINE;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	COUNT_IDLE();
	char i = 0;
	for (;;) {
		i += 3;
		work[i]++;
		if (work[i] & i) work[(char)(i ^ 0x55)] += i;
		if (!i && !pos_ready) next();
	}
	return 0;
}
