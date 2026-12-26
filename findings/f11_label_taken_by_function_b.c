// F11: `jmp done` should go to the label in the same block. It goes to the function done() of the file compiled before,
// which this file does not even declare. No message.   oscar64 -O2 -g f11_label_taken_by_function_a.c f11_label_taken_by_function_b.c
void call_done(void);
__noinline void draw(void)
{
	__asm {
		lda $d012
		jmp done
		sta $d021
	done:
		nop
	}
}
int main(void) { draw(); call_done(); return 0; }
