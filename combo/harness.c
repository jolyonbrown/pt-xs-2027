// Harness of the combination search (docs/combination-plan.md): a stable interrupt that calls a stream of timed writes.
// Like search/harness.c, with two differences: text, sprites, border and background share no colours, so that every pixel says
// where it comes from, and the interrupt comes in line 38, so that one stream covers the whole visible frame.
// Colours: border 6, background 11, text 1 2 3 4 5 7 12, sprites 8 9 10 13 14 15, idle and invalid modes 0.
#pragma stacksize( 256 )
#pragma heapsize( 0 )
#pragma region( main, 0x1000, 0x2000, , , {code, data, bss, heap, stack} )
#include <c64/vic.h>
#include "cyc.h"

#define STREAM   0xc400

#define P(a)     (*(vbyte *)(a))

__export volatile char cfg_back, cfg_idle, cfg_sprites, cfg_y;
typedef void (*streamfn)(void);

__hwinterrupt void irq(void)
{
	STABILISE(ENTRY);
	((streamfn)STREAM)();
	vic.intr_ctrl = 0xff;
}

static const char text[8] = {1, 2, 3, 4, 5, 7, 12, 1};
static const char spr[8] = {8, 9, 10, 13, 14, 15, 8, 9};
static const char sx[8] = {8, 60, 110, 160, 210, 4, 54, 94};   // 5 to 7: plus 256; 0 and 7 reach into the side borders

__noinline void fill_bank(char b)
{
	char *base = (char *)((unsigned)b << 14);
	char k = b * 37;
	const char *font = (const char *)0xd000;
	if (b == 1)
		for (unsigned i = 0; i < 0x0c00; i++) base[i] = (char)i ^ (char)(i >> 5);
	for (unsigned i = 0; i < 0x400; i++) base[0x0c00 + i] = (char)i + k + (char)(i >> 6);
	for (char s = 0; s < 8; s++) {
		base[0x0ff8 + s] = 8 + s;
		if (b == 1) base[0x07f8 + s] = 8 + ((s + 1) & 7), base[0x0bf8 + s] = 8 + ((s + 2) & 7);
		for (char r = 0; r < 21; r++) {
			char *p = base + 0x200 + 64 * (unsigned)s + 3 * r;
			p[0] = 0xc0 | r; p[1] = 0xff >> (r & 7); p[2] = (s << 4) | (r << 1) | 1;
		}
		base[0x200 + 64 * (unsigned)s + 63] = 0xff;
	}
	if (b & 1)
		for (unsigned i = 0; i < 0x1000; i++) base[0x1000 + i] = font[i];
	for (unsigned i = 0; i < 0x2000; i++) base[0x2000 + i] = font[(i + ((unsigned)b << 9)) & 0x7ff] ^ 0x1b;
	base[0x39ff] = 0x4e;
	base[0x3fff] = cfg_idle;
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
	*(vbyte *)0x01 = 0x33;
	fill_bank(0); fill_bank(1); fill_bank(2); fill_bank(3);
	*(vbyte *)0x01 = 0x35;
	for (unsigned i = 0; i < 0x400; i++) ((char *)0xd800)[i] = text[((char)i * 5 + (char)(i >> 5)) & 7];
	P(0xd020) = 6; P(0xd021) = cfg_back; P(0xd022) = 12; P(0xd023) = 1; P(0xd024) = 3; P(0xd025) = 13; P(0xd026) = 14;
	for (char s = 0; s < 8; s++) {
		P(0xd000 + 2 * s) = sx[s];
		P(0xd001 + 2 * s) = cfg_y;
		P(0xd027 + s) = spr[s];
	}
	P(0xd010) = 0xe0;
	P(0xd015) = cfg_sprites;
	P(0xd016) = 0x08; P(0xd018) = 0x34; P(0xdd00) = 0x06;
	P(0xd017) = 0; P(0xd01b) = 0; P(0xd01c) = 0; P(0xd01d) = 0;
	*(void **)0xfffe = irq;
	vic.raster = 38;
	vic.ctrl1 = 0x1b;
	vic.intr_ctrl = 0xff;
	vic.intr_enable = 1;
	for (;;) ;
	return 0;
}
