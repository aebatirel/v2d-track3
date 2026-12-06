#!/bin/bash
# References on the newest object tracks (owner go-ahead 2026-12-05 ~10:19 UTC, "go ahead with the GPU run", for the
# stated $0.8-1.5). Plan: docs/research/grasp-vision-2026-12-03/stepE2E_prereg.md.
# mkref (variant "v2c": as gcp_refs_fresh.sh's "mc", i.e. library_v2 assets + --wrist_cost 3.0) on the step-3 v2 tracks
# (run 20261204-meshtrack2-3c18f06, results/meshtrack/v2/ep<N>/), after the GT-free board identity fix
# (pipeline/identity_fix.py, library_v3 boards) wherever the roster is the board pair. Nothing is perceived again.
# Hands: the MediaPipe hands of the G1 run (20261025-g1-022fece, refs/perc2m/ep<N>/; dev 24 from 20261024-w1-37cc551,
# refs/perc2mck/ep24/). Their camera trajectory equals the v2 tracks' bit for bit (checked 2026-12-05 on eps 0, 13, 23,
# 24), so the world-frame hands fit the new tracks. Ground truth: pipeline_ep.sh checks that the public parquet exists;
# mkref reads object names from it, never the pose field (as for every earlier reference).
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/refs_v2.sh'   (EPS="..." to override)
# Outputs: /content/refs/perc2v2c/ep<N>/ (reference parquet, logs) and /content/results/idfix/ep<N>/ (identity_fix.json,
# repaired poses) -> HF store runs/<run_id>/.
. /content/v2d-track3/ops/box/lib.sh
set -u
P=$REPO_DIR/pipeline; J=/content/job.log
EPS=${EPS:-"13 22 23 26 40 41 42 43 44 45 24"}
TRK=${TRK:-20261204-meshtrack2-3c18f06}; SNAP=${SNAP:-pt2.11-cu130-py313-20261020}; PAR=${PAR:-2}
hands_src() { [ "$1" = 24 ] && echo runs/20261024-w1-37cc551/refs/perc2mck/ep24 || echo runs/20261025-g1-022fece/refs/perc2m/ep$1; }
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "refs_v2 code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD), episodes [$EPS], tracks $TRK" >> $J

label "refs_v2: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "refs_v2: data"
bash $P/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J

label "refs_v2: inputs"
for ep in $EPS; do
  S=/content/src/v2/ep$ep; R=/content/refs/perc2v2c/ep$ep; mkdir -p $S $R /content/cache/depth/ep$ep
  for f in poses.npz poses_world_vo.npz; do bash $OPS/fetch_file.sh runs/$TRK/results/meshtrack/v2/ep$ep/$f $S/$f >> /content/setup.log 2>&1; done
  for f in hands.npz hands_refined.npz; do bash $OPS/fetch_file.sh $(hands_src $ep)/$f $R/$f >> /content/setup.log 2>&1; done
  bash $OPS/fetch_file.sh cache/depth/public/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy >> /content/setup.log 2>&1
  [ -s /content/cache/depth/ep$ep/depths_fs0.5.npy ] && ln -sf /content/cache/depth/ep$ep/depths_fs0.5.npy $S/depths_fs0.5.npy
  if python -c "import numpy as np,sys; n=sorted(k[6:] for k in np.load('$S/poses.npz').files if k.startswith('cam_T_')); sys.exit(0 if n==['wooden_piece_1','wooden_piece_2'] else 1)"; then
    python $P/identity_fix.py /content/t3/v/ep${ep}_c.mp4 /content/t3/calib.json $S \
      $REPO_DIR/meshes/library_v3/wooden_piece_1.glb $REPO_DIR/meshes/library_v3/wooden_piece_2.glb >> /content/setup.log 2>&1 \
      || log "ep$ep: identity_fix FAILED (track kept as is)" >> $J
    mkdir -p /content/results/idfix/ep$ep; cp $S/identity_fix.json $S/poses.npz /content/results/idfix/ep$ep/ 2> /dev/null
    log "ep$ep identity_fix: $(tr -d '\n ' < $S/identity_fix.json 2> /dev/null | cut -c1-160)" >> $J
  fi
  log "ep$ep inputs: poses $(ls $S/poses*.npz 2> /dev/null | wc -l)/2, hands $(ls $R/hands*.npz 2> /dev/null | wc -l)/2, depth $(readlink -e $S/depths_fs0.5.npy > /dev/null && echo ok || echo MISSING)" >> $J
done
export MESH_DIR=$REPO_DIR/meshes/library_v2 ASSETS=/content/assets
python $P/make_assets.py $MESH_DIR $ASSETS >> $J 2>&1 || { log "make_assets FAILED" >> $J; exit 1; }
log "inputs ready ($(el))" >> $J

one() {
  local ep=$1 s=$(date +%s)
  ( export PERC=perc2 VARIANT=v2c PDIR=/content/src/v2/ep$ep MKREF_ARGS="--wrist_cost 3.0" STOP_AFTER=reference \
      SPLIT=public STEPS=0; bash $P/pipeline_ep.sh $ep ) > /content/refs_ep$ep.log 2>&1
  log "refs ep$ep rc=$? in $(( ($(date +%s) - s) / 60 )) min: $(grep -a 'reference:\|qa_ref\|FAILED' /content/refs_ep$ep.log | cut -c1-200 | tr '\n' ' ')" >> $J
  cp /content/refs_ep$ep.log /content/refs/perc2v2c/ep$ep/pipeline_log.txt 2> /dev/null
}
label "refs_v2: mkref [$EPS]"
pids=()
for ep in $EPS; do
  one $ep & pids+=($!)
  if [ ${#pids[@]} -ge $PAR ]; then wait "${pids[@]}"; pids=(); bash $OPS/store.sh push-run > /dev/null 2>&1 || true; fi
done
[ ${#pids[@]} -gt 0 ] && wait "${pids[@]}"
ok=$(ls /content/refs/perc2v2c/ep*/processed/*/*/*.parquet 2> /dev/null | wc -l)
log "refs_v2 done: $ok references of $(echo $EPS | wc -w) ($(el))" >> $J
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
[ $ok -gt 0 ]
