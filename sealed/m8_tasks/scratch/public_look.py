"""Scratch: a program with the public signature (no truth): looks, logs the clusters it sees, does nothing else."""
import numpy as np
from actions2 import *
def run(r, sk):
    rgb, P = r.look()
    for o in objects(P):
        r.log('object', center=np.asarray(o['center']), top=float(o['top']))
    return None
