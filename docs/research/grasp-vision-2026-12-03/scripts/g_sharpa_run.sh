#!/bin/bash
# G3 / G4 Sharpa arms (stepG_prereg.md, 2026-12-07). CPU only, GT-free (sim_vs_ref against OUR reference).
# Per episode and arm: seed reference -> CPU1's search per phase (ep 18: phase 1 starts from the phase-0 result) ->
# CPU1's 8-copy rescore per phase of the final baked reference.
#   S: CPU2's 'ik' arm (pressure-map contact IK, template squeeze 0.4), already built on 2026-12-05;
#   T: grasp lock (CPU2's args) + --wrap_ratio 0 --wrap_where_held 0 (power wrap at the human's place);
#   U: as T + --wrap_ref com (power wrap at the COM point, palm facing down; no human input).
# Usage: g_sharpa_run.sh OUT_DIR ARM EP
# Env: FCD (FlashCHORD dir with .venv), SPY (python with pandas), KIT; /content/refs/sf/ep<N> linked (as CPU1 / CPU2).
set -u
O=$1; ARM=$2; EP=$3; mkdir -p $O
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; export FCD PY=$FCD/.venv/bin/python
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); GE=$REPO/tools/grasp_evolve.py
G=${G:-/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp}
export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-2}
GA="--single_hand 1 --mcp_first 1 --close 10 --palm_clear -0.001 --wrap_where_held 1 --snap 1 --approach_cm 15 --onset_anchor 1"
L=$O/run_${ARM}_ep$EP.log
log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
hive() { echo processed/sequence_id=t3_ep0$1/robot_name=sharpa_wave; }
nphases() { case $1 in 39) echo 1;; 18) echo 2;; esac; }
IN=/content/refs/sf/ep$EP/$(hive $EP)/ref_sf.parquet
N=$($PY -c "import pyarrow.parquet as pq, numpy as np; print(len(np.array(pq.read_table('$IN').column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3)))")
[ -n "$N" ] || { log "no episode length"; exit 1; }
log "code $(git -C $REPO rev-parse --short HEAD); arm $ARM ep $EP; N $N; FCD $FCD; OMP $OMP_NUM_THREADS"
case $ARM in
  S) A=$G/cpu2/arms/ep${EP}_ik ;;
  T) A=$O/arms/ep${EP}_T; X="--wrap_ratio 0 --wrap_where_held 0" ;;
  U) A=$O/arms/ep${EP}_U; X="--wrap_ratio 0 --wrap_where_held 0 --wrap_ref com" ;;
  *) log "unknown arm"; exit 1 ;;
esac
if [ $ARM != S ] && [ ! -s $A/$(hive $EP)/ref_gl_ilc.parquet ]; then
  s=$(date +%s); bash $REPO/tools/cpu_glock_zero.sh $IN $A "$GA $X" > /dev/null 2>&1
  log "arm build rc=$? $(( $(date +%s) - s )) s: $(grep -E 'sim_vs_ref|FAIL' $A/run.log | tr '\n' ' ')"
  log "wrap: $(grep -a -o '"wrap": {[^}]*}' $A/$(hive $EP)/ref_gl_grasp_lock.json 2>/dev/null | cut -c1-300 | tr '\n' ' ')"
fi
D=$A/$(hive $EP); GLJ=$D/ref_gl_grasp_lock.json; cur=$D/ref_gl_ilc.parquet
[ -s $cur ] || { log "no seed reference $cur"; exit 1; }
tree() {   # a reference tree (hive layout + reconstructed_stage) for a baked parquet
  local t=$O/trees/${ARM}_ep$EP/$1; mkdir -p $t/$(hive $EP); cp -f $2 $t/$(hive $EP)/ref.parquet
  ln -sfn $A/reconstructed_stage $t/reconstructed_stage; echo $t/$(hive $EP)/ref.parquet; }
for k in $(seq 0 $(( $(nphases $EP) - 1 ))); do
  s=$(date +%s); J=$O/search_${ARM}_ep${EP}_p$k
  ( cd $FCD && $PY $GE $cur $GLJ $J.json --phase $k --pop 32 --robust 4 --jitter 0.005 --gens 20 \
      --sigma_pos 0.03 --sigma_fin 0.3 --all_objects --keep_env --seed 0 --bake $J.parquet ) > $J.log 2>&1
  log "search phase $k rc=$? $(( $(date +%s) - s )) s: $($PY -c "import json; d=json.load(open('$J.json')); g=d['generations']; print('window', d['window'], 'unedited', g[0].get('unedited'), 'best', d['best']['fit'], 'gen', d['best']['gen'], 'of', len(g))" 2>&1 | tail -1)"
  [ -s $J.parquet ] && cur=$(tree p$k $J.parquet)
done
for k in $(seq 0 $(( $(nphases $EP) - 1 ))); do
  s=$(date +%s); R=$O/rescore_${ARM}_ep${EP}_p$k
  ( cd $FCD && $PY $GE $cur $GLJ $R.json --phase $k --rescore 8 --theta_zero --pop 8 --jitter 0.005 --from0 \
      --f1 $(( N - 1 )) --all_objects --seed 1 ) > $R.log 2>&1
  log "rescore phase $k rc=$? $(( $(date +%s) - s )) s: $(grep -a '"rescore"' $R.log | tail -1 | cut -c1-400)"
done
log "DONE"
