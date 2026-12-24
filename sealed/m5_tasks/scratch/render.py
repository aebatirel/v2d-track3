"""Scratch: render the start and end of one trial (cam and view cameras) to PNGs.
    python3 render.py <task.py> <program.py> <seed> <out prefix> [public]"""
import sys
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np, mujoco, cv2
import harness4
task, prog, seed, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
oracle = len(sys.argv) <= 5 or sys.argv[5] != 'public'

class Rec:
    size = (960, 720)
    def __init__(self): self.inset = None; self.n = 0
    def begin(self, m, d, rb):
        self.m, self.d = m, d
        self.r = mujoco.Renderer(m, 480, 640)
        self.snap('start')
    def hook(self, rb):
        self.n += 1
    def snap(self, tag):
        for cam in ('cam', 'view'):
            self.r.update_scene(self.d, camera=cam)
            cv2.imwrite(f'{out}_{tag}_{cam}.png', self.r.render()[:, :, ::-1])
    def end(self, result):
        self.snap('end')
    def camera_frame(self, *a): pass

rec = Rec()
res = harness4.run_trial(task, seed, prog, recorder=rec, oracle=oracle, time_limit=60, wall_limit=180)
log = res.pop('log', None)
print({k: v for k, v in res.items()})
if '-v' in sys.argv:
    for e in log['events']:
        print(e)
