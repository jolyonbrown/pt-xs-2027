// Which cycle does VICE's monitor report for a CPU access? Reads $D012 every 8 cycles for
// several lines, so that (63 and 8 having no common factor) every cycle of a line is hit.
// check_cycle_ref.py compares the values read with the monitor's own line/cycle report.
#include <c64/vic.h>
#include <c64/cia.h>

__export char seen[160];

int main(void)
{
	cia1.icr = 0x7f;                // no KERNAL timer interrupt
	vic.ctrl1 = 0x0b;               // screen off: no badlines, no stolen cycles
	for (;;)
	{
		while (vic.raster != 200) ;
		#pragma unroll(full)
		for (char i = 0; i < 160; i++)
			seen[i] = vic.raster;
	}
	return 0;
}
