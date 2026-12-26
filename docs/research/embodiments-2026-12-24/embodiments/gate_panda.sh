#!/bin/bash
# H16: 14 tasks x 20 fresh scenes (two halves each). bash gate_panda.sh <out>
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; O=$(cd $1 && pwd); U=$HERE/../..; export OMP_NUM_THREADS=1; unset NOSLIP GRIP_N
{ for x in pour:70 bottle: rack:74 drawer:76 sorter:77 lid:71 slot:72 mug:73 tower:75; do t=${x%:*}; p=${x#*:}; [ $p ] && for h in 720 730; do echo "$t $p$h $h"; done; done
  for x in 25-a:bottle 25-b:driverstand 25-b:toolcaddy 25-a:hob 24:ring_stacker 24:bridge; do IFS=: read f t <<< $x
    for h in 79960 79970; do echo "$U/unseen-tasks-2026-12-$f/$t.py $h $h --program $U/unseen-tasks-2026-12-$f/${t}_prog.py"; done; done
} | while read t s h p; do n=$(basename $t .py)_$h; echo "python3 $HERE/run_motion.py --robot panda --lib changed --task $t $p --n 10 --seed0 $s --workers 1 --out $O/$n > $O/$n.log 2>&1"
done | xargs -P 4 -d '\n' -I{} bash -c '{}'
echo DONE
