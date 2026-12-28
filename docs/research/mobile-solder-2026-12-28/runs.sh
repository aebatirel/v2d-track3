#!/bin/bash
# Layouts side by side, one core each: bash runs.sh <out dir> "<layouts>" [more options for sim.py]
cd "$(dirname "$0")"; export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; out=$1; L=$2; shift 2; mkdir -p $out
for l in $L; do while [ $(jobs -rp | wc -l) -ge 4 ]; do wait -n; done; python3 sim.py $l $out/$l "$@" > $out/$l.log 2>&1 & done; wait
