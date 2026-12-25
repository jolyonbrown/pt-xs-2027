// Does the picture depend on the instruction after a write that starts a bad line in mid-line?
// One write per frame of YSCROLL=7 on line 135, then one of three instructions picked by -dNEXT.
// Written to check a level 2 observation of the search without using the search's harness.
#include <c64/vic.h>
#include <c64/cia.h>
#include "cyc.h"

#ifndef NEXT
#define NEXT 0
#endif
#ifndef WAIT
#define WAIT 75                           // write in line 135, cycle 33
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
	vic.ctrl1 = 0x1f;                     // line 135 = $87: YSCROLL 7 makes it a bad line at once
#if NEXT == 0
	WAIT4();                              // LDA abs  $AD
#elif NEXT == 1
	WAIT3();                              // LDA zp   $A5
#else
	*(vbyte *)0x02 = 0x55;                // LDA #    $A9
#endif
	while (vic.raster != 30) ;            // the next frame (or line 286)
	vic.ctrl1 = 0x1b;
	vic.intr_ctrl = 0xff;
}

int main(void)
{
	*(vbyte *)0xdc0d = 0x7f;
	*(vbyte *)0xdd0d = 0x7f;
	READ(0xdc0d); READ(0xdd0d);
	vic.ctrl1 = 0x0b;
	vic.spr_enable = 0;
	for (int i = 0; i < 1000; i++) {      // solid characters in white, on black
		((char *)0x0400)[i] = 0xa0;
		((char *)0xd800)[i] = 1;
	}
	vic.color_back = 0;
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;
	*(vbyte *)0xdd04 = 62;
	*(vbyte *)0xdd05 = 0;
	sync_timer();
	*(vbyte *)0x01 = 0x35;
	*(void **)0xfffe = irq;
	vic.raster = 133;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	vic.ctrl1 = 0x1b;
	for (;;) ;
	return 0;
}
