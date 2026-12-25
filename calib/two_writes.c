// Two timed writes to $D011 per frame: value A, then the normal value again. Written to check level 2
// results of the search without using the search's harness (calib/check_two_writes.py).
// With -dHOLD, A is written at the bottom of the frame instead and only the second write is timed.
#include <c64/vic.h>
#include <c64/cia.h>
#include "cyc.h"

#ifndef IRQLINE
#define IRQLINE 128
#endif
#ifndef WAIT
#define WAIT 105                          // the first write lands in line IRQLINE + 1, cycle 21 + WAIT
#endif
#ifndef GAP
#define GAP 21                            // cycles from the first write to the second
#endif
#ifndef AVAL
#define AVAL 0x1c
#endif
#define TBASE 41                          // as in stable_raster.c: same code in front

volatile char copy;
__export volatile char entry_t;

__hwinterrupt void irq(void)
{
	char t = TA_LO;
	entry_t = t;
	t -= TBASE;
	copy = t;
	char u = copy;
	SLIDE1(t,0); SLIDE1(u,1); SLIDE1(t,2); SLIDE1(u,3); SLIDE1(t,4); SLIDE1(u,5); SLIDE1(t,6);
	DELAY(WAIT);
#ifndef HOLD
	vic.ctrl1 = AVAL;
	DELAY(GAP - 6);
#endif
	vic.ctrl1 = 0x1b;
#ifdef HOLD
	while (vic.raster != 30) ;            // the next frame's line 30, or 286
	vic.ctrl1 = AVAL;
#endif
	vic.intr_ctrl = 0xff;
}

int main(void)
{
	*(vbyte *)0xdc0d = 0x7f;
	*(vbyte *)0xdd0d = 0x7f;
	READ(0xdc0d); READ(0xdd0d);
	vic.ctrl1 = 0x0b;
	vic.spr_enable = 0;
	vic.color_back = 0;
	unsigned r = 1;
	for (int i = 0; i < 1000; i++) {      // no two rows alike, no blanks
		r = r * 25173 + 13849;
		((char *)0x0400)[i] = 0x81 + ((r >> 8) & 15);
		((char *)0xd800)[i] = 1 + ((r >> 12) & 3);
	}
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;
	*(vbyte *)0xdd04 = 62;
	*(vbyte *)0xdd05 = 0;
	sync_timer();
	*(vbyte *)0x01 = 0x35;
	*(void **)0xfffe = irq;
	vic.raster = IRQLINE;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	vic.ctrl1 = 0x1b;
	for (;;) ;
	return 0;
}
