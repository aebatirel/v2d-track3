#!/bin/bash
# Re-run of toybox and corner (practice + dev) after the colour change (corner walls never the box's colour,
# toybox knob light grey on a dark lid). Same commands as run_all.sh.
cd /tmp
R=/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py
T=/home/user/v2d-track3/sealed/m5_tasks
for spec in "toybox 98000 98100" "corner 87000 87100"; do
  set -- $spec
  MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 $R --task $T/$1.py --program $T/oracle_$1.py --oracle \
    --n 3 --seed0 $2 --workers 3 --out $T/oracle_runs/$1_practice > $T/oracle_runs/$1_practice.log 2>&1
  MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 $R --task $T/$1.py --program $T/oracle_$1.py --oracle \
    --n 20 --seed0 $3 --workers 4 --out $T/oracle_runs/$1_dev > $T/oracle_runs/$1_dev.log 2>&1
  echo "$1 done"
done
