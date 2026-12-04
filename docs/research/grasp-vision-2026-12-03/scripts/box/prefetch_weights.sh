#!/bin/bash
# First used by hand on box 64097161 (run 20261204-gcpP1mano2-717e879, 2026-12-04); called by ops/jobs/gcp_p1_mano.sh since.
# Parallel-range prefetch of the pinned weights, v2 (2026-12-04). On this host the speed of one HF/CDN connection
# varies from ~0.1 to ~8 MB/s, so a fixed split waits for its slowest part. v2 is a work queue of 32 MB chunks,
# 16 at a time; a connection slower than 2 MB/s for 10 s is dropped and the chunk retried on a new connection.
# Each file is checked against its pinned sha256; then huggingface_hub's local-dir metadata (commit, etag = LFS sha256,
# time) is written so the job's `hf download --revision <commit>` returns the file without downloading it again.
set -u
ROOT=${ROOT:-/content}; PF=$ROOT/cache/pf2; mkdir -p $PF
chunk() {  # chunk <loc> <url> <prefix> <i> <a> <b>
  local loc=$1 url=$2 out=$3.$4 a=$5 b=$6 want=$(( $6 - $5 + 1 ))
  [ -s $out ] && [ $(stat -c %s $out) -eq $want ] && return 0
  for t in $(seq 1 15); do
    curl -sfL --speed-limit 2000000 --speed-time 10 -r $a-$b -o $out "$loc" && [ $(stat -c %s $out) -eq $want ] && return 0
  done
  for t in 1 2 3; do   # last resort: fresh redirect, no speed floor
    curl -sfL -r $a-$b -o $out "$url" && [ $(stat -c %s $out) -eq $want ] && return 0; sleep 5
  done
  echo "chunk $out failed"; return 1
}
export -f chunk
get() {  # get <url> <dest> <sha256> <commit> <local_dir> <relpath>
  local url=$1 dst=$2 sha=$3 rev=$4 ld=$5 rel=$6
  [ -s "$dst" ] && echo "$sha  $dst" | sha256sum -c --quiet 2> /dev/null && { echo "have $rel"; return 0; }
  mkdir -p "$(dirname $dst)"
  local hdr size loc; hdr=$(curl -sI "$url" | tr -d '\r')
  size=$(echo "$hdr" | grep -i '^x-linked-size' | tail -1 | tr -dc 0-9)
  loc=$(echo "$hdr" | grep -i '^location' | tail -1 | cut -d' ' -f2-)
  [ -n "$size" ] && [ -n "$loc" ] || { echo "no size/location for $rel"; return 1; }
  local cs=$((32 * 1024 * 1024)) pre=$PF/$(basename $dst) t0=$(date +%s)
  local n=$(( (size + cs - 1) / cs ))
  seq 0 $((n - 1)) | xargs -P 16 -I{} bash -c \
    "a=\$(({} * $cs)); b=\$((a + $cs - 1)); [ \$b -ge $size ] && b=$((size - 1)); chunk '$loc' '$url' '$pre' {} \$a \$b" \
    || { echo "download failed: $rel"; return 1; }
  for i in $(seq 0 $((n - 1))); do cat $pre.$i; done > "$dst.part" && mv "$dst.part" "$dst" && rm -f $pre.*
  echo "$sha  $dst" | sha256sum -c --quiet || { echo "SHA MISMATCH $rel"; rm -f "$dst"; return 1; }
  mkdir -p "$ld/.cache/huggingface/download/$(dirname $rel)"
  sleep 1; python3 -c "import time,sys; open(sys.argv[1],'w').write(f'{sys.argv[2]}\n{sys.argv[3]}\n{time.time()}\n')" \
    "$ld/.cache/huggingface/download/$rel.metadata" "$rev" "$sha"
  echo "OK $rel $(du -h $dst | cut -f1) in $(( $(date +%s) - t0 )) s"
}
H=https://huggingface.co
WR=99fe3d7acff8104ecca1055df7467709506c2fa6; CR=2e7e4fd6df735e59f87c5deddd379862b8cc9642; DR=fa2424590fc84dbdd94e32c2726061418f777e0d
ONLY=${ONLY:-all}
[ $ONLY = all -o $ONLY = det ] && get $H/spaces/rolpotamias/WiLoR/resolve/$WR/pretrained_models/detector.pt $ROOT/wilor_w/pretrained_models/detector.pt \
  5ef3df44e42d2db52d4ffe91f83a22ce9925e2acc9abebf453f2c5d22e380033 $WR $ROOT/wilor_w pretrained_models/detector.pt
[ $ONLY = all ] && get $H/spaces/rolpotamias/WiLoR/resolve/$WR/pretrained_models/wilor_final.ckpt $ROOT/wilor_w/pretrained_models/wilor_final.ckpt \
  3e97aafc7dd08d883a4cc5a027df61fdb6fda6136dbd1319405413862ada6bb2 $WR $ROOT/wilor_w pretrained_models/wilor_final.ckpt
[ $ONLY = all ] && get $H/datasets/dqj5182/haco-checkpoints/resolve/$CR/NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt \
  $ROOT/haco_w/NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt \
  3f1c01e1c99c42228a621e1f463eb7630ecc050b94cc2630c94dd83d8aad1a85 $CR $ROOT/haco_w NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt
[ $ONLY = all ] && get $H/datasets/dqj5182/haco-data/resolve/$DR/demo/data/base_data.tar.gz $ROOT/haco_w/demo/data/base_data.tar.gz \
  5e7c9fc17cd89e6607b8f5bf89dba5b8deb68d994d4891ec3c40910b4dcc663a $DR $ROOT/haco_w demo/data/base_data.tar.gz
echo PREFETCH-DONE
