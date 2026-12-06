#!/bin/bash
# runq7.sh JOBS: each non-empty line "W EP PHASE G DT TAG [flags]" -> f4_run.sh, P at a time; start/end lines in $G/f8/queue_b.log
G=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp
S=/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts
one() { [ -z "$1" ] && return 0; echo "$(date -u +%FT%TZ) start $*" >> $G/f8/queue_b.log; REFDIR=$G/f8b bash $S/f8_run.sh "$@"; echo "$(date -u +%FT%TZ) end rc=$? $*" >> $G/f8/queue_b.log; }
export -f one; export G S
grep -v '^\s*$' "$1" | xargs -r -P ${P:-3} -L 1 bash -c 'one "$@"' _
echo "$(date -u +%FT%TZ) QDONE $1" >> $G/f8/queue_b.log
