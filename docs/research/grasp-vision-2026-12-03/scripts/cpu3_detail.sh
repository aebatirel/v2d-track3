#!/bin/bash
# CPU3 post-hoc descriptive (2026-12-05 about 21:39 UTC, after the pre-registered results): the same 8-copy rescore as
# CPU1/CPU2/CPU3 (seed 1, jitter 0.005, frame 0 to the end), with GE_DETAIL=1 so grasp_evolve.py also prints per copy:
# the hold's median ADD, the median height error vs OUR reference, and the highest rise of the held object during its
# hold. Tells whether a grasp that carries in the exact copy also carries in the jittered copies. GT-free.
# Usage: cpu3_detail.sh G OCT_RUN OUT EP "NAME=REF:GL ..."
set -u
G=$1; OCT=$2; O=$3; ep=$4; ARMS=$5; mkdir -p $O
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; PY=$FCD/.venv/bin/python
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); GE=$REPO/tools/grasp_evolve.py
export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-1} GE_DETAIL=1
N=$(case $ep in 39) echo 319;; 18) echo 353;; esac)
echo "$(date -u +%FT%TZ) code $(git -C $REPO rev-parse --short HEAD) ep $ep" >> $O/run_ep$ep.log
for spec in $ARMS; do
  nm=${spec%%=*}; rg=${spec#*=}; ref=${rg%%:*}; gl=${rg#*:}
  NP=$(python3 -c "import json; print(len(json.load(open('$gl'))['phases']))")
  for k in $(seq 0 $(( NP - 1 ))); do
    s=$(date +%s)
    ( cd $FCD && $PY $GE $ref $gl $O/detail_ep${ep}_${nm}_p$k.json --phase $k --rescore 8 --theta_zero --pop 8 --jitter 0.005 \
        --from0 --f1 $(( N - 1 )) --all_objects --seed 1 ) > $O/detail_ep${ep}_${nm}_p$k.log 2>&1
    echo "$(date -u +%FT%TZ) ep$ep $nm phase $k rc=$? $(( $(date +%s) - s )) s" >> $O/run_ep$ep.log
  done
done
echo "$(date -u +%FT%TZ) DETAIL ep$ep DONE" >> $O/run_ep$ep.log
