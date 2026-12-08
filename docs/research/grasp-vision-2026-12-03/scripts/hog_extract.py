"""Compact per-frame extract of HOGraspNet labelled frames (scratch only; academic-use terms, never in git).
For each sequence directory given, writes OUT_DIR/<sequence>.npz with, per selected annotation (one per frame number,
cameras in the order mas, sub1, sub2, sub3, as gc5_hog.frames):
  trial, frame (int); cls (annotations[0].class_id); obj (int); subject (int)
  rot (3), pose (45), betas (10), scale, root (3): the dataset's MANO fit (float32)
  objmat (4, 4) (dataset units, cm), J (21, 3) world joints in metres (rebuilt, = annotations[0].data / 100)
  sd (778) our signed distance to the placed object, metres (float16), contact (778) the dataset's map (float16, -1 if
  missing).
Reads no ground truth of OUR episodes. Usage: hog_extract.py OBJ_DIR MANO_RIGHT.pkl OUT_DIR SEQ_DIR...
Run with python -I (the sequence directories are downloaded data)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gc5_hog as g  # noqa: E402

OBJ, PKL, OUT = sys.argv[1:4]
m = g.load_mano(PKL); cache = {}; Path(OUT).mkdir(parents=True, exist_ok=True)
for sd_ in sys.argv[4:]:
    sd_ = Path(sd_); mm = g.SEQ.match(sd_.name)
    if not mm:
        continue
    subj, oid = int(mm.group(2)), int(mm.group(3))
    scan = g.get_scan(cache, OBJ, oid); R = {k: [] for k in ('trial', 'frame', 'cls', 'rot', 'pose', 'betas', 'scale', 'root',
                                                            'objmat', 'J', 'sd', 'contact')}
    for td in sorted(sd_.glob('trial_*')):
        for f in g.frames(td):
            d = g.load(f); M = d['Mesh'][0]; V, J, side = g.hand_world(m, d)
            assert side == 'right', (f, side)
            c = np.asarray(d.get('contact', []), float)
            R['trial'].append(int(td.name.split('_')[-1])); R['frame'].append(int(f.stem.split('_')[-1]))
            R['cls'].append(int(d['annotations'][0]['class_id'])); R['rot'].append(M['mano_trans'][0])
            R['pose'].append(M['mano_pose'][0]); R['betas'].append(M['mano_betas'][0])
            R['scale'].append(float(d['hand']['mano_scale'])); R['root'].append(d['hand']['mano_xyz_root'])
            R['objmat'].append(M['object_mat']); R['J'].append(J); R['sd'].append(g.sd_frame(scan, d, V))
            R['contact'].append(c if len(c) == 778 else -np.ones(778))
    if not R['frame']:
        continue
    A = {k: np.asarray(v) for k, v in R.items()}
    for k in ('rot', 'pose', 'betas', 'scale', 'root', 'objmat', 'J'):
        A[k] = A[k].astype(np.float32)
    A['sd'] = A['sd'].astype(np.float16); A['contact'] = A['contact'].astype(np.float16)
    np.savez_compressed(Path(OUT) / f'{sd_.name}.npz', subject=subj, obj=oid, seq_class=int(mm.group(4)), **A)
    print(sd_.name, len(A['frame']), flush=True)
