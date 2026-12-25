"""Scratch: the ranges of every scene field over 2000 unrelated seeds (7000000...), to check the task texts."""
import sys
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np
from dataclasses import asdict
import harness4
for t in ('jar', 'slidebox', 'chest', 'bottle'):
    mod = harness4.task_module(f'/home/user/v2d-track3/sealed/m8_tasks/{t}.py')
    S = [asdict(mod.sample_scene(np.random.default_rng(k))) for k in range(7000000, 7002000)]
    print('==', t)
    for k, v in S[0].items():
        if k.startswith('cam') or 'rgba' in k: continue
        a = np.array([np.ravel(s[k]) for s in S], float)
        if a.shape[1] == 2:
            r, az = np.hypot(*a.T), np.degrees(np.arctan2(a[:, 1], a[:, 0]))
            print(f'  {k}: r {r.min():.4f}..{r.max():.4f}  az {az.min():.1f}..{az.max():.1f}')
        elif a.shape[1] == 1:
            print(f'  {k}: {a.min():.4f}..{a.max():.4f}')
