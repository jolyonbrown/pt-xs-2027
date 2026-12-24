// F4 (not a bug: C allows it). Set-up for the later loop is scheduled between two volatile
// accesses whose distance in cycles matters. There is no C-level fence against that.
#define V(a) (*(volatile unsigned char *)(a))
int main(void)
{
	char line = 20;
	while (V(0xd012) != 20) ;
	do line++; while (V(0xd012) == line);
	V(0xdd0e) = 0x11;                      // must follow the loop exit directly
	V(0x01) = 0x35;
	V(0xd020) = 14;
	for (int i = 0; i < 1000; i++)
		((char *)0x0400)[i] = i, ((char *)0xd800)[i] = 1;
	return 0;
}
