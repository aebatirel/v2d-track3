#!/bin/bash
# F3 input preparation for one fresh episode (CPU, GT-free inference side). The same chain that built F1's ep39 / ep18
# inputs (cpu2_run.sh), on the E2E references (stepE2E: runs/20261205-refsv2-7a819df/refs/perc2v2c/ep<N>; eps 0 and 11:
# runs/20261204-meshtrack2-3c18f06/refs/perc2mc/ep<N>), already downloaded under $W/in:
#   1. support_fill.py (as glock_public.sh SF=1) on /content/assets (make_assets.py of meshes/library_v2, as refs_v2.sh);
#   2. grasp lock + wrist ILC + zero replay (tools/cpu_glock_zero.sh, the recipe's GL args) -> holds, ref_gl_ilc.parquet;
#   3. pressure_map.py --dump with the E2E split of that episode (placement A, as CPU2's pm_dev);
#   4. pm_targets.py (human contact targets per hold; MANO-derived, scratch only);
#   5. franka_scene_export.py (the simulator's own geometry).
# Usage: W=<f3 scratch> E2E=<e2e scratch> BOX=<WiLoR/HACO dir> GT=<T3 public> SCANS=<scan root> bash f3_prep.sh EP
set -u
ep=$1; REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; export FCD PY=$FCD/.venv/bin/python
SPY=${SPY:?}; export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
GA="--single_hand 1 --mcp_first 1 --close 10 --palm_clear -0.001 --wrap_where_held 1 --snap 1 --approach_cm 15 --onset_anchor 1"
L=$W/prep_ep$ep.log; log() { echo "$(date -u +%FT%TZ) ep$ep $*" >> $L; echo "$(date -u +%FT%TZ) ep$ep $*" >> $W/prep.log; }
log "code $(git -C $REPO rev-parse --short HEAD)"
if [ $ep = 0 ] || [ $ep = 11 ]; then R0=$W/in/runs/20261204-meshtrack2-3c18f06/refs/perc2mc/ep$ep; else R0=$W/in/runs/20261205-refsv2-7a819df/refs/perc2v2c/ep$ep; fi
P0=$(ls $R0/processed/*/*/*.parquet | head -1); hive=$(dirname ${P0#$R0/})
SFT=$W/sf/ep$ep; mkdir -p $SFT/$hive; cp -r $R0/reconstructed_stage $SFT/
python3 $REPO/pipeline/support_fill.py $P0 $(ls $R0/reconstructed_stage/*.usda | head -1) $SFT/assets $SFT/$hive/ref_sf.parquet > $W/sf_ep$ep.log 2>&1 \
  || { log "support_fill FAILED $(tail -1 $W/sf_ep$ep.log | cut -c1-200)"; exit 1; }
log "support_fill ok"
ln -sfn $SFT /content/refs/sf/ep$ep; IN=/content/refs/sf/ep$ep/$hive/ref_sf.parquet; ARM=$W/arms/ep${ep}_copied
KIT=$KIT SPY=$SPY bash $REPO/tools/cpu_glock_zero.sh $IN $ARM "$GA" > /dev/null 2>&1
log "glock rc=$? $(grep -E 'sim_vs_ref|FAIL' $ARM/run.log | tr '\n' ' ')"
GLJ=$ARM/$hive/ref_gl_grasp_lock.json; [ -s $GLJ ] || { log "no grasp lock json"; exit 1; }
OMP_NUM_THREADS=2 $SPY $REPO/docs/research/grasp-vision-2026-12-03/scripts/pressure_map.py --box $BOX --split $E2E/e2e_ep$ep.json --gt $GT \
  --scans $SCANS --lib $REPO/meshes/library_v2 --out $W/pm_ep$ep.json --dump $W/pm_dump > $W/pm_ep$ep.log 2>&1
log "pressure_map rc=$? $(tail -1 $W/pm_ep$ep.log | cut -c1-120)"
$SPY $REPO/pipeline/pm_targets.py $W/pm_dump $ep $IN $GLJ /content/refs/sf/ep$ep/assets/urdf $W/pm_targets_ep$ep.json > $W/pm_targets_ep$ep.log 2>&1
log "pm_targets rc=$?"
mkdir -p $W/scene; ( cd $FCD && FC=$FCD $PY $REPO/pipeline/franka_scene_export.py $ARM/$hive/ref_gl_ilc.parquet $W/scene/ep$ep.npz ) > $W/scene_ep$ep.log 2>&1
log "scene rc=$?"
log "DONE"
