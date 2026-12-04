#!/bin/bash
# Fresh test split for the grasp-vision redesign (docs/research/grasp-vision-2026-12-03/components.md, "What a fair test
# needs"; owner go-ahead 2026-12-04 "go ahead with the $1-2 GPU run and the hand fit"). Builds our perceived references
# (mkref, variant "mc" = perc2m tracks with library_v2 assets + --wrist_cost 3.0, as the October perc2mc references of
# episodes 12 and 27) for the 12 public episodes that have none: 0 11 13 22 23 26 40 41 42 43 44 45.
# Nothing is perceived again: the object/camera tracks (perc2m) and the MediaPipe hands (hands.npz, hands_refined.npz)
# of run 20261025-g1-022fece (mesh v5 G1, code 022fece) are reused, so only mkref runs here (it needs the GPU:
# flash_chord + warp on cuda:0). Ground truth: pipeline_ep.sh checks that the public parquet exists; mkref reads
# object names from it, never the pose field (as for every earlier reference).
# Launch with SETUP=none (own setup: parallel snapshot download, ops/box/fetch_env.sh; plain HTTP, no Xet).
#   ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/gcp_refs_fresh.sh'      (EPS="..." to override)
# Outputs: /content/refs/perc2mc/ep<N>/ (reference parquet, hold phases inputs, logs) -> HF store runs/<run_id>/refs/.
. /content/v2d-track3/ops/box/lib.sh
set -u
P=$REPO_DIR/pipeline; J=/content/job_refs.log
EPS=${EPS:-"0 11 13 22 23 26 40 41 42 43 44 45"}; SRC=${SRC:-20261025-g1-022fece}
SNAP=${SNAP:-pt2.11-cu130-py313-20261020}; PAR=${PAR:-2}
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "gcp_refs_fresh code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD), episodes [$EPS], source $SRC"

label "refs: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env"
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED"; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK\|MB, sha' /content/setup.log | tr '\n' ' ') ($(el))"
. /venv/main/bin/activate 2> /dev/null || true

label "refs: data"
bash $P/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -2 /content/setup.log | tr '\n' ' ') ($(el))"

label "refs: inputs"
for ep in $EPS; do
  PULL_SUB="perc2m/ep$ep refs/perc2m/ep$ep" bash $OPS/store.sh pull-run $SRC > /dev/null 2>&1 || log "ep$ep: pull-run FAILED"
  bash $OPS/store.sh pull-depth $ep public > /dev/null 2>&1 || log "ep$ep: no cached depth"
done
# keep the reused inputs out of this run's upload (push-run stages /content/perc2m and /content/refs): move them aside
mkdir -p /content/src; mv /content/perc2m /content/src/perc2m; mv /content/refs/perc2m /content/src/refs_perc2m
for ep in $EPS; do
  mkdir -p /content/refs/perc2mc/ep$ep
  cp /content/src/refs_perc2m/ep$ep/hands.npz /content/src/refs_perc2m/ep$ep/hands_refined.npz /content/refs/perc2mc/ep$ep/ 2> /dev/null
  ln -sf /content/cache/depth/ep$ep/depths_fs0.5.npy /content/src/perc2m/ep$ep/
  log "ep$ep inputs: poses $(ls /content/src/perc2m/ep$ep/poses.npz 2> /dev/null | wc -l), hands $(ls /content/refs/perc2mc/ep$ep/hands*.npz 2> /dev/null | wc -l)/2, depth $(readlink -e /content/src/perc2m/ep$ep/depths_fs0.5.npy > /dev/null && echo ok || echo MISSING)"
done
export MESH_DIR=$REPO_DIR/meshes/library_v2 ASSETS=/content/assets
python $P/make_assets.py $MESH_DIR $ASSETS >> $J 2>&1 || { log "make_assets FAILED"; exit 1; }
log "inputs ready ($(el))"

one() {
  local ep=$1 s=$(date +%s)
  ( export PERC=perc2 VARIANT=mc PDIR=/content/src/perc2m/ep$ep MKREF_ARGS="--wrist_cost 3.0" STOP_AFTER=reference \
      SPLIT=public STEPS=0; bash $P/pipeline_ep.sh $ep ) > /content/refs_ep$ep.log 2>&1
  log "ep$ep rc=$? in $(( ($(date +%s) - s) / 60 )) min: $(grep -a 'reference:\|qa_ref\|FAILED' /content/refs_ep$ep.log | cut -c1-200 | tr '\n' ' ')"
  cp /content/refs_ep$ep.log /content/refs/perc2mc/ep$ep/pipeline_log.txt 2> /dev/null
}
label "refs: mkref [$EPS]"
pids=()
for ep in $EPS; do
  one $ep & pids+=($!)
  if [ ${#pids[@]} -ge $PAR ]; then wait "${pids[@]}"; pids=(); bash $OPS/store.sh push-run > /dev/null 2>&1 || true; fi
done
[ ${#pids[@]} -gt 0 ] && wait "${pids[@]}"
ok=$(ls /content/refs/perc2mc/ep*/processed/*/*/*.parquet 2> /dev/null | wc -l)
log "gcp_refs_fresh done: $ok references of $(echo $EPS | wc -w) ($(el))"
[ $ok -gt 0 ]
