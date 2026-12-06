"""Scene consistency of a reference's starting poses (F8b; owner 2026-12-06: "the input fixes"). GT-free: our reference
and our scene export only.
Problem (F6c / F8b diagnostics): in the no-gripper floor run some objects do not stay where our reference puts them at
frame 0, so the gripper closes on a pose the simulated object has left:
  - tilted rest poses: the object stands on an edge with its COM outside the support polygon and topples (public ep 11
    beige cup, ep 21 pitcher: COM 32 mm outside; the pitcher rolls off the table);
  - interpenetration: a lid 17-21 mm inside its pot (ep 0, ep 2), a pot 23 mm inside the rack (ep 26); they pop apart;
  - floating: racks about 1 cm above the table (ep 12, 13, 27).
Plain settling under gravity is not a fix for the first two: it turns a tilt error into a toppled object.
Rule, frame 0 only. 0. An object that stays within REST_MM and REST_DEG of its reference pose over a 2 s no-gripper
floor run is at rest: it is kept exactly (it still counts as an obstacle). The others, in order of their lowest point
(then COM height):
  1. STABLE-POSE SNAP: an object whose lowest point is within NEAR of the table top and whose COM lies less than
     MARGIN_MIN inside its support polygon (points within BAND of the lowest point) is turned to the nearest stable
     resting pose of its convex hull (trimesh compute_stable_poses: quasi-static rest poses on a plane), by the
     smallest rotation about its COM that takes its current down direction to that pose's, if that rotation is at most
     SNAP_MAX_DEG; then placed on the table top. (Stable poses as in Dex-Net's object model; Goldberg et al. 1999.)
  2. INTERPENETRATION: against the table and the objects already placed, if the object penetrates by more than PEN_TOL,
     the smaller of two moves that clears it, at most PEN_MAX and keeping its COM over the table: straight up (a lid sits
     on its pot) or horizontally away from the other object's COM. If neither works, the pose is kept and reported.
  3. FLOATING: if its lowest point is more than GAP_TOL above everything below it and at most DROP_MAX, drop it
     vertically to contact. Larger gaps are reported, not changed (a tracking error, not a placement error).
  4. PHYSICS SETTLE (geometry first, then physics, as physics-consistent real-to-sim scene construction does, e.g.
     arXiv 2602.12633): all objects free for SETTLE_S; an object takes its settled pose only if it moved at most
     SETTLE_MM and SETTLE_DEG from its projected pose.
The correction of each object is a constant rigid transform in its body frame, delta = T_ref(0)^-1 T_new(0), applied to
every frame (a registration bias of the track). Objects with no change are untouched.
Writes the corrected reference (same schema) and a report; checks the floor run (no gripper, 2 s) before and after.
Usage: scene_consistency.py SCENE.npz REF.parquet OUT.parquet REPORT.json --hand_dir DIR
"""
import argparse, json, sys, os
import numpy as np
import mujoco
import pyarrow as pa
import pyarrow.parquet as pq
import trimesh
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import franka_grasp as fg

NEAR, BAND, MARGIN_MIN, SNAP_MAX_DEG = 0.005, 0.002, 0.005, 30.0
PEN_TOL, GAP_TOL, DROP_MAX, CLEAR = 0.0005, 0.002, 0.030, 0.0005
SETTLE_S, SETTLE_MM, SETTLE_DEG = 1.0, 15.0, 10.0
PEN_MAX = 0.030
REST_MM, REST_DEG = 5.0, 3.0


def wxyz_to_R(q): return Rot.from_quat(np.asarray(q)[[1, 2, 3, 0]]).as_matrix()
def R_to_wxyz(R): x = Rot.from_matrix(R).as_quat(); return np.array([x[3], x[0], x[1], x[2]])


def margin(W, com):
    P = W[W[:, 2] <= W[:, 2].min() + BAND][:, :2]
    if len(P) < 3: return -1.0
    try: H = ConvexHull(P)
    except Exception: return -1.0
    return float(min(-(e[:2] @ com[:2] + e[2]) for e in H.equations))


def main():
    p = argparse.ArgumentParser(); p.add_argument('scene'); p.add_argument('ref'); p.add_argument('out'); p.add_argument('report')
    p.add_argument('--hand_dir', required=True); a = p.parse_args()
    S = fg.load_scene(a.scene); t = pq.read_table(a.ref); names = t.column('object_body_names')[0].as_py()
    T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
    tops = [s['pos'][2] + s['scale'][1] for s in S['support']]; top = max(tops)
    sup = S['support'][int(np.argmax(tops))]
    V = {o: np.concatenate(S['objects'][o]['hulls']) for o in S['objects']}
    com_b = {o: S['objects'][o]['com'] for o in S['objects']}
    pose = {o: (OP[0, names.index(o)].copy(), wxyz_to_R(OQ[0, names.index(o)])) for o in S['objects']}
    world = lambda o: pose[o][1] @ V[o].T + pose[o][0][:, None]
    comw = lambda o: pose[o][1] @ com_b[o] + pose[o][0]
    sim = fg.Sim(S, [], a.hand_dir, 0.002, {o: (pose[o][0], R_to_wxyz(pose[o][1])) for o in S['objects']})
    far = {o: np.array([10.0 * (i + 1), 0.0, 10.0]) for i, o in enumerate(S['objects'])}

    def place_all(done):
        for o in S['objects']:
            q = sim.obj_q[o]
            sim.d.qpos[q:q + 3] = pose[o][0] if o in done else far[o]; sim.d.qpos[q + 3:q + 7] = R_to_wxyz(pose[o][1])
        mujoco.mj_kinematics(sim.m, sim.d)

    def dist(o, done, dmax=0.05):
        """min signed distance of o's geoms to the static geoms and to the placed objects' geoms, and to whom."""
        place_all(done | {o}); best, who = dmax, None; ft = np.zeros(6)
        others = [(g, 'static') for g in sim.static_geoms] + [(g, x) for x in done if x != o for g in sim.obj_geoms[x]]
        for g1 in sim.obj_geoms[o]:
            for g2, w in others:
                d = mujoco.mj_geomDistance(sim.m, sim.d, g1, g2, dmax, ft)
                if d < best: best, who = d, w
        return best, who

    def floor(OPx, OQx):
        p0 = {o: (OPx[0, names.index(o)], OQx[0, names.index(o)]) for o in S['objects']}
        s2 = fg.Sim(S, [], a.hand_dir, 0.002, p0); s2.reset(p0); out = {}
        for _ in range(1000): mujoco.mj_step(s2.m, s2.d)
        for o in S['objects']:
            b = s2.obj_b[o]; j = names.index(o)
            ang = np.degrees(Rot.from_matrix(wxyz_to_R(OQx[0, j]).T @ s2.d.xmat[b].reshape(3, 3)).magnitude())
            out[o] = dict(drift_mm=round(1000 * float(np.linalg.norm(s2.d.xpos[b] - OPx[0, j])), 1), rot_deg=round(float(ang), 1))
        return out
    rest0 = floor(OP, OQ)                                                 # 0. which objects are not at rest
    order = sorted(S['objects'], key=lambda o: (round(world(o)[2].min(), 3), comw(o)[2]))
    rep = {'top_m': round(top, 4), 'order': order, 'objects': {}}; done = set()
    for o in order:
        r = {}; W = world(o); c = comw(o); zmin = W[2].min(); orig = pose[o]
        r['at_rest'] = bool(rest0[o]['drift_mm'] <= REST_MM and rest0[o]['rot_deg'] <= REST_DEG)
        if r['at_rest']: done.add(o); rep['objects'][o] = r; continue      # at rest: kept exactly, still an obstacle
        inside = np.hypot(*(c[:2] - sup['pos'][:2])) < sup['scale'][0]
        on_table = abs(zmin - top) <= NEAR and inside
        r['on_table'] = bool(on_table); r['margin_mm'] = round(1000 * margin(W.T, c), 1) if on_table else None
        if on_table and margin(W.T, c) < MARGIN_MIN:                      # 1. stable-pose snap
            hull = trimesh.Trimesh(V[o]).convex_hull
            Ts, pr = trimesh.poses.compute_stable_poses(hull, center_mass=com_b[o], sigma=0.0, n_samples=1, threshold=0.0)
            dc = pose[o][1].T @ [0, 0, -1.0]; best = None
            for Tm, pp in zip(Ts, pr):
                ds = Tm[:3, :3].T @ [0, 0, -1.0]; ang = np.degrees(np.arccos(np.clip(ds @ dc, -1, 1)))
                if best is None or ang < best[0]: best = (ang, ds, float(pp))
            r['snap_deg'] = round(best[0], 1); r['snap_pose_prob'] = round(best[2], 3)
            if best[0] <= SNAP_MAX_DEG:
                ax = np.cross(best[1], dc); n = np.linalg.norm(ax)
                Q = Rot.from_rotvec(ax / n * np.radians(best[0])).as_matrix() if n > 1e-9 else np.eye(3)   # body: ds -> dc
                Rn = pose[o][1] @ Q; pn = c - Rn @ com_b[o]                          # keep the COM
                pose[o] = (pn, Rn); pose[o] = (pn + [0, 0, top - world(o)[2].min()], Rn)
                r['snapped'] = True; r['margin_after_mm'] = round(1000 * margin(world(o).T, comw(o)), 1)
            else: r['snapped'] = False
        d, who = dist(o, done); r['d0_mm'] = round(1000 * d, 1); r['d0_with'] = who
        if d < -PEN_TOL:                                                     # 2. interpenetration
            start, opts = pose[o], []
            dirs = [('vertical', None)] + ([('horizontal', who)] if who != 'static' else [])
            for name, w in dirs:
                pose[o] = start; dd, ww, tot = d, who, 0.0
                v0 = np.r_[(comw(o)[:2] - comw(w)[:2]) / (np.linalg.norm(comw(o)[:2] - comw(w)[:2]) + 1e-12), 0.0] if w else np.array([0, 0, 1.0])
                while dd < -PEN_TOL and tot <= PEN_MAX:
                    step = -dd + CLEAR; pose[o] = (pose[o][0] + v0 * step, pose[o][1]); tot += step; dd, ww = dist(o, done)
                c_ = comw(o); on_sup = np.hypot(*(c_[:2] - sup['pos'][:2])) < sup['scale'][0]
                if dd >= -PEN_TOL and tot <= PEN_MAX and on_sup: opts.append((tot, name, pose[o], dd, ww))
            if opts:
                tot, name, pose[o], d, who = min(opts, key=lambda x: x[0]); r['pen_fix'] = name; r['pen_move_mm'] = round(1000 * tot, 1)
            else:
                pose[o] = orig; r['pen_fix'] = 'none (more than PEN_MAX or off the support)'; r['unresolved'] = True
                d, who = dist(o, done)                                       # an object we cannot make consistent is
        if d > GAP_TOL:                                                      # 3. floating
            if d <= DROP_MAX:
                pose[o] = (pose[o][0] - [0, 0, d - CLEAR / 2], pose[o][1]); r['dropped_mm'] = round(1000 * (d - CLEAR / 2), 1)
                d, who = dist(o, done)
            else: r['floating_mm'] = round(1000 * d, 1)
        r['d_final_mm'] = round(1000 * d, 1); done.add(o); rep['objects'][o] = r
    # 4. physics settle (the geometric stages leave small residuals, e.g. a lid tilted on its rim): all objects free for
    # SETTLE_S from the projected poses; an object takes its settled pose if it moved at most SETTLE_MM / SETTLE_DEG,
    # otherwise it keeps its projected pose (reported: the scene is still not at rest there).
    p0 = {o: (pose[o][0], R_to_wxyz(pose[o][1])) for o in S['objects']}
    s3 = fg.Sim(S, [], a.hand_dir, 0.002, p0); s3.reset(p0)
    for _ in range(int(SETTLE_S / 0.002)): mujoco.mj_step(s3.m, s3.d)
    for o in S['objects']:
        b = s3.obj_b[o]; ps, Rs = s3.d.xpos[b].copy(), s3.d.xmat[b].reshape(3, 3).copy()
        mv = 1000 * float(np.linalg.norm(ps - pose[o][0])); ang = float(np.degrees(Rot.from_matrix(pose[o][1].T @ Rs).magnitude()))
        r = rep['objects'][o]; r['settle_mm'] = round(mv, 1); r['settle_deg'] = round(ang, 1)
        r['settle_taken'] = bool(mv <= SETTLE_MM and ang <= SETTLE_DEG and not r.get('unresolved') and not r['at_rest'])
        if r['settle_taken']: pose[o] = (ps, Rs)
    for o in S['objects']:
        r = rep['objects'][o]; j = names.index(o); R0 = wxyz_to_R(OQ[0, j]); p0_ = OP[0, j].copy()
        dR = R0.T @ pose[o][1]; dp = R0.T @ (pose[o][0] - p0_)                     # body-frame delta
        r['delta_mm'] = round(1000 * float(np.linalg.norm(pose[o][0] - p0_)), 1)
        r['delta_deg'] = round(float(np.degrees(Rot.from_matrix(dR).magnitude())), 1)
        r['changed'] = bool(r['delta_mm'] > 0.5 or r['delta_deg'] > 0.5)        # sub-mm / sub-degree settles are noise
        if r['changed']:
            for f in range(T):
                Rf = wxyz_to_R(OQ[f, j]); OP[f, j] = OP[f, j] + Rf @ dp; OQ[f, j] = R_to_wxyz(Rf @ dR)

    OP0 = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ0 = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
    rep['floor_before_2s'] = rest0; rep['floor_after_2s'] = floor(OP, OQ)
    cols = {c: t.column(c) for c in t.column_names}
    cols['object_body_position'] = pa.array([OP.tolist()], type=t.schema.field('object_body_position').type)
    cols['object_body_wxyz'] = pa.array([OQ.tolist()], type=t.schema.field('object_body_wxyz').type)
    pq.write_table(pa.table(cols, schema=t.schema), a.out)
    json.dump(rep, open(a.report, 'w'), indent=1); print(json.dumps(rep))


if __name__ == '__main__':
    main()
