#!/bin/bash
# Amendment 9: rack, pour, mug x 20, the Franka's other tasks x 10, rack and pour on the UR5e and the SO-101 x 10, lib changed4; then forces. bash gate_gentle.sh <out>
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; O=$(cd $1 && pwd); U=$HERE/../..; export OMP_NUM_THREADS=1; unset NOSLIP GRIP_N
job() { echo "python3 $HERE/run_motion.py --robot $1 --lib changed4 --task $2 --n 10 --seed0 $4 --workers 1 $5 --out $O/$1-$3_$4 > $O/$1-$3_$4.log 2>&1"; }
{ for h in 800 810; do job panda rack rack 74$h; job panda pour pour 70$h; job panda mug mug 73$h; done
  for r in ur5e_smooth so101; do job $r rack rack 74800; job $r pour pour 70800; done
  for x in lid:71 slot:72 tower:75 drawer:76 sorter:77; do job panda ${x%:*} ${x%:*} ${x#*:}800; done
  for x in 25-a:bottle 25-b:driverstand 25-b:toolcaddy 25-a:hob 24:ring_stacker 24:bridge; do IFS=: read f t <<< $x; p=$U/unseen-tasks-2026-12-$f/$t; job panda $p.py $t 70930 "--program ${p}_prog.py"; done
} | xargs -P 4 -d '\n' -I{} bash -c '{}'
for s in $(seq 74800 74819); do echo $s; done | xargs -P 4 -I{} bash -c "python3 $HERE/plate_force.py panda changed4 {} 2>/dev/null | tail -1" | sort > $O/plate_force.txt
echo DONE
