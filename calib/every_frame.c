// A different picture every frame: catches a lab that hands back stale or skipped frames.
#include <c64/vic.h>
#include <c64/cia.h>
__export volatile char count;
int main(void)
{
	*(volatile char *)0xdc0d = 0x7f;
	vic.ctrl1 = 0x0b;
	for (;;)
	{
		while (vic.raster != 255) ;
		while (vic.raster == 255) ;
		count++;
		vic.color_border = count & 15;
	}
	return 0;
}
