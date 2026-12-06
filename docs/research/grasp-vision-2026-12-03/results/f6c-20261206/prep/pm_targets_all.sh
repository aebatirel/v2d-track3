#!/bin/bash
# F6c: pm_targets.py per eval episode from the GT-free pressure-map dump (written in f6c only; f6e is not touched).
G=$G; W=$G/f6c; REPO=/home/user/v2d-track3
for ep in 1 3 5 6 8 10 14 15 16 19 20 25 28 30 32 33 35 36 37 38; do
  P0=$(ls /content/refs/sf/ep$ep/processed/*/*/ref_sf.parquet | head -1); hive=$(dirname ${P0#/content/refs/sf/ep$ep/})
  $G/venv/bin/python $REPO/pipeline/pm_targets.py $W/pm_dump $ep $P0 $W/arms/ep${ep}_copied/$hive/ref_gl_grasp_lock.json \
    /content/refs/sf/ep$ep/assets/urdf $W/pm_targets_ep$ep.json > $W/pm_targets_ep$ep.log 2>&1
  echo "$(date -u +%FT%TZ) ep$ep pm_targets rc=$?" >> $W/prep.log
done
