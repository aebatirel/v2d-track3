#!/bin/bash
# bash all7.sh <out> <robot> <plain|patched> <noise> <seed offset kit> <seed six> <n, multiple of 5>   (V71: see run7.py; V: the main session's folder)
H=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) H ROB=$2 K=$3 FORCE_NOISE=$4 YIELD_N=15 OMP_NUM_THREADS=1; U=$H/../../../unseen-tasks-2026-12-2; P=$H/../programs
{ for h in $(seq 0 5 $(($7 - 1))); do for x in rack:74 pour:70 lid:71 slot:72 mug:73 tower:75 drawer:76 sorter:77; do echo ${x%:*} $V/programs7/${x%:*}.py $((${x#*:}000 + $5 + h)); done
  for t in 5-a/hob 5-a/bottle 5-b/toolcaddy 5-b/driverstand 4/ring_stacker 4/bridge; do echo $U$t.py $P/$(basename $t).py $(($6 + h)); done; done
} | xargs -P4 -L1 bash -c 'python3 $H/run7.py $ROB $K $0 $1 $2 5 > $O/$(basename $0 .py)_$2.txt 2> $O/$(basename $0 .py)_$2.err'
echo DONE
