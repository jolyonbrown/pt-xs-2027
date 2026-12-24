// F1: a volatile read whose value is discarded is not performed (C99 5.1.2.3, 6.7.3).
// The usual victim is `cia1.icr;`, reading a register for its side effect.
#define V(a) (*(volatile unsigned char *)(a))
struct S { volatile unsigned char a; };
__noinline void t_cast(void)   { (void)V(0xdc0d); }
__noinline void t_bare(void)   { V(0xdd0d); }
__noinline void t_member(void) { (*(struct S *)0xd01e).a; }
__noinline void t_local(void)  { char x = V(0xd01f); }     // the workaround
int main(void) { t_cast(); t_bare(); t_member(); t_local(); return 0; }
