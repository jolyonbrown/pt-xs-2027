#!/bin/sh
# Level 2 from the reference frames to the end of the run. Each step starts only if the one before passed. Usage: go2.sh [pid of the running refs job]
cd "$(dirname "$0")/.." || exit 1
log=build/level2/go.log
say() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> $log; }
step() {	# name, command...
	n=$1; shift
	say "start $n"
	if nice "$@" > "build/level2/$n.log" 2>&1; then say "ok    $n: $(tail -n1 "build/level2/$n.log")"; else say "STOP  $n failed"; exit 1; fi
}
[ -n "$1" ] && while kill -0 "$1" 2>/dev/null; do sleep 5; done
step refs-rest python3 search/level2.py refs 6
[ "$(ls build/level2/refs/*.bin | wc -l)" = 11792 ] || { say "STOP  reference files missing"; exit 1; }
step refs-remake python3 search/check_remake.py
step refs-level1 python3 search/check_opcode.py cause
step opcode-effect python3 search/check_opcode.py effect
for c in csel rows null cpu pilot; do step "check-$c" python3 search/check_level2.py $c; done
sh search/freeze2.sh all > results/level2-freeze.txt
# Changed since the first reference frames, on purpose (SEARCHLOG 17 and 18): the process pool in level2.py, the opcode after a write in pair.py
# (the 268 reference files it affects were made again), and the space file, which says so.
grep -v '^#' build/level2/freeze-code.txt | grep -vE 'search/level2.py|search/pair.py|level2-space.md' > build/level2/a; grep -v '^#' results/level2-freeze.txt | grep -v 'build/level2/refs' | grep -vE 'search/level2.py|search/pair.py|level2-space.md' > build/level2/b
cmp build/level2/a build/level2/b || { say "STOP  code changed since the reference frames were started"; exit 1; }
say "frozen: $(sha256sum results/level2-freeze.txt | cut -c1-16)"
step run python3 search/level2.py run 6
sh search/freeze2.sh all | grep -v '^#' > build/level2/b; grep -v '^#' results/level2-freeze.txt > build/level2/a
cmp build/level2/a build/level2/b || { say "STOP  something frozen changed during the run"; exit 1; }
say "ALL DONE"
