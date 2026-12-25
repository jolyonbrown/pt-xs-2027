#!/bin/sh
# Hashes of everything that decides a level 2 result. Usage: freeze2.sh code | all
cd "$(dirname "$0")/.." || exit 1
code="search/harness.c search/stream.py search/space.py search/score.py search/engine.py search/level1.py search/landing.py
search/bus.py search/pair.py search/space2.py search/score2.py search/level2.py lab/vice.py lab/run.py lab/include/cyc.h
build/harness/harness.prg build/landing.json build/level1/base_*.vsf build/level1/statics.json build/level1/statics.npy results/level2-space.md"
echo "# $1, $(date '+%Y-%m-%d %H:%M:%S')"
sha256sum $code
[ "$1" = all ] && echo "$(cat build/level2/refs/*.bin | sha256sum | cut -d' ' -f1)  build/level2/refs (all $(ls build/level2/refs/*.bin | wc -l) files, in name order)"
exit 0
