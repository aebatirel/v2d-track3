#!/bin/bash
# Milestone 8, after the model sessions: my programs (programs8/, library v6.1) on the four new tasks, smooth robot. One lane; run several side by side.
# Usage: bash gates_new8.sh <suffix> <offset: 0 practice, 100 dev, 300 final> "<task ...>" [n] [workers]     (a finished task is skipped)
set -u
cd "$(dirname "$0")"
declare -A B=([jar]=88000 [slidebox]=89000 [chest]=84000 [bottle]=85000)
for t in $3; do
  out=results/m8new/${t}_$1; mkdir -p results/m8new; [ -f $out/summary.json ] && continue
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 timeout 7200 python3 run_trials6.py --robot smooth \
    --task ../../../sealed/m8_tasks/$t.py --program programs8/$t.py --n ${4:-20} --seed0 $(( ${B[$t]} + $2 )) --workers ${5:-1} --wall_limit 1800 --out $out > $out.log 2>&1
  echo "$t done: $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s['successes'], '/', s['n'], s['failures'])" 2>&1 | tail -1)"
done
