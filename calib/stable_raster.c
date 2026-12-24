// Calibration 1: a stable raster interrupt in C, with no inline assembly.
//
//  - Once, with the screen off: find the exact raster phase by sampling $D012 in a loop one
//    cycle shorter than a raster line, then start CIA2 timer A with a period of 63 cycles.
//    From then on the timer is a copy of the raster's horizontal position.
//  - In the interrupt: the timer says how late this entry is, and the slide waits the rest.
//    The slide alternates between two copies of the value so that the handler uses both X and
//    Y: Oscar64 v1.32.273 saves the wrong one when only one is used (findings, F2).
//
// -dSTABLE=0 builds the control: the same handler with the slide given a constant.
#include <c64/vic.h>
#include <c64/cia.h>
#include "cyc.h"

#ifndef STABLE
#define STABLE 1
#endif
#ifndef TBASE
#define TBASE 41     // timer value at the latest possible entry; measured by check_stable.py
#endif
#define IRQ_LINE 100

volatile char copy, zero;
__export volatile char entry_t;  // timer value at the last interrupt, for the lab to read
char work[256];

__hwinterrupt void irq(void)
{
	char t = TA_LO;
	entry_t = t;
#if STABLE
	t -= TBASE;
#else
	t = zero;                             // same code, no correction
#endif
	copy = t;
	char u = copy;
	SLIDE1(t,0); SLIDE1(u,1); SLIDE1(t,2); SLIDE1(u,3); SLIDE1(t,4); SLIDE1(u,5); SLIDE1(t,6);
	vic.color_border = VCOL_WHITE;
	vic.color_back   = VCOL_RED;
	WAIT4(); WAIT4(); WAIT4();
	vic.color_border = VCOL_BLUE;
	vic.color_back   = VCOL_BLACK;
	vic.intr_ctrl = 0xff;
}

int main(void)
{
	*(vbyte *)0xdc0d = 0x7f;              // no CIA interrupts: neither jitter nor KERNAL
	*(vbyte *)0xdd0d = 0x7f;
	READ(0xdc0d); READ(0xdd0d);
	vic.ctrl1 = 0x0b;                     // screen off, no badlines
	vic.spr_enable = 0;
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;             // badlines are decided at line $30: now they are off
	*(vbyte *)0xdd04 = 62;                // period 63: one raster line
	*(vbyte *)0xdd05 = 0;
	sync_timer();

	*(vbyte *)0x01 = 0x35;                // KERNAL and BASIC out, I/O in
	*(void **)0xfffe = irq;
	vic.raster = IRQ_LINE;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	vic.ctrl1 = 0x1b;                     // screen on
	                                      // (interrupts are already enabled: BASIC's SYS)
	// The program being interrupted: instructions of 2 to 7 cycles and a data-dependent path,
	// so that its length has no simple ratio to the frame and the entry really jitters.
	for (char i = 0;; i += 3)
	{
		work[i]++;
		if (work[i] & i)
			work[(char)(i ^ 0x55)] += i;
	}
	return 0;
}
