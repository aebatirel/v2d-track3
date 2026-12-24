#!/bin/bash
# Scorer checks: each deliberately wrong program (and a program that does nothing) on the first 5 dev seeds.
R=/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py
T=/home/user/v2d-track3/sealed/m5_tasks
N=$T/scratch/neg
declare -A SEED0=([toybox]=98100 [bridge]=99100 [stove]=86100 [corner]=87100)
for task in toybox bridge stove corner; do
  for prog in $T/scratch/noop.py $N/${task}_*.py; do
    name=$(basename $prog .py)
    out=$N/out_${task}_${name#${task}_}
    MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 $R --task $T/$task.py --program $prog --oracle --n 5 \
      --seed0 ${SEED0[$task]} --workers 4 --out $out > $out.log 2>&1
    echo "$task $name: $(python3 -c "import json;d=json.load(open('$out/summary.json'));print(d['successes'], d['failures'], d['other_failures'])")"
  done
done
