#!/bin/bash
# F6b input preparation for one EVAL episode with a pot (1, 3, 5, 6, 8, 28), GT-free (eval episodes have no ground truth
# we may read; nothing here reads any). The same chain as f4_prep.sh, on the support-filled reference that the October
# eval pack's policy for that episode used (runs/<run>/refs/sf/ep<N>, run from pack 6 / pack 7's checkpoints.json):
#   ep1 20261025-std0116-ee7ba8e; ep3, ep5 20261024-seed43-61101f5; ep6 20261024-pack-31ef267;
#   ep8 20261025-evb0810-ee7ba8e; ep28 20261025-std1928-ee7ba8e. Downloaded under $W/in/runs/<run>/refs/sf/ep<N>.
# F6c (2026-12-06): the other 14 eval episodes, same rule (the pack's run for that episode); eps 10 and 25, whose pack
#   runs (20261026-gl10A2-5e0e100, 20261026-c25s42-feb0407) hold no refs/sf, use 20261024-pack-31ef267's, as eps 6
#   and 35-38 do. (pm_targets for F6c are written separately, after the eval pressure maps; step 2 below writes the
#   empty CPU-tier file, which F6c overwrites.)
#   1. grasp lock + wrist ILC + zero replay (tools/cpu_glock_zero.sh, the recipe's GL args, as F3 / F4);
#   2. CPU tier: NO pressure map (the eval videos have no WiLoR / HACO output yet); pm_targets_ep<N>.json = {"holds": []}
#      so franka_grasp.py forms no human pair (only G2, G4, G5);
#   3. franka_scene_export.py.
# Usage: W=<f6e scratch> SPY=... KIT=... bash f6e_prep.sh EP
set -u
ep=$1; REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; export FCD PY=$FCD/.venv/bin/python
SPY=${SPY:?}; export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
GA="--single_hand 1 --mcp_first 1 --close 10 --palm_clear -0.001 --wrap_where_held 1 --snap 1 --approach_cm 15 --onset_anchor 1"
L=$W/prep_ep$ep.log; log() { echo "$(date -u +%FT%TZ) ep$ep $*" >> $L; echo "$(date -u +%FT%TZ) ep$ep $*" >> $W/prep.log; }
log "code $(git -C $REPO rev-parse --short HEAD)"
case $ep in 1) RUN=20261025-std0116-ee7ba8e;; 3|5) RUN=20261024-seed43-61101f5;; 6) RUN=20261024-pack-31ef267;;
  8) RUN=20261025-evb0810-ee7ba8e;; 28) RUN=20261025-std1928-ee7ba8e;;
  14|20) RUN=20261025-evb1420-ee7ba8e;; 15|16) RUN=20261024-seed43-61101f5;; 19) RUN=20261025-std1928-ee7ba8e;;
  30) RUN=20261025-std30-ee7ba8e;; 32) RUN=20261026-fr32s46b-5e0e100;; 33) RUN=20261029-rcB-34bf6ae;;
  10|25|35|36|37|38) RUN=20261024-pack-31ef267;; *) log "not an eval episode"; exit 1;; esac
SRC=$W/in/runs/$RUN/refs/sf/ep$ep; SFT=$W/sf/ep$ep; mkdir -p $W/sf; rm -rf $SFT; cp -r $SRC $SFT
P0=$(ls $SFT/processed/*/*/ref_sf.parquet | head -1); hive=$(dirname ${P0#$SFT/})
cp $SFT/$hive/ref_sf_support_fill.json $W/sf_ep$ep.log; log "support_fill (stored record) copied from $RUN"
# the stored parquet names its URDFs under /content/refs/sf/ep<N>/assets (eval numbers do not collide with public ones)
ln -sfn $SFT /content/refs/sf/ep$ep; IN=/content/refs/sf/ep$ep/$hive/ref_sf.parquet; ARM=$W/arms/ep${ep}_copied
KIT=$KIT SPY=$SPY bash $REPO/tools/cpu_glock_zero.sh $IN $ARM "$GA" > /dev/null 2>&1
log "glock rc=$? $(grep -E 'sim_vs_ref|FAIL' $ARM/run.log | tr '\n' ' ')"
GLJ=$ARM/$hive/ref_gl_grasp_lock.json; [ -s $GLJ ] || { log "no grasp lock json"; exit 1; }
echo '{"holds": []}' > $W/pm_targets_ep$ep.json; log "pm_targets: none (CPU tier)"
mkdir -p $W/scene; ( cd $FCD && FC=$FCD $PY $REPO/pipeline/franka_scene_export.py $ARM/$hive/ref_gl_ilc.parquet $W/scene/ep$ep.npz ) > $W/scene_ep$ep.log 2>&1
log "scene rc=$?"
log "DONE"
