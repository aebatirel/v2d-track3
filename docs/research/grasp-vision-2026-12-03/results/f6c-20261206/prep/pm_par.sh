#!/bin/bash
# F6c: GT-free pressure map, one process per eval episode, 4 at a time (OMP 1); dumps to one directory (names carry the episode).
G=$G; W=$G/f6c
one() { cd /home/user/v2d-track3; echo "$(date -u +%FT%TZ) pm ep$1 start" >> $W/prep.log
  OMP_NUM_THREADS=1 $G/venv/bin/python docs/research/grasp-vision-2026-12-03/scripts/pressure_map.py --box $G/evalmano/wh --split $W/split.json \
    --gt none --scans $W/scans --lib meshes/library_v2 --eps $1 --out $W/pm_eval_ep$1.json --dump $W/pm_dump > $W/pm_eval_ep$1.log 2>&1
  echo "$(date -u +%FT%TZ) pm ep$1 rc=$? $(grep holds $W/pm_eval_ep$1.log | head -1 | cut -c1-120)" >> $W/prep.log; }
export -f one; export G W
echo 3 5 6 8 10 14 15 16 19 20 25 28 30 32 33 35 36 37 38 1 | tr ' ' '\n' | xargs -P 4 -I{} bash -c 'one {}'
echo "$(date -u +%FT%TZ) PMDONE" >> $W/prep.log
