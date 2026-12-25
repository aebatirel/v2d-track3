#!/bin/bash
# Milestone 8: my programs (programs61/, library v6.1) on the smooth robot. One lane; run several with different tasks side by side.
# Usage: bash gates8.sh <suffix> <offset: 100 dev, 340 fresh> "<task:seedblock ...>" [n]      (a finished task is skipped)
set -u
cd "$(dirname "$0")"
for ts in $3; do
  t=${ts%%:*}; s=$(( ${ts##*:} + $2 )); task=kit:$t
  for m in m4 m5; do [ -f ../../../sealed/${m}_tasks/$t.py ] && task=../../../sealed/${m}_tasks/$t.py; done
  out=results/m8/${t}_$1; mkdir -p results/m8; [ -f $out/summary.json ] && continue
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 timeout 7200 python3 run_trials6.py --robot smooth --task $task \
    --program programs61/$t.py --n ${4:-20} --seed0 $s --workers 1 --wall_limit 1800 --out $out > $out.log 2>&1
  echo "$t done: $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s['successes'], '/', s['n'], s['failures'])" 2>&1 | tail -1)"
done
echo "LANE_DONE $1"
