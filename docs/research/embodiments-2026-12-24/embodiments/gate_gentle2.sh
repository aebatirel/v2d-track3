#!/bin/bash
# Amendment 9, second gate: rack only (all that changed since results/gentle): Franka x 20, UR5e and SO-101 x 10, then forces. bash gate_gentle2.sh <out>
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; O=$(cd $1 && pwd); export OMP_NUM_THREADS=1; unset NOSLIP GRIP_N
for x in "panda 74820 5" "panda 74825 5" "panda 74830 5" "panda 74835 5" "ur5e_smooth 74820 10" "so101 74820 10"; do set -- $x
  echo "python3 $HERE/run_motion.py --robot $1 --lib changed4 --task rack --n $3 --seed0 $2 --workers 1 --out $O/$1-rack_$2 > $O/$1-rack_$2.log 2>&1"; done | xargs -P 4 -d '\n' -I{} bash -c '{}'
for s in $(seq 74820 74839); do echo $s; done | xargs -P 4 -I{} bash -c "python3 $HERE/plate_force.py panda changed4 {} 2>/dev/null | tail -1" | sort > $O/plate_force.txt
echo DONE
