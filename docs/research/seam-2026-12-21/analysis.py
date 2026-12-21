"""Follow-up on the seam test's execution and calibration numbers (same code, same plans, CPU).

1. Where the weld maxima happen: per weld, the share of samples inside the assumed tolerances (cross-track 1 mm,
   CTWD 2 mm, angle 10 deg), the time into the weld of the worst cross-track and CTWD samples, and the maxima
   after the first 0.5 s (the arc-start window).
2. Travel speed variation over 1 s (5 mm) windows as well as the 0.2 s windows of the main run.
3. Calibration with a touch-off: the same random joint offsets as part 5, but the tip error at one reference point
   (the seam start; for soldering, the first pad) is measured and subtracted, as a touch sensor or a camera
   fiducial would. What is left is the error the offsets cause relative to that point.

Usage: python analysis.py --v2d-demo <so101-viz>/v2d_demo --out results/analysis_<b> --mounts <b>
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seam_test as S  # noqa: E402  (parses the same command-line arguments)
import numpy as np  # noqa: E402

TOL = dict(ct=1.0, ctwd=2.0, ang=10.0)


def weld_samples(tk, Q, lab, seq, qs, ip):
    out = []
    ii = np.clip(np.round(ip).astype(int), 0, len(Q) - 1)
    for k, it in enumerate(seq):
        idx = [j for j in range(len(qs)) if lab[ii[j]] == ('weld', k)]
        path = np.array([s['tip'] for s in it['smp'][:len(it['Q'])]])
        axes = np.array([s['axis'] for s in it['smp'][:len(it['Q'])]])
        ct, ctw, ang, along = [], [], [], []
        for j in idx:
            tip, u = tk.fk(qs[j])
            dd = np.linalg.norm(path - tip, axis=1)
            m = int(dd.argmin())
            seg = path[min(m + 1, len(path) - 1)] - path[max(m - 1, 0)]
            tdir = seg / (np.linalg.norm(seg) + 1e-12)
            v = tip - path[m]
            ax = axes[m]
            along.append(m * S.STEP + v @ tdir)
            v_perp = v - (v @ tdir) * tdir
            ctw.append(1000 * abs(v_perp @ ax))
            ct.append(1000 * float(np.linalg.norm(v_perp - (v_perp @ ax) * ax)))
            ang.append(np.degrees(np.arccos(np.clip(u @ ax, -1, 1))))
        ct, ctw, ang, along = map(np.array, (ct, ctw, ang, along))
        t = np.arange(len(ct)) * 0.01
        late = t >= 0.5

        def cv(win):
            sp = (along[win:] - along[:-win]) / (win * 0.01)
            return round(100 * float(sp.std() / max(sp.mean(), 1e-9)), 1)
        out.append(dict(seam=it['seam'], weld_s=round(float(t[-1]), 2),
                        inside_all_pct=round(100 * float(np.mean((ct <= TOL['ct']) & (ctw <= TOL['ctwd'])
                                                                 & (ang <= TOL['ang']))), 1),
                        inside_after_0_5s_pct=round(100 * float(np.mean((ct[late] <= TOL['ct'])
                                                                        & (ctw[late] <= TOL['ctwd'])
                                                                        & (ang[late] <= TOL['ang']))), 1),
                        cross_track_max_mm=round(float(ct.max()), 2), cross_track_max_at_s=round(float(t[ct.argmax()]), 2),
                        ctwd_max_mm=round(float(ctw.max()), 2), ctwd_max_at_s=round(float(t[ctw.argmax()]), 2),
                        cross_track_max_after_0_5s_mm=round(float(ct[late].max()), 2),
                        ctwd_max_after_0_5s_mm=round(float(ctw[late].max()), 2),
                        cross_track_p95_mm=round(float(np.percentile(ct, 95)), 2),
                        ctwd_p95_mm=round(float(np.percentile(ctw, 95)), 2),
                        speed_cv_pct_0_2s=cv(20), speed_cv_pct_1s=cv(100)))
    return out


def touch_off(tk, Qs, sigmas=(0.5, 1.0, 2.0), n=300):
    """Same draws as seam_test.calibration (seed 1): worst tip error along the path, raw and after subtracting the
    error at the first point."""
    rng = np.random.default_rng(1)
    base = [tk.fk(q)[0] for q in Qs[::5]]
    out = {}
    for sg in sigmas:
        raw, res = [], []
        for _ in range(n):
            dq = rng.normal(0, sg * S.D2R, 5)
            e = np.array([tk.fk(q + dq)[0] - b for q, b in zip(Qs[::5], base)])
            raw.append(np.linalg.norm(e, axis=1).max())
            res.append(np.linalg.norm(e - e[0], axis=1).max())
        out[f'{sg}'] = dict(raw_mm_median=round(1000 * float(np.median(raw)), 2),
                            raw_mm_p95=round(1000 * float(np.percentile(raw, 95)), 2),
                            after_touch_off_mm_median=round(1000 * float(np.median(res)), 2),
                            after_touch_off_mm_p95=round(1000 * float(np.percentile(res, 95)), 2))
    return out


if __name__ == '__main__':
    T0 = time.time()
    a = S.a
    os.makedirs(a.out, exist_ok=True)
    beta = float(a.mounts)
    items, tkw, seams = S.weld_feasibility(beta, 0.0)[1:]
    sf, opts, tks, pads = S.solder_feasibility(beta, 0.0)
    wp, wseq = S.weld_best_path(tkw, items, seams)
    sp_, sseq = S.solder_best_path(tks, opts, pads)
    R = dict(mount_deg=beta, order=wp and wp['order_best'])
    _, wgeoms = S.weld_parts()
    R['execution'] = {}
    if wseq:
        Qw, lw, rw = S.weld_trajectory(tkw, wseq)
        for tag, servo, bus in (('fitted servos, 30 Hz bus', 'fitted', 'raw_sync'),
                                ('fitted servos, 6 Hz bus', 'fitted', 'raw_serial'),
                                ('ideal servos, 30 Hz bus', None, 'raw_sync')):
            ts, qs, ip, ab = S.run_on_rig(beta, wgeoms, Qw, servo, bus, 'executor')
            R['execution'][tag] = dict(aborted=ab, weld=weld_samples(tkw, Qw, lw, wseq, qs, ip))
            print(tag, R['execution'][tag], flush=True)
    allq = [q for it in wseq for q in it['Q']]
    R['touch_off'] = dict(weld=touch_off(tkw, allq) if allq else None,
                          solder=touch_off(tks, [o['q'] for _, o in sseq]) if sseq else None)
    # per seam too: a touch-off at each seam's start
    R['touch_off_per_seam'] = {it['seam']: touch_off(tkw, list(it['Q'])) for it in wseq}
    R['wall_s'] = round(time.time() - T0, 1)
    print('touch-off', json.dumps(R['touch_off']), '\nper seam', json.dumps(R['touch_off_per_seam']),
          '\nwall', R['wall_s'], flush=True)
    json.dump(R, open(os.path.join(a.out, 'analysis.json'), 'w'), indent=1, default=float)
