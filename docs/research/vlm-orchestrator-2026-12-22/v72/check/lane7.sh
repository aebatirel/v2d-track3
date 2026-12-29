#!/bin/bash
# lane7.sh <robot> <plain|patched> <task or path> <program> <seed0> <n>      -> $O/e/<robot>_<kind>/<task>_<seed0>.txt    other arms, the other session's bench, v7.1 / the patched copy
O=/tmp/franka_patch; E=/tmp/franka_patch/emb/docs/research/embodiments-2026-12-24
export MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 FORCE_NOISE=1 YIELD_N=15 V71=/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/v71
d=$O/e/$1_$2; mkdir -p $d; k=$(basename $3 .py)_$5; [ -f $d/$k.ok ] && exit 0
cd $E/handover/bench; timeout 3000 python3 run7.py $1 $2 $3 $4 $5 $6 > $d/$k.txt 2> $d/$k.err && touch $d/$k.ok || echo "FAILED $1 $2 $k"
