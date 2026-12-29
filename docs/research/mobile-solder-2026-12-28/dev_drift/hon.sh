export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; cd /tmp/claude-0/s/075597499440/scratchpad/li/dr/wD
for L in "$@"; do mkdir -p ../s/H$L; for s in 20 50 80 110 140 170 200; do for l in 1 3 22 24; do echo $l $s $L; done; done; done | xargs -P 4 -L 1 bash -c 'python3 honest.py $0 $1 $2 ../s/H$2/$0_$1 > ../s/H$2/$0_$1.log 2>&1'; echo done > ../s/H.done
