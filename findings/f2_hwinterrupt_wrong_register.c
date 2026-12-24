// F2: __hwinterrupt saves Y when the handler uses X, and X when it uses Y. The interrupted
// program's index register is silently destroyed.
#define V(a) (*(volatile unsigned char *)(a))
char work[256];
__hwinterrupt void irq(void)
{
	char t = V(0xdd04);
	char v = ((volatile char *)0x10ff)[t];
	V(0xd019) = 0xff;
}
int main(void) { *(void **)0xfffe = irq; for (char i = 0;; i += 3) work[i]++; return 0; }
