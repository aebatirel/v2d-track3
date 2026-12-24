#!/bin/bash
# Gate: bash gate.sh <offset> <outdir>. UR5e (stock library; rack also with lib_changed) and the SO-101 control on the
# same 20 scenes per task, and the SO-101 through the parent's own runners on the first 5 (identity check, H3).
set -u
O=$1; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $2; OUT=$(cd $2 && pwd)
P=$(cd "$HERE/../../vlm-orchestrator-2026-12-22" && pwd); KIT=${V2D_KIT:-/home/user/aebatirel/so101-home/v2d_demo}
export MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1
declare -A T=([pour]=70 [lid]=71 [slot]=72 [mug]=73 [rack]=74 [tower]=75 [drawer]=76 [sorter]=77)
J=()
for t in mug tower lid slot pour rack drawer sorter; do
  J+=("python3 $HERE/run.py --robot ur5e --task $t --n 20 --seed0 ${T[$t]}$O --workers 1 --out $OUT/ur5e_$t > $OUT/ur5e_$t.log 2>&1"); done
J+=("python3 $HERE/run.py --robot ur5e --lib changed --task rack --n 20 --seed0 74$O --workers 1 --out $OUT/ur5e_rack_changedlib > $OUT/ur5e_rack_changedlib.log 2>&1")
J+=("python3 $HERE/run.py --robot so101 --lib changed --task rack --n 20 --seed0 74$O --workers 1 --out $OUT/so101_rack_changedlib > $OUT/so101_rack_changedlib.log 2>&1")
for t in mug tower lid slot pour rack drawer sorter; do
  J+=("python3 $HERE/run.py --robot so101 --task $t --n 20 --seed0 ${T[$t]}$O --workers 1 --out $OUT/so101_$t > $OUT/so101_$t.log 2>&1")
  case $t in
    tower|drawer|sorter) J+=("cd $P && python3 run_trials4.py --task ../../../sealed/m4_tasks/$t.py --program programs5/$t.py --n 5 --seed0 ${T[$t]}$O --workers 1 --out $OUT/stock_$t > $OUT/stock_$t.log 2>&1");;
    *) J+=("cd $KIT && PYTHONPATH=$KIT:$P python3 -m sim.run_trials --task ${t}_lib --n 5 --seed0 ${T[$t]}$O --workers 1 --out $OUT/stock_$t --opt 'program=\"$P/programs5/$t.py\"' strict=true time_limit=60 wall_limit=180 diagnostics=false 'api=\"v2\"' > $OUT/stock_$t.log 2>&1");;
  esac; done
printf '%s\0' "${J[@]}" | xargs -0 -P 4 -I{} bash -c '{}'
echo GATE_DONE
