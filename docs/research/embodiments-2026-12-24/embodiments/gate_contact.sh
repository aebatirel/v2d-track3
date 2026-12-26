#!/bin/bash
# Amendment 10: rack: Franka x 20, UR5e and SO-101 x 10, then forces. bash gate_contact.sh <out>
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; O=$(cd $1 && pwd); export OMP_NUM_THREADS=1; unset NOSLIP GRIP_N
for x in "panda 74840 5" "panda 74845 5" "panda 74850 5" "panda 74855 5" "ur5e_smooth 74840 10" "so101 74840 10"; do set -- $x
  echo "python3 $HERE/run_motion.py --robot $1 --lib changed5 --task rack --n $3 --seed0 $2 --workers 1 --out $O/$1-rack_$2 > $O/$1-rack_$2.log 2>&1"; done | xargs -P 4 -d '\n' -I{} bash -c '{}'
for s in $(seq 74840 74839); do echo $s; done | xargs -P 4 -I{} bash -c "python3 $HERE/plate_force.py panda changed5 {} 2>/dev/null | tail -1" | sort > $O/plate_force.txt
echo DONE
