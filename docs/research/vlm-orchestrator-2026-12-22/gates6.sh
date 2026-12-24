#!/bin/bash
# Milestone 6: the reference programs (programs5/, unchanged) on the old and the smooth robot, same scenes.
# Usage: bash gates6.sh <robot: kit|smooth> <suffix> <offset added to each task's seed block: 100 dev, 300 fresh> [tasks] [workers]
set -u
cd "$(dirname "$0")"
for ts in ${4:-tower:95000 drawer:96000 sorter:97000 rack:94000 mug:93000 lid:91000 slot:92000 pour:90000}; do
  t=${ts%%:*}; s=$(( ${ts##*:} + $3 )); task=kit:$t; [ -f ../../../sealed/m4_tasks/$t.py ] && task=../../../sealed/m4_tasks/$t.py
  out=results/m6/${t}_$1_$2
  mkdir -p results/m6
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 timeout 7200 python3 run_trials6.py --robot $1 --task $task \
    --program programs5/$t.py --n 20 --seed0 $s --workers ${5:-1} --wall_limit 1800 --out $out > $out.log 2>&1
  echo "$1 $t done: $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s['successes'], '/', s['n'], s['failures'])" 2>&1 | tail -1)"
done
echo "ALL_DONE $1"
