// F14: w is an unsigned char, so after `w += 7` it wraps at 256. At -O2 the 7 is moved into the address, LDA table+7,x, which does not wrap:
// up to seven bytes behind the table are read. Reading before the addition is right.   oscar64 -O2 -g f14_char_index_does_not_wrap.c
__export char table[256], behind[8], out[40];
__noinline void walk(char w) { for (char k = 0; k < 40; k++) { w += 7; out[k] = table[w]; } }
int main(void)
{
	for (int i = 0; i < 256; i++) table[i] = i;
	for (char i = 0; i < 8; i++) behind[i] = 0xee;
	walk(3);
	return out[36];                        // 3 + 37 * 7 = 262, so 6
}
