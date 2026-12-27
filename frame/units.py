#!/usr/bin/env python3
"""Counts the cycles of every row unit of frame/full.c from the compiler's listing, with the cycles the VIC takes, without an emulator.

Each unit must open the side border in cycle 56 of its lines, write $D011 where the trick needs it, use no zero page
(apart from reading $02 as a delay), and take 504 cycles. The compiler may choose other registers for one unit than for the next, so all are checked."""
import re, sys
READ = {'#': 'rr', 'zp': 'rrr', 'abs': 'rrrr', 'idx': 'rrrr'}

def functions(asm):
    out, name = {}, None
    for line in open(asm):
        m = re.match(r'^([A-Za-z_]\w*): ; ', line)
        if m: name = m[1]; out[name] = []
        m = re.match(r'^([0-9a-f]{4}) : (?:[0-9a-f_]{2} ){3}([A-Z]{3})\s*([^;\n]*?)\s*(?:;.*)?$', line)
        if m and name: out[name].append((int(m[1], 16), m[2], m[3]))
    return out

def bus(op, arg, base=0x18):
    """(cycles as r and w, address) of one instruction"""
    n = int(re.search(r'\$([0-9a-f]+)', arg)[1], 16) if '$' in arg else None
    kind = '' if n is None else '#' if arg[0] == '#' else ('idx' if ',' in arg else 'abs' if len(re.search(r'\$([0-9a-f]+)', arg)[1]) > 2 else 'zp')
    if op in ('LDA', 'LDX', 'LDY'):
        return READ[kind] + ('r' if kind == 'idx' and (n & 255) + base > 255 else ''), n     # the index is at least $18 where it matters
    if op in ('STA', 'STX', 'STY'): return {'abs': 'rrrw', 'idx': 'rrrrw', 'zp': 'rrw'}[kind], n
    if op == 'INC': return 'rrrrww', n
    if op == 'JSR': return 'rrrwwr', n
    if op == 'JMP': return 'rrr', n
    if op == 'RTS': return 'r' * 6, None
    if op in ('TAX', 'TAY', 'TXA', 'TYA', 'DEX', 'INX', 'CLC', 'SEC'): return 'rr', None
    raise SystemExit(f'units.py does not know {op} {arg}')

def walk(fs, name):
    """the straight line of instructions through a unit and what it calls"""
    for pc, op, arg in fs[name]:
        yield op, arg
        if op == 'JSR':
            target = int(arg[1:5], 16)
            yield from walk(fs, next(f for f in fs if fs[f] and fs[f][0][0] == target))
        if op == 'RTS': return

ENTRY = 49                                    # the unit's first instruction, cycle of line L0 + 1
def simulate(fs, name, bad=None):
    """bad: None, 0 (a bad line from cycle 12 on in line 8) or 'late' (from the second $D011 write on). Returns writes [(line, cycle, address)], end."""
    t, writes, trigger = 63 + ENTRY, [], 8 * 63 + 12 if bad == 0 else None
    seq = [*walk(fs, name), ('LDA', '$1000'), ('BNE', None), ('JSR', '$1000'), ('JMP', '$1000')]
    for op, arg in seq:
        cyc, a = ('rrr', None) if op == 'BNE' else bus(op, arg)
        if op != 'BNE' and a is not None and a < 0x100 and arg[0] != '#' and not (op == 'LDA' and a == 2): raise SystemExit(f'{name} uses the zero page: {op} {arg}')
        for c in cyc:
            while c == 'r' and ((t - 1) % 63 + 1 >= 63 or (t - 1) % 63 + 1 <= 10 or trigger and trigger <= t <= 8 * 63 + 54): t += 1
            if c == 'w' and a and a >> 8 == 0xd0 and op != 'JSR':
                writes.append(((t - 1) // 63, (t - 1) % 63 + 1, a if a != 0xd00e or ',' not in arg else 0xd016))
                if bad == 'late' and a == 0xd011 and (t - 1) // 63 == 8: trigger = t + 1
            t += 1
    return writes, ((t - 1) // 63, (t - 1) % 63 + 1)

def check(asm, show=False):
    fs, wrong = functions(asm), []
    for name in ['unit_normal', 'unit_drop', *(f'part_{m}' for m in range(1, 37))]:
        m = int(name[5:]) if name[:5] == 'part_' else None
        w, end = simulate(fs, name, 0 if name == 'unit_normal' else 'late' if m else None)
        opens = [(l, c) for i, (l, c) in enumerate((l, c) for l, c, a in w if a == 0xd016) if i % 2 == 0]
        d11 = [(l, c) for l, c, a in w if a == 0xd011 and l > 6]
        want = [(l, 56) for l in range(1, 9 if m is None else 8)]
        good = opens == want and end == (9, ENTRY)
        if m:
            good &= d11 == [(7, 60), (8, 14 + m)]
            late = [x[1:] for x in fs[f'late_{m}']]
            good &= late[-1][0] == 'RTS' and late[-2][1] == '$d011'      # the opcode after the write gives the blank columns their colour
        if name == 'unit_drop': good &= d11[0][0] == 7 and d11[0][1] < 55 and d11[1] == (8, 60)
        if show or not good: print('ok ' if good else 'BAD', name, 'opens', opens, 'd011', d11, 'end', end)
        if not good: wrong.append(name)
    return wrong

if __name__ == '__main__':
    bad = check(sys.argv[1], len(sys.argv) > 2)
    print('BAD units:' if bad else 'all 38 units right', *bad); sys.exit(bool(bad))
