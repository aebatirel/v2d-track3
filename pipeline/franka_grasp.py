"""F1: a Franka parallel gripper (MuJoCo Menagerie hand) at the pressure map's opposition place, in a standalone MuJoCo
copy of FlashCHORD's scene (pre-registration: docs/research/grasp-vision-2026-12-03/stepF1_prereg.md, amendment 1).

GT-free: reads OUR reference (ref_gl_ilc.parquet: object path, robot wrist), its grasp lock report (hold phases), the
pressure map's targets (pm_targets_ep<N>.json, MANO-derived), and the scene export (franka_scene_export.py).

Usage (python with mujoco, scipy, pyarrow):
  franka_grasp.py --scene ep39.npz --ref REF.parquet --gl GL.json --pm pm_targets_ep39.json --hand_dir MENAGERIE
                  --g 46 --out OUT [--dt 0.01] [--floor_only]
Writes OUT/scores.json (scores and scalar descriptors only), OUT/selection.json (grasp poses; MANO-derived, scratch
only), OUT/trace_<arm>.npz (exact-copy object and gripper traces).
"""
import argparse, json, os, time
import numpy as np
import mujoco
import pyarrow.parquet as pq
from scipy.optimize import linprog
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation as Rot, Slerp

FPS, SUBSTEP_DT_FC = 20.0, 0.01
GRAV = np.array([0.0, 0.0, -9.81])
TCP = 0.0584 + 0.0445                      # hand origin -> pad centre along the approach axis (hand z)
QMAX = 0.04                                # finger slide range; jaw width = 2 q (innermost faces: small pad boxes)
HAND_SOLREF, OBJ_SOLREF, TABLE_SOLREF, GROUND_SOLREF = '0.02 1.5811', '0.02 1.5811', '0.02 1.5811', '0.02 1.0'
FRIC = '1 0.005 0.0001'
MU, KP_OPEN, KV_OPEN = 1.0, 1000.0, 20.0
# amendment 3: a stiff closing limit (the real jaws stop at zero width) and no finger-finger contact; F1_FINGER_FIX=0
# reproduces the run before it (MuJoCo's default limit softness; the fingers could pass through each other)
FINGER_FIX = os.environ.get('F1_FINGER_FIX', '1') == '1'
LIMIT_SOLIMP = '0.99 0.999 0.001 0.5 2' if FINGER_FIX else '0.9 0.95 0.001 0.5 2'
THR = np.arange(0.01, 0.10, 0.01); AX = np.linspace(0, 1, THR.size)
_r = np.random.default_rng(0); PTS = _r.normal(size=(500, 3)); PTS = 0.05 * PTS / np.linalg.norm(PTS, axis=1, keepdims=True)


def f3(v):
    return ' '.join(f'{x:.7g}' for x in np.ravel(v))


# ----------------------------------------------------------------------------------------------------------- scene
def load_scene(path):
    d = np.load(path, allow_pickle=True)
    objs = [str(o) for o in d['objects']]
    S = {'objects': {}, 'support': [], 'ground': []}
    for o in objs:
        hulls = [d[f'{o}__shape{k}_verts_body'].astype(float) for k in range(int(d[f'{o}__nshapes']))
                 if str(d[f'{o}__shape{k}_type']) == 'MESH']
        S['objects'][o] = dict(mass=float(d[f'{o}__mass']), com=d[f'{o}__com'].astype(float),
                               inertia=d[f'{o}__inertia'].astype(float).reshape(3, 3), hulls=hulls)
    k = 0
    while f'support__shape{k}_type' in d:
        S['support'].append(dict(type=str(d[f'support__shape{k}_type']), pos=d[f'support__shape{k}_pos'].astype(float),
                                 quat=d[f'support__shape{k}_quat_xyzw'].astype(float), scale=d[f'support__shape{k}_scale'].astype(float)))
        k += 1
    return S


def build_xml(S, hands, hand_dir, dt, obj_pose0, torsion=False):
    """hands: list of hold indices that get a gripper (one gripper per hold)."""
    A, W, C, E, ACT = [], [], [], [], []
    A.append(f'<mesh name="hand_c" file="{hand_dir}/assets/hand.stl"/>')
    A.append(f'<mesh name="finger_0" file="{hand_dir}/assets/finger_0.obj"/>')
    W.append(f'<geom name="ground" type="plane" size="0 0 1" solref="{GROUND_SOLREF}"/>')
    for k, s in enumerate(S['support']):
        assert s['type'] == 'CYLINDER', s['type']
        W.append(f'<geom name="table{k}" type="cylinder" size="{s["scale"][0]:.6g} {s["scale"][1]:.6g}" pos="{f3(s["pos"])}" '
                 f'quat="{f3(np.r_[s["quat"][3], s["quat"][:3]])}" solref="{TABLE_SOLREF}"/>')
    for o, ob in S['objects'].items():
        p, q = obj_pose0[o]
        I = ob['inertia']
        g = []
        for k, h in enumerate(ob['hulls']):
            A.append(f'<mesh name="{o}_h{k}" vertex="{f3(h)}"/>')
            g.append(f'<geom name="{o}_g{k}" type="mesh" mesh="{o}_h{k}" solref="{OBJ_SOLREF}"/>')
        W.append(f'<body name="{o}" pos="{f3(p)}" quat="{f3(q)}"><freejoint name="{o}_free"/>'
                 f'<inertial pos="{f3(ob["com"])}" mass="{ob["mass"]:.6g}" '
                 f'fullinertia="{I[0,0]:.7g} {I[1,1]:.7g} {I[2,2]:.7g} {I[0,1]:.7g} {I[0,2]:.7g} {I[1,2]:.7g}"/>' + ''.join(g) + '</body>')
    pads = ['size="0.0085 0.004 0.0085" pos="0 0.0055 0.0445"', 'size="0.003 0.002 0.003" pos="0.0055 0.002 0.05"',
            'size="0.003 0.002 0.003" pos="-0.0055 0.002 0.05"', 'size="0.003 0.002 0.0035" pos="0.0055 0.002 0.0395"',
            'size="0.003 0.002 0.0035" pos="-0.0055 0.002 0.0395"']
    for h in hands:
        fing = []
        for side, quat in (('L', '1 0 0 0'), ('R', '0 0 0 1')):
            cd = ' condim="4"' if torsion else ''                                  # F2 factor T: torsional pads
            geoms = f'<geom name="f{side}{h}_mesh" type="mesh" mesh="finger_0" solref="{HAND_SOLREF}"{cd}/>' + ''.join(
                f'<geom name="f{side}{h}_pad{i}" type="box" {pd} solref="{HAND_SOLREF}"{cd}/>' for i, pd in enumerate(pads))
            fing.append(f'<body name="f{side}{h}" pos="0 0 0.0584" quat="{quat}" gravcomp="1">'
                        f'<inertial mass="0.015" pos="0 0 0" diaginertia="2.375e-6 2.375e-6 7.5e-7"/>'
                        f'<joint name="j{side}{h}" type="slide" axis="0 1 0" range="0 {QMAX}" armature="0.1" damping="1" '
                        f'solimplimit="{LIMIT_SOLIMP}"/>'
                        + geoms + '</body>')
            ACT.append(f'<general name="a{side}{h}" joint="j{side}{h}" gainprm="1 0 0" biasprm="0 0 0" biastype="affine" '
                       f'ctrllimited="false" forcelimited="true" forcerange="-100 100"/>')
        W.append(f'<body name="tgt{h}" mocap="true" pos="0 0 {5 + h}"/>')
        W.append(f'<body name="hand{h}" pos="0 0 {5 + h}" gravcomp="1"><freejoint name="hand{h}_free"/>'
                 f'<inertial mass="0.73" pos="-0.01 0 0.03" diaginertia="0.001 0.0025 0.0017"/>'
                 f'<geom name="hand{h}_c" type="mesh" mesh="hand_c" solref="{HAND_SOLREF}"/>' + ''.join(fing) + '</body>')
        E.append(f'<weld body1="tgt{h}" body2="hand{h}" solref="0.01 1" relpose="0 0 0 1 0 0 0"/>')
        E.append(f'<joint joint1="jL{h}" joint2="jR{h}" solref="0.005 1" solimp="0.95 0.99 0.001"/>')   # amendment 2
        C += [f'<exclude body1="hand{h}" body2="fL{h}"/>', f'<exclude body1="hand{h}" body2="fR{h}"/>']
        if FINGER_FIX: C.append(f'<exclude body1="fL{h}" body2="fR{h}"/>')        # amendment 3: fingers never cross
    for i, h1 in enumerate(hands):                       # the two grippers on ep18 do not collide with each other
        for h2 in hands[i + 1:]:
            for b1 in (f'hand{h1}', f'fL{h1}', f'fR{h1}'):
                for b2 in (f'hand{h2}', f'fL{h2}', f'fR{h2}'):
                    C.append(f'<exclude body1="{b1}" body2="{b2}"/>')
    return (f'<mujoco model="f1"><compiler angle="radian" autolimits="true" inertiafromgeom="false"/>'
            f'<option timestep="{dt}" integrator="implicitfast" cone="pyramidal" impratio="20" iterations="100" '
            f'ls_iterations="50" solver="Newton" ccd_iterations="35"/>'
            f'<default><geom friction="{FRIC}" condim="3" solimp="0.9 0.95 0.001 0.5 2"/></default>'
            f'<asset>{"".join(A)}</asset><worldbody>{"".join(W)}</worldbody>'
            f'<contact>{"".join(C)}</contact><equality>{"".join(E)}</equality><actuator>{"".join(ACT)}</actuator></mujoco>')


class Sim:
    def __init__(self, S, hands, hand_dir, dt, obj_pose0, torsion=False):
        self.m = mujoco.MjModel.from_xml_string(build_xml(S, hands, hand_dir, dt, obj_pose0, torsion))
        self.d = mujoco.MjData(self.m); self.hands = hands; self.objs = list(S['objects'])
        m = self.m; nm = lambda t, n: mujoco.mj_name2id(m, t, n)
        self.obj_b = {o: nm(mujoco.mjtObj.mjOBJ_BODY, o) for o in self.objs}
        self.obj_q = {o: m.jnt_qposadr[nm(mujoco.mjtObj.mjOBJ_JOINT, f'{o}_free')] for o in self.objs}
        self.obj_geoms = {o: {g for g in range(m.ngeom) if m.geom_bodyid[g] == self.obj_b[o]} for o in self.objs}
        self.static_geoms = {g for g in range(m.ngeom) if m.geom_bodyid[g] == 0}
        self.H = {}
        for h in hands:
            b = {k: nm(mujoco.mjtObj.mjOBJ_BODY, f'{k}{h}') for k in ('hand', 'fL', 'fR', 'tgt')}
            self.H[h] = dict(b=b, mocap=m.body_mocapid[b['tgt']], qa=m.jnt_qposadr[nm(mujoco.mjtObj.mjOBJ_JOINT, f'hand{h}_free')],
                             jq={s: m.jnt_qposadr[nm(mujoco.mjtObj.mjOBJ_JOINT, f'j{s}{h}')] for s in 'LR'},
                             act={s: nm(mujoco.mjtObj.mjOBJ_ACTUATOR, f'a{s}{h}') for s in 'LR'},
                             geoms={g for g in range(m.ngeom) if m.geom_bodyid[g] in (b['hand'], b['fL'], b['fR'])},
                             fgeoms={s: {g for g in range(m.ngeom) if m.geom_bodyid[g] == b[f'f{s}']} for s in 'LR'})

    def reset(self, obj_pose0):
        mujoco.mj_resetData(self.m, self.d)
        for o, (p, q) in obj_pose0.items():
            a = self.obj_q[o]; self.d.qpos[a:a + 3] = p; self.d.qpos[a + 3:a + 7] = q

    def set_hand(self, h, pos, quat_wxyz, q):
        H = self.H[h]; a = H['qa']
        self.d.qpos[a:a + 3] = pos; self.d.qpos[a + 3:a + 7] = quat_wxyz
        self.d.mocap_pos[H['mocap']] = pos; self.d.mocap_quat[H['mocap']] = quat_wxyz
        for s in 'LR': self.d.qpos[H['jq'][s]] = q

    def park(self, h):
        self.set_hand(h, np.array([0.0, 0.0, 5.0 + h]), np.array([1.0, 0, 0, 0]), QMAX)

    def motor(self, h, F):
        for s in 'LR':
            a = self.H[h]['act'][s]; self.m.actuator_gainprm[a, :3] = (1, 0, 0); self.m.actuator_biasprm[a, :3] = 0
            self.d.ctrl[a] = -F

    def both_touch(self, h, allobj):
        """F5 H2': both fingers of gripper h have a contact with an object geom (current contact list)."""
        t = {'L': False, 'R': False}
        for c in self.d.contact[:self.d.ncon]:
            for s in 'LR':
                fg = self.H[h]['fgeoms'][s]
                if (c.geom1 in fg and c.geom2 in allobj) or (c.geom2 in fg and c.geom1 in allobj): t[s] = True
        return t['L'] and t['R']

    def servo(self, h, q):
        for s in 'LR':
            a = self.H[h]['act'][s]; self.m.actuator_gainprm[a, :3] = (KP_OPEN, 0, 0)
            self.m.actuator_biasprm[a, :3] = (0, -KP_OPEN, -KV_OPEN); self.d.ctrl[a] = q

    def contacts(self):
        mujoco.mj_kinematics(self.m, self.d); mujoco.mj_collision(self.m, self.d)
        return self.d.contact[:self.d.ncon]


# ------------------------------------------------------------------------------------------------------ candidates
def hull_planes(V):
    ch = ConvexHull(V); return ch, ch.equations           # equations: n . x + d <= 0 inside, n outward unit


def ray_exit(p, a, planes_list, tol=2e-4):
    """First exit of the ray p + t a (t >= 0) from the union of convex hulls. Returns (t_exit, exit normal) or None."""
    iv = []
    for k, eq in enumerate(planes_list):
        nd = eq[:, :3] @ a; nc = eq[:, :3] @ p + eq[:, 3]
        lo, hi, hin = -np.inf, np.inf, None
        ok = True
        for j in range(len(eq)):
            if abs(nd[j]) < 1e-12:
                if nc[j] > tol: ok = False; break
                continue
            t = -nc[j] / nd[j]
            if nd[j] > 0:
                if t < hi: hi, hin = t, j
            else:
                lo = max(lo, t)
        if ok and hi > lo and hi > 0 and hin is not None:
            iv.append((lo, hi, eq[hin, :3]))
    if not iv: return None
    iv.sort(key=lambda x: x[0])
    cur, n = 0.0, None
    started = False
    for lo, hi, nn in iv:
        if not started:
            if lo <= tol and hi > tol: cur, n, started = hi, nn, True
            continue
        if lo <= cur + tol and hi > cur: cur, n = hi, nn
    return (cur, n) if started else None


def thin_part(ob, n=20000, seed=0, ratio=0.5, step=0.01):
    """F6 H8: generic, object-agnostic part label. n area-weighted surface points of the object's collision hulls are cut
    into `step` slices along the object's first principal axis; a slice is thin when its largest extent across that axis
    is < ratio x the largest slice's. Returns f(c) -> True when the object-frame point c falls in a thin slice (nearest
    populated slice)."""
    rng = np.random.default_rng(seed); tris, area = [], []
    for h in ob['hulls']:
        ch = ConvexHull(h)
        for s in ch.simplices:
            v = ch.points[s]; ar = 0.5 * np.linalg.norm(np.cross(v[1] - v[0], v[2] - v[0]))
            if ar > 1e-10: tris.append(v); area.append(ar)
    area = np.array(area); pick = rng.choice(len(tris), size=n, p=area / area.sum()); r = rng.random((n, 2))
    r[r.sum(1) > 1] = 1 - r[r.sum(1) > 1]
    pts = np.array([tris[i][0] + r[k, 0] * (tris[i][1] - tris[i][0]) + r[k, 1] * (tris[i][2] - tris[i][0]) for k, i in enumerate(pick)])
    mu = pts.mean(0); X = pts - mu; E = np.linalg.svd(X, full_matrices=False)[2]
    t = X @ E[0]; lo = t.min(); k = np.floor((t - lo) / step).astype(int); nb = k.max() + 1
    wid = np.full(nb, np.nan)
    for b in range(nb):
        m = k == b
        if m.sum() >= 3: wid[b] = max(np.ptp(X[m] @ E[1]), np.ptp(X[m] @ E[2]))
    thin = wid < ratio * np.nanmax(wid); pop = np.flatnonzero(~np.isnan(wid))

    def f(c):
        b = int(np.floor(((np.asarray(c) - mu) @ E[0] - lo) / step)); b = pop[np.argmin(np.abs(pop - b))]
        return bool(thin[b])
    f.widths_cm = [None if np.isnan(w) else round(100 * float(w), 1) for w in wid]
    return f


def frame_from(a, dvec):
    y = a / np.linalg.norm(a); z = dvec - y * (dvec @ y); z /= np.linalg.norm(z); x = np.cross(y, z)
    return np.stack([x, y, z], 1)


def candidates(ob, rng, n_samples=800, wmin=0.005, wmax=0.070, exit_deg=25.0, n_dirs=12):
    hulls = ob['hulls']; P = [hull_planes(h) for h in hulls]; planes = [e for _, e in P]
    tris, area, nrm = [], [], []
    for k, (ch, eq) in enumerate(P):
        for s, e in zip(ch.simplices, eq):
            v = ch.points[s]; ar = 0.5 * np.linalg.norm(np.cross(v[1] - v[0], v[2] - v[0]))
            if ar > 1e-10: tris.append((k, v)); area.append(ar); nrm.append(e[:3])
    area = np.array(area); pick = rng.choice(len(tris), size=n_samples, p=area / area.sum())
    out, stats = [], dict(samples=n_samples, inner=0, no_exit=0, width=0, exit_angle=0)
    for i in pick:
        k, v = tris[i]; r1, r2 = rng.random(2)
        if r1 + r2 > 1: r1, r2 = 1 - r1, 1 - r2
        p = v[0] + r1 * (v[1] - v[0]) + r2 * (v[2] - v[0]); n = nrm[i]
        if any(np.max(planes[j][:, :3] @ p + planes[j][:, 3]) < -5e-4 for j in range(len(planes)) if j != k):
            stats['inner'] += 1; continue
        a = -n; ex = ray_exit(p + 1e-5 * a, a, planes)
        if ex is None: stats['no_exit'] += 1; continue
        w, ne = ex
        if not (wmin <= w <= wmax): stats['width'] += 1; continue
        if np.degrees(np.arccos(np.clip(ne @ a, -1, 1))) > exit_deg: stats['exit_angle'] += 1; continue
        c = p + a * w / 2
        u = np.cross(a, [1.0, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1.0, 0]); u /= np.linalg.norm(u); vv = np.cross(a, u)
        for th in np.arange(n_dirs) * 2 * np.pi / n_dirs:
            dvec = np.cos(th) * u + np.sin(th) * vv
            out.append(dict(c=c, a=a, d=dvec, w=float(w), R=frame_from(a, dvec)))
    stats['poses'] = len(out)
    return out, stats


# ------------------------------------------------------------------------------------------------------------- LP
def pyramid(n):
    t1 = np.cross(n, [1.0, 0, 0]) if abs(n[0]) < 0.9 else np.cross(n, [0, 1.0, 0]); t1 /= np.linalg.norm(t1); t2 = np.cross(n, t1)
    return np.stack([n + MU * t1, n - MU * t1, n + MU * t2, n - MU * t2])


def fmin_lp(con, com, s_dir, Ws, mu_t=0.0):
    """con: list of (finger 'L'/'R', point_obj, normal_obj into the object). Smallest per-finger actuator force F such
    that the contact forces equal W on every frame (torque about the COM zero). The fingers are coupled (amendment 2):
    the two fingers' contact forces along their closing directions sum to 2F. Both fingers must touch. Returns F or inf."""
    if not con or {c[0] for c in con} != {'L', 'R'}: return float('inf')
    E = np.concatenate([pyramid(n) for _, _, n in con])                                # (4nc, 3)
    Rr = np.concatenate([np.repeat((p - com)[None], 4, 0) for _, p, _ in con])
    Tq = np.cross(Rr, E)
    fing = np.concatenate([[f] * 4 for f, _, _ in con])
    if mu_t > 0:              # F2 (T1): two torsional edges per contact, normal force with a spin torque +-mu_t about n
        Et = np.concatenate([np.stack([n, n]) for _, _, n in con])
        Tt = np.concatenate([np.stack([np.cross(p - com, n) + mu_t * n, np.cross(p - com, n) - mu_t * n]) for _, p, n in con])
        E = np.concatenate([E, Et]); Tq = np.concatenate([Tq, Tt]); fing = np.concatenate([fing, np.concatenate([[f] * 2 for f, _, _ in con])])
    nv = E.shape[0]; nf = len(Ws); N = 1 + nf * nv
    Aeq, beq = [], []
    for i, W in enumerate(Ws):
        o = 1 + i * nv
        for r in range(3):
            row = np.zeros(N); row[o:o + nv] = E[:, r]; Aeq.append(row); beq.append(W[r])
        for r in range(3):
            row = np.zeros(N); row[o:o + nv] = Tq[:, r]; Aeq.append(row); beq.append(0.0)
        row = np.zeros(N); row[o:o + nv] = np.where(fing == 'L', E @ s_dir['L'], E @ s_dir['R']); row[0] = -2   # amendment 2:
        Aeq.append(row); beq.append(0.0)                                   # coupled fingers, the two squeezes sum to 2F
    c = np.zeros(N); c[0] = 1
    r = linprog(c, A_eq=np.array(Aeq), b_eq=np.array(beq), bounds=[(0, None)] * N, method='highs')
    return float(r.x[0]) if r.status == 0 else float('inf')


PAD_MU_T = 0.005   # F7 H9 soft model: torsion limit per unit normal force (m); (2/3) mu r for a uniform 7.5 mm patch, mu = 1


def pad_contacts(con, s_dir, model):
    """F7 H9 (stepF7_prereg.md): the squeeze's load check with the jaw pushing only along its closing direction.
    MuJoCo's contact normals at the pad edges can point along the pad face (e.g. up, under a pot's rim), which lets the
    LP carry the weight on the pad edge with no squeeze (F6b: every rim pinch had F_min 0).
      patch: every contact point of a pad keeps its position; its normal becomes the pad's closing direction s_dir[s]
             (REACH, Danielczuk et al. ISRR 2019: the jaw pushes along its approach, pressure weighted by n.a; the
             pressure distribution over the patch is left free here, as the simulator's contact solver leaves it).
      soft:  one soft point contact per pad at the centroid of its contact points, normal s_dir[s]; the caller adds the
             torsion limit PAD_MU_T (Dex-Net-style soft-finger point contact)."""
    out = []
    for s in 'LR':
        P = [p for f, p, _ in con if f == s]
        if not P: return []
        if model == 'soft': out.append((s, np.mean(P, 0), s_dir[s]))
        else: out += [(s, p, s_dir[s]) for p in P]
    return out


# ------------------------------------------------------------------------------------------------------- helpers
def quat_wxyz(R):
    q = Rot.from_matrix(R).as_quat(); return np.r_[q[3], q[:3]]


def obj_T(OP, OQ, f, j):
    return OP[f, j], Rot.from_quat(OQ[f, j][[1, 2, 3, 0]]).as_matrix()


def onset(OP, OQ, j):
    R0 = Rot.from_quat(OQ[0, j][[1, 2, 3, 0]])
    for f in range(len(OP)):
        ang = np.degrees((Rot.from_quat(OQ[f, j][[1, 2, 3, 0]]) * R0.inv()).magnitude())
        if np.linalg.norm(OP[f, j] - OP[0, j]) > 0.005 or ang > 3.0: return f
    return None


def human_pair(tg):
    th = [k for k in tg if k.endswith('_thumb')][0]; side = th.split('_')[0]
    vf1 = np.array(tg[th]['point_obj'])
    oth = [tg[f'{side}_{n}'] for n in ('index', 'middle', 'ring', 'pinky') if f'{side}_{n}' in tg]
    w = np.array([t['force_N'] for t in oth]); vf2 = (np.array([t['point_obj'] for t in oth]) * w[:, None]).sum(0) / w.sum()
    idx = np.array(tg[f'{side}_index']['point_obj'])
    return dict(vf1=vf1, vf2=vf2, c=(vf1 + vf2) / 2, a=(vf2 - vf1) / np.linalg.norm(vf2 - vf1), index=idx,
                thumb_force=float(tg[th]['force_N']), sep_mm=float(1000 * np.linalg.norm(vf2 - vf1)))


def dist_D(c, a, hp):
    ang = np.arccos(np.clip(abs(a @ hp['a']), -1, 1)); return float(np.linalg.norm(c - hp['c']) + 0.05 * ang)


def add_auc(sp, sq_wxyz, OP, OQ):
    off = np.einsum('fij,vj->fvi', Rot.from_quat(sq_wxyz[:, [1, 2, 3, 0]]).as_matrix() - Rot.from_quat(OQ[:, [1, 2, 3, 0]]).as_matrix(), PTS) + (sp - OP)[:, None]
    add = np.linalg.norm(off, axis=-1).mean(-1)
    return float(np.trapezoid([np.mean(add < x) for x in THR], x=AX)), add


# --------------------------------------------------------------------------------------------------------- main
def main():
    p = argparse.ArgumentParser()
    p.add_argument('--scene', required=True); p.add_argument('--ref', required=True); p.add_argument('--gl', required=True)
    p.add_argument('--pm', required=True); p.add_argument('--hand_dir', required=True); p.add_argument('--out', required=True)
    p.add_argument('--g', type=int, nargs='+', required=True, help='pre-registered grasp frame per hold (onset - 1)')
    p.add_argument('--dt', type=float, default=SUBSTEP_DT_FC); p.add_argument('--samples', type=int, default=800)
    p.add_argument('--copies', type=int, default=8); p.add_argument('--floor_only', action='store_true')
    p.add_argument('--arms', default='G0,G1,G2')
    # F2 factors (stepF2_prereg.md): T torsional pads, S settled-contact selection, C closed loop on the object pose
    p.add_argument('--torsion', action='store_true'); p.add_argument('--settle', action='store_true')
    p.add_argument('--loop', action='store_true')
    p.add_argument('--F_fixed', type=float, default=None, help='F2 probe: squeeze of every arm fixed to this value (N)')
    p.add_argument('--close_speed', type=float, default=None, help='F4 H2: speed-limited close (m/s per finger) until both pads touch, then the squeeze')
    p.add_argument('--g3_radius', type=float, default=0.10, help='F4 H3: G3 = min F_min among candidates with D <= this (m)')
    p.add_argument('--grasp_speed', type=float, default=None, help="F5 H2': from g-8 to the hold end, squeeze at F only while both pads "
                   "touch (checked every physics step); otherwise the position target closes at this speed (m/s per finger)")
    p.add_argument('--g4_overlap_mm', type=float, default=2.0, help='F5 H5: G4 = min F_min among candidates overlapping other objects <= this')
    p.add_argument('--path_check', type=float, default=0.0, help='F6 H7: also require the 0.5 mm object / support clearance '
                   'every this many metres along the 10 cm approach line (0 = off)')
    p.add_argument('--reanchor', action='store_true', help="F6 H7': over the approach, carry the plan by the object's simulated "
                   'pose (stands in for perceiving the object before grasping); frozen when the close starts at g-8')
    p.add_argument('--holds', type=int, nargs='+', default=None, help='F3: plan only these grasp-lock phases (indices); --g per selected phase')
    p.add_argument('--squeeze_model', choices=['contact', 'patch', 'soft'], default='contact', help='F7 H9: load check behind '
                   'the squeeze clip(2 F_min, 10, 70): contact = MuJoCo contact normals (as before); patch / soft = pad_contacts(); '
                   'selection is unchanged (it still uses the contact-normal F_min)')
    p.add_argument('--tiebreak', choices=['D', 'com'], default='com', help='F8 T1 (default com since F8a, 2026-12-06; D reproduces F1-F7): among candidates with equal F_min, G2 / G3 / G4 / G5 '
                   'take the nearest the human pair (D; candidate order without a pair) or the nearest the object COM (com: '
                   'grasp centre to COM distance, Roa & Suarez 2015 Q_DCC)')
    p.add_argument('--cand_arms', default=None, help='F8 census: comma-separated kept-candidate indices (as in cands_h0.json); '
                   'each becomes an arm C<i> (one hold per run)')
    p.add_argument('--no_pair', action='store_true', help='F8: ignore the human pair (as a hold without thumb + index targets)')
    p.add_argument('--dump_cands', action='store_true', help='F8 diagnostic: write cands_h<h>.json (per kept candidate: scalars only, '
                   'F_min, F_min_q, width, approach_up, thin, D, other-object overlap; which arm picked it)')
    p.add_argument('--select_only', action='store_true', help='F8 diagnostic: stop after selection (no rollouts)')
    p.add_argument('--dump_contacts', action='store_true', help='F7 diagnostic: write contacts.json (per selected arm: each jaw '
                   'contact at the closed width, its normal against the closing direction, its place on the pad)')
    a = p.parse_args(); t_start = time.time(); os.makedirs(a.out, exist_ok=True)
    S = load_scene(a.scene)
    t = pq.read_table(a.ref); names = t.column('object_body_names')[0].as_py()
    T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
    WP = {s: np.array(t.column(f'robot_{s}_wrist_position')[0].as_py(), float).reshape(T, 3) for s in ('left', 'right')}
    GL = json.load(open(a.gl)); PM = json.load(open(a.pm))
    phases = GL['phases'] if a.holds is None else [GL['phases'][i] for i in a.holds]; assert len(phases) == len(a.g)
    assert not (a.close_speed and a.grasp_speed), 'F4 --close_speed and F5 --grasp_speed are alternatives'
    assert not (a.reanchor and a.loop), 'F6 --reanchor and F2 --loop are alternatives'
    assert not (a.settle and a.squeeze_model != 'contact'), 'F7 --squeeze_model applies to the unsettled LP only'
    pose0 = {o: (OP[0, names.index(o)], OQ[0, names.index(o)]) for o in S['objects']}
    nsub = int(round(1.0 / FPS / a.dt))
    out = dict(args=vars(a), T=T, substeps=nsub, objects=names, holds=[], floor=None)
    MU_T = 0.005 if a.torsion else 0.0                     # the scene's torsional coefficient (m); used by the S1 LP only

    def rollout(sim, plans):
        """plans: {h: dict(grasp=(p_obj, R_obj) or None ...)}; returns per-frame object poses and gripper q."""
        sim.reset(pose0)
        for h in sim.hands:
            if h not in plans: sim.park(h)
        sched = {h: schedule(pl) for h, pl in plans.items()}
        for h, sc in sched.items():
            p0, q0 = sc['pose'](0); sim.set_hand(h, p0, q0, sc['q_open']); sim.servo(h, sc['q_open'])
        mujoco.mj_forward(sim.m, sim.d)
        SP = np.zeros((T, len(names), 3)); SQ = np.zeros((T, len(names), 4)); JQ = np.zeros((T, len(plans), 2)); HE = np.zeros((T, len(plans)))
        NC = np.zeros((T, len(plans), 2)); SPR = np.zeros((T, len(plans), 2))   # logging only: jaw-object contacts per finger, spread (m)
        allobj = set().union(*sim.obj_geoms.values()) if sim.obj_geoms else set()
        mode = {h: None for h in plans}
        tgt = {h: sc['pose'](0) for h, sc in sched.items()}            # mocap target at the start of frame f
        CL = np.zeros((T, len(plans), 3))                                # F2 C1 log: active, correction cm, deg
        for f in range(T):
            for j, o in enumerate(names):
                b = sim.obj_b[o]; SP[f, j] = sim.d.xpos[b]; SQ[f, j] = sim.d.xquat[b]
            for i, h in enumerate(plans):
                JQ[f, i] = [sim.d.qpos[sim.H[h]['jq'][s]] for s in 'LR']
                HE[f, i] = np.linalg.norm(sim.d.xpos[sim.H[h]['b']['hand']] - sim.d.mocap_pos[sim.H[h]['mocap']])
                for k_, s_ in enumerate('LR'):
                    fg_ = sim.H[h]['fgeoms'][s_]
                    P_ = np.array([c.pos for c in sim.d.contact[:sim.d.ncon] if (c.geom1 in fg_ and c.geom2 in allobj) or (c.geom2 in fg_ and c.geom1 in allobj)])
                    NC[f, i, k_] = len(P_)
                    SPR[f, i, k_] = float(np.max(np.linalg.norm(P_[:, None] - P_[None], axis=-1))) if len(P_) > 1 else 0.0
            if f == T - 1: break
            for h, sc in sched.items():
                kind, val = sc['finger'](f); sc['vc'] = False; sc['gs'] = None
                if a.grasp_speed and kind == 'motor':                            # F5 H2': gated per physics step below
                    sc['gs'] = val; mode[h] = 'gated'; continue
                sc['qg'] = None
                if a.close_speed and kind == 'motor' and not sc.get('touched'):   # F4 H2: close at a capped speed
                    i_ = list(plans).index(h)                                     # until both pads touch the object,
                    if NC[f, i_, 0] > 0 and NC[f, i_, 1] > 0: sc['touched'] = True   # then the scheduled squeeze
                    else:
                        if 'qv' not in sc: sc['qv'] = float(np.mean([sim.d.qpos[sim.H[h]['jq'][s]] for s in 'LR']))
                        sc['vc'] = True; mode[h] = 'vclose'; continue
                if kind == 'motor': sim.motor(h, val)
                else:
                    if kind == 'open_ramp':                   # ramp from the q held at the end of the hold to open
                        if mode[h] != 'open_ramp': sc['q_rel'] = float(np.mean([sim.d.qpos[sim.H[h]['jq'][s]] for s in 'LR']))
                        val = sc['q_rel'] + val * (sc['q_open'] - sc['q_rel'])
                    sim.servo(h, val)
                mode[h] = kind
            nxt = {}
            for i, (h, sc) in enumerate(sched.items()):
                Pp, qp = sc['pose'](f + 1); pl = plans[h]
                if a.reanchor:                       # F6 H7': look, then move. Over the approach (g-28 .. g-8) the plan is
                    g_ = pl['g']                     # carried by D = T_sim(object, now) T_ref(object, g)^-1, frozen at g-8
                    if max(0, g_ - 28) <= f + 1 <= g_ - 8:
                        b_ = sim.obj_b[names[pl['j']]]; pO_, RO_ = obj_T(OP, OQ, g_, pl['j'])
                        Rd = sim.d.xmat[b_].reshape(3, 3) @ RO_.T; sc['delta'] = (Rd, sim.d.xpos[b_] - Rd @ pO_)
                    if sc.get('delta') is not None:
                        Rd, td = sc['delta']; Pp = Rd @ Pp + td
                        qp = quat_wxyz(Rd @ Rot.from_quat(qp[[1, 2, 3, 0]]).as_matrix())
                if not pl.get('loop'): nxt[h] = (Pp, qp); continue
                jaw = 2 * float(np.mean([sim.d.qpos[sim.H[h]['jq'][s]] for s in 'LR']))
                Rp = Rot.from_quat(qp[[1, 2, 3, 0]]).as_matrix()
                if pl['g'] <= f + 1 <= pl['end'] and jaw > 0.001:          # closed loop while the jaws hold something
                    bo = sim.obj_b[names[pl['j']]]; po = sim.d.xpos[bo]; Ro = sim.d.xmat[bo].reshape(3, 3)
                    bh = sim.H[h]['b']['hand']; ph = sim.d.xpos[bh]; Rh = sim.d.xmat[bh].reshape(3, 3)
                    pr, Rr = obj_T(OP, OQ, f + 1, pl['j'])
                    dp = pr + Rr @ (Ro.T @ (ph - po)) - Pp; nd = np.linalg.norm(dp)
                    if nd > 0.05: dp *= 0.05 / nd
                    dr = Rot.from_matrix(Rr @ Ro.T @ Rh @ Rp.T).as_rotvec(); na = np.linalg.norm(dr)
                    if na > np.radians(30): dr *= np.radians(30) / na
                    sc['last'] = (dp, dr); CL[f + 1, i] = (1, 100 * np.linalg.norm(dp), np.degrees(np.linalg.norm(dr)))
                elif f + 1 > pl['end'] and sc.get('last') is not None: dp, dr = sc['last']   # keep the last offset after the hold
                else: nxt[h] = (Pp, qp); continue
                nxt[h] = (Pp + dp, quat_wxyz(Rot.from_rotvec(dr).as_matrix() @ Rp))
            for k in range(nsub):
                s = (k + 1) / nsub
                for h, sc in sched.items():
                    if sc.get('vc'):                                        # F4 H2: the servo target closes at close_speed
                        sc['qv'] = max(0.0, sc['qv'] - a.close_speed * sim.m.opt.timestep); sim.servo(h, sc['qv'])
                    if sc.get('gs') is not None:                            # F5 H2': squeeze only while both pads touch;
                        if sim.both_touch(h, allobj): sim.motor(h, sc['gs']); sc['qg'] = None
                        else:                                               # else close from here at grasp_speed
                            if sc.get('qg') is None: sc['qg'] = float(np.mean([sim.d.qpos[sim.H[h]['jq'][s_]] for s_ in 'LR']))
                            sc['qg'] = max(0.0, sc['qg'] - a.grasp_speed * sim.m.opt.timestep); sim.servo(h, sc['qg'])
                    pa, qa_ = tgt[h]; pb, qb = nxt[h]
                    sim.d.mocap_pos[sim.H[h]['mocap']] = (1 - s) * pa + s * pb
                    sim.d.mocap_quat[sim.H[h]['mocap']] = slerp(qa_, qb, s)
                mujoco.mj_step(sim.m, sim.d)
            tgt = nxt
        rollout.log = (NC, SPR, CL)
        return SP, SQ, JQ, HE

    def slerp(q0, q1, s):
        if np.dot(q0, q1) < 0: q1 = -q1
        r = Slerp([0, 1], Rot.from_quat([q0[[1, 2, 3, 0]], q1[[1, 2, 3, 0]]]))(s).as_quat(); return np.r_[r[3], r[:3]]

    def schedule(pl):
        g, end, j = pl['g'], pl['end'], pl['j']; pg, Rg = pl['grasp']              # grasp pose in the object frame
        dvec = Rg[:, 2]
        pO, RO = obj_T(OP, OQ, g, j)
        grasp_w = (pO + RO @ pg, RO @ Rg); back = lambda P, R, dist: (P - dist * (R[:, 2]), R)
        pre_w = back(*grasp_w, 0.10)
        a0, a1 = max(0, g - 28), g - 8
        end_w = (OP[end, j] + obj_T(OP, OQ, end, j)[1] @ pg, obj_T(OP, OQ, end, j)[1] @ Rg)

        def pose(f):
            if f <= a0: P, R = pre_w
            elif f <= a1:
                s = (f - a0) / max(1, a1 - a0); P, R = (1 - s) * pre_w[0] + s * grasp_w[0], grasp_w[1]
            elif f < g: P, R = grasp_w
            elif f <= end:
                po, Ro = obj_T(OP, OQ, f, j); P, R = po + Ro @ pg, Ro @ Rg
            elif f <= end + 8: P, R = end_w
            elif f <= end + 28:
                s = (f - end - 8) / 20; P, R = end_w[0] - s * 0.10 * end_w[1][:, 2], end_w[1]
            else: P, R = end_w[0] - 0.10 * end_w[1][:, 2], end_w[1]
            return np.asarray(P, float), quat_wxyz(R)

        def finger(f):
            if f < g - 8: return 'servo', pl['q_open']
            if f < g: return 'motor', pl['F'] * (f - (g - 8)) / 8.0
            if f <= end: return 'motor', pl['F']
            if f <= end + 8: return 'open_ramp', (f - end) / 8.0
            return 'servo', pl['q_open']
        return dict(pose=pose, finger=finger, q_open=pl['q_open'], last=None)

    def score(SP, SQ):
        per = {}
        for j, o in enumerate(names):
            auc, add = add_auc(SP[:, j], SQ[:, j], OP[:, j], OQ[:, j]); per[o] = (auc, add)
        return float(np.mean([v[0] for v in per.values()])), per

    # ---------------------------------------------------------------------------------------------- H-F0: floor
    sim0 = Sim(S, [], a.hand_dir, a.dt, pose0)
    SP, SQ, _, _ = rollout(sim0, {}); fl, per = score(SP, SQ)
    out['floor'] = dict(auc=round(fl, 4), per_object={o: round(v[0], 4) for o, v in per.items()},
                        max_drift_cm={o: round(100 * float(np.linalg.norm(SP[:, j] - SP[0, j], axis=1).max()), 2) for j, o in enumerate(names)},
                        settle_dz_mm={o: round(1000 * float(SP[-1, j, 2] - OP[0, j, 2]), 2) for j, o in enumerate(names)})
    print('FLOOR', json.dumps(out['floor']), f'{time.time() - t_start:.0f}s', flush=True)
    if a.floor_only:
        json.dump(out, open(f'{a.out}/scores.json', 'w'), indent=1); return

    # ----------------------------------------------------------------------------------------- selection per hold
    hands = list(range(len(phases)))
    sim = Sim(S, hands, a.hand_dir, a.dt, pose0, torsion=a.torsion)
    rng = np.random.default_rng(0); sel = {}
    for h, ph in enumerate(phases):
        o = ph['object']; j = names.index(o); g = a.g[h]; ob = S['objects'][o]
        on = onset(OP, OQ, j); end = min(int(ph['end']), T - 1); h0 = int(ph['hold_from'])
        pmo = [x for x in PM['holds'] if x['object'] == o]                # F3: an object can have several holds
        try:                                                              # F5: a hold without a thumb + index target
            pm = ([x for x in pmo if int(x['hold'][0]) == int(ph['hold_from'])] or pmo)[0]; hp = human_pair(pm['targets'])
        except (IndexError, KeyError): hp = None                         # has no human pair: only G2 and G4 exist
        if a.no_pair: hp = None                                           # F8: the no-pair condition
        side = ph['hand']
        # load on lifted frames (as load_grasp.py / CPU3)
        from scipy.signal import savgol_filter
        acc = savgol_filter(OP[:, j], 9, 2, deriv=2, axis=0) * FPS ** 2
        z0 = np.median(OP[max(0, h0):max(0, h0) + 10, j, 2]); lifted = [f for f in range(h0, end + 1) if OP[f, j, 2] >= z0 + 0.02]
        if not lifted: lifted = list(range(h0, end + 1))
        LF = [lifted[i] for i in np.linspace(0, len(lifted) - 1, min(12, len(lifted))).astype(int)]
        Ws = [ob['mass'] * Rot.from_quat(OQ[f, j][[1, 2, 3, 0]]).inv().apply(acc[f] - GRAV) for f in LF]
        pO, RO = obj_T(OP, OQ, g, j)
        other = [x for x in hands if x != h]

        def place(cand, q):
            sim.reset({**pose0, o: (pO, OQ[g, j])})
            for x in other: sim.park(x)
            P = pO + RO @ (cand['c'] - TCP * cand['R'][:, 2]); R = RO @ cand['R']
            sim.set_hand(h, P, quat_wxyz(R), q)
            return P, R

        def pen(cand, q, back=0.0):
            c2 = dict(cand); c2['c'] = cand['c'] - back * cand['R'][:, 2]
            place(c2, q); worst, worst_other = 0.0, 0.0
            for c in sim.contacts():
                g1, g2 = c.geom1, c.geom2
                if (g1 in sim.H[h]['geoms']) == (g2 in sim.H[h]['geoms']): continue
                og = g2 if g1 in sim.H[h]['geoms'] else g1
                if og in sim.obj_geoms[o] or og in sim.static_geoms: worst = min(worst, c.dist)
                else: worst_other = min(worst_other, c.dist)
            return -worst, -worst_other

        def jaw_contacts(cand):
            q = max(0.0, (cand['w'] - 0.002) / 2); place(cand, q); con = []
            for c in sim.contacts():
                for s in 'LR':
                    fg = sim.H[h]['fgeoms'][s]
                    if c.geom1 in fg and c.geom2 in sim.obj_geoms[o]: nw = c.frame[:3]
                    elif c.geom2 in fg and c.geom1 in sim.obj_geoms[o]: nw = -c.frame[:3]
                    else: continue
                    con.append((s, RO.T @ (c.pos - pO), RO.T @ nw))
            return con

        s_dir = lambda cand: {'L': -cand['a'], 'R': cand['a']}       # finger L sits on +y = +a side, closes toward -a

        def settle(cand, F_test=20.0):
            """F2 S1: close the jaws with F_test on the free object at our reference pose at g; contacts after 0.5 s."""
            sim.reset({**pose0, o: (pO, OQ[g, j])})
            for x in other: sim.park(x)
            P = pO + RO @ (cand['c'] - TCP * cand['R'][:, 2]); R = RO @ cand['R']
            sim.set_hand(h, P, quat_wxyz(R), cand['q_open']); sim.servo(h, cand['q_open'])
            n, nr = int(round(0.5 / a.dt)), max(1, int(round(0.1 / a.dt)))
            for k in range(n):
                sim.motor(h, F_test * min(1.0, (k + 1) / nr)); mujoco.mj_step(sim.m, sim.d)
            b = sim.obj_b[o]; po = sim.d.xpos[b].copy(); Ro = sim.d.xmat[b].reshape(3, 3).copy(); con = []
            for c in sim.d.contact[:sim.d.ncon]:
                if c.dist >= 5e-4: continue
                for s_ in 'LR':
                    fg_ = sim.H[h]['fgeoms'][s_]
                    if c.geom1 in fg_ and c.geom2 in sim.obj_geoms[o]: nw = c.frame[:3]
                    elif c.geom2 in fg_ and c.geom1 in sim.obj_geoms[o]: nw = -c.frame[:3]
                    else: continue
                    con.append((s_, Ro.T @ (c.pos - po), Ro.T @ nw))
            ah = Ro.T @ sim.d.xmat[sim.H[h]['b']['hand']].reshape(3, 3)[:, 1]
            jaw = 2000 * float(np.mean([sim.d.qpos[sim.H[h]['jq'][s]] for s in 'LR']))
            return con, {'L': -ah, 'R': ah}, 1000 * float(np.linalg.norm(po - pO)), jaw
        C, cst = candidates(ob, rng, a.samples)
        kept = []
        for cand in C:
            q_open = min(QMAX, (cand['w'] + 0.010) / 2)
            pg, po = pen(cand, q_open)
            if pg > 5e-4: continue
            pp, _ = pen(cand, q_open, back=0.10)
            if pp > 5e-4: continue
            if a.path_check > 0 and any(pen(cand, q_open, back=b)[0] > 5e-4 for b in np.arange(a.path_check, 0.10 - 1e-9, a.path_check)):
                cst['path_rejected'] = cst.get('path_rejected', 0) + 1; continue   # F6 H7: the approach line hits the object
            cand['q_open'] = q_open; cand['pen_other_mm'] = 1000 * po; kept.append(cand)
        for cand in kept:
            cand['D'] = dist_D(cand['c'], cand['a'], hp) if hp is not None else 0.0
            cand['dcom'] = float(np.linalg.norm(cand['c'] - ob['com']))  # F8 T1: grasp centre to COM (object frame)
            cand['tb'] = cand['D'] if a.tiebreak == 'D' else cand['dcom']
            con_, sd_ = jaw_contacts(cand), s_dir(cand)
            cand['Fmin'] = fmin_lp(con_, ob['com'], sd_, Ws)
            if a.squeeze_model != 'contact':                          # F7 H9: the squeeze's load check
                cand['Fmin_q'] = fmin_lp(pad_contacts(con_, sd_, a.squeeze_model), ob['com'], sd_, Ws,
                                         PAD_MU_T if a.squeeze_model == 'soft' else 0.0)
        cst['kept'] = len(kept); cst['load_feasible'] = int(sum(np.isfinite(c['Fmin']) for c in kept))
        cst['Fmin_le_35'] = int(sum(c['Fmin'] <= 35 for c in kept))
        if a.squeeze_model != 'contact':
            cst['Fmin_q_feasible'] = int(sum(np.isfinite(c['Fmin_q']) for c in kept))
            cst['Fmin_q_le_35'] = int(sum(c['Fmin_q'] <= 35 for c in kept))
        if a.settle:
            for cand in kept:
                con, sd, mv, jw = settle(cand)
                cand['Fmin_s'] = fmin_lp(con, ob['com'], sd, Ws, MU_T); cand['nc_s'] = [sum(x[0] == s_ for x in con) for s_ in 'LR']
                cand['moved_mm'] = mv; cand['jaw_s_mm'] = jw
            cst['settled_feasible'] = int(sum(np.isfinite(c['Fmin_s']) for c in kept))
            cst['settled_Fmin_le_35'] = int(sum(c['Fmin_s'] <= 35 for c in kept))
            cst['settled_contacts_median_LR'] = [float(np.median([c['nc_s'][k] for c in kept])) for k in (0, 1)] if kept else None
        arms = {}
        if hp is not None:
            # G0: thumb-index midpoint, axis along them, approach from our reference wrist at g
            th = hp['vf1']; ix = hp['index']; a0 = (ix - th) / np.linalg.norm(ix - th); c0 = (th + ix) / 2
            wr = RO.T @ (WP[side][g] - pO); dv = c0 - wr
            R0 = frame_from(a0, dv); w0 = float(np.linalg.norm(ix - th))
            G0 = dict(c=c0, a=a0, d=R0[:, 2], w=w0, R=R0, q_open=min(QMAX, (w0 + 0.010) / 2))
            G0['D'] = dist_D(c0, a0, hp); G0['Fmin'] = fmin_lp(jaw_contacts(G0), ob['com'], s_dir(G0), Ws)
            G0['pen_mm'], G0['pen_other_mm'] = [1000 * x for x in pen(G0, G0['q_open'])]
            G0['pen_pre_mm'] = 1000 * pen(G0, G0['q_open'], back=0.10)[0]
            arms['G0'] = G0
        FK = 'Fmin_s' if a.settle else 'Fmin'                       # F2 S1: select on the settled-contact LP
        f1 = [c for c in kept if c[FK] <= 35]
        if f1 and hp is not None: arms['G1'] = min(f1, key=lambda c: c['D'])
        fe = [c for c in kept if np.isfinite(c[FK])]
        if fe: arms['G2'] = min(fe, key=lambda c: (round(c[FK], 6), c['tb']))
        fr = [c for c in fe if c['D'] <= a.g3_radius]                # F4 H3: load-aware within a radius of the human pair
        if fr and hp is not None: arms['G3'] = min(fr, key=lambda c: (round(c[FK], 6), c['tb']))
        fo = [c for c in fe if c.get('pen_other_mm', 0.0) <= a.g4_overlap_mm]   # F5 H5: lowest F_min, no other-object overlap
        if fo: arms['G4'] = min(fo, key=lambda c: (round(c[FK], 6), c['tb']))
        thin = thin_part(ob)                                          # F6 H8: G5 body-first
        for c in kept: c['thin'] = thin(c['c'])
        cst['thin_kept'] = int(sum(c['thin'] for c in kept)); cst['slice_widths_cm'] = thin.widths_cm
        g1 = arms.get('G1'); fb = [c for c in fo if not c['thin']]
        if g1 is not None and not g1['thin']: arms['G5'] = g1
        elif fb: arms['G5'] = min(fb, key=lambda c: (round(c[FK], 6), c['tb']))
        elif g1 is not None: arms['G5'] = g1
        elif 'G4' in arms: arms['G5'] = arms['G4']
        if a.cand_arms:                                               # F8 census: roll out these kept candidates
            for i in [int(x) for x in a.cand_arms.split(',')]: arms[f'C{i}'] = kept[i]
        for k, c in arms.items():
            fm = c['Fmin'] if k == 'G0' else c[FK]                    # G0 is unchanged by S
            if a.squeeze_model != 'contact' and k != 'G0': fm = c['Fmin_q']   # F7 H9: squeeze only; the choice is unchanged
            c['F'] = float(np.clip(2 * fm, 10, 70)) if np.isfinite(fm) else 70.0
            if a.F_fixed is not None: c['F'] = float(a.F_fixed)        # F2 probe P1/P2 (twist capacity vs squeeze)
            c['grasp'] = (c['c'] - TCP * c['R'][:, 2], c['R'])
        if a.dump_contacts:                                           # F7 diagnostic (scalars per contact; no hand data)
            dump = {}
            for k, c in arms.items():
                rows = []
                for s_, p_, n_ in jaw_contacts(c):
                    q_ = c['R'].T @ (p_ - c['c'])                         # gripper frame: x across the pad, y = jaw axis, z = approach
                    rows.append(dict(finger=s_, n_dot_close=round(float(n_ @ s_dir(c)[s_]), 3),
                                     n_world_z=round(float((RO @ n_)[2]), 3), pad_x_mm=round(1000 * q_[0], 1),
                                     jaw_y_mm=round(1000 * q_[1], 1), pad_z_mm=round(1000 * q_[2], 1)))
                dump[k] = dict(Fmin=(round(c['Fmin'], 2) if np.isfinite(c['Fmin']) else None), width_mm=round(1000 * c['w'], 1),
                               com_obj_from_grip_mm=[round(1000 * float(x), 1) for x in c['R'].T @ (ob['com'] - c['c'])], contacts=rows)
            json.dump(dump, open(f'{a.out}/contacts_h{h}.json', 'w'), indent=1)
        if a.dump_cands:                                              # F8 diagnostic (scalars per candidate; scratch only)
            fz = lambda x: round(float(x), 3) if np.isfinite(x) else None
            json.dump([dict(i=i, Fmin=fz(c['Fmin']), Fmin_q=fz(c['Fmin_q']) if 'Fmin_q' in c else None, width_mm=round(1000 * c['w'], 1),
                            approach_up=round(float((RO @ c['R'][:, 2]) @ [0, 0, -1]), 3), thin=bool(c.get('thin')),
                            D_cm=round(100 * c['D'], 2), pen_other_mm=round(c.get('pen_other_mm', 0.0), 2),
                            com_dist_mm=round(1000 * float(np.linalg.norm(c['c'] - ob['com'])), 1),
                            arms=[k for k, x in arms.items() if x is c]) for i, c in enumerate(kept)],
                      open(f'{a.out}/cands_h{h}.json', 'w'))
        sel[h] = dict(object=o, j=j, g=g, end=end, hold_from=h0, onset=on, hp=hp, arms=arms, cand_stats=cst, LF=LF)
        
        out['holds'].append(dict(object=o, hand=side, g=g, onset_recomputed=on, hold=[h0, end], load_frames=len(LF),
                                 load_N_max=round(float(max(np.linalg.norm(W) for W in Ws)), 2), cand_stats=cst,
                                 human=(dict(thumb_force_N=hp['thumb_force'], vf_sep_mm=round(hp['sep_mm'], 1)) if hp is not None else None),
                                 arms={k: dict(D_cm=round(100 * c['D'], 2), Fmin_N=(round(c['Fmin'], 2) if np.isfinite(c['Fmin']) else None),
                                               F_N=round(c['F'], 1), width_mm=round(1000 * c['w'], 1),
                                               approach_up=round(float((RO @ c['R'][:, 2]) @ [0, 0, -1]), 3),
                                               pen_other_mm=round(c.get('pen_other_mm', 0.0), 2), thin=c.get('thin'),
                                               **({'Fmin_q_N': (round(c['Fmin_q'], 2) if np.isfinite(c['Fmin_q']) else None)} if 'Fmin_q' in c else {}),
                                               **({'Fmin_settled_N': (round(c['Fmin_s'], 2) if np.isfinite(c['Fmin_s']) else None),
                                                   'settled_contacts_LR': c['nc_s'], 'settle_moved_mm': round(c['moved_mm'], 1),
                                                   'settle_jaw_mm': round(c['jaw_s_mm'], 1)} if 'Fmin_s' in c else {}),
                                               **({'pen_mm': round(c['pen_mm'], 2), 'pen_pre_mm': round(c['pen_pre_mm'], 2)} if k == 'G0' else {}))
                                       for k, c in arms.items()}))
        print('SELECT', json.dumps(out['holds'][-1]), f'{time.time() - t_start:.0f}s', flush=True)
    json.dump({h: dict(object=s['object'], g=s['g'], arms={k: dict(c=c['c'].tolist(), a=c['a'].tolist(), R=c['R'].tolist(), w=c['w'], F=c['F'],
                                                                     q_open=c['q_open']) for k, c in s['arms'].items()})
               for h, s in sel.items()}, open(f'{a.out}/selection.json', 'w'), indent=1)

    if a.select_only:                                                  # F8 diagnostic: no rollouts
        json.dump(out, open(f'{a.out}/scores.json', 'w'), indent=1); return
    # ------------------------------------------------------------------------------------------------ rollouts
    jit = np.random.default_rng(1).normal(size=(len(phases), a.copies - 1, 6)) * 0.005
    out['arms'] = {}
    for arm in a.arms.split(','):
        if not all(arm in sel[h]['arms'] for h in hands):
            out['arms'][arm] = dict(missing=[sel[h]['object'] for h in hands if arm not in sel[h]['arms']]); continue
        res = {}
        base = {h: dict(g=sel[h]['g'], end=sel[h]['end'], j=sel[h]['j'], grasp=sel[h]['arms'][arm]['grasp'],
                        q_open=sel[h]['arms'][arm]['q_open'], F=sel[h]['arms'][arm]['F'], loop=a.loop) for h in hands}
        cache_exact = None
        for h in hands:
            j = sel[h]['j']; h0, end = sel[h]['hold_from'], sel[h]['end']
            rr = 100 * (OP[h0:end + 1, j, 2] - OP[0, j, 2]).max()
            copies = []
            for c in range(a.copies):
                plans = {x: dict(base[x]) for x in hands}
                if c > 0:
                    pg, Rg = base[h]['grasp']; dp, dr = jit[h, c - 1, :3], jit[h, c - 1, 3:]
                    plans[h]['grasp'] = (pg + dp, Rot.from_rotvec(dr).as_matrix() @ Rg)
                if c == 0 and cache_exact is not None: SP, SQ, JQ, HE, rollout.log = cache_exact
                else: SP, SQ, JQ, HE = rollout(sim, plans)
                if c == 0: cache_exact = (SP, SQ, JQ, HE, rollout.log)
                sc, per = score(SP, SQ); add = per[sel[h]['object']][1]
                rise = 100 * float((SP[h0:end + 1, j, 2] - SP[0, j, 2]).max())
                hmed = 100 * float(np.median(add[h0:end + 1]))
                copies.append(dict(auc=round(sc, 4), per_object={o: round(v[0], 4) for o, v in per.items()}, rise_cm=round(rise, 1),
                                   hold_add_median_cm=round(hmed, 1), lift=bool(rise >= 0.5 * rr), on_path=bool(rise >= 0.5 * rr and hmed <= 5.0),
                                   jaw_mm_at_mid=round(2000 * float(JQ[(h0 + end) // 2, h].mean()), 1),
                                   hand_track_err_mm_max=round(1000 * float(HE[sel[h]['g']:end + 1, h].max()), 1),
                                   **({'loop_frames': int(rollout.log[2][:, h, 0].sum()),
                                       'loop_corr_cm_median': round(float(np.median(rollout.log[2][rollout.log[2][:, h, 0] > 0, h, 1])), 1) if rollout.log[2][:, h, 0].any() else None,
                                       'loop_corr_deg_median': round(float(np.median(rollout.log[2][rollout.log[2][:, h, 0] > 0, h, 2])), 1) if rollout.log[2][:, h, 0].any() else None}
                                      if a.loop else {})))
                if c == 0:
                    np.savez_compressed(f'{a.out}/trace_{arm}.npz', SP=SP, SQ=SQ, JQ=JQ, HE=HE, NC=rollout.log[0], SPR=rollout.log[1], CL=rollout.log[2])
            v = np.array([x['auc'] for x in copies])
            res[sel[h]['object']] = dict(mean=round(float(v.mean()), 4), worst2=round(float(np.sort(v)[:2].mean()), 4), exact=copies[0]['auc'],
                                         lift=int(sum(x['lift'] for x in copies)), on_path=int(sum(x['on_path'] for x in copies)),
                                         ref_rise_cm=round(float(rr), 1), copies=copies)
            print('ROLL', arm, sel[h]['object'], json.dumps({k: v for k, v in res[sel[h]['object']].items() if k != 'copies'}),
                  f'{time.time() - t_start:.0f}s', flush=True)
        out['arms'][arm] = res
    out['seconds'] = round(time.time() - t_start, 1)
    json.dump(out, open(f'{a.out}/scores.json', 'w'), indent=1)
    print('DONE', out['seconds'], flush=True)


if __name__ == '__main__':
    main()
