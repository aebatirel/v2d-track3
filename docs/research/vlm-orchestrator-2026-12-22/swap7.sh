#!/bin/bash
# Milestone 7 swap test (H19, H20 rack): Gemma's submitted v5 programs unchanged but for the library's name, on the smooth robot, 100 scenes
# (+400..+499), with the time limits of the model runs. Scenes are cut into 4 blocks of 25 so that 4 lanes can share the work.
# Usage: bash swap7.sh <lane 0-3> "<task/rep:program_k:seedblock ...>" "<lib5 lib6>"
set -u
cd "$(dirname "$0")"
L=$1
for lib in $3; do for x in $2; do
  IFS=: read -r tr prog sb <<< "$x"; t=${tr%%/*}; rep=${tr##*/}
  src=runs/text_v5/gemini__gemma-4-31b-it/$tr/$prog.py
  dir=results/m7/swap/${t}_${rep}_$lib; mkdir -p $dir
  if [ $lib = lib5 ]; then cmp -s $src $dir/program.py || cp $src $dir/program.py
  else sed 's/\blib5\b/lib6/g' $src > $dir/.p$L; mv $dir/.p$L $dir/program.py; fi
  task=kit:$t; [ -f ../../../sealed/m5_tasks/$t.py ] && task=../../../sealed/m5_tasks/$t.py
  out=$dir/block$L; [ -f $out/summary.json ] && continue
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 timeout 7200 python3 run_trials6.py --robot smooth --task $task \
    --program $dir/program.py --n 25 --seed0 $(( sb + 400 + 25 * L )) --workers 1 --wall_limit 180 --time_limit 60 --out $out > $dir/block$L.log 2>&1
  echo "$t $rep $lib block $L: $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s['successes'], '/', s['n'], s['failures'])" 2>&1 | tail -1)"
done; done
echo "LANE_DONE $L"
