#!/bin/bash
# runq.sh JOBS: each line "EP PHASE G DT TAG [flags]" -> f3_run.sh, 2 at a time; logs start/end to $G/f3/runs/queue.log
G=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp
S=/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts
one() { echo "$(date -u +%FT%TZ) start $*" >> $G/f3/runs/queue.log; bash $S/f3_run.sh $G "$@"; echo "$(date -u +%FT%TZ) end rc=$? $*" >> $G/f3/runs/queue.log; }
export -f one; export G S
grep -v '^$' "$1" | xargs -P ${P:-2} -L 1 bash -c 'one "$@"' _
echo "$(date -u +%FT%TZ) QDONE $1" >> $G/f3/runs/queue.log
