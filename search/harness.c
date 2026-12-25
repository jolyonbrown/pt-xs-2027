// Search harness: a stable raster interrupt that calls an instruction stream the lab writes into RAM.
//
// Built from the calibrated pieces in lab/include/cyc.h (sync_timer, STABILISE). The lab stops the
// machine at main(), pokes cfg_screen and cfg_irq, and lets the set-up run. From then on, once a
// frame at raster line cfg_irq, the interrupt removes its jitter and calls STREAM.
//
// Memory seen by the VIC is filled completely, so no picture can depend on power-on contents.
// Offsets inside each of the four 16K banks:
//   0000 pattern   0200 sprite shapes (blocks 8-15)   0400,0800 other screens (bank 1 only)
//   0c00 screen    1000 font   1800 second font   2000-3fff bitmap, 39ff and 3fff idle bytes
// The program itself sits at 1000-1fff of bank 0, where the VIC sees the character ROM instead.
#pragma stacksize( 256 )
#pragma heapsize( 0 )
#pragma region( main, 0x1000, 0x2000, , , {code, data, bss, heap, stack} )
#include <c64/vic.h>
#include <c64/cia.h>
#include "cyc.h"

#define STREAM   0xc400
#ifndef LATEST
#define LATEST   34            // timer at the latest entry is 36; measured, see search/landing.py
#endif
#define P(a)     (*(vbyte *)(a))

enum { TEXT, BITMAP, SPRITES, NOBAD, CAL_NOBAD, CAL_TEXT };

__export volatile char cfg_screen, cfg_irq;
__export volatile char entry_t;

typedef void (*streamfn)(void);

__hwinterrupt void irq(void)
{
	entry_t = TA_LO;
	STABILISE(LATEST);
	((streamfn)STREAM)();
	vic.intr_ctrl = 0xff;
}

static const char colours[15] = {14, 6, 2, 5, 4, 7, 8, 1, 3, 9, 10, 11, 12, 13, 15};

__noinline void fill_bank(char b)
{
	char *base = (char *)((unsigned)b << 14);
	char k = b * 37;
	const char *font = (const char *)0xd000;

	if (b == 1)
	{
		for (unsigned i = 0; i < 0x0c00; i++)
			base[i] = (char)i ^ (char)(i >> 5);
	}
	for (unsigned i = 0; i < 0x400; i++)
		base[0x0c00 + i] = (char)i + k;
	for (char s = 0; s < 8; s++)
	{
		base[0x0ff8 + s] = 8 + s;
		if (b == 1)
			base[0x07f8 + s] = 8 + ((s + 1) & 7), base[0x0bf8 + s] = 8 + ((s + 2) & 7);
		for (char r = 0; r < 21; r++)
		{
			char *p = base + 0x200 + 64 * (unsigned)s + 3 * r;
			p[0] = 0xc0 | r;
			p[1] = 0xff >> (r & 7);
			p[2] = (s << 4) | (r << 1) | 1;
		}
		base[0x200 + 64 * (unsigned)s + 63] = 0xff;
	}
	if (b & 1)                            // banks 0 and 2 show the ROM here
		for (unsigned i = 0; i < 0x1000; i++)
			base[0x1000 + i] = font[i];
	for (unsigned i = 0; i < 0x2000; i++)
		base[0x2000 + i] = font[(i + ((unsigned)b << 9)) & 0x7ff] ^ 0x1b;
	base[0x39ff] = 0x4e;
	base[0x3fff] = 0xb1;
}

__noinline void setup_search(char scr)
{
	*(vbyte *)0x01 = 0x33;                // character ROM visible to the CPU
	fill_bank(0); fill_bank(1); fill_bank(2); fill_bank(3);
	*(vbyte *)0x01 = 0x35;
	for (unsigned i = 0; i < 0x400; i++)
	{
		char c = ((char)i * 7 + (char)(i >> 5)) & 15;
		if (c == 6) c = 1;
		((char *)0xd800)[i] = c;
	}
	for (char i = 0; i < 15; i++)
		P(0xd020 + i) = colours[i];
	for (char s = 0; s < 8; s++)
	{
		P(0xd000 + 2 * s) = 40 + 36 * s;
		P(0xd001 + 2 * s) = 128;
	}
	P(0xd010) = 0xc0;
	P(0xd015) = scr == SPRITES ? 0xff : 0;
	P(0xd016) = scr == BITMAP ? 0x18 : 0x08;
	P(0xd018) = scr == BITMAP ? 0x38 : 0x34;
	P(0xd017) = 0; P(0xd01b) = 0; P(0xd01c) = 0; P(0xd01d) = 0;
	P(0xdd00) = 0x06;                     // VIC bank 1
}

__noinline void setup_cal(char scr)      // the picture of calib/side_border.c
{
	vic.color_border = VCOL_LT_BLUE;
	vic.color_back = VCOL_RED;
	P(0x3fff) = 0;
	if (scr == CAL_TEXT)
		for (int i = 0; i < 1000; i++)
			((char *)0x0400)[i] = i, ((char *)0xd800)[i] = 1;
}

int main(void)
{
	char scr = cfg_screen;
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

	if (scr < CAL_NOBAD)
		setup_search(scr);
	*(vbyte *)0x01 = 0x35;
	if (scr >= CAL_NOBAD)
		setup_cal(scr);
	*(void **)0xfffe = irq;
	vic.raster = cfg_irq;
	vic.ctrl1 = scr == BITMAP ? 0x3b : (scr == NOBAD || scr == CAL_NOBAD) ? 0x0b : 0x1b;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	for (;;) ;
	return 0;
}
