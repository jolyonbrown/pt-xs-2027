#!/bin/sh
# While level 2 runs: keep VICE's own log files in /dev/shm small (it reports every snapshot it reads or writes). Their head stays, because
# lab/vice.py looks there for the chip model. Changes nothing the emulator reads. Ends when the given process ends.
d=/dev/shm/vicsearch-$(id -u)
while kill -0 "$1" 2>/dev/null; do
	find "$d" -name vice.log -size +8M -exec truncate -s 256K {} +
	for x in "$d"/*; do		# folders of workers that have ended (the name ends in the process id)
		p=$(basename "$x" | sed 's/^[a-z]*//')
		[ -n "$p" ] && [ "$p" -gt 1000 ] 2>/dev/null && [ ! -d "/proc/$p" ] && rm -rf "$x"
	done
	sleep 60
done
