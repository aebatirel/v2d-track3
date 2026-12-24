#!/bin/bash
# bash batchm.sh <offset> <n> <outroot> "<robots>" task...   motion-measured runs; $LIBR = stock | changed
O=$1; N=$2; OUT=$3; RS=$4; shift 4; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $OUT; L=${LIBR:-stock}
declare -A T=([pour]=70 [lid]=71 [slot]=72 [mug]=73 [rack]=74 [tower]=75 [drawer]=76 [sorter]=77)
for t in "$@"; do for r in $RS; do echo $t ${T[$t]}$O $r; done; done | xargs -P ${PAR:-4} -L 1 bash -c 'python3 '$HERE'/run_motion.py --robot $2 --lib '$L' --task $0 --n '$N' --seed0 $1 --workers 1 --out '$OUT'/${2}_$0'${SUF:-}' > '$OUT'/${2}_$0'${SUF:-}'.log 2>&1'
