"""Milestone 5 development probe (never a model's program): the tower's first stack (as programs5/tower.py), then
one look whose blobs are saved to $PROBE_OUT/stack_<hash>.npz for offline work on see()'s stack split. Reads no
ground truth."""
import hashlib
import os

import numpy as np

from lib5 import *
from actions2.perceive2 import objects


def run(r, sk):
    sc = see(r, show=False)
    blocks = sorted(sc.all('block'), key=lambda p: -p.width)
    if len(blocks) != 3:
        return 'perception'
    dest = place_on(blocks[0], blocks[1], orient=('faces', blocks[0].box.yaw))
    held, why = pick_for(r, blocks[1], dest)
    if held is None:
        return why
    put(r, held, dest)
    rgb, P = r.look(VIEW)
    P, _ = drop_robot(r, P)
    objs = objects(P[P[:, 2] < 0.15])
    h = hashlib.sha1(P.tobytes()).hexdigest()[:12]
    np.savez_compressed(os.path.join(os.environ['PROBE_OUT'], f'stack_{h}.npz'),
                        **{f'blob{i}': o['P'] for i, o in enumerate(objs)})
    r.log('probe_saved', file=f'stack_{h}.npz')
    return 'perception'
