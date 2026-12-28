#!/bin/bash
# Amendment 13: bash gate_noise2.sh <out> <level> <rack|all>   rack: 74900-939; all: the 14 tasks x 20 (7T900-919, 70600-619). LIMIT_OFF=1: the rack's touch stop off
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=$2 OMP_NUM_THREADS=1; U=$HERE/../../unseen-tasks-2026-12-2; unset NOSLIP GRIP_N
{ if [ $3 = rack ]; then for s in 74900 74910 74920 74930; do echo rack $s; done; else
  for h in 0 10; do for x in rack:74 pour:70 lid:71 slot:72 mug:73 tower:75 drawer:76 sorter:77; do echo ${x%:*} $((${x#*:}900 + h)); done
  for t in 5-a/hob 5-a/bottle 5-b/toolcaddy 5-b/driverstand 4/ring_stacker 4/bridge; do echo $U$t.py $((70600 + h)); done; done; fi
} | xargs -P4 -L1 bash -c 'python3 $HERE/push_force.py panda changed5 $0 $1 10 > $O/$(basename $0 .py)_$1.txt 2> /dev/null'
echo DONE
