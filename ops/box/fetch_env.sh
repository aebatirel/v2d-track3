#!/bin/bash
# Restore an environment snapshot from the HF store with parallel range requests (written 2026-12-04, first used by
# ops/jobs/gcp_refs_fresh.sh). store.sh restore-env fetches each 8 GB part over one connection; on 2026-12-04 one
# HF/CDN connection ran at 0.1-8 MB/s (and Xet at ~0.8 MB/s), while 8 parallel ranges gave 52.7 MB/s (work log
# 16:3x UTC). Same scheme as docs/research/grasp-vision-2026-12-03/scripts/box/prefetch_weights.sh v2: a work queue of
# 32 MB chunks, 16 at a time, a connection slower than 2 MB/s for 10 s is dropped and the chunk retried.
# Each part is checked against the snapshot's SHA256SUMS before anything is extracted. Chunks live under
# /content/cache (a path the stall watchdog watches) and are deleted after the extraction.
# Usage: bash fetch_env.sh <snapshot name>        (prints ENV-RESTORE-OK <name> on success)
. /etc/v2d_env 2> /dev/null || true
set -u
NAME=$1; : "${HF_STORE:?}"
B=https://huggingface.co/datasets/$HF_STORE/resolve/main/env/$NAME
AUTH="Authorization: Bearer ${HF_TOKEN:-}"
PF=/content/cache/envdl/$NAME; mkdir -p $PF
command -v zstd > /dev/null || apt-get -qq install -y zstd > /dev/null 2>&1
chunk() {  # chunk <signed cdn url> <resolve url> <out> <a> <b>
  local loc=$1 url=$2 out=$3 a=$4 b=$5 want=$(( $5 - $4 + 1 ))
  [ -s $out ] && [ $(stat -c %s $out) -eq $want ] && return 0
  for t in $(seq 1 15); do
    curl -sfL --speed-limit 2000000 --speed-time 10 -r $a-$b -o $out "$loc" && [ $(stat -c %s $out) -eq $want ] && return 0
  done
  for t in 1 2 3; do   # last resort: a fresh redirect (the signed URL may have expired), no speed floor
    curl -sfL -H "$AUTH" -r $a-$b -o $out "$url" && [ $(stat -c %s $out) -eq $want ] && return 0; sleep 5
  done
  echo "chunk $out failed"; return 1
}
export -f chunk; export AUTH
curl -sfL -H "$AUTH" -o $PF/SHA256SUMS $B/SHA256SUMS || { echo "no SHA256SUMS for env/$NAME"; exit 1; }
cs=$((32 * 1024 * 1024)); t0=$(date +%s)
PARTS=$(awk '{print $2}' $PF/SHA256SUMS)
for p in $PARTS; do
  hdr=$(curl -sI -H "$AUTH" "$B/$p" | tr -d '\r')
  size=$(echo "$hdr" | grep -i '^x-linked-size' | tail -1 | tr -dc 0-9)
  loc=$(echo "$hdr" | grep -i '^location' | tail -1 | cut -d' ' -f2-)
  [ -n "$size" ] && [ -n "$loc" ] || { echo "no size/location for $p"; exit 1; }
  n=$(( (size + cs - 1) / cs ))
  seq 0 $((n - 1)) | xargs -P 16 -I{} bash -c \
    "a=\$(({} * $cs)); b=\$((a + $cs - 1)); [ \$b -ge $size ] && b=$((size - 1)); chunk '$loc' '$B/$p' '$PF/$p.'{} \$a \$b" \
    || { echo "download failed: $p"; exit 1; }
  got=$(for i in $(seq 0 $((n - 1))); do cat $PF/$p.$i; done | sha256sum | cut -d' ' -f1)
  [ "$got" = "$(awk -v p=$p '$2 == p {print $1}' $PF/SHA256SUMS)" ] || { echo "SHA MISMATCH $p"; exit 1; }
  echo "$p: $((size / 1000000)) MB, sha256 OK, $(( $(date +%s) - t0 )) s since start"
  echo $n > $PF/$p.n
done
# Progress file under the watched cache path every 10 chunks (2026-12-05: on a slow-disk host the extraction took
# over 30 min with no new file under the watchdog's paths, and the stall watchdog destroyed box 64288928 mid-extract).
for p in $PARTS; do n=$(cat $PF/$p.n); for i in $(seq 0 $((n - 1))); do cat $PF/$p.$i
  if [ $((i % 10)) -eq 0 ]; then echo "$(date -u +%FT%TZ) extracting $p $i/$n" > $PF/extract.progress.$p.$i; fi; done; done \
  | zstd -q -d | tar -C / -xf - || { echo "extract failed"; exit 1; }
rm -rf $PF
apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y libeigen3-dev libboost-all-dev > /dev/null 2>&1 || true
echo "ENV-RESTORE-OK $NAME in $(( $(date +%s) - t0 )) s"
