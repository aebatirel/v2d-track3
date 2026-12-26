"""Forces on the plate in the rack task (diagnosis, reads the simulator): python3 plate_force.py <robot> <lib> <seed>
Prints result, and for finger contacts and for anything else (rack, table, hand): median and peak normal force (N) on the plate, the
smallest total width over which a finger pressed (mm), and the peak force of the robot against the rack or the standing plates."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, seed = sys.argv[1:4]
run.CFG.update(robot=robot, lib=lib, task='rack', program=os.path.join(run.PARENT, 'programs5/rack.py'), time_limit=60)
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import mujoco, numpy as np, programs.harness as K
F, O, H, T = [], [], [0.0], []


def hook(a):
    m, d = a.m, a.d; pl = m.body('plate').id; f = np.zeros(6); by, oth, hit = {}, 0.0, 0.0
    robot_ = lambda b: m.body(m.body_rootid[b]).name in ('link0', 'base', 'ur5e') or m.body(b).name.startswith(('link', 'hand', 'left_finger', 'right_finger'))
    for i in range(d.ncon):
        c = d.contact[i]; b = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
        mujoco.mj_contactForce(m, d, i, f); n = [m.body(x).name for x in b]
        if pl in b:
            o = n[1] if b[0] == pl else n[0]
            if 'finger' in o: by[o] = by.get(o, 0) + f[0]
            else: oth += f[0]
        elif any(robot_(x) for x in b) and any(x == 'rack' or x.startswith('pre') for x in n): hit += f[0]
    if by: F.append(max(by.values())); T.append((a.t, F[-1], oth, float(a.jaw_des), float(np.abs(d.qvel[7:9]).max())))
    O.append(oth); H[0] = max(H[0], hit)


B = K.Robot


def rb(*a, **k):
    r = B(*a, **k); r._arm.hooks.append(hook); return r


K.Robot = rb
r = run.one(int(seed)); F = F or [0]
A5 = max(np.convolve(F, np.ones(5) / 5, 'valid')) if len(F) > 5 else 0      # over 50 ms: without the simulator's contact flicker
print(seed, r['success'], r.get('failure'), 'finger on plate: median %.0f peak %.0f N, over 50 ms %.0f N | rack/table on plate peak %.0f N | robot on rack or other plates peak %.0f N' % (np.median(F), max(F), A5, max(O), H[0]))
if os.environ.get('WHEN'):
    E = [(e['t'], e['ev'] + ' ' + str(e.get('name', ''))) for e in r['log']['events'] if e['ev'] in ('pick', 'reorient', 'lean', 'leaning', 'put', 'step')]
    A = np.array(T)
    while len(A) and A[:, 1].max() > 25:
        i = int(np.argmax(A[:, 1])); t = A[i, 0]; b = [x for x in E if x[0] <= t][-1:]; n = [x for x in E if x[0] > t][:1]
        k = np.abs(A[:, 0] - t) < 0.3
        print('   %.2f s: %.0f N (over 25 N for %.2f s; other contacts %.0f N) after %s, before %s' % (t, A[i, 1], 0.01 * (A[k, 1] > 25).sum(), A[k, 2].max(), b, n)); A = A[~k]
