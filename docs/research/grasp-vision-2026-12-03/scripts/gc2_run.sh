#!/bin/bash
# GC2 (stepGC2_prereg.md): refit arms over the 13 E2E + 3 dev episodes (the 47 GL holds), CPU, 4 parallel, OMP 1.
#   B  --pull_region all (frozen fit, GC reproduction + fit report)   F0 --pull_region none
#   FR --pull_region obman                                           FC --pull_by_hold $G/gc2/fc_map.json (Hands23 type)
#   S  (GC7, 2026-12-08) = B plus --start_dump $G/gc2/S/start_{b,d} (the hand before the articulated fit)
#   P  (GC8, 2026-12-08, stepGC8_prereg.md) = B plus --type_prior $G/gc2/gc8_prior.json (per-type finger prior)
#   T / TT / TTP (GC10, 2026-12-08, stepGC10_prereg.md): placement on fingertip HACO vertices (--place_mask tips);
#      TT also limits the contact pull to fingertips (--pull_region tips); TTP adds GC8's type prior. All dump the start.
# Usage: G=<scratchpad>/grasp [SPLITS="d:18 b:0 ..."] bash gc2_run.sh ARM [ARM ...]
#   SPLITS (added 20:24 after the first run hit the 2 h background limit): rerun only these splits; default all 16.
# Outputs: $G/gc2/<ARM>/pm_{b,d}<ep>.json (+ .log), hand dumps $G/gc2/<ARM>/hand_{b,d}/ (MANO-derived: scratch only),
# queue log $G/gc2/queue.log. Inference only: --gt none.
set -u
SPLITS=${SPLITS:-}
. $G/e2e/env.sh
HERE=$(cd "$(dirname "$0")" && pwd); PM=$HERE/pressure_map.py; LIB=$(cd "$HERE/../../../../meshes/library_v2" && pwd)
job() {
  a=$1; t=${2%%:*}; e=${2##*:}; O=$G/gc2/$a; mkdir -p $O
  if [ $t = b ]; then sp=$W/e2e_ep$e.json; else sp=$G/mano/inputs.json; fi
  case $a in B) opt="--pull_region all";; F0) opt="--pull_region none";; FR) opt="--pull_region obman";;
             FC) opt="--pull_by_hold $G/gc2/fc_map.json";;
             S) opt="--pull_region all --start_dump $O/start_$t";;   # GC7 (2026-12-08): arm B + the starting hand dump
             P) opt="--pull_region all --type_prior $G/gc2/gc8_prior.json";;   # GC8 (2026-12-08): arm B + type prior
             T) opt="--pull_region all --place_mask tips --start_dump $O/start_$t";;              # GC10
             TT) opt="--pull_region tips --place_mask tips --start_dump $O/start_$t";;            # GC10
             TTP) opt="--pull_region tips --place_mask tips --type_prior $G/gc2/gc8_prior.json --start_dump $O/start_$t";;   # GC10
             *) echo "unknown arm $a"; return 1;; esac
  echo "$(date -u +%FT%TZ) start $a $t$e" >> $G/gc2/queue.log
  OMP_NUM_THREADS=1 $PY $PM --box $BOX --split $sp --eps $e --gt none --scans $SCANS --lib $LIB --no-anchor $opt \
    --fit_report --hand_dump $O/hand_$t --out $O/pm_$t$e.json > $O/pm_$t$e.log 2>&1
  echo "$(date -u +%FT%TZ) end $a $t$e rc=$?" >> $G/gc2/queue.log
}
export -f job; export G PM LIB PY BOX SCANS W
mkdir -p $G/gc2
for a in "$@"; do
  for s in ${SPLITS:-b:40 b:41 b:42 b:43 b:23 b:24 b:44 d:18 d:24 b:0 b:45 b:22 b:11 b:13 b:26 d:39}; do echo "$a $s"; done
done | xargs -P 4 -L 1 bash -c 'job $0 $1'
echo "$(date -u +%FT%TZ) ALL DONE $*" >> $G/gc2/queue.log
