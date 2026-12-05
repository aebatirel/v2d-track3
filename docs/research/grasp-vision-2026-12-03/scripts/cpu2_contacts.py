"""CPU2 descriptive diagnostic (GT-free): where does a built reference's robot hand touch the object during a hold,
compared with the pressure map's targets? For each reference: at the grasp frame g and at the middle of the hold, per
finger (DP link) and the palm: the distance from the link's closest collision sample to the label's target point (mm),
and the link's gap to the object's hulls (mm; < 0 inside).
Usage (FlashCHORD venv, FC set): cpu2_contacts.py PM_TARGETS.json GRASP_LOCK.json NAME=REF.parquet [NAME=REF.parquet ...]"""
import json, os, sys
import numpy as np
import pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../pipeline'))
import contact_retarget as cr  # noqa: E402

TG = json.load(open(sys.argv[1])); GL = json.load(open(sys.argv[2])); fc = os.environ.get('FC', os.getcwd())
for arg in sys.argv[3:]:
    nm, ref = arg.split('=', 1)
    st, env = cr.build_scene(os.path.abspath(ref), fc); m = st.scene.model; fk = cr.FK(m)
    t = pq.read_table(ref); q = np.asarray(st.scene.robot_reference.joint_q, float); T = len(q)
    names = t.column('object_body_names')[0].as_py()
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
    bl = list(getattr(m, 'body_label', None) or getattr(m, 'body_key', []))
    for h in TG['holds']:
        o, side = h['object'], h['hand']; j = names.index(o)
        ph = next(x for x in GL['phases'] if x['object'] == o and x['hand'] == side)
        g = int(ph['grasp_frame']); mid = (int(ph['hold_from']) + int(ph['end'])) // 2
        sdf = cr.HullSDF(m, next(i for i, l in enumerate(bl) if l.startswith(f'track3_{o}/')))
        bodies, pb, pl = cr.hand_geometry(m, side); out = {}
        for f in (g, mid):
            Ro = Rot.from_quat(OQ[f, j][[1, 2, 3, 0]])
            Xo = Ro.inv().apply(cr.world_points(fk(q[f]), pb, pl) - OP[f, j]); d = sdf(Xo); r = {}
            for part in ('thumb', 'index', 'middle', 'ring', 'pinky', 'palm'):
                link = f'{side}_hand_C_MC' if part == 'palm' else f'{side}_{part}_DP'
                msk = pb == bodies[link]; L = f'{side[0]}_{part}'; e = {'gap_mm': round(1000 * float(d[msk].min()), 1)}
                if L in h['targets']:
                    e['to_target_mm'] = round(1000 * float(np.linalg.norm(Xo[msk] - np.array(h['targets'][L]['point_obj']), axis=1).min()), 1)
                r[part] = e
            out[f'f{f}'] = r
        print(nm, o, side, json.dumps(out), flush=True)
