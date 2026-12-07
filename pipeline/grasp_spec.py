"""Object-centric, embodiment-neutral grasp spec ("job description") per hold (G3, stepG_prereg.md; owner 2026-12-07:
"if we know where and what holds the object we can create much sustainable policies in any embodiment").
INFERENCE ONLY: our pressure-map contact dumps (the fitted hand on OUR mesh, scripts/pressure_map.py --dump), OUR
reference trajectory, our object's mass and COM (the reference's URDF). No ground truth.

Per pressure-map hold (hand, object, frames) the spec holds what any robot must satisfy, not how a hand did it:
  object         name, mass (kg), COM (object frame);
  load           over the hold's lifted frames (rise >= 2 cm over the median of the first 10 frames): the force the
                 grasp must apply per kg, |a - g| (N/kg), median and p90; and the "lever": the distance from the
                 load-weighted contact centroid to the COM (QB1 of the grasp-quality literature), so torque per kg
                 = 9.81 x lever;
  task_force     "weight" if the object is lifted on >= half of the hold's frames, else "interaction" (Feix, Bullock &
                 Dollar 2014: grip force set by the weight vs by the task);
  min_grip       the friction LP of the pressure map (frame_physics, mu = 1 and 0.5) on this hand's contacts alone:
                 minimum total normal force per kg, p50 / p90, and the fraction of frames it can hold the load at all;
  regions        per hand part (thumb, index, ..., palm): object-frame point (medoid), inward normal, mean load share,
                 presence, spread; the forces are left to each robot (they depend on its own contact layout);
  opposition     the pair of regions with the most opposed normals (min n_i . n_j), weighted by share: the axis a
                 two-jaw gripper or a thumb-finger pair would use;
  grasp_class    power if the palm carries >= 0.15 of the load, else not-power. NOT VALIDATED: G2 found no agreement
                 with Hands23 (AUROC 0.44); kept as a field for later labels.
The regions are MANO-derived: spec files stay out of git (scratch / HF store). Print only scalars.
Usage ($G/venv python): grasp_spec.py DUMP_DIR EP REF.parquet PM_OUT.json URDF_DIR OUT.json
  PM_OUT.json: pressure_map.py's output for that episode (its 'holds' define the holds)."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.signal import savgol_filter
from scipy.spatial.transform import Rotation as Rot

SCRIPTS = Path(__file__).resolve().parents[1] / 'docs/research/grasp-vision-2026-12-03/scripts'
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from pressure_map import frame_physics  # noqa: E402
from score_c2_lp import FPS, G as GRAV  # noqa: E402
from pm_targets import urdf_mass_com  # noqa: E402

PALM_POWER = 0.15


def regions_of(pts, nrm, share, present):
    out = {}
    for L in sorted(pts):
        P_ = np.concatenate(pts[L]); N_ = np.concatenate(nrm[L])
        if len(P_) > 400:
            P_, N_ = P_[:: len(P_) // 400 + 1], N_[:: len(N_) // 400 + 1]
        D = np.linalg.norm(P_[:, None] - P_[None], axis=2); m_ = int(np.argmin(D.sum(1))); c_ = P_[m_]
        near = np.linalg.norm(P_ - c_, axis=1) < 0.01; n_ = N_[near].mean(0); n_ /= max(np.linalg.norm(n_), 1e-9)
        out[L.split('_', 1)[1]] = dict(point_obj=[round(float(x), 5) for x in c_], inward_normal_obj=[round(float(x), 4) for x in n_],
                                       share=round(share.get(L, 0.0), 3), present=round(present[L], 2),
                                       spread_mm=round(1000 * float(np.median(D[m_])), 1))
    return out


def main():
    p = argparse.ArgumentParser()
    for k in ('dump', 'ep', 'ref', 'pm_out', 'urdf_dir', 'out'):
        p.add_argument(k)
    a = p.parse_args(); ep = int(a.ep)
    t = pq.read_table(a.ref); names = t.column('object_body_names')[0].as_py()
    T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
    pm = json.load(open(a.pm_out)); out = {'args': vars(a), 'holds': []}
    for h in pm['holds']:
        o, s = h['object'], h['hand']; f0, f1 = h['frames']
        if o not in names or int(h.get('episode', ep)) != ep:
            continue
        j = names.index(o); mass, com = urdf_mass_com(Path(a.urdf_dir) / f'{o}_rigid.urdf')
        acc = savgol_filter(OP[:, j], 9, 2, deriv=2, axis=0) * FPS ** 2; R = Rot.from_quat(OQ[:, j][:, [1, 2, 3, 0]])
        z = OP[:, j, 2]; base = float(np.median(z[:10])); lifted = z >= base + 0.02
        pts, nrm, phys, frames, cents = {}, {}, [], [], []
        for k in range(f0, min(f1 + 1, T)):
            fp = Path(a.dump) / f'ep{ep}_{o}_{k}.npz'
            if not fp.exists() or not lifted[k]:
                continue
            d = np.load(fp); labs = [L for L in d.files if not L.endswith('_n') and L.startswith(s + '_')]
            if not labs:
                continue
            C = [(L, d[L], d[L + '_n']) for L in labs]
            for L, P_, N_ in C:
                pts.setdefault(L, []).append(P_); nrm.setdefault(L, []).append(N_)
            Fb = R[k].inv().apply(acc[k] - GRAV); x = frame_physics(C, Fb, com); phys.append(x); frames.append(k)
            if x['feasible'] and x['share']:
                w = np.array([x['share'].get(L, 0.0) for L, _, _ in C]); cc = np.array([P_.mean(0) for _, P_, _ in C])
                if w.sum() > 0:
                    cents.append((w[:, None] * cc).sum(0) / w.sum())
        feas = [x for x in phys if x['feasible'] and x['Fmin_mu1'] and x['Fmin_mu1'] > 0]
        share = {L: float(np.mean([x['share'].get(L, 0.0) for x in feas])) if feas else 0.0 for L in pts}
        present = {L: len(pts[L]) / max(1, len(frames)) for L in pts}
        reg = regions_of(pts, nrm, share, present) if pts else {}
        opp = None
        if len(reg) >= 2:
            keys = list(reg); best = None
            for i in range(len(keys)):
                for k2 in range(i + 1, len(keys)):
                    A, B = reg[keys[i]], reg[keys[k2]]
                    c = float(np.dot(A['inward_normal_obj'], B['inward_normal_obj']))
                    sc = c - 0.5 * min(A['share'], B['share'])
                    if best is None or sc < best[0]:
                        best = (sc, keys[i], keys[k2], c)
            opp = dict(parts=[best[1], best[2]], normal_dot=round(best[3], 3),
                       width_mm=round(1000 * float(np.linalg.norm(np.subtract(reg[best[1]]['point_obj'], reg[best[2]]['point_obj']))), 1))
        Fk = [float(np.linalg.norm(acc[k] - GRAV)) for k in frames]
        palm = share.get(f'{s}_palm', 0.0) / max(sum(share.values()), 1e-9) if feas else None
        spec = dict(episode=ep, hand=s, object=o, frames=[f0, f1], mass_kg=mass, com_obj=[round(float(x), 4) for x in com],
                    lifted_frames=len(frames),
                    task_force='weight' if lifted[f0:f1 + 1].mean() >= 0.5 else 'interaction',
                    load=dict(force_per_kg_p50_p90=[round(float(np.percentile(Fk, q)), 2) for q in (50, 90)] if Fk else None,
                              lever_mm=round(1000 * float(np.median([np.linalg.norm(c - com) for c in cents])), 1) if cents else None),
                    min_grip=dict(feasible_fraction=round(len(feas) / max(1, len(phys)), 3),
                                  mu1_N_per_kg_p50_p90=[round(float(np.percentile([x['Fmin_mu1'] for x in feas], q)), 1) for q in (50, 90)] if feas else None,
                                  mu05_feasible_fraction=round(float(np.mean([np.isfinite(x['Fmin_mu05']) for x in feas])), 3) if feas else None),
                    grasp_class=None if palm is None else ('power' if palm >= PALM_POWER else 'not-power'),
                    grasp_class_validated=False, palm_share=None if palm is None else round(palm, 3),
                    opposition=opp, regions=reg)
        out['holds'].append(spec)
        print(json.dumps({k: v for k, v in spec.items() if k not in ('regions', 'com_obj', 'opposition')}
                         | {'opposition_width_mm': opp and opp['width_mm'], 'n_regions': len(reg)}), flush=True)
    json.dump(out, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
