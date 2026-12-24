"""The timed paths (play_tool, play_joints): split a moving path into two calls; the hand must not stop between them."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
run.use_robot('ur5e')
import numpy as np
from embodiments import ur5e as U
from sim.scene import add_cameras
from sim.control import topdown_R
sp = U.base_spec(); add_cameras(sp, (0.2, -0.3, 0.52), (0.19, -0.03, 0.0), 55.0); m = sp.compile()
d, arm, cam = U.start_sim(m); r = U.UR5eRobot(arm, cam, d, np.random.default_rng(0))
R = topdown_R(0.3); p0 = np.array([0.2, -0.1, 0.12])
r.move_joints(r.reach(p0, R, r.seed(p0))[1], 1.5); r.hold(0.3)
v = np.array([0.0, 0.15, 0.0]); log = []
arm.hooks.append(lambda a: log.append(np.r_[a.t, r.tcp_measured(), r.tcp()]))
s0 = r.tcp()
T1, T2 = 0.8, 0.8                                 # ramp up to 15 cm/s, then on in the second call, ramp down in a third
r.play_tool(lambda s: s0 + v * s ** 2 / (2 * T1), lambda s: R, T1); t_a = arm.t
s1 = r.tcp(); r.play_tool(lambda s: s1 + v * s, lambda s: R, T2 / 2); t_b = arm.t
q0 = r.q; s2 = r.tcp(); ts = np.linspace(0, 0.8, 41); Q = [q0]
for s in ts[1:]: Q.append(r.ik(s2 + v * (s - s ** 2 / 1.6), R, Q[-1])[0])
r.play_joints(ts, Q); r.hold(0.2)
L = np.array(log); sp_ = np.linalg.norm(np.diff(L[:, 1:4], axis=0), axis=1) / 0.01
for n, t in (('tool -> tool', t_a), ('tool -> joints', t_b)):
    i = int(np.argmin(np.abs(L[:, 0] - t))); print(f'{n}: measured speed around the join {sp_[i - 8:i + 9].min():.3f}-{sp_[i - 8:i + 9].max():.3f} m/s (path 0.150)')
print('worst tracking %.1f mm' % (1000 * np.linalg.norm(L[:, 1:4] - L[:, 4:7], axis=1).max()))
