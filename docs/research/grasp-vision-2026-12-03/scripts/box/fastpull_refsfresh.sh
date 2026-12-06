#!/bin/bash
# Hand fix on box 64131240 (run 20261204-refsfresh-4b37922), 2026-12-04 ~20:45 UTC. The job's input stage
# (store.sh pull-run / pull-depth = `hf download --include`) lists the whole store repo per call and had not finished
# its first of 36 calls after 7 min. This fetches the exact files by plain HTTPS in parallel into the places the job
# expects, then stops the job's slow `hf download` calls so its loop moves on (each then logs "pull-run FAILED" /
# "no cached depth"; the files are already in place). Nothing else of the job changes.
. /etc/v2d_env
B=https://huggingface.co/datasets/$HF_STORE/resolve/main; SRC=20261025-g1-022fece
EPS="0 11 13 22 23 26 40 41 42 43 44 45"
get() { mkdir -p "$(dirname $2)"; for t in 1 2 3 4 5; do
  curl -sfL -H "Authorization: Bearer $HF_TOKEN" -o $2.part "$B/$1" && mv $2.part $2 && return 0; sleep 3; done; echo "FAIL $1"; }
for ep in $EPS; do
  get runs/$SRC/perc2m/ep$ep/poses.npz /content/perc2m/ep$ep/poses.npz &
  get runs/$SRC/refs/perc2m/ep$ep/hands.npz /content/refs/perc2m/ep$ep/hands.npz &
  get runs/$SRC/refs/perc2m/ep$ep/hands_refined.npz /content/refs/perc2m/ep$ep/hands_refined.npz &
  get cache/depth/public/ep$ep/depths_fs0.5.npy /content/hfstore/cache/depth/public/ep$ep/depths_fs0.5.npy &
done
wait
for ep in $EPS; do
  mkdir -p /content/cache/depth/ep$ep
  ln -sf /content/hfstore/cache/depth/public/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/
  echo "ep$ep: $(ls /content/perc2m/ep$ep/poses.npz /content/refs/perc2m/ep$ep/hands*.npz 2> /dev/null | wc -l)/3 files," \
       "depth $(du -h /content/hfstore/cache/depth/public/ep$ep/depths_fs0.5.npy 2> /dev/null | cut -f1)"
done
echo FASTPULL-DONE
until grep -q 'inputs ready\|make_assets FAILED' /content/job.log; do pkill -f 'hf download' 2> /dev/null; sleep 2; done
echo "job past its input stage"
