#!/bin/bash
# Scorer checks: each deliberately wrong program (and a program that does nothing) on the first 5 dev seeds.
# run_neg.sh [task ...]
R=/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py
T=/home/user/v2d-track3/sealed/m8_tasks
N=$T/scratch/neg
export OMP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1
cd /tmp
declare -A SEED0=([jar]=88100 [slidebox]=89100 [chest]=84100 [bottle]=85100)
for task in ${@:-jar slidebox chest bottle}; do
  for prog in $N/noop.py $N/${task}_*.py; do
    name=$(basename $prog .py)
    out=$N/out_${task}_${name#${task}_}
    python3 $R --task $T/$task.py --program $prog --oracle --n 5 --seed0 ${SEED0[$task]} --workers 2 --out $out > $out.log 2>&1
    echo "$task $name: $(python3 -c "import json;d=json.load(open('$out/summary.json'));print(d['successes'], d['failures'], d['other_failures'])")"
  done
done
