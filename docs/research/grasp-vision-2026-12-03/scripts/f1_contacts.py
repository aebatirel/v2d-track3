"""F1 post-hoc (descriptive): jaw-object contacts per finger (count, spread) that the load LP used (jaws closed 1 mm
into the object at the grasp pose), against the exact-copy rollout's at the grasp frame and through the hold, plus the
load's torque about the closing axis at the jaw centre. Usage: f1_contacts.py OUT_DIR SCENE.npz REF.parquet HAND_DIR"""
import json, sys
import numpy as np, pyarrow.parquet as pq, mujoco
sys.path.insert(0, 'pipeline'); import franka_grasp as fg
from scipy.spatial.transform import Rotation as Rot
out, scene, ref, hand_dir = sys.argv[1:5]
S = fg.load_scene(scene); t = pq.read_table(ref); names = t.column('object_body_names')[0].as_py()
T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
sel = json.load(open(f'{out}/selection.json')); sc = json.load(open(f'{out}/scores.json'))
pose0 = {o: (OP[0, names.index(o)], OQ[0, names.index(o)]) for o in S['objects']}
hands = sorted(int(h) for h in sel); sim = fg.Sim(S, hands, hand_dir, 0.01, pose0)
for arm in ('G1', 'G2'):
    z = np.load(f'{out}/trace_{arm}.npz')
    for hs, s in sel.items():
        h = int(hs); o = s['object']; j = names.index(o); A = s['arms'][arm]; g = s['g']
        hold = [x for x in sc['holds'] if x['object'] == o][0]['hold']
        c, a, R, w = np.array(A['c']), np.array(A['a']), np.array(A['R']), A['w']
        pO = OP[g, j]; RO = Rot.from_quat(OQ[g, j][[1, 2, 3, 0]]).as_matrix()
        sim.reset({**pose0, o: (pO, OQ[g, j])})
        for x in hands:
            if x != h: sim.park(x)
        sim.set_hand(h, pO + RO @ (c - fg.TCP * R[:, 2]), fg.quat_wxyz(RO @ R), max(0.0, (w - 0.002) / 2))
        per = {}
        for cc in sim.contacts():
            for k in 'LR':
                fgm = sim.H[h]['fgeoms'][k]
                if (cc.geom1 in fgm and cc.geom2 in sim.obj_geoms[o]) or (cc.geom2 in fgm and cc.geom1 in sim.obj_geoms[o]): per.setdefault(k, []).append(cc.pos.copy())
        lp = {k: (len(v), round(1000 * float(np.max(np.linalg.norm(np.array(v)[:, None] - np.array(v)[None], axis=-1))), 1) if len(v) > 1 else 0.0) for k, v in per.items()}
        com = S['objects'][o]['com']; r = c - com; tau_a = float(np.cross(r, S['objects'][o]['mass'] * np.array([0, 0, 9.81])) @ a)   # object frame, gravity only, illustrative
        f = np.arange(g, hold[1] + 1); NC, SPR = z['NC'][f, h], z['SPR'][f, h]
        q = [0, 2, 10, 40, 80, len(f) - 1]; q = [x for x in q if x < len(f)]
        lever = 1000 * float(np.linalg.norm((c - com) - a * ((c - com) @ a)))
        print(f'{out.split("/")[-1]} {arm} {o}: LP pose contacts (n, spread mm) per finger {lp} | rollout frames {f[q].tolist()} '
              f'n L/R {[NC[x].astype(int).tolist() for x in q]} spread mm {[np.round(1000 * SPR[x], 1).tolist() for x in q]} '
              f'| COM lever off the closing axis {lever:.0f} mm, F_g {A["F"]:.1f} N')
