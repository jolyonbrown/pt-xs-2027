#!/bin/sh
# The run alone, from where it stopped: only if every frozen file is unchanged, before and after.
cd "$(dirname "$0")/.." || exit 1
log=build/level2/go.log
say() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> $log; }
same() { sh search/freeze2.sh all | grep -v '^#' > build/level2/b; grep -v '^#' results/level2-freeze.txt > build/level2/a; cmp build/level2/a build/level2/b; }
same || { say "STOP  something frozen has changed"; exit 1; }
say "start run (continued)"
nice python3 search/level2.py run 6 >> build/level2/run.log 2>&1 || { say "STOP  run failed"; exit 1; }
same || { say "STOP  something frozen changed during the run"; exit 1; }
say "ALL DONE"
