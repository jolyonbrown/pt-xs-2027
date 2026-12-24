// The smallest picture with a known content: a red band in the border, lines 100-110.
#include <c64/vic.h>
int main(void)
{
	*(volatile char *)0xdc0d = 0x7f;      // no KERNAL interrupt
	for (;;)
	{
		while (vic.raster != 100) ;
		vic.color_border = 2;
		while (vic.raster != 110) ;
		vic.color_border = 0;
	}
	return 0;
}
