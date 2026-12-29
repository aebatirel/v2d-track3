#!/bin/bash
# last practice round 2, version A: 8 whole panels, 4 at a time
export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; cd $(dirname $0); mkdir -p wA/r old25/r; rm -f wA/r/done
printf '%s\n' "wA l 1" "wA l 3" "wA l 22" "wA l 24" "old25 l 22" "old25 l 24" "wA f 3" "wA u 2" | xargs -P 4 -L 1 bash -c '
v=$0; c=$1; l=$2; k=""; [ $c = f ] && k="--flash_knocks 1"; [ $c = l ] && k="--arcs $(for t in $(seq 25 30 265); do echo -n "$t 4.5 "; done)"
cd $v; python3 sim.py $l r/${c}_$l --shake 1 --arm 3 --light 1 $k > r/${c}_$l.log 2>&1'
echo done > wA/r/done
