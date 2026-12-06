#!/bin/bash
# Grasp-vision pilot P1, MANO stage (docs/research/grasp-vision-2026-12-03/README.md §6-§7, tests C1-C3; owner go-ahead
# 2026-12-03 for P1 incl. running these third-party models on the rented box; MANO files uploaded by the owner to the
# HF store weights/ on 2026-12-04). Launch with SETUP=none (own setup below).
# Public data only: the 20 Track 3 PUBLIC colour videos (ego_cam_a). No eval video is processed, no parquet is read.
#   wilor_haco  WiLoR hand mesh + HACO per-vertex contact on every detected hand of every frame
# Scoring (C1/C3, mocap diagnostics) runs on CPU in the agent's container afterwards.
# Weights: WiLoR (HF space rolpotamias/WiLoR), HACO checkpoint and demo base data (HF datasets dqj5182/haco-*), all
# pinned to a revision and checked against the sha256 of their LFS objects (read from the HF API on 2026-12-04).
# 2026-12-04 run 20261204-gcpP1mano2-717e879 needed hand fixes (work log 16:33-16:45); folded in afterwards: one store
# file per download, prefetch_weights.sh, dill in the requirements, plain HTTP (no Xet) for the data stage.
# Outputs: /content/results/gcp_p1_mano/ -> HF store runs/<run_id>/results/gcp_p1_mano/ (watchdog pushes every 30 min).
# 2026-12-06: MANO_SPLIT=evaluation (wrapper gcp_p1_mano_eval.sh) runs the same models on the 20 EVAL colour videos
# (ego_cam_a only, 563 MB) into /content/results/gcp_p1_mano_eval/. Owner go-ahead 2026-12-06 14:29 UTC ("Go ahead") for
# a GT-free held-out check (F6c): eval episodes have no ground truth; only videos are read. Default stays public.
. /content/v2d-track3/ops/box/lib.sh
set -u
G=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts/box
SPLIT=${MANO_SPLIT:-public}
if [ "$SPLIT" = evaluation ]; then OUT=/content/results/gcp_p1_mano_eval; VDIR=/content/t3/eval/v; SMOKE=ep1_a.mp4
else OUT=/content/results/gcp_p1_mano; VDIR=/content/t3/v; SMOKE=ep12_a.mp4; fi
mkdir -p $OUT/logs
export HF_HUB_DISABLE_PROGRESS_BARS=1 UV_LINK_MODE=copy PIP_DISABLE_PIP_VERSION_CHECK=1
WILOR_SHA=fcb911312a38fa8badd30d9656a167485d61b8f9
HACO_SHA=c774211b968bdf836f9511dbd5ff23bb19fe1c44
WILOR_SPACE_REV=99fe3d7acff8104ecca1055df7467709506c2fa6
HACO_CKPT_REV=2e7e4fd6df735e59f87c5deddd379862b8cc9642
CHUMPY_SHA=580566eafc9ac68b2614b64d6f7aaa84eebb70da
HACO_DATA_REV=fa2424590fc84dbdd94e32c2726061418f777e0d
SHA_WILOR_CKPT=3e97aafc7dd08d883a4cc5a027df61fdb6fda6136dbd1319405413862ada6bb2
SHA_WILOR_DET=5ef3df44e42d2db52d4ffe91f83a22ce9925e2acc9abebf453f2c5d22e380033
SHA_HACO_CKPT=3f1c01e1c99c42228a621e1f463eb7630ecc050b94cc2630c94dd83d8aad1a85
SHA_HACO_BASE=5e7c9fc17cd89e6607b8f5bf89dba5b8deb68d994d4891ec3c40910b4dcc663a
TORCH_CU128="torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128"
PY=/content/hmvenv/bin/python
W=/content/WiLoR; H=/content/HACO

stage() {  # stage <name> <timeout_min> <command...>: logs to $OUT/logs/<name>.log, marker in job.log (as gcp_p1.sh)
  local n=$1 tm=$2; shift 2
  [ -e $OUT/.done_$n ] && { log "STAGE-$n skipped (done earlier)"; return 0; }
  label "p1mano: $n"; log "STAGE-$n start"
  if timeout $(( tm * 60 )) bash -o pipefail -c "$*" >> $OUT/logs/$n.log 2>&1; then
    touch $OUT/.done_$n; log "STAGE-$n-OK"
  else
    log "STAGE-$n-FAIL rc=$? (tail of $OUT/logs/$n.log):"; tail -15 $OUT/logs/$n.log
  fi
}

log "gcp_p1_mano start (split $SPLIT); commit $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD)"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
command -v uv > /dev/null || pip install -q uv

if [ "$SPLIT" = evaluation ]; then   # only the 20 eval cam-a videos, not the whole 1.47 GB Track 3 tree
EV=track_3/evaluation/videos/chunk-000/observation.images.ego_cam_a
stage data 40 "
  set -e
  export HF_HUB_DISABLE_XET=1
  hf download nvidia/video_to_data_challenge --repo-type dataset --include '$EV/*' --local-dir /content/hfds > /dev/null
  mkdir -p $VDIR
  for f in /content/hfds/$EV/episode_*.mp4; do n=\$(basename \$f .mp4); n=\$((10#\${n#episode_})); ln -f \$f $VDIR/ep\${n}_a.mp4; done
  ls $VDIR/*_a.mp4 | wc -l
  [ \$(ls $VDIR/*_a.mp4 | wc -l) -eq 20 ]"
else
stage data 40 "
  set -e
  export HF_HUB_DISABLE_XET=1   # 2026-12-04: Xet ran at ~0.8 MB/s on the box; plain HTTP fetched a 35 MB video in seconds
  bash $REPO_DIR/pipeline/fetch_data.sh
  ls /content/t3/v/*_a.mp4 | wc -l"
fi

stage env 60 "
  set -e
  apt-get -qq update > /dev/null 2>&1 || true
  apt-get -qq install -y libgl1 libegl1 libglib2.0-0 > /dev/null 2>&1 || echo 'apt GL libraries: install failed (stub used)'
  uv python install 3.10 > /dev/null
  git clone -q https://github.com/rolpotamias/WiLoR.git $W && git -C $W checkout -q $WILOR_SHA
  git clone -q https://github.com/dqj5182/HACO_RELEASE.git $H && git -C $H checkout -q $HACO_SHA
  git -C $W log -1 --format='WiLoR %H %cd'; git -C $H log -1 --format='HACO %H %cd'
  uv venv -q --python 3.10 /content/hmvenv
  uv pip install -q --python $PY $TORCH_CU128
  uv pip install -q --python $PY -r $G/wilor_haco_requirements.txt
  # chumpy (needed to unpickle the MANO .pkl files): its setup.py imports pip, so no build isolation. Commit 580566e
  # (2025-08) already dropped the numpy-alias import that HACO's README Q&A patches by hand.
  uv pip install -q --python $PY pip 'setuptools<70' wheel
  uv pip install -q --python $PY --no-build-isolation 'chumpy @ git+https://github.com/mattloper/chumpy@$CHUMPY_SHA'
  $PY -c 'import torch, chumpy, smplx, ultralytics, timm; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0), ultralytics.__version__, timm.__version__)'
  uv pip freeze --python $PY > $OUT/logs/pip_freeze.txt"

stage weights 60 "
  set -e
  { [ -d $W ] && [ -d $H ]; } || exit 3
  # One file per call: with several names the CLI lists the whole store repo first, which stalled on 2026-12-04.
  for s in RIGHT LEFT; do hf download \$HF_STORE weights/MANO_\$s.pkl --repo-type dataset --local-dir /content/mano > /dev/null; done
  # Parallel, sha256-checked prefetch (one HF connection ran at 0.1-8 MB/s on 2026-12-04); the hf downloads below then
  # find the files with their local-dir metadata and skip them.
  bash $G/prefetch_weights.sh
  mkdir -p $W/mano_data $W/pretrained_models
  cp /content/mano/weights/MANO_RIGHT.pkl $W/mano_data/
  hf download rolpotamias/WiLoR pretrained_models/wilor_final.ckpt pretrained_models/detector.pt --repo-type space \
     --revision $WILOR_SPACE_REV --local-dir /content/wilor_w > /dev/null
  echo '$SHA_WILOR_CKPT  /content/wilor_w/pretrained_models/wilor_final.ckpt' | sha256sum -c
  echo '$SHA_WILOR_DET  /content/wilor_w/pretrained_models/detector.pt' | sha256sum -c
  mv /content/wilor_w/pretrained_models/wilor_final.ckpt /content/wilor_w/pretrained_models/detector.pt $W/pretrained_models/
  hf download dqj5182/haco-checkpoints NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt --repo-type dataset \
     --revision $HACO_CKPT_REV --local-dir /content/haco_w > /dev/null
  echo '$SHA_HACO_CKPT  /content/haco_w/NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt' | sha256sum -c
  hf download dqj5182/haco-data demo/data/base_data.tar.gz --repo-type dataset --revision $HACO_DATA_REV \
     --local-dir /content/haco_w > /dev/null
  echo '$SHA_HACO_BASE  /content/haco_w/demo/data/base_data.tar.gz' | sha256sum -c
  mkdir -p $H/data && tar -xzf /content/haco_w/demo/data/base_data.tar.gz -C $H/data
  rm /content/haco_w/demo/data/base_data.tar.gz
  mkdir -p $H/data/base_data/human_models/mano
  for s in RIGHT LEFT; do   # our registered MANO files, unless the demo data already carries them
    [ -s $H/data/base_data/human_models/mano/MANO_\$s.pkl ] && echo \"HACO base_data has MANO_\$s.pkl\" \
      || cp /content/mano/weights/MANO_\$s.pkl $H/data/base_data/human_models/mano/
  done
  ls $H/data/base_data $H/data/base_data/human_models/mano $H/data/base_data/pretrained_models/hamer
  du -sh $W/pretrained_models $H/data/base_data /content/haco_w"

# torch >= 2.6 loads checkpoints with weights_only=True; these upstream checkpoints (Lightning, ultralytics) need the
# old pickle path. Scoped to this process; the files are the pinned, checksummed ones above.
stage smoke 30 "
  set -e
  [ -s $W/pretrained_models/wilor_final.ckpt ] || exit 3
  export TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
  $PY $G/wilor_haco_t3.py --wilor $W --haco $H --haco-ckpt /content/haco_w/NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt \
     --out $OUT/wilor_haco --max-frames 40 $VDIR/$SMOKE"

stage wilor_haco 240 "
  set -e
  [ -e $OUT/.done_smoke ] || exit 3
  export TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
  $PY $G/wilor_haco_t3.py --wilor $W --haco $H --haco-ckpt /content/haco_w/NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt \
     --out $OUT/wilor_haco \$(ls -v $VDIR/ep*_a.mp4)"

log "gcp_p1_mano done: $(grep -oE 'STAGE-[a-z0-9_]+-(OK|FAIL)' /content/job.log 2> /dev/null | tr '\n' ' ')"
du -sh $OUT/* 2> /dev/null
