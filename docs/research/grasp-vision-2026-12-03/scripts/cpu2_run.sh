#!/bin/bash
# CPU2 runs (stepCPU2_prereg.md, written 2026-12-05 about 20:30 UTC). CPU only, GT-free (sim_vs_ref against OUR reference).
# Per development episode: A0 copied (grasp lock, no template), A1 contact IK (pressure_grasp.py --squeeze none, uniform
# template squeeze 0.4), A2 contact IK + force squeeze (pressure_grasp.py --squeeze force). Each arm: grasp lock with the
# recipe's arguments -> wrist ILC (4, CPU) -> zero replay (tools/cpu_glock_zero.sh), then CPU1's 8-copy rescore per hold.
# Usage: cpu2_run.sh OUT_DIR PM_DUMP_DIR "EPS"
# Env: FCD (FlashCHORD dir with .venv), SPY (python with pandas/scipy), KIT (submission kit); /content/refs/sf/ep<N> linked.
# 2026-12-05 ~21:53 UTC fix: the episode length was read with the system python3, which has no pyarrow, so it came
# out empty and --f1 became -1: the rescores scored frame 0 to hold end + 20, not frame 0 to the end as
# pre-registered. Now read with the FlashCHORD venv python, and the script stops if it is empty.
set -u
O=$1; PMD=$2; EPS=${3:-"39 18"}; mkdir -p $O
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; export FCD PY=$FCD/.venv/bin/python
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); GE=$REPO/tools/grasp_evolve.py
export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
GA="--single_hand 1 --mcp_first 1 --close 10 --palm_clear -0.001 --wrap_where_held 1 --snap 1 --approach_cm 15 --onset_anchor 1"
log() { echo "$(date -u +%FT%TZ) $*" >> $O/run.log; }
log "code $(git -C $REPO rev-parse --short HEAD); FCD $FCD; eps $EPS"
hive() { echo processed/sequence_id=t3_ep0$1/robot_name=sharpa_wave; }
nframes() { $PY -c "import pyarrow.parquet as pq, numpy as np; print(len(np.array(pq.read_table('$1').column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3)))"; }
arm() {   # arm EP NAME "EXTRA_GL_ARGS"
  local s=$(date +%s); bash $REPO/tools/cpu_glock_zero.sh $IN $O/arms/ep$1_$2 "$GA $3" > /dev/null 2>&1
  log "arm ep$1 $2 rc=$? $(( $(date +%s) - s )) s: $(grep -E 'sim_vs_ref|FAIL' $O/arms/ep$1_$2/run.log | tr '\n' ' ')"; }
rescore() {   # rescore EP NAME
  local ep=$1 nm=$2 k s; local D=$O/arms/ep${ep}_$nm/$(hive $ep); local np_=$(python3 -c "import json; print(len(json.load(open('$D/ref_gl_grasp_lock.json'))['phases']))")
  for k in $(seq 0 $(( np_ - 1 ))); do
    s=$(date +%s)
    ( cd $FCD && $PY $GE $D/ref_gl_ilc.parquet $D/ref_gl_grasp_lock.json $O/rescore_ep${ep}_${nm}_p$k.json --phase $k --rescore 8 \
        --theta_zero --pop 8 --jitter 0.005 --from0 --f1 $(( $(nframes $IN) - 1 )) --all_objects --seed 1 ) > $O/rescore_ep${ep}_${nm}_p$k.log 2>&1
    log "rescore ep$ep $nm phase $k rc=$? $(( $(date +%s) - s )) s: $(grep -a '"rescore"' $O/rescore_ep${ep}_${nm}_p$k.log | tail -1 | cut -c1-300)"
  done; }
for ep in $EPS; do
  IN=/content/refs/sf/ep$ep/$(hive $ep)/ref_sf.parquet
  [ -s $O/arms/ep${ep}_copied/$(hive $ep)/ref_gl_ilc.parquet ] || arm $ep copied ""
  GLJ=$O/arms/ep${ep}_copied/$(hive $ep)/ref_gl_grasp_lock.json
  s=$(date +%s); $SPY $REPO/pipeline/pm_targets.py $PMD $ep $IN $GLJ /content/refs/sf/ep$ep/assets/urdf $O/pm_targets_ep$ep.json > $O/pm_targets_ep$ep.log 2>&1
  log "pm_targets ep$ep rc=$? $(( $(date +%s) - s )) s"
  for sq in none force; do
    s=$(date +%s); ( cd $FCD && FC=$FCD $PY $REPO/pipeline/pressure_grasp.py $IN $GLJ $O/pm_targets_ep$ep.json $O/tpl_ep${ep}_$sq.json --squeeze $sq --rounds 6 --iters 30 ) > $O/tpl_ep${ep}_$sq.log 2>&1
    log "pressure_grasp ep$ep $sq rc=$? $(( $(date +%s) - s )) s"
  done
  arm $ep ik "--templates $O/tpl_ep${ep}_none.json --template_squeeze 0.4"
  arm $ep ikforce "--templates $O/tpl_ep${ep}_force.json"
  for nm in copied ik ikforce; do rescore $ep $nm; done
done
log "CPU2 DONE"
