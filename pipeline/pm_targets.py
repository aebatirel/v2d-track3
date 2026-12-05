"""Pressure-map grasp targets for the robot hand (CPU2, owner 2026-12-05 ~20:16 UTC: "try these again: (a) move the robot
fingertips onto the pressure map's contact points, (b) set each finger's squeeze from the force it needs").
INFERENCE ONLY: our pressure-map contact dumps (placement A: the fitted hand on OUR mesh, docs/research/grasp-vision-2026-12-03/
scripts/pressure_map.py --dump), OUR reference trajectory and OUR object's mass and centre of mass. No ground truth.

Per grasp-lock hold (the carrying hand of grasp_lock.py's report: object, hand, hold_from .. end):
  - frames: the dump's lifted frames of that object inside the hold;
  - contacts: the carrying hand's labels only (grasp_lock carries with one hand); per frame the friction LP of the pressure
    map (frame_physics: mu = 1, required force per unit mass from OUR reference) is solved again with those contacts alone;
  - per label: target = the medoid of its merged contact points over the frames (object frame), normal = the mean inward
    normal of the points within 1 cm of it; mean share over the feasible frames;
  - selected labels: mean share >= MIN_SHARE (default 0.05); if no frame is feasible with one hand, labels present on at
    least half of the frames;
  - force per selected label (N): max(F_MIN, SF * mass * p90 over feasible frames of Fmin * share[label]), with Fmin the
    LP's minimum total normal force per kg at mu 0.5 (at mu 1 on frames where mu 0.5 is infeasible). The simulator's
    friction is mu 1 in a pyramidal cone, whose worst direction gives mu / sqrt(2) = 0.71; 0.5 is the LP value below it.
    SF 2 and F_MIN 4 N are October's force-design setting (mqf25, work log 2026-10-23), not tuned here.
Usage ($G/venv python): pm_targets.py DUMP_DIR EP REF.parquet GRASP_LOCK.json URDF_DIR OUT.json [--sf 2] [--f_min 4]
"""
import argparse, json, sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.signal import savgol_filter
from scipy.spatial.transform import Rotation as Rot

SCRIPTS = Path(__file__).resolve().parents[1] / 'docs/research/grasp-vision-2026-12-03/scripts'
sys.path.insert(0, str(SCRIPTS))
from pressure_map import frame_physics  # noqa: E402
from score_c2_lp import FPS, G as GRAV  # noqa: E402

SIDE = {'left': 'l', 'right': 'r'}


def urdf_mass_com(path):
    r = ET.parse(path).getroot(); i = r.find('.//inertial')
    return float(i.find('mass').get('value')), np.array([float(x) for x in i.find('origin').get('xyz').split()])


def main():
    p = argparse.ArgumentParser()
    for k in ('dump', 'ep', 'ref', 'grasp_lock', 'urdf_dir', 'out'):
        p.add_argument(k)
    p.add_argument('--sf', type=float, default=2.0); p.add_argument('--f_min', type=float, default=4.0)
    p.add_argument('--min_share', type=float, default=0.05)
    a = p.parse_args(); ep = int(a.ep)
    t = pq.read_table(a.ref); names = t.column('object_body_names')[0].as_py()
    T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
    gl = json.load(open(a.grasp_lock)); out = {'args': vars(a), 'holds': []}
    for ph in gl['phases']:
        o, side = ph['object'], ph['hand']; j = names.index(o); s = SIDE[side]
        f0, f1 = int(ph.get('hold_from', ph['start'])), int(ph['end'])
        mass, com = urdf_mass_com(Path(a.urdf_dir) / f'{o}_rigid.urdf')
        acc = savgol_filter(OP[:, j], 9, 2, deriv=2, axis=0) * FPS ** 2
        R = Rot.from_quat(OQ[:, j][:, [1, 2, 3, 0]])
        frames, pts, nrm, phys = [], {}, {}, []
        for k in range(f0, min(f1 + 1, T)):
            fp = Path(a.dump) / f'ep{ep}_{o}_{k}.npz'
            if not fp.exists():
                continue
            d = np.load(fp); labs = [L for L in d.files if not L.endswith('_n') and L.startswith(s + '_')]
            if not labs:
                continue
            C = [(L, d[L], d[L + '_n']) for L in labs]
            for L, P_, N_ in C:
                pts.setdefault(L, []).append(P_); nrm.setdefault(L, []).append(N_)
            Fb = R[k].inv().apply(acc[k] - GRAV)
            phys.append(dict(k=k, **frame_physics(C, Fb, com))); frames.append(k)
        feas = [x for x in phys if x['feasible'] and x['Fmin_mu1'] and x['Fmin_mu1'] > 0]
        labels = sorted(pts)
        share = {L: float(np.mean([x['share'].get(L, 0.0) for x in feas])) if feas else 0.0 for L in labels}
        present = {L: len(pts[L]) / max(1, len(frames)) for L in labels}
        sel = [L for L in labels if share[L] >= a.min_share] if feas else [L for L in labels if present[L] >= 0.5]
        targets = {}
        for L in sel:
            P_ = np.concatenate(pts[L]); N_ = np.concatenate(nrm[L])
            D = np.linalg.norm(P_[:, None] - P_[None], axis=2); m_ = int(np.argmin(D.sum(1))); c_ = P_[m_]
            near = np.linalg.norm(P_ - c_, axis=1) < 0.01; n_ = N_[near].mean(0); n_ /= max(np.linalg.norm(n_), 1e-9)
            fk = np.array([(x['Fmin_mu05'] if np.isfinite(x['Fmin_mu05']) else x['Fmin_mu1']) * x['share'].get(L, 0.0)
                           for x in feas]) if feas else np.zeros(1)
            force = max(a.f_min, a.sf * mass * float(np.percentile(fk, 90)))
            targets[L] = dict(part=L.split('_', 1)[1], point_obj=[round(float(x), 5) for x in c_],
                              inward_normal_obj=[round(float(x), 4) for x in n_], spread_mm=round(1000 * float(np.median(D[m_])), 1),
                              mean_share=round(share[L], 3), present=round(present[L], 2), force_N=round(force, 2))
        h = dict(object=o, hand=side, hold=[f0, f1], grasp_frame=ph.get('grasp_frame'), mass_kg=mass, com_obj=com.tolist(),
                 dump_frames=len(frames), feasible_one_hand=len(feas),
                 Fmin_mu1_p50_p90=[round(float(np.percentile([x['Fmin_mu1'] for x in feas], q)), 2) for q in (50, 90)] if feas else None,
                 mu05_feasible=int(sum(np.isfinite(x['Fmin_mu05']) for x in feas)),
                 labels_seen={L: dict(share=round(share[L], 3), present=round(present[L], 2)) for L in labels},
                 targets=targets)
        out['holds'].append(h)
        print(json.dumps({k: v for k, v in h.items() if k != 'targets'}), flush=True)
        for L, v in targets.items():
            print('  ', L, json.dumps(v), flush=True)
    json.dump(out, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
