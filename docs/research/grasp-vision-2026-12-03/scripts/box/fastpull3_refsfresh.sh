#!/bin/bash
# Third hand fix on box 64131240, 2026-12-04 ~21:00 UTC, replacing fastpull2_refsfresh.sh. Bug in fastpull2: killing
# /content/fastpull.sh also killed its per-file subshells, so a single fetch that finished would never be renamed from
# .part. This version: stops fastpull2 and its range fetches (finished 32 MB chunks are kept and reused); for each depth
# file without a final copy, either waits for a still-running single fetch that is >= 85 % done and renames it if its
# size is right, or fetches it in parallel 32 MB ranges with a speed floor (as ops/box/fetch_env.sh). Every depth file
# is then checked against the store's sha256 (X-Linked-ETag), linked, and the job's slow `hf download` calls are
# stopped so its loop moves on (as fastpull_refsfresh.sh).
. /etc/v2d_env
B=https://huggingface.co/datasets/$HF_STORE/resolve/main
EPS="0 11 13 22 23 26 40 41 42 43 44 45"; D=/content/hfstore/cache/depth/public; PF=/content/cache/pf_depth; mkdir -p $PF
AUTH="Authorization: Bearer $HF_TOKEN"; export AUTH
pkill -f /content/fastpull2.sh; pkill -f "xargs -P 16"; pkill -f "chunk '"; pkill -f "$PF/"; sleep 2
chunk() {  # chunk <signed url> <resolve url> <out> <a> <b>
  local loc=$1 url=$2 out=$3 a=$4 b=$5 want=$(( $5 - $4 + 1 ))
  [ -s $out ] && [ $(stat -c %s $out) -eq $want ] && return 0
  for t in $(seq 1 15); do
    curl -sfL --speed-limit 2000000 --speed-time 10 -r $a-$b -o $out "$loc" && [ $(stat -c %s $out) -eq $want ] && return 0
  done
  for t in 1 2 3; do curl -sfL -H "$AUTH" -r $a-$b -o $out "$url" && [ $(stat -c %s $out) -eq $want ] && return 0; sleep 5; done
  echo "chunk $out failed"; return 1
}
export -f chunk
declare -A SIZE SHA
for ep in $EPS; do
  u=$B/cache/depth/public/ep$ep/depths_fs0.5.npy; f=$D/ep$ep/depths_fs0.5.npy
  hdr=$(curl -sI -H "$AUTH" "$u" | tr -d '\r')
  SIZE[$ep]=$(echo "$hdr" | grep -i '^x-linked-size' | tail -1 | tr -dc 0-9)
  SHA[$ep]=$(echo "$hdr" | grep -i '^x-linked-etag' | tail -1 | tr -dc 0-9a-f)
  [ -s $f ] && continue
  have=$(stat -c %s $f.part 2> /dev/null || echo 0)
  if [ $(( have * 100 )) -ge $(( ${SIZE[$ep]} * 85 )) ]; then
    while pgrep -f "ep$ep/depths_fs0.5.npy.part" > /dev/null; do sleep 5; done
    [ "$(stat -c %s $f.part 2> /dev/null)" = "${SIZE[$ep]}" ] && mv $f.part $f && { echo "ep$ep: single fetch finished"; continue; }
  fi
  for p in $(pgrep -f "ep$ep/depths_fs0.5.npy.part"); do kill $(ps -o ppid= -p $p) $p 2> /dev/null; done
  sleep 1; rm -f $f.part
  loc=$(echo "$hdr" | grep -i '^location' | tail -1 | cut -d' ' -f2-)
  cs=$((32 * 1024 * 1024)); n=$(( (${SIZE[$ep]} + cs - 1) / cs )); t0=$(date +%s)
  seq 0 $((n - 1)) | xargs -P 16 -I{} bash -c \
    "a=\$(({} * $cs)); b=\$((a + $cs - 1)); [ \$b -ge ${SIZE[$ep]} ] && b=$((${SIZE[$ep]} - 1)); chunk '$loc' '$u' '$PF/ep$ep.'{} \$a \$b" \
    || echo "ep$ep: chunked fetch FAILED"
  for i in $(seq 0 $((n - 1))); do cat $PF/ep$ep.$i; done > $f.tmp && mv $f.tmp $f && rm -f $PF/ep$ep.*
  echo "ep$ep: chunked $(( ${SIZE[$ep]} / 1000000 )) MB in $(( $(date +%s) - t0 )) s"
done
bad=0
for ep in $EPS; do
  f=$D/ep$ep/depths_fs0.5.npy
  mkdir -p /content/cache/depth/ep$ep; ln -sf $f /content/cache/depth/ep$ep/
  s=$(sha256sum $f 2> /dev/null | cut -d' ' -f1)
  [ "$s" = "${SHA[$ep]}" ] && ok=sha256-OK || { ok="SHA MISMATCH"; bad=1; }
  echo "ep$ep: $(ls /content/perc2m/ep$ep/poses.npz /content/refs/perc2m/ep$ep/hands*.npz 2> /dev/null | wc -l)/3 files, depth $ok"
done
echo "FASTPULL3-DONE bad=$bad"
until grep -q 'inputs ready\|make_assets FAILED' /content/job.log; do pkill -f 'hf download' 2> /dev/null; sleep 2; done
echo "job past its input stage"
