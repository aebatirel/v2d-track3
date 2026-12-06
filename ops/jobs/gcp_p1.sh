#!/bin/bash
# Grasp-vision pilot P1, MANO-free part (docs/research/grasp-vision-2026-12-03/README.md §7; owner go-ahead 2026-12-03,
# including running these third-party models on the rented box). Launch with SETUP=none (own setup below).
# Public data only: Track 2 tier 1 (all 30 episodes) and the 20 Track 3 PUBLIC episodes. No eval episodes.
# Stages are independent: one failing does not stop the next; each ends with a STAGE-<name>-OK/FAIL line in job.log.
#   soma    SOMA-X MHR hands vs the tracked object scan on Track 2 -> per-vertex distances (T1)
#   egotac  EgoTac h4 (force + contact on 2 x 778 MANO vertices) on Track 3 public colour video and Track 2 exo video
#   hands23 Hands23 detector (hand box, side, contact state, 8-way grasp class) on frames of both
# Outputs: /content/results/gcp_p1/ -> HF store runs/<run_id>/results/gcp_p1/ (watchdog pushes every 30 min).
. /content/v2d-track3/ops/box/lib.sh
set -u
G=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts/box
OUT=/content/results/gcp_p1; mkdir -p $OUT/logs
export HF_HUB_DISABLE_PROGRESS_BARS=1 UV_LINK_MODE=copy PIP_DISABLE_PIP_VERSION_CHECK=1
T2=/content/hfds/track_2/tier_1_multiview_caption
EGOTAC_SHA=87ba7059304bd581050315f3a9af3029710ed690
EGOTAC_HF_REV=fd2a5b12ed64aef699046d56e235c8201914ea58
EGOTAC_H4_SHA256=06a18fdb47ebbe91f231d5b416e394126aa93596dc78a086a93e696adf442c48
HANDS23_SHA=1bc0f919ffa7a9f375e7e8042e1d26f3743d5819
D2_SHA=247691a1c292654867deb35cabb27f18d75a1363
TORCH_CU128="torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128"

stage() {  # stage <name> <timeout_min> <command...>: logs to $OUT/logs/<name>.log, marker in job.log
  local n=$1 tm=$2; shift 2
  [ -e $OUT/.done_$n ] && { log "STAGE-$n skipped (done earlier)"; return 0; }
  label "p1: $n"; log "STAGE-$n start"
  # pipefail + explicit guards: run 20261203-gcpP1-7819f8a logged "hands23 OK" although demo.py failed (the exit code
  # of `| tail` hid it) and a failed `[ ] && [ ]` guard does not stop `set -e`
  if timeout $(( tm * 60 )) bash -o pipefail -c "$*" >> $OUT/logs/$n.log 2>&1; then
    touch $OUT/.done_$n; log "STAGE-$n-OK"
  else
    log "STAGE-$n-FAIL rc=$? (tail of $OUT/logs/$n.log):"; tail -15 $OUT/logs/$n.log
  fi
}

log "gcp_p1 start; commit $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD)"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
command -v uv > /dev/null || pip install -q uv

stage data 40 "
  set -e
  hf download nvidia/video_to_data_challenge --repo-type dataset --include 'track_2/tier_1_multiview_caption/*' \
     --local-dir /content/hfds > /dev/null
  bash $REPO_DIR/pipeline/fetch_data.sh
  ls $T2/data/chunk-000 | wc -l; ls $T2/videos/chunk-000/observation.images.exo_camera | wc -l; ls /content/t3/v/*_a.mp4 | wc -l"

# ---- environments (each in its own venv; failures only affect their stage) ----
stage env_soma 40 "
  set -e
  uv python install 3.11 > /dev/null
  uv venv -q --python 3.11 /content/somavenv
  uv pip install -q --python /content/somavenv/bin/python py-soma-x==0.3.6 pyarrow
  /content/somavenv/bin/python -c 'import torch, soma; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))'"

stage env_egotac 40 "
  set -e
  uv python install 3.10 > /dev/null
  git clone -q https://github.com/Mr-Zwkid/EgoTac.git /content/EgoTac && git -C /content/EgoTac checkout -q $EGOTAC_SHA
  uv venv -q --python 3.10 /content/egovenv
  uv pip install -q --python /content/egovenv/bin/python $TORCH_CU128
  uv pip install -q --python /content/egovenv/bin/python -r $G/egotac_requirements.txt
  /content/egovenv/bin/hf download wkzhang/EgoTac egotac_base_h4.pt --revision $EGOTAC_HF_REV --local-dir /content/EgoTac/weights > /dev/null
  echo '$EGOTAC_H4_SHA256  /content/EgoTac/weights/egotac_base_h4.pt' | sha256sum -c
  /content/egovenv/bin/python -c 'import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))'"

# ---- stage 1: SOMA-X hands vs object scans on Track 2 (T1) ----
stage soma 120 "
  set -e
  { [ -e /content/somavenv/bin/python ] && [ -d $T2/data ]; } || exit 3
  /content/somavenv/bin/python $G/soma_t2_contact.py --root $T2 --out $OUT/soma_t2"

# ---- stage 2: EgoTac on Track 3 public colour video and Track 2 exo video ----
stage egotac 180 "
  set -e
  { [ -e /content/egovenv/bin/python ] && [ -s /content/EgoTac/weights/egotac_base_h4.pt ]; } || exit 3
  cd /content/EgoTac
  mkdir -p $OUT/egotac/t3 $OUT/egotac/t2 $OUT/egotac/preview
  for v in \$(ls -v /content/t3/v/ep*_a.mp4); do
    e=\$(basename \$v _a.mp4); [ -s $OUT/egotac/t3/\$e.npz ] && continue
    /content/egovenv/bin/python infer.py --checkpoint weights/egotac_base_h4.pt --input \$v --output $OUT/egotac/t3/\$e.npz --device cuda
  done
  for v in \$(ls -v $T2/videos/chunk-000/observation.images.exo_camera/episode_*.mp4); do
    n=\$(basename \$v .mp4); e=ep\$((10#\${n#episode_})); [ -s $OUT/egotac/t2/\$e.npz ] && continue
    /content/egovenv/bin/python infer.py --checkpoint weights/egotac_base_h4.pt --input \$v --output $OUT/egotac/t2/\$e.npz --device cuda
  done
  for e in 12 22; do   # two strip previews for a visual check (MANO-free style)
    /content/egovenv/bin/python infer.py --checkpoint weights/egotac_base_h4.pt --input /content/t3/v/ep\${e}_a.mp4 \
      --output /tmp/prev_\$e.npz --preview $OUT/egotac/preview/t3_ep\$e.mp4 --preview-style strips --preview-fps 20 --device cuda || true
  done"

# ---- stage 3 (best effort, last): Hands23 detector; detectron2 compiled against the image's torch 2.11 / CUDA 13 ----
stage env_hands23 45 "
  set -e
  export CUDA_HOME=/usr/local/cuda MAX_JOBS=\$(nproc)
  export TORCH_CUDA_ARCH_LIST=\$(python -c 'import torch; c = torch.cuda.get_device_capability(); print(c[0], c[1], sep=chr(46))')
  if [ ! -f \$CUDA_HOME/include/cublas_v2.h ]; then
    CV=\$(ls -d /usr/local/cuda-1* | sort -V | tail -1 | sed 's/.*cuda-//; s/\./-/')
    apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y cuda-libraries-dev-\$CV > /dev/null 2>&1
  fi
  pip install -q --no-build-isolation 'git+https://github.com/facebookresearch/detectron2.git@$D2_SHA'
  pip install -q parso tqdm pillow opencv-python-headless
  git clone -q https://github.com/EvaCheng-cty/hands23_detector.git /content/hands23 && git -C /content/hands23 checkout -q $HANDS23_SHA
  sed -i '/^from cgi import test/d' /content/hands23/demo.py   # cgi was removed in Python 3.13 and is unused
  mkdir -p /content/hands23/model_weights
  # 2026-12-03: this host serves a certificate that expired 2025-05-08 (verified download impossible; no mirror or
  # checksum published). Left verified on purpose: the run fails here until the owner decides (see work log).
  wget -q -O /content/hands23/model_weights/model_hands23.pth https://fouheylab.eecs.umich.edu/~dandans/projects/hands23/model_weights/model_hands23.pth
  sha256sum /content/hands23/model_weights/model_hands23.pth
  python -c 'import detectron2, torch; print(detectron2.__version__, torch.__version__)'"

stage hands23 150 "
  set -e
  { [ -s /content/hands23/model_weights/model_hands23.pth ] && [ -e /content/egovenv/bin/python ]; } || exit 3
  /content/egovenv/bin/python $G/extract_frames.py --stride 6 --out /content/h23in/t3 \$(ls -v /content/t3/v/ep*_a.mp4)
  /content/egovenv/bin/python $G/extract_frames.py --stride 3 --out /content/h23in/t2 \$(ls -v $T2/videos/chunk-000/observation.images.exo_camera/episode_*.mp4)
  cd /content/hands23
  for d in t3 t2; do   # an image list, not --data_dir globbing: the demo's path stripping breaks on a trailing slash
    ls /content/h23in/\$d > /content/h23in/\$d.txt
    python demo.py --data_dir /content/h23in/\$d --image_list_txt /content/h23in/\$d.txt --save_dir $OUT/hands23/\$d \
      --save_img '' | grep -v -E '^Processing' | tail -5
    rm -rf $OUT/hands23/\$d/masks
  done"

log "gcp_p1 done: $(grep -oE 'STAGE-[a-z0-9_]+-(OK|FAIL)' /content/job.log 2> /dev/null | tr '\n' ' ')"
du -sh $OUT/* 2> /dev/null
