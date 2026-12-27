#!/bin/bash
# Library v7.1 (v71/lib7), retry option off: my programs, smooth robot. One lane; run several with different tasks side by side.
# Usage: bash gates10.sh <results dir under results/> <offset: 100 dev, 360 or 500 fresh> "<task ...>" [n]     (a finished task is skipped)
# The 12 older tasks use programs7/, slidebox, chest and bottle programs9/.
set -u
cd "$(dirname "$0")"
declare -A B=([mug]=93000 [lid]=91000 [slot]=92000 [pour]=90000 [rack]=94000 [drawer]=96000 [sorter]=97000 [tower]=95000 [bridge]=99000 [toybox]=98000 [stove]=86000 [corner]=87000
              [slidebox]=89000 [chest]=84000 [bottle]=85000 [jar]=88000)
for t in $3; do
  task=kit:$t; prog=programs7/$t.py
  for m in m4 m5 m8; do [ -f ../../../sealed/${m}_tasks/$t.py ] && task=../../../sealed/${m}_tasks/$t.py; done
  [ -f programs9/$t.py ] && prog=programs9/$t.py
  end=results/$1/$t; [ -f $end/summary.json ] && continue
  out=${WORK:-/tmp/retry10}/$1/$t; mkdir -p ${WORK:-/tmp/retry10}/$1 results/$1
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 timeout 7200 python3 run_trials10.py --lib v71 --robot smooth --task $task \
    --program $prog --n ${4:-20} --seed0 $(( ${B[$t]} + $2 )) --workers 1 --wall_limit 1800 --out $out > $out.log 2>&1
  echo "$t done: $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s['successes'], '/', s['n'], s['failures'])" 2>&1 | tail -1)"
  cp -r $out $end && cp $out.log $end.log; [ -n "${SAVE:-}" ] && bash save10.sh $end
done
