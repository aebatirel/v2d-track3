#!/bin/bash
# shot.sh <task> <program.py> <seed> <tag> [-v]: run one trial, tile the start / end renders into scratch/img/<tag>.png
T=/home/user/v2d-track3/sealed/m8_tasks; cd /tmp
export OMP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1
python3 $T/scratch/render.py $T/$1.py $2 $3 $T/scratch/img/$4 oracle $5
python3 - $T/scratch/img/$4 <<'PY'
import cv2, numpy as np, os, sys
S = sys.argv[1]
f = [f'{S}_{t}_{c}.png' for t in ('start', 'end') for c in ('cam', 'view')]
a = [cv2.imread(x) for x in f]
cv2.imwrite(S + '.png', np.vstack([np.hstack(a[:2]), np.hstack(a[2:])]))
[os.remove(x) for x in f]
PY
