"""Scratch: the fixed camera's image at the start of several scenes: starts.py <task> <seed0> <n> <out.png>"""
import sys
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np, mujoco, cv2
import harness4
from sim.pick_place import HOME
mod = harness4.task_module(sys.argv[1]); s0, n = int(sys.argv[2]), int(sys.argv[3])
out = []
for seed in range(s0, s0 + n):
    s = mod.sample_scene(np.random.default_rng(seed)); m = mod.build(s)
    d = mujoco.MjData(m); d.qpos[:6] = HOME; mujoco.mj_forward(m, d)
    r = mujoco.Renderer(m, 480, 640); r.update_scene(d, camera='cam')
    out.append(cv2.resize(r.render()[:, :, ::-1], (480, 360))); r.close()
rows = [np.hstack(out[i:i + 3]) for i in range(0, n, 3)]
cv2.imwrite(sys.argv[4], np.vstack(rows))
