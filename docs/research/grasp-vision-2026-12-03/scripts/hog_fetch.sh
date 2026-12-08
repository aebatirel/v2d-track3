#!/usr/bin/env bash
# HOGraspNet labelled frames, fetched in batches with the dataset's own scripts (README: download_data.py --type 3,
# unzip_data.py), each batch reduced to the compact extract (hog_extract.py) and its raw files deleted.
# Scratch only (academic-use terms; data never in git). Idempotent: a subject with a marker is skipped.
# Usage: E=<ext dir> G=<grasp dir> X=<extract dir> bash hog_fetch.sh SUBJECT...   (batches of BATCH, default 10)
set -u
SC=$(cd "$(dirname "$0")" && pwd); W=$E/hogwork; BATCH=${BATCH:-10}
mkdir -p "$X/done"
todo=(); for s in "$@"; do [ -e "$X/done/S$s" ] || todo+=("$s"); done
for ((i = 0; i < ${#todo[@]}; i += BATCH)); do
  b=("${todo[@]:i:BATCH}"); list=$(IFS=,; echo "${b[*]}")
  echo "$(date -u +%H:%M:%S) batch $list download"
  (cd "$W" && HOG_DIR=$W "$E/hogvenv/bin/python" scripts/download_data.py --type 3 --subject "$list" > "$X/dl_$i.log" 2>&1)
  (cd "$W" && HOG_DIR=$W "$E/hogvenv/bin/python" scripts/unzip_data.py > "$X/unzip_$i.log" 2>&1)
  rm -f "$W"/data/zipped/annotations/*.zip
  for s in "${b[@]}"; do
    p=$(printf %02d "$s")   # folders are zero-padded (_S01_ .. _S09_); fixed 2026-12-08 after S1-S9 were extracted by hand
    seqs=$(ls -d "$W"/data/labeling_data/*_S${p}_obj_* 2>/dev/null)
    if [ -z "$seqs" ]; then echo "$(date -u +%H:%M:%S) S$s: no sequences (download failed?)"; continue; fi
    "$G/venv/bin/python" -I -W ignore "$SC/hog_extract.py" "$W/data/obj_scanned_models" "$E/mano_models/MANO_RIGHT.pkl" "$X/npz" $seqs \
      > "$X/ex_S$s.log" 2>&1
    rc=$?; n=$(wc -l < "$X/ex_S$s.log")
    echo "$(date -u +%H:%M:%S) S$s: extract rc $rc, $n sequences, $(echo $seqs | wc -w) dirs"
    if [ $rc -eq 0 ]; then
      touch "$X/done/S$s"
      case " 43 63 83 84 93 " in *" $s "*) ;; *) rm -rf $seqs ;; esac   # keep GC5's 5 subjects raw
    fi
  done
  df -h "$X" | tail -1
done
echo "$(date -u +%H:%M:%S) ALL DONE"
