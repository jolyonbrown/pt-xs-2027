// F12: two volatile writes come out in the wrong order: $D011 before $D016.   oscar64 -O2 -g f12_volatile_writes_swapped.c
#define P(a) (*(volatile unsigned char *)(a))
__export volatile char p, q;
__noinline void two(void) { char y = p, a = q; P(0xd016) = a; P(0xd011) = y; }
int main(void) { char s = P(0xd012); p = s; q = s; two(); return 0; }
