"""F6c inputs (GT-free): per eval episode, the pressure-map split {ref, hands, poses} that matches the support-filled
reference F6b / F6c simulate (f6e_prep.sh's run per episode). Nothing here reads ground truth.
- base reference: refs/perc2mck/ep<N> (else refs/perc2mcks/ep<N>) of the same run, accepted only if its object path
  equals the support-filled reference's (support fill changes assets, not paths): max |dpos| <= 0.1 mm;
- hands: that base reference's hands.npz (MediaPipe, as in F4's splits);
- poses: perc2/ep<N>/poses.npz of the same run, accepted if every object that travels >= 5 cm in the reference has a
  rigid-fit RMS <= 15 mm between its reference path and world_T_cam @ cam_T_<obj> (ep 30 test: 0.96 mm over 25.5 cm);
  else the runs in ALT, in order (ep 33's run 20261029-rcB-34bf6ae pulled its reference and stored no perc2 tracks).
Usage: f6c_split.py IN_DIR OUT_SPLIT.json OUT_CHECK.json   (IN_DIR: downloads under runs/<run>/...)"""
import json, os, subprocess, sys, urllib.parse
import numpy as np, pyarrow.parquet as pq
RUN = {1: '20261025-std0116-ee7ba8e', 3: '20261024-seed43-61101f5', 5: '20261024-seed43-61101f5', 6: '20261024-pack-31ef267',
       8: '20261025-evb0810-ee7ba8e', 28: '20261025-std1928-ee7ba8e', 14: '20261025-evb1420-ee7ba8e', 20: '20261025-evb1420-ee7ba8e',
       15: '20261024-seed43-61101f5', 16: '20261024-seed43-61101f5', 19: '20261025-std1928-ee7ba8e', 30: '20261025-std30-ee7ba8e',
       32: '20261026-fr32s46b-5e0e100', 33: '20261029-rcB-34bf6ae', 10: '20261024-pack-31ef267', 25: '20261024-pack-31ef267',
       35: '20261024-pack-31ef267', 36: '20261024-pack-31ef267', 37: '20261024-pack-31ef267', 38: '20261024-pack-31ef267'}   # = f6e_prep.sh
ALT = {33: ['20261025-fr3233-043275f', '20261026-fr3233s43-6a8a0e2', '20261024-pack-31ef267']}
API = 'https://huggingface.co/api/datasets/aebatirel/v2d-store/tree/main/'
RES = 'https://huggingface.co/datasets/aebatirel/v2d-store/resolve/main/'
IN, OUT, CHK = sys.argv[1:4]


def get(path):   # a store folder (recursive) or file -> local copy under IN; returns the local path or None
    d = json.loads(subprocess.run(['curl', '-s', '-H', 'Authorization: Bearer dummy', API + path + '?recursive=true'],
                                  capture_output=True, text=True).stdout)
    files = [x for x in d if x['type'] == 'file'] if isinstance(d, list) else None
    if files is None:   # not a folder: try it as a file
        dst = os.path.join(IN, path); os.makedirs(os.path.dirname(dst), exist_ok=True)
        r = subprocess.run(['curl', '-sfL', '-H', 'Authorization: Bearer dummy', '-o', dst, RES + urllib.parse.quote(path)])
        return dst if r.returncode == 0 and os.path.getsize(dst) > 0 else None
    for x in files:
        dst = os.path.join(IN, x['path']); os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not (os.path.exists(dst) and os.path.getsize(dst) == x['size']):
            subprocess.run(['curl', '-sfL', '-H', 'Authorization: Bearer dummy', '-o', dst, RES + urllib.parse.quote(x['path'])])
    return os.path.join(IN, path) if files else None


def ref(p):
    t = pq.read_table(p); n = t.column('object_body_names')[0].as_py()
    T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    return n, np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(n), 3)


def kabsch_rms(A, B):
    a, b = A - A.mean(0), B - B.mean(0); U, _, Vt = np.linalg.svd(a.T @ b); d = np.sign(np.linalg.det(U @ Vt))
    R = (U @ np.diag([1, 1, d]) @ Vt).T; return float(np.sqrt(((a @ R.T - b) ** 2).sum(1).mean()))


split, check = {}, {}
for ep, run in sorted(RUN.items()):
    c = {'run': run}; sfd = os.path.join(IN, f'runs/{run}/refs/sf/ep{ep}')
    sfp = [os.path.join(r, f) for r, _, fs in os.walk(sfd) for f in fs if f == 'ref_sf.parquet']
    if not sfp: c['error'] = 'no support-filled reference downloaded'; check[ep] = c; continue
    names, OPs = ref(sfp[0])
    for base in ('perc2mck', 'perc2mcks'):
        bd = get(f'runs/{run}/refs/{base}/ep{ep}/processed'); hd = get(f'runs/{run}/refs/{base}/ep{ep}/hands.npz')
        if not bd or not hd: c[base] = 'missing'; continue
        bp = [os.path.join(r, f) for r, _, fs in os.walk(bd) for f in fs if f.endswith('.parquet')][0]
        n2, OPb = ref(bp); T = min(len(OPs), len(OPb))
        dp = 1000 * float(np.abs(OPs[:T] - OPb[:T]).max()) if n2 == names else None
        c[base] = {'max_dpos_mm': None if dp is None else round(dp, 3)}
        if dp is not None and dp <= 0.1:
            c['base'] = base; split[str(ep)] = {'ref': bp, 'hands': hd}; break
    c['poses_check'] = []
    for pr in [run] + ALT.get(ep, []):
        if str(ep) not in split: break
        pz = get(f'runs/{pr}/perc2/ep{ep}/poses.npz')
        if not pz: c['poses_check'].append({'run': pr, 'missing': True}); continue
        P = np.load(pz); W = P['world_T_cam']; T = min(len(W), len(OPs)); fit = {}
        for j, o in enumerate(names):
            tr = 100 * float(np.ptp(OPs[:T, j], 0).max())
            if tr < 5: continue
            X = np.stack([(W[k] @ P[f'cam_T_{o}'][k])[:3, 3] for k in range(T)])
            fit[o] = {'travel_cm': round(tr, 1), 'rigid_fit_rms_mm': round(1000 * kabsch_rms(X, OPs[:T, j]), 2)}
        ok = all(v['rigid_fit_rms_mm'] <= 15 for v in fit.values())
        c['poses_check'].append({'run': pr, 'fit': fit, 'accepted': ok})
        if ok:
            split[str(ep)]['poses'] = pz; split[str(ep)]['poses_source'] = f'{pr}/perc2'; break
    if str(ep) in split and 'poses' not in split[str(ep)]:
        del split[str(ep)]; c['error'] = 'no consistent perc2 poses'
    check[ep] = c; print(ep, json.dumps(c), flush=True)
json.dump(split, open(OUT, 'w'), indent=1); json.dump(check, open(CHK, 'w'), indent=1)
print('split episodes', sorted(map(int, split)))
