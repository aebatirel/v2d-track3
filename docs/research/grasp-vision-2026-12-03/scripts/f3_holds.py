"""F3 hold list and grasp frames (GT-free: OUR reference, its grasp lock report, our pressure-map targets).
Per grasp-lock phase: object, hand, hold window, the reference rise in the hold (cm above frame 0, as franka_grasp.py's
"ref_rise"), the pick-up onset (first frame >= hold_from where the object has moved > 5 mm or 3 deg from its rest pose:
the frame-0 pose, as F1, unless the pose at hold_from already differs from it by more than that, then the pose at
hold_from),
g = onset - 1, and whether the pressure map gives a thumb and an index target for that hold (human_pair needs both).
Included (stepF3_prereg.md): rise >= 3 cm, onset found, thumb and index targets.
Usage: f3_holds.py OUT.json EP:ARM_HIVE_DIR:PM_TARGETS.json ...
F6b (eval CPU tier, no pressure map): f3_holds.py --no_pm OUT.json EP:HIVE:PM ... includes holds with rise >= 3 cm and an
onset; the thumb + index requirement is dropped (the rows still report it)."""
import json, sys
import numpy as np, pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot

NO_PM = '--no_pm' in sys.argv; argv = [x for x in sys.argv if x != '--no_pm']
out = {}
for spec in argv[2:]:
    ep, hive, pmf = spec.split(':')
    t = pq.read_table(f'{hive}/ref_gl_ilc.parquet'); names = t.column('object_body_names')[0].as_py()
    T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
    GL = json.load(open(f'{hive}/ref_gl_grasp_lock.json'))
    try: PM = json.load(open(pmf))
    except Exception: PM = {'holds': []}
    rows = []
    for i, ph in enumerate(GL['phases']):
        o = ph['object']; j = names.index(o); h0 = int(ph['hold_from']); end = min(int(ph['end']), T - 1)
        rise = 100 * float((OP[max(h0, 0):end + 1, j, 2] - OP[0, j, 2]).max())
        def moved(f, r):
            ang = np.degrees((Rot.from_quat(OQ[f, j][[1, 2, 3, 0]]) * Rot.from_quat(OQ[r, j][[1, 2, 3, 0]]).inv()).magnitude())
            return np.linalg.norm(OP[f, j] - OP[r, j]) > 0.005 or ang > 3.0
        r = max(h0, 0) if moved(max(h0, 0), 0) else 0; on = None
        for f in range(max(h0, 0), end + 1):
            if moved(f, r): on = f; break
        pmo = [x for x in PM['holds'] if x['object'] == o]
        pm = ([x for x in pmo if int(x['hold'][0]) == h0] or pmo or [None])[0]
        tg = (pm or {}).get('targets', {}) or {}
        side = ph['hand'][0]
        has = any(k.endswith('_thumb') for k in tg) and any(k.endswith('_index') for k in tg)
        inc = bool(rise >= 3.0 and on is not None and on >= 1 and (has or NO_PM))
        rows.append(dict(phase=i, object=o, hand=ph['hand'], hold=[h0, end], ref_rise_cm=round(rise, 1), onset=on,
                         g=(on - 1 if on else None), pm_labels=sorted(tg), thumb_index=has, included=inc,
                         why=None if inc else ('rise < 3 cm' if rise < 3.0 else 'no onset' if not on else 'no thumb + index target')))
    out[ep] = rows
    for r in rows: print(ep, r)
json.dump(out, open(argv[1], 'w'), indent=1)
