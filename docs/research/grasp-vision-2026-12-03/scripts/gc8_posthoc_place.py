# post-hoc (GC8, after the verdict): at similar finger curl, do our hands sit closer to the object than true precision
# grasps? Per hold / per trial medians of: curl (deg), palm min distance (mm, clipped 30), index/middle proximal min
# distance (mm, clipped 30), index/middle whole-finger share within 10 mm. Aggregates only.
# Usage: gc8_posthoc_place.py FEAT_CACHE MANO_AUX IDMAP GL_SCORE SCRIPTS_DIR FEIX_CSV OUT.json NAME=DUMP_B,DUMP_D ...
import csv, json, sys
from pathlib import Path
import numpy as np
D = sys.argv[5]; sys.path.insert(0, D)
OUT = sys.argv[7]
from gc_classify import vertex_parts
from gc9_features import contact_feats, PARTS
FEAT, AUX, IDM, GLS, _, CSV = sys.argv[1:7]; arms = sys.argv[8:]
P = vertex_parts(np.load(AUX)); idm = json.load(open(IDM)); gl = json.load(open(GLS))['holds']
tax = {int(r['feix_id']): r['power_class'].lower() for r in csv.DictReader(open(CSV))}
ix = {p: i for i, p in enumerate(PARTS)}
def summ(pose, con):
    curl = np.degrees(pose[:, [0, 1]].sum(1) + pose[:, [3, 4]].sum(1)) / 2
    mind = con[:, 10:] * 10   # mm
    return dict(curl=float(np.median(curl)), palm_mm=float(np.median(mind[:, ix['palm']])),
                prox_mm=float(np.median((mind[:, ix['index_prox']] + mind[:, ix['middle_prox']]) / 2)),
                tip_share=float(np.median((con[:, ix['index']] + con[:, ix['middle']]) / 2)))
z = np.load(FEAT); sel = z['sel'] & (z['subject'] % 5 != 0)   # train subjects only, as the prior
key = np.array([f'{s}/{t}' for s, t in zip(z['seq'], z['trial'])])[sel]; co = np.array([tax[int(c)] for c in z['cls'][sel]])
pose, con = z['pose'][sel].astype(float), z['contact'][sel].astype(float)
out = {}
for c in ('precision', 'power'):
    ks = sorted(set(key[co == c])); idx = {k: np.where(key == k)[0] for k in ks}
    S_ = [summ(pose[idx[k]], con[idx[k]]) for k in ks[::5]]
    out[f'HOG_{c}'] = {m: round(float(np.median([s[m] for s in S_])), 1) for m in S_[0]} | {'n': len(S_)}
from gc9_features import pose_feats
for spec in arms:
    name, dirs = spec.split('='); db, dd = dirs.split(',')
    for c in ('precision', 'power'):
        hs = [h for h in idm if gl[h]['consensus'] == c]; S_ = []
        for hid in hs:
            h = idm[hid]
            zz = np.load(Path(db if h['src'] == 'B' else dd) / f"hand_ep{h['ep']}_{h['object']}_{h['hand']}_{h['frames'][0]}.npz")
            S_.append(summ(pose_feats(zz['J'], h['hand']), contact_feats(zz['sd'], P)))
        out[f'{name}_{c}'] = {m: round(float(np.median([s[m] for s in S_])), 1) for m in S_[0]} | {'n': len(S_)}
json.dump(out, open(OUT, 'w'), indent=1)
for k, v in out.items(): print(k, v)
