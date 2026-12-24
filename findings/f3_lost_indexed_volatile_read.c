// F3: of three indexed volatile reads through two live indices, the middle one ($1000,u) is dropped.
#define V(a) (*(volatile unsigned char *)(a))
__noinline void t_two(void)
{
	char t = V(0xdd04), u = V(0x02);
	char a = ((volatile char *)0x10ff)[t];
	char b = ((volatile char *)0x1000)[u];
	char c = ((volatile char *)0x10fe)[t];
	V(0xd020) = 3;
}
int main(void) { t_two(); return 0; }
