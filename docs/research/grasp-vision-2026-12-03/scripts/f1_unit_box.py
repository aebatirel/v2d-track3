"""Validity check: the gripper grasps a 0.3 kg box (30 mm wide) on the table with F, lifts 20 cm in 1 s, holds 2 s,
tilts it 90 degrees. Reports slip of the box in the hand frame."""
import sys, numpy as np, mujoco
sys.path.insert(0, 'pipeline'); import franka_grasp as fg
from scipy.spatial.transform import Rotation as Rot
G = sys.argv[1]
S = fg.load_scene(f'{G}/franka/scene/ep39.npz')
hx, hy, hz = 0.06, 0.015, 0.02
V = np.array([[sx * hx, sy * hy, sz * hz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
I = 0.3 / 12 * np.diag([(2*hy)**2 + (2*hz)**2, (2*hx)**2 + (2*hz)**2, (2*hx)**2 + (2*hy)**2])
S['objects'] = {'box': dict(mass=0.3, com=np.zeros(3), inertia=I, hulls=[V])}
top = 0.6 + hz
pose0 = {'box': (np.array([0.0, -0.1, top]), np.array([1.0, 0, 0, 0]))}
for dt in (0.01, 0.002):
    for F in (5, 10, 30, 70):
        sim = fg.Sim(S, [0], f'{G}/franka/menagerie_panda', dt, pose0); m, d = sim.m, sim.d
        R = np.array([[1, 0, 0], [0, 1, 0], [0, 0, -1.0]]) @ np.diag([1, -1, 1]) # z down, y along box y
        R = np.stack([np.cross([0, 1.0, 0], [0, 0, -1.0]), [0, 1.0, 0], [0, 0, -1.0]], 1)
        c = np.array([0.0, -0.1, top + 0.005]); Ph = c - fg.TCP * R[:, 2]
        sim.reset(pose0); sim.set_hand(0, Ph, fg.quat_wxyz(R), 0.025); sim.servo(0, 0.025)
        nsub = int(round(0.05 / dt)); rel0 = None; out = []
        for f in range(120):
            t = f * 0.05
            if f < 10: sim.servo(0, 0.025)
            else: sim.motor(0, F * min(1, (f - 10) / 8))
            lift = 0 if f < 20 else min(0.2, 0.2 * (f - 20) / 20)
            ang = 0 if f < 80 else min(np.pi / 2, np.pi / 2 * (f - 80) / 20)
            Rt = Rot.from_rotvec([ang, 0, 0]).as_matrix() @ R
            for k in range(nsub):
                d.mocap_pos[0] = c + [0, 0, lift] - fg.TCP * Rt[:, 2]; d.mocap_quat[0] = fg.quat_wxyz(Rt); mujoco.mj_step(m, d)
            hb = sim.H[0]['b']['hand']; Rh = d.xmat[hb].reshape(3, 3); rel = Rh.T @ (d.xpos[sim.obj_b['box']] - d.xpos[hb])
            if f == 19: rel0 = rel.copy()
            if f in (19, 40, 79, 119): out.append((f, np.round(1000 * (rel - (rel0 if rel0 is not None else rel)), 1).tolist(), round(d.xpos[sim.obj_b['box']][2] - top, 3)))
        print('dt', dt, 'F', F, 'slip mm (hand frame) / rise m at frames 19,40,79,119:', out, 'jaw mm', round(2000 * d.qpos[sim.H[0]['jq']['L']], 1))
