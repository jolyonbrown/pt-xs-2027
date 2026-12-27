// F13: "error 3035: No recursive functions in interrupt". A call through a function pointer is refused in a function that an interrupt calls.
// In the interrupt itself it is accepted, with warning 2005. With -dJUMP: a JMP kept as data and called as a function works in both places and is
// 14 cycles faster. The warning stays, and is right: nobody saves the zero page that the target uses.
typedef void (*Fn)(void);
__export volatile Fn go;
__export volatile char hop[3];
__noinline void one(void) { *(volatile char *)0xd020 = 1; }
#ifdef JUMP
#define GO ((Fn)hop)()
#else
#define GO go()
#endif
__noinline void rows(void) { GO; GO; }
__hwinterrupt void irq(void) { rows(); }
int main(void) { go = one; hop[0] = 0x4c; *(Fn *)(hop + 1) = one; *(void **)0xfffe = irq; one(); return 0; }
