"""Scratch: the same seed gives the same scene twice (dev seeds of every task)."""
import sys
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np
from dataclasses import asdict
import harness4
for task, s0 in (('jar', 88100), ('slidebox', 89100), ('chest', 84100), ('bottle', 85100)):
    mod = harness4.task_module(f'/home/user/v2d-track3/sealed/m8_tasks/{task}.py')
    same = all(asdict(mod.sample_scene(np.random.default_rng(k))) == asdict(mod.sample_scene(np.random.default_rng(k)))
               for k in range(s0, s0 + 20))
    print(task, 'same scene twice on 20 dev seeds:', same)
