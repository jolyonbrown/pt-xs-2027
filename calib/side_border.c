// Calibration 2: opened side borders in C, with no inline assembly.
//
// The border starts when the beam passes the right-hand compare position, which is X=335 with
// CSEL=0 and X=344 with CSEL=1 (Bauer 3.9). Switching CSEL from 1 to 0 after 335 and before 344
// means neither compare matches and the border never starts.
//
//  BAD=0  200 lines without badlines (DEN is 0 in line $30), an even 63 cycles each
//  BAD=1  a normal text screen: every 8th line the VIC takes 40-43 cycles from the CPU,
//         and the CPU has just enough left for the two writes
//  PHASE  the delay that places the write; swept by check_side_border.py
#include <c64/vic.h>
#include <c64/cia.h>
#include "cyc.h"

#ifndef BAD
#define BAD 0
#endif
#ifndef PHASE                 // the value that puts the write in cycle 56
#define PHASE (BAD ? 33 : 31) // (without badlines the loop's LDX # comes before the first write)
#endif
#define IRQ_LINE 48            // the DEN write must come after line $30

char work[256];

// STA $D016 (CSEL=0) and 6 cycles later STA $D016 (CSEL=1): LDA #, STA, LDA #, STA = 12 cycles
#ifndef V0
#define V0 0x00
#define V1 0x08
#endif
#ifndef REG
#define REG 0xd016                // check_surprise.py also writes a colour register instead
#endif
#define OPEN()    *(vbyte *)REG = V0; *(vbyte *)REG = V1
#define LINE(n)   OPEN(); DELAY((n) - 12)

__hwinterrupt void irq(void)
{
	STABILISE(41);
	vic.ctrl1 = 0x1b;             // DEN back on after line $30: opens the vertical border only
	DELAY(PHASE);
#if !BAD
	DELAY(63); DELAY(63);         // start two lines later
#endif
#if BAD
	LINE(63);                     // line 49
	OPEN(); DELAY(8);             // line 50: leaves the next STA's opcode fetch for cycle 10
	LINE(63 - 2);                 // line 51, a badline: the VIC stops the STA from its third
	                              // cycle (12) to cycle 54, so its write is in cycle 56.
	                              // The 2 is the loop's own LDY #
	for (char i = 0; i < 25; i++) // lines 52-251, the last three of them already below the text
	{
		LINE(63); LINE(63); LINE(63); LINE(63); LINE(63); LINE(63);
		OPEN(); DELAY(8);         // the line before a badline
		LINE(63 - 7);             // the badline; the 7 is the loop's own DEY, BEQ, JMP
	}
#else
	for (char i = 0; i < 25; i++)
	{
		LINE(63); LINE(63); LINE(63); LINE(63); LINE(63); LINE(63); LINE(63);
		LINE(63 - 7);             // the loop's own DEX, BEQ, JMP
	}
#endif
	vic.color_border = VCOL_LT_BLUE;
#if !BAD
	vic.ctrl1 = 0x0b;             // DEN off again, before the next line $30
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
	while (vic.raster != 255) ;
	while (vic.raster != 0) ;
	*(vbyte *)0xdd04 = 62;
	*(vbyte *)0xdd05 = 0;
	sync_timer();

	*(vbyte *)0x01 = 0x35;
	*(void **)0xfffe = irq;
	vic.color_border = VCOL_LT_BLUE;
	vic.color_back = VCOL_RED;
	*(vbyte *)0x3fff = 0;         // what the VIC shows in the idle state
	vic.raster = IRQ_LINE;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
#if BAD
	vic.ctrl1 = 0x1b;
	for (int i = 0; i < 1000; i++)
		((char *)0x0400)[i] = i, ((char *)0xd800)[i] = 1;
#endif
	for (char i = 0;; i += 3)
	{
		work[i]++;
		if (work[i] & i)
			work[(char)(i ^ 0x55)] += i;
	}
	return 0;
}
