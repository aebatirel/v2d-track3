"""Scratch: sample every seed of a range (sample_scene must never fail) and build a few."""
import sys, time
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np
import harness4
task, s0, s1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
nbuild = int(sys.argv[4]) if len(sys.argv) > 4 else 3
mod = harness4.task_module(task)
t = time.time(); bad = []
for seed in range(s0, s1):
    try:
        s = mod.sample_scene(np.random.default_rng(seed))
        if seed - s0 < nbuild:
            mod.build(s)
    except RuntimeError as e:
        bad.append((seed, str(e)))
print(task.split('/')[-1], 'seeds', s0, s1, 'failed', bad, f'{time.time()-t:.1f}s')
