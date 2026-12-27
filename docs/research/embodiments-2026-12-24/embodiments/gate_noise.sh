#!/bin/bash
# Amendment 12: as gate_yield.sh (reflex on), with force noise at level <level>, fresh scenes. bash gate_noise.sh <out> <level>
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=$2 OMP_NUM_THREADS=1; U=$HERE/../../unseen-tasks-2026-12-2; unset NOSLIP GRIP_N
{ for h in 0 10; do for x in rack:74 pour:70 lid:71 slot:72 mug:73 tower:75 drawer:76 sorter:77; do echo ${x%:*} $((${x#*:}880 + h)); done
  for t in 5-a/hob 5-a/bottle 5-b/toolcaddy 5-b/driverstand 4/ring_stacker 4/bridge; do echo $U$t.py $((70980 + h)); done; done
} | xargs -P4 -L1 bash -c 'python3 $HERE/push_force.py panda changed5 $0 $1 10 > $O/$(basename $0 .py)_$1.txt 2> /dev/null'
echo DONE
