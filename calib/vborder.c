// When does the VIC compare the line number with the top and bottom of the window?
// One write per frame that clears RSEL, on line LINE; -dWAIT=n moves it by whole cycles. Written to
// check a level 1 result of the search (B9) without using the search's harness.
#include <c64/vic.h>
#include <c64/cia.h>
#include "cyc.h"

#ifndef LINE
#define LINE 51
#endif
#ifndef WAIT
#define WAIT 60
#endif
#ifndef RESTORE
#define RESTORE 100                       // raster low byte at which RSEL is set again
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
	vic.ctrl1 = 0x14;                     // RSEL 0, YSCROLL 4: no badline on lines 49-51, 249-251
	while (vic.raster != RESTORE) ;
	vic.ctrl1 = 0x1c;
	vic.intr_ctrl = 0xff;
}

int main(void)
{
	*(vbyte *)0xdc0d = 0x7f;
	*(vbyte *)0xdd0d = 0x7f;
	READ(0xdc0d); READ(0xdd0d);
	vic.ctrl1 = 0x0b;
	vic.spr_enable = 0;
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;
	*(vbyte *)0xdd04 = 62;
	*(vbyte *)0xdd05 = 0;
	sync_timer();
	*(vbyte *)0x01 = 0x35;
	*(void **)0xfffe = irq;
	vic.raster = LINE - 2;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	vic.ctrl1 = 0x1c;
	for (;;) ;
	return 0;
}
