#!/bin/bash
# Amendment 7: Franka on all 14 tasks, UR5e and SO-101 on the four, lib changed2. bash gate_panda2.sh <out> <panda|control>
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; O=$(cd $1 && pwd); U=$HERE/../..; export OMP_NUM_THREADS=1; unset NOSLIP GRIP_N
job() { echo "python3 $HERE/run_motion.py --robot $1 --lib changed2 --task $2 --n 10 --seed0 $4 --workers 1 $5 --out $O/$1-$3_$4 > $O/$1-$3_$4.log 2>&1"; }
kit() { for h in 740 750; do job $1 $2 $2 $3$h; done; }
un() { for h in 79980 79990; do t=$U/unseen-tasks-2026-12-$2/$3; job $1 $t.py $3 $h "--program ${t}_prog.py"; done; }
four() { kit $1 pour 70; un $1 25-a bottle; un $1 25-b driverstand; kit $1 rack 74; }
{ if [ $2 = panda ]; then four panda; kit panda drawer 76; kit panda sorter 77; kit panda lid 71; kit panda slot 72; kit panda mug 73; kit panda tower 75
    un panda 25-b toolcaddy; un panda 25-a hob; un panda 24 ring_stacker; un panda 24 bridge
  else four ur5e_smooth; four so101; fi; } | xargs -P 4 -d '\n' -I{} bash -c '{}'
echo DONE
