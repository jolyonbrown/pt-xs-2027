// F15: a volatile variable that this program never writes is read as a constant. It may be changed from outside (a monitor, another program).
__export volatile char v = 5;
int main(void) { *(volatile char *)0xd020 = v; return 0; }       // should be LDA v, not LDA #5
