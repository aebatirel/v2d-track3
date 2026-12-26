#!/bin/bash
# Amendment 6: all 14 tasks on a robot, 10 scenes each. bash first_try.sh <robot> <out> [workers]
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $2; O=$(cd $2 && pwd); U=$HERE/../..; export OMP_NUM_THREADS=1; unset NOSLIP LIB LIBR
{ for x in rack:74700 tower:75700 drawer:76700 sorter:77700 pour:70700 lid:71700 slot:72700 mug:73700; do echo "${x%:*} ${x#*:} "; done
  for x in 24:ring_stacker:79900 24:bridge:79910 25-a:hob:79920 25-a:bottle:79930 25-b:toolcaddy:79940 25-b:driverstand:79950; do IFS=: read f t s <<< $x
    echo "$U/unseen-tasks-2026-12-$f/$t.py $s --program $U/unseen-tasks-2026-12-$f/${t}_prog.py"; done
} | while read t s p; do n=$(basename $t .py); echo "python3 $HERE/run_motion.py --robot $1 --lib changed --task $t $p --n 10 --seed0 $s --workers 1 --out $O/$n > $O/$n.log 2>&1"
done | xargs -P ${3:-4} -d '\n' -I{} bash -c '{}'
echo DONE
