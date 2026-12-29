#!/bin/bash
# bash long.sh <name> <jobs> "<panels>" "<states s>" [--set ...]    a flash of 4.5 s one second after each saved state, whatever happens there; run until 10 s after it
export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; cd $(dirname $0); n=$1; P=$2; L=$3; S=$4; shift 4; mkdir -p s/$n
for s in $S; do for l in $L; do [ -s ${CK:-ck}/$l/at_$s.pkl ] && echo $l $s $((s + 1)) $((s + 9)); done; done | xargs -P $P -L 1 bash -c 'python3 sim.py $0 s/'$n'/$0_$1 --shake 1 --arm 3 --light 1 --flash_knocks 1 --resume '${CK:-ck}'/$0/at_$1.pkl --until $3 --arcs $2 4.5 '"$*"' > s/'$n'/$0_$1.log 2>&1'
grep -l "Traceback" s/$n/*.log; python3 stray.py s/$n/*/
