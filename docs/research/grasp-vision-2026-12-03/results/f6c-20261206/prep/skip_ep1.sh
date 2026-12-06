#!/bin/bash
# Stop the per-episode ep 1 pressure map as soon as it starts: ep 1's dump from the serial run (same code and arguments) is complete.
G=$G
while ! grep -q PMDONE $G/f6c/prep.log; do
  p=$(pgrep -f -- "pressure_map.py .*--eps 1 --out"); if [ -n "$p" ]; then kill $p; echo "$(date -u +%FT%TZ) ep1 rerun stopped at start (serial dump kept)" >> $G/f6c/prep.log; exit 0; fi
  sleep 5; done
