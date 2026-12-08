#!/bin/bash
# runq6c.sh JOBS: each non-empty line "W EP PHASE G DT TAG [flags]" -> f4_run.sh, P at a time; start/end lines in $G/f6c/queue.log
G=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp
S=/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts
one() { [ -z "$1" ] && return 0; echo "$(date -u +%FT%TZ) start $*" >> $G/f6c/queue.log; bash $S/f4_run.sh "$@"; echo "$(date -u +%FT%TZ) end rc=$? $*" >> $G/f6c/queue.log; }
export -f one; export G S
grep -v '^\s*$' "$1" | xargs -r -P ${P:-3} -L 1 bash -c 'one "$@"' _
echo "$(date -u +%FT%TZ) QDONE $1" >> $G/f6c/queue.log
