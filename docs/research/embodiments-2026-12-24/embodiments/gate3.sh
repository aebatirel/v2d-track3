#!/bin/bash
# Amendment 5: bash gate3.sh results/gate3b 40   (offset added to the seeds: 0 = first run, 40 = the run after the speed fix)
HERE=$(cd "$(dirname "$0")" && pwd); K=${2:-0}; mkdir -p $1; O=$(cd $1 && pwd); U=$HERE/../..; unset NOSLIP UR_PADS UR_BASE LIB LIBR
j() { echo "python3 $HERE/run_motion.py --robot $1 --lib changed --task $2 --n 20 --seed0 $(($3+K)) --workers 1 --out $O/$4 $5 > $O/$4.log 2>&1"; }
A=$U/unseen-tasks-2026-12-25-a; B=$U/unseen-tasks-2026-12-25-b
(j ur5e_smooth $A/bottle.py 79800 bottle "--program $A/bottle_prog.py"
j so101 $A/bottle.py 79800 so101_bottle "--program $A/bottle_prog.py"
j ur5e_smooth $B/driverstand.py 79820 driverstand "--program $B/driverstand_prog.py"
j ur5e_smooth rack 74640 rack) | xargs -P 4 -d '\n' -I{} bash -c '{}'
echo GATE_DONE
