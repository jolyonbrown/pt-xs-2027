#!/bin/sh
# Every minute: age (s) and memory (MB) of each emulator of the search, and what the machine has left. If an emulator outgrows its replacement
# (LIMIT MB) or the machine runs low, stops the whole job: chunks are written whole, so nothing is lost. Usage: memwatch2.sh PROCESS-GROUP
cd "$(dirname "$0")/.." || exit 1
LIMIT=200
while kill -0 "$1" 2>/dev/null; do
	e=$(ps -o etimes=,rss=,args= -g "$1" | awk '/x64sc/ && /vicsearch/{printf "%d:%d ", $1, $2/1024; if($2/1024>m) m=$2/1024} END{printf "| max %d", m}')
	free=$(free -m | awk 'NR==2{print $7}')
	step=$(tail -qn1 build/level2/go.log | cut -d' ' -f3,4)
	echo "$(date +%H:%M:%S) $step | $e | free $free | shm $(du -sm /dev/shm/vicsearch-"$(id -u)" | cut -f1) | level2 $(du -sm build/level2 | cut -f1)" >> build/level2/mem.log
	if [ "${e##* }" -gt $LIMIT ] || [ "$free" -lt 1200 ]; then
		echo "$(date '+%Y-%m-%d %H:%M:%S') STOP  memory: largest emulator ${e##* } MB, free $free MB" >> build/level2/go.log
		kill -TERM "-$1"
		exit 1
	fi
	sleep 60
done
