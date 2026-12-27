#!/bin/bash
# The retry option on Gemma's six unchanged milestone 9 programs and on my programs written as jobs.
# Usage: bash retry10.sh <out dir> <offset: 600 dev, 700 fresh> <arms: "v7:0 v7:3 v71:0 v71:3 jobs"> [n] ; one set after the other, 4 workers; a finished set is skipped
# WORK: folder for the running set (default /tmp/retry10). SAVE=1: commit and push every finished set
set -u
cd "$(dirname "$0")"; export MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 LP_NUM_THREADS=1
declare -A B=([slidebox]=89000 [chest]=84000 [bottle]=85000); S=../../../sealed/m8_tasks; n=${4:-100}
set_() { out=$1; shift; [ -f $out/summary.json ] && return; w=${WORK:-/tmp/retry10}/$out; mkdir -p $(dirname $out) $w; rm -f $w/trials.jsonl; python3 run_trials10.py "$@" --n $n --workers 4 --out $w > $w.log 2>&1
  cp -r $w $out && cp $w.log $out.log; [ -n "${SAVE:-}" ] && bash save10.sh $out          # only finished sets come into the repository
  echo "$(date -u +%H:%M) $out $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s['successes'], '/', s['n'], s['failures'], s['other_failures'])" 2>&1 | tail -1)"; }
for arm in $3; do
  if [ $arm = jobs ]; then
    for t in slidebox chest bottle; do set_ $1/jobs/$t --lib v71 --retry 3 --task $S/$t.py --program programs_jobs/$t.py --seed0 $(( ${B[$t]} + $2 )); done; continue; fi
  lib=${arm%%:*}; N=${arm##*:}; L=""; [ $lib = v71 ] && L="--lib v71"; C=""
  for t in slidebox chest; do [ $N -gt 0 ] && C="--check checks/$t.py"
    for k in 1 2 3; do d=runs/text_v7/gemini__gemma-4-31b-it/$t/rep$k; b=$(python3 -c "import json;print(json.load(open('$d/state.json'))['best_reply'])")
      set_ $1/${lib}_retry$N/${t}_gemma$k $L --retry $N $C --task $S/$t.py --program $d/program_$b.py --seed0 $(( ${B[$t]} + $2 )); done; done
done
echo all done
