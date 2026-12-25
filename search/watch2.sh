#!/bin/sh
# One line: time, progress, memory available, /dev/shm and disk used by the search, number of emulators.
cd "$(dirname "$0")/.." || exit 1
echo "$(date +%H:%M:%S) $(tail -qn1 build/level2/$1.log) | free $(free -m | awk 'NR==2{print $7}') MB, shm $(du -sm /dev/shm/vicsearch-$(id -u) | cut -f1) MB, build/level2 $(du -sm build/level2 | cut -f1) MB, emulators $(pgrep -fc 'monlogname /dev/shm/vicsearch')"
