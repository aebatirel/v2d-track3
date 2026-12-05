#!/bin/bash
# Fetch ONE file of the HF store with parallel 32 MB range requests and check it against the store's sha256
# (X-Linked-ETag). Same scheme as ops/box/fetch_env.sh and the 2026-12-04 hand fix fastpull3_refsfresh.sh, which
# replaced `store.sh pull-depth` after `hf download --include` stalled (it lists the whole store) and single
# connections ran at 13-117 KB/s. Small files (no X-Linked-Size: stored in git, not LFS) are fetched in one request.
# Usage: bash fetch_file.sh <path in store> <local file>          (prints FETCH-OK or FETCH-FAILED)
. /etc/v2d_env 2> /dev/null || true
set -u
SRC=$1; OUT=$2; : "${HF_STORE:?}"
U=https://huggingface.co/datasets/$HF_STORE/resolve/main/$SRC
AUTH="Authorization: Bearer ${HF_TOKEN:-}"; export AUTH
mkdir -p "$(dirname $OUT)"; PF=/content/cache/ff/$(echo $SRC | tr '/' '_'); mkdir -p $PF
chunk() {  # chunk <signed cdn url> <resolve url> <out> <a> <b>
  local loc=$1 url=$2 out=$3 a=$4 b=$5 want=$(( $5 - $4 + 1 ))
  [ -s $out ] && [ $(stat -c %s $out) -eq $want ] && return 0
  for t in $(seq 1 15); do
    curl -sfL --speed-limit 2000000 --speed-time 10 -r $a-$b -o $out "$loc" && [ $(stat -c %s $out) -eq $want ] && return 0
  done
  for t in 1 2 3; do curl -sfL -H "$AUTH" -r $a-$b -o $out "$url" && [ $(stat -c %s $out) -eq $want ] && return 0; sleep 5; done
  echo "chunk $out failed"; return 1
}
export -f chunk
hdr=$(curl -sI -H "$AUTH" "$U" | tr -d '\r')
size=$(echo "$hdr" | grep -i '^x-linked-size' | tail -1 | tr -dc 0-9)
sha=$(echo "$hdr" | grep -i '^x-linked-etag' | tail -1 | cut -d' ' -f2- | tr -d '"' | tr -dc 0-9a-f)
if [ -z "$size" ]; then
  curl -sfL -H "$AUTH" -o $OUT "$U" && echo "FETCH-OK $SRC (small)" || echo "FETCH-FAILED $SRC"; rm -rf $PF; exit 0
fi
loc=$(echo "$hdr" | grep -i '^location' | tail -1 | cut -d' ' -f2-)
cs=$((32 * 1024 * 1024)); n=$(( (size + cs - 1) / cs )); t0=$(date +%s)
seq 0 $((n - 1)) | xargs -P 16 -I{} bash -c \
  "a=\$(({} * $cs)); b=\$((a + $cs - 1)); [ \$b -ge $size ] && b=$((size - 1)); chunk '$loc' '$U' '$PF/c.'{} \$a \$b"
for i in $(seq 0 $((n - 1))); do cat $PF/c.$i; done > $OUT.tmp && rm -rf $PF
got=$(sha256sum $OUT.tmp | cut -d' ' -f1)
if [ "$got" = "$sha" ]; then
  mv $OUT.tmp $OUT; echo "FETCH-OK $SRC $((size / 1000000)) MB in $(( $(date +%s) - t0 )) s, sha256 OK"
else
  rm -f $OUT.tmp; echo "FETCH-FAILED $SRC (sha256 mismatch or incomplete)"
fi
