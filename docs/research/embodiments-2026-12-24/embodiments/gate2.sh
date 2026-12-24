#!/bin/bash
# Amendment 3: bash gate2.sh results/gate2
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; O=$(cd $1 && pwd); U=$HERE/../../unseen-tasks-2026-12-24
unset NOSLIP UR_PADS UR_BASE
j() { echo "python3 $HERE/run_motion.py --robot $1 --lib $2 --task $3 --n 20 --seed0 $4 --workers 1 --out $O/$5 $6 > $O/$5.log 2>&1"; }
(j ur5e_smooth changed rack 74620 rack_changedlib
j so101 changed rack 74620 so101_rack_changedlib
j ur5e changed rack 74620 stopgo_rack_changedlib
j ur5e_smooth stock $U/bridge.py 79620 bridge "--program $U/bridge_prog.py"
j ur5e_smooth stock $U/ring_stacker.py 79520 ring_stacker "--program $U/ring_stacker_prog.py"
i=70; for t in pour lid slot mug rack tower drawer sorter; do j ur5e_smooth stock $t ${i}620 $t; i=$((i+1)); done) | xargs -P 4 -d '\n' -I{} bash -c '{}'
echo GATE_DONE
