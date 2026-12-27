// Cycle-counted building blocks in plain C (no inline assembly).
// Each relies on what Oscar64 generates for a volatile read, so anything built from them must
// be checked in the .asm listing and in the lab's trace. All of them clobber A.
//
// The reads go into an unused local on purpose: Oscar64 drops a volatile read whose value is
// discarded, `(void)*p` or `*p;` (docs/oscar64-findings.md, F1).
#ifndef CYC_H
#define CYC_H

typedef volatile unsigned char vbyte;

#define READ(a)   do { char v_ = *(vbyte *)(a); } while (0)
#define WAIT3()   READ(0x02)       // LDA zp    3 cycles
#define WAIT4()   READ(0x0ff0)     // LDA abs   4 cycles

// A delay of 28 + t cycles, t = 0..7: LDA $10ff-k,x takes 4 cycles, and 5 when it crosses into
// the next page, i.e. when t > k.
#define SLIDE1(t, k)  do { char v_ = ((vbyte *)(0x10ff - (k)))[t]; } while (0)
#define SLIDE7(t)     do { SLIDE1(t,0); SLIDE1(t,1); SLIDE1(t,2); SLIDE1(t,3); \
                           SLIDE1(t,4); SLIDE1(t,5); SLIDE1(t,6); } while (0)

// A constant delay of n cycles, 6 <= n <= 137 (also 3 and 4), from 3- and 4-cycle reads. The
// `if`s are on constants and leave no code behind.
#define D3_(n)    ((4 - ((n) & 3)) & 3)             // how many 3-cycle reads
#define D4_(n)    (((n) - 3 * D3_(n)) >> 2)         // how many 4-cycle reads
#define W2_       WAIT4(); WAIT4()
#define W4_       W2_; W2_
#define W8_       W4_; W4_
#define DELAY(n)  do { if (D3_(n) & 1) WAIT3(); if (D3_(n) & 2) { WAIT3(); WAIT3(); } \
                       if (D4_(n) & 1) WAIT4(); if (D4_(n) & 2) { W2_; } if (D4_(n) & 4) { W4_; } \
                       if (D4_(n) & 8) { W8_; } if (D4_(n) & 16) { W8_; W8_; } } while (0)

// Raster-locked timer and interrupt entry correction, as calibrated in calib/stable_raster.c.
#define TA_LO     (*(vbyte *)0xdd04)

// __noinline is essential: inlined, Oscar64 moved 11 cycles of the caller's own set-up between
// the loop's exit and the timer start (findings, F4).
__noinline void sync_timer(void)          // interrupts off, no badlines or sprites
{
	char line = 20;
	while (*(vbyte *)0xd012 != 20) ;
	do {                                  // 62 cycles a round
		SLIDE7(0); WAIT4(); WAIT4(); WAIT4(); WAIT4(); WAIT3(); WAIT3(); WAIT3();
		line++;
	} while (*(vbyte *)0xd012 == line);
	*(vbyte *)0xdd0e = 0x11;
}

// The loop must not straddle a page: its closing branch would take a cycle more, the round 63 cycles,
// one raster line, and the sampling point would never move (findings, F8).
#ifndef CYC_NOALIGN      // defined only by check_stable.py, to show that it notices the fault
#pragma align(sync_timer, 256)
#endif

// lab/run.py works it out from the registers the handler saves and defines ENTRY: write STABILISE(ENTRY).
#ifndef ENTRY
#define ENTRY 41
#endif
static volatile char cyc_copy_;
// `latest` is the timer value at this point for the latest possible entry; it depends on the code
// in front of it and is measured. Uses X and Y so that both are saved (findings, F2).
#define STABILISE(latest) do { char t_ = TA_LO - (latest); cyc_copy_ = t_; char u_ = cyc_copy_; \
	SLIDE1(t_,0); SLIDE1(u_,1); SLIDE1(t_,2); SLIDE1(u_,3); SLIDE1(t_,4); SLIDE1(u_,5); SLIDE1(t_,6); } while (0)

// For frame/cpu_time.py: the main program does nothing but count. COUNT=2 does so with interrupts and screen off, to show what a round costs.
#ifndef COUNT
#define COUNT 0
#endif
__export volatile unsigned idle;
#define COUNT_IDLE() do { if (COUNT == 2) { *(vbyte *)0xd01a = 0; *(vbyte *)0xd011 = 0x0b; *(vbyte *)0xd015 = 0; } if (COUNT) for (;;) idle++; } while (0)

#endif
