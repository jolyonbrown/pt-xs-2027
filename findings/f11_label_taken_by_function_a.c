// F11, first file: a global function called `done`. Compile this file before f11_label_taken_by_function_b.c.
void done(void) { *(volatile char *)0xd020 = 7; }
void call_done(void) { done(); }
