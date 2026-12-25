#!/bin/sh
# waits at most 58 s for the run to end, then prints its last line
i=0
while [ $i -lt 58 ] && pgrep -f 'level1.py run' >/dev/null; do sleep 1; i=$((i+1)); done
tail -1 "$(dirname "$0")"/../build/level1/run.log
