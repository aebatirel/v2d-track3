"""Load-based robot grasp (CPU3, owner 2026-12-05 ~21:24 UTC: "ok try the load-based grasp then"). INFERENCE ONLY: OUR
reference (object trajectory, our reference hand), the simulator's object (mass, COM, collision hulls) and the robot hand
model. No ground truth.

CPU2/CPU2b: placing the robot's fingers where the human's were (location, force, or both) never carried an object. The
grasp that does carry (ep39, October GPU search) holds with the palm plus two fingers, 7-11 cm from the human contacts.
Here the pressure map's LOAD is kept and the contact layout is the robot's own:
  - load per hold: the pressure map's per-frame requirement on our reference trajectory, W_k = m R_k^T (a_k - g) as a
    force through the COM with zero torque about it (pressure_map.py frame_physics), on up to 12 lifted frames of the
    hold (rise >= 2 cm over the median of its first 10 frames, as the pressure map);
  - a candidate grasp = the wrist pose in the object frame at grasp_lock's grasp frame; the fingers start from the
    seed posture opened by 0.3 rad (flexion) and are curled until they touch (wrap_grasp.close_fingers, as grasp lock's
    snap); its contacts = per hand link (finger PP/MP/DP, thumb MC/PP/DP, palm) the closest collision sample within
    4 mm of the object's hulls (grasp_force.find_contacts), with the hull's outward normal;
  - load margin alpha_k = the largest multiple of W_k the contacts can resist (an LP: forces in 8-edge friction
    pyramids at mu 1/sqrt(2), the worst direction of the simulator's mu 1 pyramid; finger joint torques J^T f within
    kp x the room to the joint limit, as grasp_force.ForceDesign; the palm is driven by the wrist, unlimited);
  - score = mean_k min(alpha_k, 2) (2 = October's safety factor; where no multiple is feasible, alpha_k = -(the smallest
    unbalanced part of W_k, force + torque / 5 cm, as a fraction of it), so the search has a slope below 0)
    - 100 x (hand penetration beyond 2 mm, m)
    - 100 x (depth below the support on hold frames near it, m);
  - search: cross-entropy over 6 wrist offsets (3 cm / 0.25 rad initial spread, pop 16, elite 4, 12 generations) from
    each seed: OUR reference hand at the grasp frame (the copied grasp's wrist), and the CPU2 contact-IK wrist
    (--seed_tpl, optional; from the pressure map's contacts). The best score wins.
Writes a grasp_lock --templates JSON (wrist pose, touching finger posture) and a report, including the same score for
any --eval NAME=REF.parquet (its wrist at the hold's middle frame, fingers re-closed the same way): descriptive.
Usage (FlashCHORD venv, FC set): load_grasp.py REF.parquet GRASP_LOCK.json OUT.json [--seed_tpl TPL.json] [--eval N=REF ...]
"""
import argparse, json, os, sys, time

import numpy as np
import pyarrow.parquet as pq
from scipy.optimize import linprog
from scipy.signal import savgol_filter
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contact_retarget as cr  # noqa: E402
import grasp_force as gf  # noqa: E402
import wrap_grasp as wg  # noqa: E402

FPS, GRAV, MU_D = 20.0, np.array([0.0, 0.0, -9.81]), 1.0 / np.sqrt(2)


def flexion_mask(names):
    return np.array([any(k in n for k in ('_FE', '_PIP', '_DIP', '_IP')) for n in names], float)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('ref'); p.add_argument('grasp_lock'); p.add_argument('out')
    p.add_argument('--seed_tpl', default=''); p.add_argument('--eval', nargs='*', default=[])
    p.add_argument('--pop', type=int, default=16); p.add_argument('--elite', type=int, default=4)
    p.add_argument('--gens', type=int, default=12); p.add_argument('--sig_pos', type=float, default=0.03)
    p.add_argument('--sig_rot', type=float, default=0.25); p.add_argument('--frames', type=int, default=12)
    p.add_argument('--alpha_cap', type=float, default=2.0); p.add_argument('--seed', type=int, default=0)
    a = p.parse_args(); t0 = time.time(); fc = os.environ.get('FC', os.getcwd()); rng = np.random.default_rng(a.seed)
    st, env = cr.build_scene(os.path.abspath(a.ref), fc); m = st.scene.model; fk = cr.FK(m)
    t = pq.read_table(a.ref); qref = np.asarray(st.scene.robot_reference.joint_q, float).copy(); T = len(qref)
    names = t.column('object_body_names')[0].as_py()
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
    bl = list(getattr(m, 'body_label', None) or getattr(m, 'body_key', []))
    lo_lim, hi_lim = m.joint_limit_lower.numpy(), m.joint_limit_upper.numpy(); dstart = m.joint_qd_start.numpy()
    jl = list(getattr(m, 'joint_label', None) or getattr(m, 'joint_key', [])); jidx = {l: i for i, l in enumerate(jl)}
    ke = m.joint_target_ke.numpy()
    GL = json.load(open(a.grasp_lock)); STPL = json.load(open(a.seed_tpl))['templates'] if a.seed_tpl else {}
    EV = {}
    for e in a.eval:
        nm, r_ = e.split('=', 1); te = pq.read_table(r_); Te = len(np.array(te.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
        cols = {}
        for sd in ('left', 'right'):
            cols[sd] = (np.array(te.column(f'robot_{sd}_wrist_position')[0].as_py(), float).reshape(Te, 3),
                        np.array(te.column(f'robot_{sd}_wrist_wxyz')[0].as_py(), float).reshape(Te, 4),
                        np.array(te.column(f'robot_{sd}_finger_joints')[0].as_py(), float).reshape(Te, -1),
                        te.column(f'{sd}_robot_finger_joint_names')[0].as_py())
        EV[nm] = (cols, np.array(te.column('object_body_position')[0].as_py(), float).reshape(Te, len(names), 3),
                  np.array(te.column('object_body_wxyz')[0].as_py(), float).reshape(Te, len(names), 4))
    out = {'args': vars(a), 'templates': {}, 'report': []}
    for ph in GL['phases']:
        o, side = ph['object'], ph['hand']; j = names.index(o); off = cr.SIDES[side]
        g, h0, h1 = int(ph['grasp_frame']), int(ph['hold_from']), int(ph['end']); h1 = min(h1, T - 1)
        fj = t.column(f'{side}_robot_finger_joint_names')[0].as_py(); flex = flexion_mask(fj)
        ix = [dstart[jidx[f'{side}_sharpa_wave/{n}']] for n in fj]
        kp, lo, hi = ke[ix].astype(float), lo_lim[ix].astype(float), hi_lim[ix].astype(float)
        bodies, pb, pl = cr.hand_geometry(m, side); ob = next(i for i, l in enumerate(bl) if l.startswith(f'track3_{o}/'))
        sdf = cr.HullSDF(m, ob); mass = float(m.body_mass.numpy()[ob]); com = m.body_com.numpy()[ob].astype(float)
        Ro = Rot.from_quat(OQ[:, j][:, [1, 2, 3, 0]]); R_g, p_g = Ro[g], OP[g, j]
        acc = savgol_filter(OP[:, j], 9, 2, deriv=2, axis=0) * FPS ** 2
        z0 = np.median(OP[max(0, h0):max(0, h0) + 10, j, 2]); lifted = [f for f in range(h0, h1 + 1) if OP[f, j, 2] >= z0 + 0.02]
        if not lifted:                                             # never lifted in our reference: static load on the hold
            lifted = list(range(h0, h1 + 1))
        LF = [lifted[i] for i in np.linspace(0, len(lifted) - 1, min(a.frames, len(lifted))).astype(int)]
        W = [np.r_[mass * Ro[f].inv().apply(acc[f] - GRAV), 0.0, 0.0, 0.0] for f in LF]
        ztop = float((Ro[0].apply(sdf.verts) + OP[0, j])[:, 2].min())
        low = np.array([(Ro[f].apply(sdf.verts) + OP[f, j])[:, 2].min() for f in range(h0, h1 + 1)])
        near = np.arange(h0, h1 + 1)[low < ztop + 0.02]; sup = near[np.linspace(0, len(near) - 1, min(6, len(near))).astype(int)] if len(near) else []

        def lp_alpha(con, J, Wk):
            nc = len(con); E = np.stack([gf.pyramid(c['n'], MU_D) for c in con]); nv = nc * gf.EDGES
            r = np.array([c['p'] for c in con]) - com
            G = np.vstack([E.reshape(-1, 3).T, np.cross(np.repeat(r, gf.EDGES, 0), E.reshape(-1, 3)).T])
            Tq = np.einsum('ixk,iex->kie', J, E).reshape(22, -1)
            A_eq = np.hstack([G, -Wk[:, None]]); A_ub = np.hstack([np.vstack([Tq, -Tq]), np.zeros((44, 1))])
            b_ub = np.concatenate([kp * np.maximum(hi - qc_now[0], 0), kp * np.maximum(qc_now[0] - lo, 0)])
            res = linprog(np.r_[np.zeros(nv), -1.0], A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=np.zeros(6),
                          bounds=[(0, None)] * nv + [(0, a.alpha_cap * 1.5)], method='highs')
            al = float(res.x[-1]) if res.status == 0 else 0.0
            if al > 1e-6:
                return al
            # infeasible: how close? the smallest unbalanced part of the load (force + torque / 5 cm), as a fraction of
            # it (1 = no help at all); returned as -fraction so the score keeps a slope below alpha = 0
            sc = np.r_[np.ones(3), np.ones(3) / 0.05]
            A2 = np.hstack([G * sc[:, None], np.eye(6), -np.eye(6)])
            res = linprog(np.r_[np.zeros(nv), np.ones(12)], A_ub=np.hstack([np.vstack([Tq, -Tq]), np.zeros((44, 12))]), b_ub=b_ub,
                          A_eq=A2, b_eq=Wk * sc, bounds=[(0, None)] * (nv + 12), method='highs')
            return -float(res.fun) / max(float(np.abs(Wk[:3]).sum()), 1e-9) if res.status == 0 else -1.0

        qc_now = [None]

        def evaluate(Tw, Rw, fseed):
            q = qref[g].copy(); q[off:off + 3] = R_g.apply(Tw) + p_g; q[off + 3:off + 7] = (R_g * Rw).as_quat()
            q[off + 7:off + 29] = np.clip(fseed - 0.3 * flex, lo, hi)
            qc, _, closing = wg.close_fingers(fk, q, off, side, fj, lo, hi, bodies, pb, pl, sdf,
                                             lambda X: R_g.inv().apply(X - p_g), 0.0, steps=20)
            q[off + 7:off + 29] = qc; qc_now[0] = qc; bq = fk(q)
            Xo = R_g.inv().apply(cr.world_points(bq, pb, pl) - p_g); pen = max(0.0, -float(sdf(Xo).min()) - 0.002)
            below = max([0.0] + [float(ztop - (Ro[f].apply(Xo) + OP[f, j])[:, 2].min()) for f in sup])
            con = gf.find_contacts(bq, side, bodies, pb, pl, sdf, R_g, p_g)
            if len(con) >= 2:
                J = gf.contact_jacobians(fk, q, off, con, R_g); al = [lp_alpha(con, J, Wk) for Wk in W]
            else:
                al = [-1.0] * len(W)
            s = float(np.mean(np.minimum(al, a.alpha_cap))) - 100 * pen - 100 * below
            return s, dict(score=round(s, 4), alpha=[round(x, 2) for x in al], alpha_med=round(float(np.median(al)), 2),
                           links=[c['link'] for c in con], palm='hand_C_MC' in [c['link'] for c in con],
                           pen_mm=round(1000 * pen, 1), below_mm=round(1000 * below, 1), closing=closing), qc

        Rw0 = Rot.from_quat(qref[g, off + 3:off + 7]); seeds = {'reference': (R_g.inv().apply(qref[g, off:off + 3] - p_g), R_g.inv() * Rw0,
                                                                         qref[g, off + 7:off + 29].copy())}
        if o in STPL and STPL[o]['side'] == side:
            tp = STPL[o]; fmap = dict(zip(tp['finger_joint_names'], tp['finger_joints']))
            seeds['contact_ik'] = (np.array(tp['wrist_pos_obj']), Rot.from_quat(tp['wrist_quat_obj_xyzw']), np.array([fmap[n] for n in fj]))
        rep = dict(object=o, hand=side, grasp_frame=g, hold=[h0, h1], load_frames=LF, mass_kg=mass,
                   load_N=[round(float(np.linalg.norm(w[:3])), 2) for w in W], seeds={}, evals={})
        best = None
        for sn, (T0, R0, F0) in seeds.items():
            s_ = time.time(); s0, d0, _ = evaluate(T0, R0, F0)
            mu, sg = np.zeros(6), np.r_[a.sig_pos * np.ones(3), a.sig_rot * np.ones(3)]; top = (s0, np.zeros(6), d0)
            for gen in range(a.gens):
                X = mu + sg * rng.standard_normal((a.pop, 6)); X[0] = mu
                S = []
                for x in X:
                    s, d, _ = evaluate(T0 + x[:3], Rot.from_rotvec(x[3:]) * R0, F0); S.append(s)
                    if s > top[0]:
                        top = (s, x.copy(), d)
                el = X[np.argsort(S)[::-1][:a.elite]]; mu = el.mean(0); sg = np.maximum(el.std(0), np.r_[0.002 * np.ones(3), 0.02 * np.ones(3)])
                print(f'{o} {side} seed {sn} gen {gen}: best {max(S):.3f} mean {np.mean(S):.3f} overall {top[0]:.3f}', flush=True)
            x = top[1]; s, d, qc = evaluate(T0 + x[:3], Rot.from_rotvec(x[3:]) * R0, F0)
            rep['seeds'][sn] = dict(start=d0, best=d, wrist_move_cm=round(100 * float(np.linalg.norm(x[:3])), 1),
                                    wrist_turn_deg=round(float(np.degrees(np.linalg.norm(x[3:]))), 1), seconds=round(time.time() - s_, 1))
            print(f'{o} {side} seed {sn}: start {json.dumps(d0)} best {json.dumps(d)}', flush=True)
            if best is None or s > best[0]:
                best = (s, sn, T0 + x[:3], Rot.from_rotvec(x[3:]) * R0, qc.copy())
        s, sn, Tw, Rw, qc = best
        out['templates'][o] = dict(side=side, frame=g, source='pipeline/load_grasp.py', wrist_pos_obj=[float(v) for v in Tw],
                                   wrist_quat_obj_xyzw=[float(v) for v in Rw.as_quat()], finger_joint_names=fj,
                                   finger_joints=[float(v) for v in qc])
        rep['seed_used'] = sn
        mid = (h0 + h1) // 2
        for nm, (cols, OPe, OQe) in EV.items():                     # descriptive: other grasps scored the same way
            wp, wq, fq, fn = cols[side]; Re = Rot.from_quat(OQe[mid, j][[1, 2, 3, 0]])
            fmap = dict(zip(fn, fq[mid])); Fe = np.array([fmap[n] for n in fj])
            se, de, _ = evaluate(Re.inv().apply(wp[mid] - OPe[mid, j]), Re.inv() * Rot.from_quat(wq[mid][[1, 2, 3, 0]]), Fe)
            rep['evals'][nm] = de; print(f'{o} {side} eval {nm}: {json.dumps(de)}', flush=True)
        out['report'].append(rep); print(json.dumps({k: v for k, v in rep.items() if k not in ('seeds', 'evals')}), flush=True)
    out['seconds'] = round(time.time() - t0, 1)
    json.dump(out, open(a.out, 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
