#!/bin/bash
# one chunk: lane.sh <lib path or v71> <name of set> <task> <program> <seed0> <n> <retry> <check or ->     -> $O/r/<set>/<task key>_<seed0>/
export MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
O=/tmp/franka_patch; cd /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22
k=$(basename ${3#kit:} .py); [ $7 -gt 0 ] && k=${k}_$(echo $4 | grep -o "rep[0-9]"); out=$O/r/$2/${k}_$5; [ -f $out/summary.json ] && exit 0; mkdir -p $O/r/$2; rm -rf $out
x=""; [ "$8" != - ] && x="--check $8"; [ $7 -gt 0 ] && x="$x --retry $7"
timeout 3000 python3 run_trials10.py --lib $1 --task $3 --program $4 --n $6 --seed0 $5 --workers 1 $( [ $7 -gt 0 ] || echo --wall_limit 1800 ) $x --out $out > $out.log 2>&1 || echo "FAILED $2 $k $5"
