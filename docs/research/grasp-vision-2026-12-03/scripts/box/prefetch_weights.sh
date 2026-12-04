#!/bin/bash
# Used by hand on box 64097161 (run 20261204-gcpP1mano2-717e879) on 2026-12-04, started through `ops/vast.sh exec`.
# Parallel-range prefetch of the pinned weights (this host gets ~2.5 MB/s per HF connection, ~53 MB/s with 8).
# Verifies the pinned sha256, then writes huggingface_hub's local-dir metadata (commit, etag = LFS sha256, time) so
# the job's `hf download --revision <commit>` returns the file without downloading it again.
set -u
get() {  # get <url> <dest> <sha256> <commit> <local_dir> <relpath>
  local url=$1 dst=$2 sha=$3 rev=$4 ld=$5 rel=$6
  [ -s "$dst" ] && echo "$sha  $dst" | sha256sum -c --quiet 2> /dev/null && { echo "have $rel"; return 0; }
  mkdir -p "$(dirname $dst)" /content/cache/pf
  local size; size=$(curl -sI "$url" | grep -i '^x-linked-size' | tail -1 | tr -dc 0-9)
  [ -n "$size" ] || size=$(curl -sIL "$url" | grep -i '^content-length' | tail -1 | tr -dc 0-9)
  [ -n "$size" ] || { echo "no size for $rel"; return 1; }
  local n=16 chunk=$(( (size + 15) / 16 )) pids=()
  for i in $(seq 0 $((n - 1))); do
    local a=$((i * chunk)) b=$(((i + 1) * chunk - 1)); [ $b -ge $size ] && b=$((size - 1))
    ( for t in 1 2 3 4 5; do curl -sfL -r $a-$b -o /content/cache/pf/$(basename $dst).$i "$url" && \
        [ $(stat -c %s /content/cache/pf/$(basename $dst).$i) -eq $((b - a + 1)) ] && exit 0; sleep 3; done; exit 1 ) &
    pids+=($!)
  done
  local ok=1; for p in "${pids[@]}"; do wait $p || ok=0; done
  [ $ok = 1 ] || { echo "part download failed: $rel"; return 1; }
  cat $(for i in $(seq 0 $((n - 1))); do echo /content/cache/pf/$(basename $dst).$i; done) > "$dst.part" && mv "$dst.part" "$dst"
  rm -f /content/cache/pf/$(basename $dst).*
  echo "$sha  $dst" | sha256sum -c --quiet || { echo "SHA MISMATCH $rel"; rm -f "$dst"; return 1; }
  mkdir -p "$ld/.cache/huggingface/download/$(dirname $rel)"
  sleep 1; python3 -c "import time,sys; open(sys.argv[1],'w').write(f'{sys.argv[2]}\n{sys.argv[3]}\n{time.time()}\n')" \
    "$ld/.cache/huggingface/download/$rel.metadata" "$rev" "$sha"
  echo "OK $rel $(du -h $dst | cut -f1)"
}
H=https://huggingface.co
WR=99fe3d7acff8104ecca1055df7467709506c2fa6; CR=2e7e4fd6df735e59f87c5deddd379862b8cc9642; DR=fa2424590fc84dbdd94e32c2726061418f777e0d
get $H/spaces/rolpotamias/WiLoR/resolve/$WR/pretrained_models/detector.pt /content/wilor_w/pretrained_models/detector.pt \
  5ef3df44e42d2db52d4ffe91f83a22ce9925e2acc9abebf453f2c5d22e380033 $WR /content/wilor_w pretrained_models/detector.pt
get $H/spaces/rolpotamias/WiLoR/resolve/$WR/pretrained_models/wilor_final.ckpt /content/wilor_w/pretrained_models/wilor_final.ckpt \
  3e97aafc7dd08d883a4cc5a027df61fdb6fda6136dbd1319405413862ada6bb2 $WR /content/wilor_w pretrained_models/wilor_final.ckpt
get $H/datasets/dqj5182/haco-checkpoints/resolve/$CR/NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt \
  /content/haco_w/NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt \
  3f1c01e1c99c42228a621e1f463eb7630ecc050b94cc2630c94dd83d8aad1a85 $CR /content/haco_w NeurIPS2025/haco_neurips_hamer_checkpoint.ckpt
get $H/datasets/dqj5182/haco-data/resolve/$DR/demo/data/base_data.tar.gz /content/haco_w/demo/data/base_data.tar.gz \
  5e7c9fc17cd89e6607b8f5bf89dba5b8deb68d994d4891ec3c40910b4dcc663a $DR /content/haco_w demo/data/base_data.tar.gz
echo PREFETCH-DONE
