#!/bin/bash
# Grasp-vision pilot P1, Hands23 stage (docs/research/grasp-vision-2026-12-03/README.md §6-§7; owner go-ahead
# 2026-12-03 for P1, including running Hands23 on the rented box).
# The owner ACCEPTED on 2026-12-04 an unverified download of the Hands23 weights: their host's TLS certificate expired
# on 2025-05-08, and no mirror or checksum is published. Handling:
#   - a verified download is tried first; certificate checking is turned off only if that fails with a certificate
#     error (curl exit 60), and only for that one URL;
#   - the sha256, the HTTP headers and the server certificate are recorded;
#   - the file is opened only with torch's weights-only unpickler, and its keys and shapes are checked against the
#     Hands23 model built from the repo config (scripts/box/h23_weights.py);
#   - demo.py loads the tensors-only copy written by that script, never the downloaded file;
#   - if the check passes, the downloaded file and a provenance note go to the store's weights/, so later runs load
#     it from there.
# Launch with SETUP=none (own setup below).
# Public data only: Track 3 PUBLIC cam_a video (every 6th frame) and the Track 2 tier-1 exo video (every 3rd frame), as
# in ops/jobs/gcp_p1.sh. No eval video, no parquet.
# Outputs: /content/results/gcp_p1_hands23/ -> HF store runs/<run_id>/results/gcp_p1_hands23/.
. /content/v2d-track3/ops/box/lib.sh
set -u
G=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts/box
OUT=/content/results/gcp_p1_hands23; mkdir -p $OUT/logs $OUT/hands23_weights
# HF Xet ran at about 0.8 MB/s on 2026-12-04; plain HTTP was fast
export HF_HUB_DISABLE_PROGRESS_BARS=1 HF_HUB_DISABLE_XET=1 PIP_DISABLE_PIP_VERSION_CHECK=1
T2=/content/hfds/track_2/tier_1_multiview_caption
HANDS23_SHA=1bc0f919ffa7a9f375e7e8042e1d26f3743d5819
D2_SHA=247691a1c292654867deb35cabb27f18d75a1363
H23_URL=https://fouheylab.eecs.umich.edu/~dandans/projects/hands23/model_weights/model_hands23.pth
H=/content/hands23; HW=$OUT/hands23_weights
# Pinned from the first (owner-accepted, unverified-TLS) download, run 20261204-gcpP1h23-24ffba0: 467,798,701 bytes;
# weights-only load and the architecture check passed (586 / 586 tensors). The store copy must match it.
H23_SHA256=b3d2ff966d8a19b991a3ce170e2d8f86040f614ef2edf4a55423288b278f723c

stage() {  # stage <name> <timeout_min> <command...>: logs to $OUT/logs/<name>.log, marker in job.log (as gcp_p1.sh)
  local n=$1 tm=$2; shift 2
  [ -e $OUT/.done_$n ] && { log "STAGE-$n skipped (done earlier)"; return 0; }
  label "p1h23: $n"; log "STAGE-$n start"
  if timeout $(( tm * 60 )) bash -o pipefail -c "$*" >> $OUT/logs/$n.log 2>&1; then
    touch $OUT/.done_$n; log "STAGE-$n-OK"
  else
    log "STAGE-$n-FAIL rc=$? (tail of $OUT/logs/$n.log):"; tail -15 $OUT/logs/$n.log
  fi
}

log "gcp_p1_hands23 start; commit $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD)"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader

stage data 40 "
  set -e
  hf download nvidia/video_to_data_challenge --repo-type dataset --local-dir /content/hfds \
     --include 'track_3/public/videos/chunk-000/observation.images.ego_cam_a/*' > /dev/null
  hf download nvidia/video_to_data_challenge --repo-type dataset --local-dir /content/hfds \
     --include 'track_2/tier_1_multiview_caption/videos/chunk-000/observation.images.exo_camera/*' > /dev/null
  mkdir -p /content/t3/v
  for f in /content/hfds/track_3/public/videos/chunk-000/observation.images.ego_cam_a/episode_*.mp4; do
    n=\$(basename \$f .mp4); n=\$((10#\${n#episode_})); ln -f \$f /content/t3/v/ep\${n}_a.mp4
  done
  ls /content/t3/v/*_a.mp4 | wc -l; ls $T2/videos/chunk-000/observation.images.exo_camera/episode_*.mp4 | wc -l
  [ \$(ls /content/t3/v/*_a.mp4 | wc -l) -eq 20 ]"

# detectron2 compiled against the image's torch (2.11 / CUDA 13 / py3.13), as gcp_p1.sh env_hands23 (built there OK)
stage env 50 "
  set -e
  export CUDA_HOME=/usr/local/cuda MAX_JOBS=\$(nproc)
  export TORCH_CUDA_ARCH_LIST=\$(python -c 'import torch; c = torch.cuda.get_device_capability(); print(c[0], c[1], sep=chr(46))')
  if [ ! -f \$CUDA_HOME/include/cublas_v2.h ]; then
    CV=\$(ls -d /usr/local/cuda-1* | sort -V | tail -1 | sed 's/.*cuda-//; s/\./-/')
    apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y cuda-libraries-dev-\$CV > /dev/null 2>&1
  fi
  pip install -q --no-build-isolation 'git+https://github.com/facebookresearch/detectron2.git@$D2_SHA'
  pip install -q parso tqdm pillow opencv-python-headless
  git clone -q https://github.com/EvaCheng-cty/hands23_detector.git $H && git -C $H checkout -q $HANDS23_SHA
  sed -i '/^from cgi import test/d' $H/demo.py   # cgi was removed in Python 3.13 and is unused
  python -c 'import detectron2, torch, cv2; print(detectron2.__version__, torch.__version__, cv2.__version__)'
  pip freeze > $OUT/logs/pip_freeze.txt"

stage weights 30 "
  set -e
  [ -d $H ] || exit 3
  mkdir -p /content/h23w
  if hf download \$HF_STORE weights/model_hands23.pth --repo-type dataset --local-dir /content/h23w > /dev/null 2>&1; then
    mv /content/h23w/weights/model_hands23.pth /content/h23w/raw.pth; echo 'source: HF store weights/model_hands23.pth' | tee $HW/source.txt
    echo '$H23_SHA256  /content/h23w/raw.pth' | sha256sum -c
  else
    rc=0; curl -sS --fail -o /content/h23w/raw.pth '$H23_URL' 2> $HW/verified_attempt.txt || rc=\$?
    echo \"verified download exit code \$rc\" >> $HW/verified_attempt.txt; cat $HW/verified_attempt.txt
    if [ \$rc -eq 60 ]; then   # certificate problem: the owner-accepted unverified download, this URL only
      curl -sS --fail --insecure -D $HW/headers.txt -o /content/h23w/raw.pth '$H23_URL'
      echo 'source: $H23_URL, TLS certificate NOT verified (expired; owner accepted 2026-12-04)' | tee $HW/source.txt
    elif [ \$rc -eq 0 ]; then
      echo 'source: $H23_URL, TLS verified' | tee $HW/source.txt
    else
      exit 4
    fi
    echo | timeout 20 openssl s_client -connect fouheylab.eecs.umich.edu:443 -servername fouheylab.eecs.umich.edu 2> /dev/null \
      | openssl x509 -noout -subject -issuer -dates -fingerprint -sha256 > $HW/server_cert.txt || true
    cat $HW/server_cert.txt
  fi
  sha256sum /content/h23w/raw.pth | tee $HW/sha256.txt; stat -c '%s bytes' /content/h23w/raw.pth | tee -a $HW/sha256.txt
  cd $H && python $G/h23_weights.py /content/h23w/raw.pth $H/model_weights_clean.pth $HW/load_report.json
  if grep -q 'NOT verified' $HW/source.txt; then   # keep the checked file in the store for later runs
    { cat $HW/source.txt; date -u +%FT%TZ; cat $HW/sha256.txt; echo 'weights-only load + architecture check: passed'; } \
      > /content/h23w/provenance.txt
    hf upload \$HF_STORE /content/h23w/raw.pth weights/model_hands23.pth --repo-type dataset \
      --commit-message 'Hands23 weights (unverified TLS, owner accepted 2026-12-04; checked)' > /dev/null
    hf upload \$HF_STORE /content/h23w/provenance.txt weights/model_hands23.provenance.txt --repo-type dataset \
      --commit-message 'Hands23 weights provenance' > /dev/null
    echo 'uploaded to the store weights/'
  fi"

stage hands23 150 "
  set -e
  [ -s $H/model_weights_clean.pth ] || exit 3
  python $G/extract_frames.py --stride 6 --out /content/h23in/t3 \$(ls -v /content/t3/v/ep*_a.mp4)
  python $G/extract_frames.py --stride 3 --out /content/h23in/t2 \$(ls -v $T2/videos/chunk-000/observation.images.exo_camera/episode_*.mp4)
  cd $H
  for d in t3 t2; do   # an image list, not --data_dir globbing: the demo's path stripping breaks on a trailing slash
    ls /content/h23in/\$d > /content/h23in/\$d.txt
    python demo.py --model_weights $H/model_weights_clean.pth --data_dir /content/h23in/\$d \
      --image_list_txt /content/h23in/\$d.txt --save_dir $OUT/hands23/\$d --save_img '' < /dev/null > /content/h23in/demo_\$d.log 2>&1
    grep -v '^Processing' /content/h23in/demo_\$d.log | tail -5 || true
    rm -rf $OUT/hands23/\$d/masks
    python -c \"import json, sys; d = json.load(open(sys.argv[1])); print(sys.argv[2], len(d['images']), 'images', sum(len(i['predictions']) for i in d['images']), 'hands')\" $OUT/hands23/\$d/result.json \$d
  done"

log "gcp_p1_hands23 done: $(grep -oE 'STAGE-[a-z0-9_]+-(OK|FAIL)' /content/job.log 2> /dev/null | tr '\n' ' ')"
du -sh $OUT/* 2> /dev/null
