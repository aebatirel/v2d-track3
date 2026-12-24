"""Milestone 5 development probe (never a model's program): one look with lib5's see(), every part's summary
logged, the largest block's openings() and protrusions() logged, and the look's points saved to
$PROBE_OUT/<hash>.npz (the hash is logged) for offline work on the v5 primitives. Reads no ground truth."""
import hashlib
import os

import numpy as np

from lib5 import *


def _plain(v):
    if isinstance(v, np.ndarray):
        return np.round(v, 4).tolist()
    if isinstance(v, (np.floating, np.integer)):
        return round(v.item(), 4) if isinstance(v, np.floating) else v.item()
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items() if k not in ('P', 'corners')}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    return v


def run(r, sk):
    sc = see(r, show=False)
    for p in sc.parts:
        r.log('probe_part', **{k: _plain(v) for k, v in p.summary().items()},
              box=None if p.box is None else _plain(dict(p.box)))
    blocks = sorted(sc.all('block'), key=lambda p: -p.length * p.width)
    if blocks:
        big = blocks[0]
        r.log('probe_openings', id=big.id, items=[_plain(dict(o)) for o in openings(big)])
        if big.box is not None:
            r.log('probe_protrusions', id=big.id, items=[_plain(dict(f)) for f in protrusions(big)])
    out = os.environ.get('PROBE_OUT')
    if out:
        P_all = np.asarray(getattr(sc, 'P_all', sc.P))
        h = hashlib.sha1(P_all.tobytes()).hexdigest()[:12]
        np.savez_compressed(os.path.join(out, f'{h}.npz'), P_all=P_all, P=np.asarray(sc.P),
                            **{f'part{i}_{p.kind}': p.P for i, p in enumerate(sc.parts)})
        r.log('probe_saved', file=f'{h}.npz')
    return 'perception'
