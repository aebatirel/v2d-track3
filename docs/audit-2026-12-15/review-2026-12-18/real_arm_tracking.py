"""Real-arm plate runs 5-8 (13 Dec), from so101-viz branch claude/plate-real-export-2026-12-15
(v2d_demo/results/plate_real_2026-12-13/): commanded vs measured joints and TCP (the TCP 'measured' is the kit's
forward kinematics of the measured joints, so calibration error is not in it), by segment; and the biggest per-sample
TCP speed changes in the offline re-plans (100 Hz). Usage: python real_arm_tracking.py <folder with the run CSVs>"""
import csv, sys, glob, os, numpy as np
def rd(f):
    r = list(csv.DictReader(open(f)))
    return {k: np.array([x[k] for x in r]) for k in r[0]}
for f in sorted(glob.glob(os.path.join(sys.argv[1], 'run_2026121[23]_*_arm.csv'))):
    a = rd(f); p = rd(f.replace('_arm', '_plan')); F = lambda d, k: d[k].astype(float)
    t, seg = F(a, 't_s'), a['segment']
    tc = np.stack([F(a, 'tcp_cmd_%s_m' % c) for c in 'xyz'], 1); tm = np.stack([F(a, 'tcp_meas_%s_m' % c) for c in 'xyz'], 1)
    te = np.linalg.norm(tc - tm, axis=1) * 1000
    v = np.r_[0, np.linalg.norm(np.diff(tc, axis=0), axis=1) / np.diff(t)]
    print(os.path.basename(f), 'log rows', len(t), 'median dt %.3f s' % np.median(np.diff(t)))
    for s in dict.fromkeys(seg):
        m = seg == s
        print('  %-9s TCP |cmd-meas| median %5.1f max %5.1f mm, cmd speed max %.3f m/s' % (s, np.median(te[m]), te[m].max(), v[m].max()))
    print('  corr(TCP error, commanded speed) %.2f' % np.corrcoef(te, v)[0, 1])
    pt = F(p, 't_s'); P = np.stack([F(p, 'tcp_%s_m' % c) for c in 'xyz'], 1)
    dV = np.linalg.norm(np.diff(np.diff(P, axis=0) / np.diff(pt)[:, None], axis=0), axis=1)
    i = dV.argmax()
    print('  plan: biggest TCP speed change in one 10 ms sample %.3f m/s at t=%.2f (%s)' % (dV[i], pt[i + 1], p['segment'][i + 1]))
