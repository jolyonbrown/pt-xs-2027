"""Exactly what the combination search runs (docs/combination-plan.md, section 3)."""
import random

DROP = 0xFF
SETS = [(0, 0)] + [(m, y) for m in (0xFF, 0xFE, 0xF8, 0xF0, 0x07, 0x80) for y in (50, 64, 128)]
LAYERS = [(m, y, s, u) for m, y in SETS for s in (False, True) for u in (False, True)]


def configs():
    """[(kind, (position or None, row modes))]"""
    out = [("none", (None, ()))]
    out += [("position", ((r, c, f), ())) for r in (0, 7) for f in (0, 1, 4, 7) for c in range(40)]
    for name, on in (("one", lambda j: j == 10), ("alternate", lambda j: j % 2), ("every", lambda j: j > 0)):
        for m in [*range(1, 40), DROP]:
            out.append((f"rows {name}", (None, tuple(m if on(j) else 0 for j in range(25)))))
    rnd = random.Random(2027)
    mix = lambda n: tuple([0] + [rnd.choice((0, DROP, rnd.randint(1, 39))) for _ in range(n - 1)])  # noqa: E731
    out += [("rows mixed", (None, mix(25))) for _ in range(100)]
    for _ in range(400):
        f = rnd.randrange(8)
        out.append(("both", ((rnd.randrange(25), rnd.randrange(40), f), mix((247 - 74 - f) // 8))))
    return out


ALT = tuple(12 if j % 2 else 0 for j in range(25))
GONE = tuple(DROP if j % 3 == 2 else 0 for j in range(25))
MIX = (0, 5, DROP, 20, 20, 0, DROP, DROP, 3)
SCENES = [                                  # name, blocks, layer, the 8 lines
    ("ordinary", (None, ()), (0, 0, False, False), range(98, 106)),
    ("position", ((7, 13, 1), ()), (0, 0, False, False), (60, 72, 73, 74, 75, 76, 79, 82)),
    ("partial", (None, ALT), (0, 0, False, False), (90, 91, 92, 95, 98, 99, 100, 103)),
    ("dropped", (None, GONE), (0, 0, False, False), (90, 91, 92, 95, 98, 99, 100, 103)),
    ("both", ((7, 13, 1), MIX), (0, 0, False, False), (82, 83, 84, 90, 91, 92, 99, 108)),
    ("partial, side open", (None, ALT), (0, 0, True, False), (90, 91, 92, 95, 98, 99, 100, 103)),
    ("position, sprites, side open", ((7, 13, 1), ()), (0xF0, 64, True, False), (66, 72, 73, 74, 75, 76, 79, 82)),
    ("both, sprites", ((7, 13, 1), MIX), (0xF0, 128, False, False), (130, 131, 132, 138, 139, 140, 143, 147)),
]
WRITES = [(0xD016, v) for v in (0x0B, 0x0F, 0x00, 0x07, 0x18, 0x1B)] + [(0xD018, 0x34 ^ (1 << k)) for k in range(1, 8)] \
    + [(0xDD00, v) for v in (4, 5, 7)] + [(0xD021, v) for v in (10, 13)]
assert len(configs()) == 941 and len(LAYERS) == 76 and len(WRITES) == 18
