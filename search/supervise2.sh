#!/bin/sh
# Goes on with the run after memwatch2.sh stopped it for lack of memory (other programs share the machine): when 3000 MB have been free for
# three minutes. Ends on ALL DONE or on any other stop.
cd "$(dirname "$0")/.." || exit 1
log=build/level2/go.log
while :; do
	while pgrep -f 'search/go2.sh|search/run2.sh' > /dev/null; do sleep 10; done
	last=$(tail -n1 $log)
	case "$last" in *"ALL DONE"*) exit 0;; *"STOP  memory: largest emulator "*) ;; *) echo "$(date '+%Y-%m-%d %H:%M:%S') STOP  supervisor: ended without a reason in the log" >> $log; exit 1;; esac
	big=$(echo "$last" | sed 's/.*emulator \([0-9]*\) MB.*/\1/')
	[ "$big" -gt 200 ] && exit 1			# the emulators themselves: not to be continued
	n=0
	while [ $n -lt 3 ]; do
		if [ "$(free -m | awk 'NR==2{print $7}')" -gt 3000 ]; then n=$((n + 1)); else n=0; fi
		sleep 60
	done
	setsid sh search/run2.sh &
	sleep 1
	g=$(pgrep -fo 'sh search/run2.sh')
	setsid sh search/memwatch2.sh "$g" &
	setsid sh search/janitor2.sh "$g" &
done
