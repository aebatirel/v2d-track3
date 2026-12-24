"""How often see() finds the rack and the plate from home, per robot (no motion): python3 see_rack.py <robot> <seed0> <n>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
run.use_robot(sys.argv[1])
import numpy as np, programs.harness as H, importlib
from lib5 import see, Robot2
t = importlib.import_module('sim.rack'); bad = []
for seed in range(int(sys.argv[2]), int(sys.argv[2]) + int(sys.argv[3])):
    rng = np.random.default_rng(seed); s = t.sample_scene(rng, None); m = t.build(s)
    d, rb, cam = H.start_sim(m, None); r = H.Robot(rb, cam, d, rng); rb.hold(0.8, jaw=H.HOME[5])
    sc = see(Robot2(r), show=False)
    if sc.find('rack') is None or sc.find('disc') is None: bad.append(seed)
    cam.r.close()
print(sys.argv[1], 'missed', len(bad), 'of', sys.argv[3], bad)
