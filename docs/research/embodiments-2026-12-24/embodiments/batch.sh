#!/bin/bash
# bash batch.sh <robot> <offset> <n> <outroot> task...   seeds 7T<offset>; tasks run 4 at a time, 1 worker each
R=$1; O=$2; N=$3; OUT=$4; shift 4; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $OUT
declare -A T=([pour]=70 [lid]=71 [slot]=72 [mug]=73 [rack]=74 [tower]=75 [drawer]=76 [sorter]=77)
for t in "$@"; do echo $t ${T[$t]}$O; done | xargs -P ${PAR:-4} -L 1 bash -c 'python3 '$HERE'/run.py --robot '$R' --task $0 --n '$N' --seed0 $1 --workers 1 --out '$OUT'/$0 > '$OUT'/$0.log 2>&1'
for t in "$@"; do tail -1 $OUT/$t.log | cut -c1-190; done
