#!/bin/bash
# F4 input preparation for one of the five public episodes no Franka test has used (2, 12, 21, 27, 31), on the
# October recipe references: the same generation as F1's ep39 / ep18 inputs (runs/20261024-ev3-2c1e4dd/refs/sf),
# used as F1 used them, support-filled with their own October assets:
#   ep2: 20261024-ev3-2c1e4dd/refs/sf/ep2; ep12, ep27: 20261024-ev2-2c1e4dd/refs/sf; ep21, ep31: 20261024-e2-e49e83d/refs/sf.
# The October support-fill record (ref_sf_support_fill.json) is copied to sf_ep<N>.log as in F3. Then, as f3_prep.sh:
#   1. grasp lock + wrist ILC + zero replay (tools/cpu_glock_zero.sh, the recipe's GL args);
#   2. pressure_map.py --dump with the split $E2E/e2e_ep<N>.json (the raw base reference, its own hands, the tracks:
#      ep12/27 the ev2 run's perc2m poses, ep2/21/31 the 25 Oct G1 run's perc2m poses), library_v2 as for ep39 / ep18;
#   3. pm_targets.py; 4. franka_scene_export.py.
# Usage: W=<f4 scratch> E2E=<split dir> BOX=<WiLoR/HACO dir> GT=<T3 public> SCANS=<scan root> SPY=... KIT=... bash f4_prep.sh EP
set -u
ep=$1; REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; export FCD PY=$FCD/.venv/bin/python
SPY=${SPY:?}; export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
GA="--single_hand 1 --mcp_first 1 --close 10 --palm_clear -0.001 --wrap_where_held 1 --snap 1 --approach_cm 15 --onset_anchor 1"
L=$W/prep_ep$ep.log; log() { echo "$(date -u +%FT%TZ) ep$ep $*" >> $L; echo "$(date -u +%FT%TZ) ep$ep $*" >> $W/prep.log; }
log "code $(git -C $REPO rev-parse --short HEAD)"
case $ep in 2) RUN=20261024-ev3-2c1e4dd;; 12|27) RUN=20261024-ev2-2c1e4dd;; 21|31) RUN=20261024-e2-e49e83d;; *) log "not an F4 episode"; exit 1;; esac
SRC=$W/in/runs/$RUN/refs/sf/ep$ep; SFT=$W/sf/ep$ep; mkdir -p $W/sf; rm -rf $SFT; cp -r $SRC $SFT
P0=$(ls $SFT/processed/*/*/ref_sf.parquet | head -1); hive=$(dirname ${P0#$SFT/})
cp $SFT/$hive/ref_sf_support_fill.json $W/sf_ep$ep.log; log "support_fill (October record) copied"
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
