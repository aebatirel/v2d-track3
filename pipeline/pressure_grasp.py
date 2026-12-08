"""Pressure-map grasp templates for grasp_lock.py --templates (CPU2, owner 2026-12-05 ~20:16 UTC: "try these again:
(a) move the robot fingertips onto the pressure map's contact points, (b) set each finger's squeeze from the force it
needs"). INFERENCE ONLY: OUR reference, OUR object's collision hulls, and pm_targets.py's targets (from our pressure-map
contacts and our reference trajectory). No ground truth.

(a) IK. For each hold in the targets file (object, carrying hand) at grasp_lock's grasp frame g:
    variables: the wrist pose in the object frame (3 translation + 3 rotation-vector offsets) and the 22 finger joints;
    residuals:
      - per selected label, the closest collision sample of its robot link to the label's target point (3 residuals):
        finger label -> that finger's distal link (DP); palm -> the palm link (hand_C_MC);
      - no hand sample inside the object's hulls beyond SLACK (HullSDF, body frame), weight W_PEN;
      - no hand sample below the support plane on the hold frames where the object is near it (the grasp is locked to
        the object from grasp_lock's hold_from), weight W_PEN; the plane is the object's lowest hull point at frame 0;
      - small regularisers on the finger joints and the wrist offsets.
    Two starts: OUR reference hand at g, and the same hand moved rigidly so that its target links best match the targets
    (Kabsch on the link-to-target pairs; translation only with fewer than 3 targets). Levenberg-Marquardt
    (contact_retarget.lm_solve), finger joints within their limits; the lower cost wins.
(b) Squeeze (--squeeze force). Per selected finger label, the touching sample's object-frame Jacobian J over the 22 finger
    joints (grasp_force.contact_jacobians) at the IK posture; the finger presses with the label's force F (N, from
    pm_targets.py) along the object's inward normal there (-grad of the hull SDF): joint offsets dq = sum J^T f / kp,
    kp the simulator's finger joint stiffness; clipped to the limits. Fingers without a target and the palm get none.
    With --squeeze none the template has no squeezed posture and grasp_lock applies --template_squeeze.
Usage (FlashCHORD venv; FC = the FlashCHORD checkout, as grasp_lock.py):
    pressure_grasp.py REF.parquet GRASP_LOCK.json PM_TARGETS.json OUT.json [--squeeze force|none]
"""
import argparse, json, os, sys, time

import numpy as np
import pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contact_retarget as cr  # noqa: E402
import grasp_force as gf  # noqa: E402


def kabsch(A, B):
    """R, t minimising |R A + t - B| (rows are points)."""
    ca, cb = A.mean(0), B.mean(0); H = (A - ca).T @ (B - cb); U, _, Vt = np.linalg.svd(H)
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]); R = Vt.T @ D @ U.T
    return Rot.from_matrix(R), cb - R @ ca


def main():
    p = argparse.ArgumentParser()
    p.add_argument('ref'); p.add_argument('grasp_lock'); p.add_argument('targets'); p.add_argument('out')
    p.add_argument('--squeeze', default='force', choices=['force', 'force_flex', 'none'],
                   help='force_flex (CPU2b, 2026-12-05 ~21:01): the same per-finger force, on the flexion joints only '
                   '(FE, PIP, DIP, IP); abduction and the other joints get no squeeze')
    p.add_argument('--reach_mm', type=float, default=10.0, help='force_flex: a finger gets its force squeeze only if its '
                   'touching sample is within this of its target at the IK pose; otherwise --base_squeeze on its flexion joints '
                   '(CPU2b amendment ~21:04, before any simulation: with the wrist fixed some fingers end 13-26 mm off)')
    p.add_argument('--base_squeeze', type=float, default=0.4, help='force_flex: flexion squeeze of fingers without a reached target')
    p.add_argument('--wrist', default='free', choices=['free', 'fixed'],
                   help='fixed (CPU2b, owner ~21:00 "copy the grasp and also copy the pressure points"): the wrist stays at '
                   'OUR reference hand\'s pose in the object frame at the grasp frame (the copied grasp\'s wrist); only the '
                   '22 finger joints move; palm targets are dropped (the palm is not moved by finger joints)')
    p.add_argument('--iters', type=int, default=60, help='per round')
    p.add_argument('--rounds', type=int, default=1, help='LM rounds with the touching samples fixed within a round '
                   '(amendment 2026-12-05 ~20:35, before any CPU2 arm: 1 round of nearest-sample residuals stopped early)')
    p.add_argument('--w_pen', type=float, default=3.0); p.add_argument('--slack_mm', type=float, default=1.0)
    p.add_argument('--w_reg_fin', type=float, default=0.003, help='per rad'); p.add_argument('--w_reg_rot', type=float, default=0.003)
    p.add_argument('--w_reg_pos', type=float, default=0.03, help='per m')
    a = p.parse_args(); t0 = time.time(); fc = os.environ.get('FC', os.getcwd())
    st, env = cr.build_scene(os.path.abspath(a.ref), fc); m = st.scene.model
    t = pq.read_table(a.ref); qref = np.asarray(st.scene.robot_reference.joint_q, float).copy(); T = len(qref)
    names = t.column('object_body_names')[0].as_py()
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OR = [Rot.from_quat(np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)[:, j][:, [1, 2, 3, 0]])
          for j in range(len(names))]
    blabels = list(getattr(m, 'body_label', None) or getattr(m, 'body_key', []))
    obj_body = [next(i for i, l in enumerate(blabels) if l.startswith(f'track3_{n}/')) for n in names]
    lo_lim, hi_lim = m.joint_limit_lower.numpy(), m.joint_limit_upper.numpy(); dstart = m.joint_qd_start.numpy()
    jl = list(getattr(m, 'joint_label', None) or getattr(m, 'joint_key', [])); jidx = {l: i for i, l in enumerate(jl)}
    ke = m.joint_target_ke.numpy(); fk = cr.FK(m)
    GL = json.load(open(a.grasp_lock)); TG = json.load(open(a.targets)); out = {'args': vars(a), 'templates': {}, 'report': []}
    for h in TG['holds']:
        o, side = h['object'], h['hand']; j = names.index(o); off = cr.SIDES[side]
        ph = next(x for x in GL['phases'] if x['object'] == o and x['hand'] == side)
        g, h0, h1 = int(ph['grasp_frame']), int(ph['hold_from']), int(ph['end'])
        fj = t.column(f'{side}_robot_finger_joint_names')[0].as_py()
        ix = [dstart[jidx[f'{side}_sharpa_wave/{n}']] for n in fj]
        kp, lo, hi = ke[ix].astype(float), lo_lim[ix].astype(float), hi_lim[ix].astype(float)
        bodies, pb, pl = cr.hand_geometry(m, side); sdf = cr.HullSDF(m, obj_body[j])
        R_g, p_g = OR[j][g], OP[g, j]
        ztop = float((OR[j][0].apply(sdf.verts) + OP[0, j])[:, 2].min())          # support plane: the object rests at f0
        low = np.array([(OR[j][f].apply(sdf.verts) + OP[f, j])[:, 2].min() for f in range(h0, min(h1 + 1, T))])
        near = np.arange(h0, min(h1 + 1, T))[low < ztop + 0.02]
        sup = near[np.linspace(0, len(near) - 1, min(8, len(near))).astype(int)] if len(near) else np.zeros(0, int)
        tg = []; dropped = []
        for L, v in sorted(h['targets'].items()):
            if a.wrist == 'fixed' and v['part'] == 'palm':
                dropped.append(L); continue
            link = f'{side}_hand_C_MC' if v['part'] == 'palm' else f'{side}_{v["part"]}_DP'
            if link not in bodies or not (pb == bodies[link]).any():
                print(f'{o} {side}: no collision samples for {link}; label {L} skipped', flush=True); continue
            tg.append(dict(label=L, link=link, msk=pb == bodies[link], p=np.array(v['point_obj']), n=np.array(v['inward_normal_obj']),
                           F=float(v['force_N']), finger=v['part'] != 'palm'))
        if not tg:
            out['report'].append(dict(object=o, hand=side, skipped='no targets')); continue
        Rw = Rot.from_quat(qref[g, off + 3:off + 7]); T_ref = R_g.inv().apply(qref[g, off:off + 3] - p_g); R_ref = R_g.inv() * Rw
        qf_ref = np.clip(qref[g, off + 7:off + 29], lo, hi)

        def pose(x, T0, R0):
            q = qref[g].copy(); Tw = T0 + x[:3]; R = Rot.from_rotvec(x[3:6]) * R0
            q[off:off + 3] = R_g.apply(Tw) + p_g; q[off + 3:off + 7] = (R_g * R).as_quat(); q[off + 7:off + 29] = np.clip(qf_ref + x[6:], lo, hi)
            return q, Tw, R

        def hand_obj(q):
            return R_g.inv().apply(cr.world_points(fk(q), pb, pl) - p_g)

        def touching(Xo):
            return [int(np.nonzero(c['msk'])[0][np.argmin(np.linalg.norm(Xo[c['msk']] - c['p'], axis=1))]) for c in tg]

        def residual(x, T0, R0, tt=None):                    # tt: touching samples held fixed (one per target)
            Xo = hand_obj(pose(x, T0, R0)[0]); r = [Xo[i] - c['p'] for i, c in zip(touching(Xo) if tt is None else tt, tg)]
            r.append(a.w_pen * np.maximum(0.0, -sdf(Xo) - a.slack_mm / 1000))
            for f in sup:
                r.append(a.w_pen * np.maximum(0.0, ztop - (OR[j][f].apply(Xo) + OP[f, j])[:, 2]))
            r += [a.w_reg_pos * x[:3], a.w_reg_rot * x[3:6], a.w_reg_fin * x[6:]]
            return np.concatenate([np.ravel(v) for v in r])

        def metrics(x, T0, R0):
            q, Tw, R = pose(x, T0, R0); Xo = hand_obj(q); d = sdf(Xo); tt = touching(Xo)
            zs = min([float((OR[j][f].apply(Xo) + OP[f, j])[:, 2].min() - ztop) for f in sup], default=float('nan'))
            return dict(target_mm={c['label']: round(1000 * float(np.linalg.norm(Xo[i] - c['p'])), 1) for i, c in zip(tt, tg)},
                        penetration_mm=round(1000 * float(max(0.0, -d.min())), 1), below_support_mm=round(1000 * max(0.0, -zs), 1),
                        wrist_move_cm=round(100 * float(np.linalg.norm(Tw - T_ref)), 1),
                        wrist_turn_deg=round(float(np.degrees((R * R_ref.inv()).magnitude())), 1),
                        fingers_at_limit=int(((q[off + 7:off + 29] <= lo + 1e-4) | (q[off + 7:off + 29] >= hi - 1e-4)).sum()))
        # starts: our reference hand; the same hand moved rigidly onto the targets
        Xo0 = hand_obj(pose(np.zeros(28), T_ref, R_ref)[0]); A_ = np.array([Xo0[i] for i in touching(Xo0)]); B_ = np.array([c['p'] for c in tg])
        if len(tg) >= 3:
            Rk, tk = kabsch(A_, B_)
        else:
            Rk, tk = Rot.identity(), (B_ - A_).mean(0)
        starts = {'reference': (T_ref, R_ref), 'kabsch': (Rk.apply(T_ref) + tk, Rk * R_ref)}
        lo_x = np.r_[-0.15 * np.ones(3), -1.5 * np.ones(3), lo - qf_ref]; hi_x = np.r_[0.15 * np.ones(3), 1.5 * np.ones(3), hi - qf_ref]
        hstep = np.r_[0.002 * np.ones(3), 0.01 * np.ones(3), 0.01 * np.ones(22)]
        nv = 28
        if a.wrist == 'fixed':                                     # the copied grasp's wrist; fingers only
            starts = {'reference': (T_ref, R_ref)}; lo_x, hi_x, hstep, nv = lo_x[6:], hi_x[6:], hstep[6:], 22
        full = (lambda v: v) if nv == 28 else (lambda v: np.r_[np.zeros(6), v])  # noqa: E731
        sols = {}
        for nm, (T0, R0) in starts.items():
            s_ = time.time(); x0 = np.zeros(nv)
            before = metrics(full(x0), T0, R0)
            x = x0
            for _ in range(a.rounds):                            # the touching samples are re-picked between rounds
                tt = touching(hand_obj(pose(full(x), T0, R0)[0]))
                x, c = cr.lm_solve(lambda x_: residual(full(x_), T0, R0, tt), x, hstep, iters=a.iters, lo=lo_x, hi=hi_x)
            x = full(x); c = float(residual(x, T0, R0) @ residual(x, T0, R0))
            sols[nm] = dict(x=x, cost=float(c), T0=T0, R0=R0, before=before, after=metrics(x, T0, R0), seconds=round(time.time() - s_, 1))
            print(f'{o} {side} start {nm}: cost {c:.3e} before {json.dumps(before)} after {json.dumps(sols[nm]["after"])} '
                  f'{sols[nm]["seconds"]} s', flush=True)
        best = min(sols, key=lambda k: sols[k]['cost']); S = sols[best]
        q_ik, Tw, R = pose(S['x'], S['T0'], S['R0']); qf = q_ik[off + 7:off + 29].copy()
        tpl = dict(side=side, frame=g, source='pipeline/pressure_grasp.py', wrist_pos_obj=[float(v) for v in Tw],
                   wrist_quat_obj_xyzw=[float(v) for v in R.as_quat()], finger_joint_names=fj, finger_joints=[float(v) for v in qf])
        sq = None
        if a.squeeze in ('force', 'force_flex'):
            Xo = hand_obj(q_ik); tt = touching(Xo); con = []
            for i, c in zip(tt, tg):
                if c['finger']:
                    con.append(dict(link=c['link'], body=int(pb[i]), local=pl[i], label=c['label'], F=c['F'],
                                    n_out=sdf.grad(Xo[i:i + 1])[0]))
            tau = np.zeros(22)
            if con:
                J = gf.contact_jacobians(fk, q_ik, off, con, R_g)
                for c, Jc in zip(con, J):
                    tau += Jc.T @ (c['F'] * -c['n_out'])
            reached = None
            if a.squeeze == 'force_flex':                          # flexion joints only (grasp_lock.flexion_mask), reached fingers
                flexm = np.array([any(k in n for k in ('_FE', '_PIP', '_DIP', '_IP')) for n in fj], float)
                tau = np.zeros(22); reached = {}
                if con:
                    for c, Jc in zip(con, J):
                        i_ = [i for i, cc in zip(tt, tg) if cc['label'] == c['label']][0]
                        reached[c['label']] = bool(np.linalg.norm(Xo[i_] - [cc['p'] for cc in tg if cc['label'] == c['label']][0]) <= a.reach_mm / 1000)
                        if reached[c['label']]:
                            tau += Jc.T @ (c['F'] * -c['n_out'])
                fing = {fn: np.array([f'_{fn}_' in n for n in fj], float) for fn in cr.FINGERS}
                base = sum(fing[fn] for fn in cr.FINGERS if not reached.get(f'{side[0]}_{fn}', False))
                dq = flexm * tau / np.maximum(kp, 1e-6) + a.base_squeeze * flexm * base
            else:
                dq = tau / np.maximum(kp, 1e-6)
            qs = np.clip(qf + dq, lo, hi)
            tpl['finger_joints_squeezed'] = [float(v) for v in qs]
            sq = dict(forces_N={c['label']: c['F'] for c in con}, dq_rad={n: round(float(v), 3) for n, v in zip(fj, qs - qf) if abs(v) > 1e-3},
                      dq_unclipped_max=round(float(np.abs(dq).max()), 3), clipped=int((np.abs(qs - qf - dq) > 1e-4).sum()),
                      extending=int((qs - qf < -1e-3).sum()), reached=reached,
                      normal_vs_target_deg={c['label']: round(float(np.degrees(np.arccos(np.clip(-c['n_out'] @ tc['n'], -1, 1)))), 1)
                                            for c in con for tc in tg if tc['label'] == c['label']})
        out['templates'][o] = tpl
        rep = dict(object=o, hand=side, grasp_frame=g, hold=[h0, h1], support_frames=[int(f) for f in sup], ztop=round(ztop, 4),
                   labels=[c['label'] for c in tg], dropped=dropped, wrist=a.wrist, start_used=best,
                   starts={k: dict(cost=v['cost'], before=v['before'], after=v['after'], seconds=v['seconds']) for k, v in sols.items()},
                   squeeze=sq)
        out['report'].append(rep); print(json.dumps(rep), flush=True)
    out['seconds'] = round(time.time() - t0, 1)
    json.dump(out, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
