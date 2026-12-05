#!/bin/bash
# CPU1 runs (stepCPU1_prereg.md, written 2026-12-05 about 20:06 UTC). CPU only, GT-free (sim_vs_ref against OUR reference).
# Arms per development episode (39, 18): copied (before the GPU search), gpu-searched (the recipe's baked reference, no
# RL), cpu-searched (the recipe's search on CPU with 8 candidates x 4 copies). Each arm is rescored per hold as 8 copies
# (jitter 0.005), window frame 0 to the end.
# Usage: cpu1_run.sh STORE_DL_ROOT OUT_DIR [STAGE [EPS]]  (STORE_DL_ROOT holds runs/20261024-ev3-2c1e4dd/...)
#   STAGE all (default): rescores of copied and gpu-searched, then the CPU searches; STAGE search: only the CPU searches
#   and their rescores for EPS (2026-12-05 20:48: the first run was stopped by the session's 30-min background limit
#   during the ep18 search).
# Needs: FlashCHORD at $FCD with its venv, flashchord_conf embodiments copied in, /content/refs/sf/ep<N> linked to the
# run's refs/sf/ep<N> (the references name those asset paths).
set -u
D=$1; O=$2; mkdir -p $O
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; PY=$FCD/.venv/bin/python
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); GE=$REPO/tools/grasp_evolve.py
B=$D/runs/20261024-ev3-2c1e4dd
export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-4}
log() { echo "$(date -u +%FT%TZ) $*" | tee -a $O/run.log; }
log "code $(git -C $REPO rev-parse --short HEAD); FCD $FCD"
hive() { echo processed/sequence_id=t3_ep0$1/robot_name=sharpa_wave; }
nframes() { case $1 in 39) echo 319;; 18) echo 353;; esac; }
nphases() { case $1 in 39) echo 1;; 18) echo 2;; esac; }
tree() {   # tree EP NAME PARQUET: a reference tree (hive layout + reconstructed_stage) for one arm
  local t=$O/trees/ep$1/$2; mkdir -p $t/$(hive $1); cp -f $3 $t/$(hive $1)/ref.parquet
  ln -sfn $B/refs/glock/ep$1/reconstructed_stage $t/reconstructed_stage; echo $t/$(hive $1)/ref.parquet; }
rescore() {   # rescore EP ARM REF
  local ep=$1 arm=$2 ref=$3 k s; local gl=$B/refs/glock/ep$ep/$(hive $ep)/ref_gl_grasp_lock.json
  for k in $(seq 0 $(( $(nphases $ep) - 1 ))); do
    s=$(date +%s)
    ( cd $FCD && $PY $GE $ref $gl $O/rescore_ep${ep}_${arm}_p$k.json --phase $k --rescore 8 --theta_zero --pop 8 --jitter 0.005 \
        --from0 --f1 $(( $(nframes $ep) - 1 )) --all_objects --seed 1 ) > $O/rescore_ep${ep}_${arm}_p$k.log 2>&1
    log "rescore ep$ep $arm phase $k rc=$? $(( $(date +%s) - s )) s: $(grep -a '"rescore"' $O/rescore_ep${ep}_${arm}_p$k.log | tail -1 | cut -c1-400)"
  done
}
cpusearch() {   # cpusearch EP COPIED_REF -> prints the final baked reference
  local ep=$1 cur=$2 k s; local gl=$B/refs/glock/ep$ep/$(hive $ep)/ref_gl_grasp_lock.json
  for k in $(seq 0 $(( $(nphases $ep) - 1 ))); do
    s=$(date +%s)
    ( cd $FCD && $PY $GE $cur $gl $O/search_ep${ep}_p$k.json --phase $k --pop 32 --robust 4 --jitter 0.005 --gens 20 \
        --sigma_pos 0.03 --sigma_fin 0.3 --all_objects --keep_env --seed 0 --bake $O/search_ep${ep}_p$k.parquet ) > $O/search_ep${ep}_p$k.log 2>&1
    echo "$(date -u +%FT%TZ) cpu search ep$ep phase $k rc=$? $(( $(date +%s) - s )) s: $(python3 -c "import json; d=json.load(open('$O/search_ep${ep}_p$k.json')); g=d['generations']; print('window', d['window'], 'unedited', g[0].get('unedited'), 'best', d['best']['fit'], 'gen', d['best']['gen'], 'of', len(g))" 2>&1 | tail -1)" >> $O/run.log
    [ -s $O/search_ep${ep}_p$k.parquet ] && cur=$(tree $ep cpu_p$k $O/search_ep${ep}_p$k.parquet)
  done
  echo $cur
}
STAGE=${3:-all}; SEPS=${4:-"39 18"}
[ $STAGE = all ] && for ep in 39 18; do
  C=$(tree $ep copied $B/results/glock_public/ep$ep/evolve/ref_before_evolve.parquet)
  rescore $ep copied $C
  rescore $ep gpu $B/refs/glock/ep$ep/$(hive $ep)/ref_gl_ilc.parquet
done
for ep in $SEPS; do
  C=$O/trees/ep$ep/copied/$(hive $ep)/ref.parquet
  F=$(cpusearch $ep $C)
  rescore $ep cpu $F
done
log "CPU1 DONE"
