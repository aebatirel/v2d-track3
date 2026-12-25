#!/bin/bash
# Milestone 7: my programs (programs6/, library v6) on the smooth robot. 20 scenes a task.
# Usage: bash gates7.sh <suffix> <offset added to each task's seed block: 100 dev, 320 fresh> [task:seedblock ...] [workers] [n]
set -u
cd "$(dirname "$0")"
for ts in ${3:-tower:95000 drawer:96000 sorter:97000 rack:94000 mug:93000 lid:91000 slot:92000 pour:90000 toybox:98000 bridge:99000 stove:86000 corner:87000}; do
  t=${ts%%:*}; s=$(( ${ts##*:} + $2 )); task=kit:$t
  for m in m4 m5; do [ -f ../../../sealed/${m}_tasks/$t.py ] && task=../../../sealed/${m}_tasks/$t.py; done
  out=results/m7/${t}_$1
  mkdir -p results/m7
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 timeout 7200 python3 run_trials6.py --robot smooth --task $task \
    --program programs6/$t.py --n ${5:-20} --seed0 $s --workers ${4:-1} --wall_limit 1800 --out $out > $out.log 2>&1
  echo "$t done: $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s['successes'], '/', s['n'], s['failures'])" 2>&1 | tail -1)"
done
echo "ALL_DONE $1"
