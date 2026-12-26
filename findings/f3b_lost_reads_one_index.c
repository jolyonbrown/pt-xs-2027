// F3, second form: four volatile reads through ONE index, the two in the middle are dropped. It happens when `d` and `k`
// are ordinary variables; declare them volatile (-dFIX) and all four are there.
#ifdef FIX
volatile char d, k;
#else
char d, k;
#endif
#define P ((volatile char *)0x1000)
#define R(n) do { char v = P[(n) + x]; } while (0)
__noinline void t_one(void)
{
	char x = d, y = k;
	R(0xff); R(0xfe); R(0xfd); R(0xfc);
	*(volatile char *)0xd020 = 3;
	do { __asm volatile { } } while (--y);
	*(volatile char *)0xd020 = 4;
}
int main(void) { d = 1; k = 2; t_one(); return 0; }
