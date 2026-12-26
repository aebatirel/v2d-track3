#!/bin/bash
# Amendment 8: rack on three robots, 20 fresh scenes; five other Franka tasks x 10; then forces. bash gate_rack.sh <out>
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; O=$(cd $1 && pwd); U=$HERE/../..; export OMP_NUM_THREADS=1; unset NOSLIP GRIP_N
job() { echo "python3 $HERE/run_motion.py --robot $1 --lib changed3 --task $2 --n $6 --seed0 $4 --workers 1 $5 --out $O/$1-$3_$4 > $O/$1-$3_$4.log 2>&1"; }
{ for h in 74780 74785 74790 74795; do job panda rack rack $h "" 5; done
  for r in ur5e_smooth so101; do for h in 74780 74790; do job $r rack rack $h "" 10; done; done
  job panda pour pour 70780 "" 10; job panda mug mug 73780 "" 10
  for x in 25-a:bottle 25-b:driverstand 25-b:toolcaddy; do IFS=: read f t <<< $x; p=$U/unseen-tasks-2026-12-$f/$t; job panda $p.py $t 70920 "--program ${p}_prog.py" 10; done
} | xargs -P 4 -d '\n' -I{} bash -c '{}'
for s in $(seq 74780 74799); do echo $s; done | xargs -P 4 -I{} bash -c "python3 $HERE/plate_force.py panda changed3 {} 2>/dev/null | tail -1" | sort > $O/plate_force.txt
echo DONE
