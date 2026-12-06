"""F3 post-hoc diagnostics (GT-free: our reference, the sim traces of the exact copy, the floor-only check).
Per included hold and arm: the held object's floor-only drift, the sim object's distance from the reference at g - 10 and g,
jaw-object contacts and jaw opening at g, g+3, g+8, g+15, mid-hold and hold end, the planned grasp width, and the
pad penetration estimate (planned width - jaw opening at g+3 when the jaws touch the object).
Usage: f3_diag.py HOLDS.json RUNS_DIR ARMS_ROOT [PREFIX] > out.txt   (ARMS_ROOT holds ep<N>_copied/...)"""
import glob, json, os, sys
import numpy as np, pyarrow.parquet as pq

H = json.load(open(sys.argv[1])); RUNS, AR = sys.argv[2], sys.argv[3]; PRE = sys.argv[4] if len(sys.argv) > 4 else ''
out = []
for ep in sorted(H, key=int):
    for h in H[ep]:
        if not h['included']: continue
        hive = glob.glob(f'{AR}/ep{ep}_copied/processed/*/robot_name=sharpa_wave')[0]
        tb = pq.read_table(hive + '/ref_gl_ilc.parquet'); names = tb.column('object_body_names')[0].as_py()
        OP = np.array(tb.column('object_body_position')[0].as_py(), float).reshape(-1, len(names), 3)
        j = names.index(h['object']); g = h['g']; h0, e = h['hold']
        for arm in ('R0', 'R70', 'RS'):
            d = f'{RUNS}/{PRE}{arm}_ep{ep}_h{h["phase"]}'
            if not os.path.exists(d + '/scores.json'): continue
            fl = [l for l in open(d + '.log') if l.startswith('FLOOR ')][0]
            drift = json.loads(fl.split(' ', 1)[1].rsplit(' ', 1)[0])['max_drift_cm'][h['object']]
            S = json.load(open(d + '/scores.json')); g1 = S['holds'][0]['arms'].get('G1')
            row = dict(ep=int(ep), object=h['object'], arm=arm, g=g, floor_drift_cm=drift)
            if g1 is None:
                row['G1'] = False; out.append(row); continue
            t = np.load(d + '/trace_G1.npz'); T = len(t['SP'])
            fr = [min(f, T - 1) for f in (g, g + 3, g + 8, g + 15, (h0 + e) // 2, e)]
            nc = [int(t['NC'][f, 0].sum()) for f in fr]; jaw = [round(2000 * float(t['JQ'][f, 0].mean()), 1) for f in fr]
            x = S['arms']['G1'][h['object']]
            row.update(G1=True, width_mm=g1['width_mm'], F_N=g1['F_N'], approach_up=g1['approach_up'],
                       sim_ref_cm_g10=round(100 * float(np.linalg.norm(t['SP'][max(g - 10, 0), j] - OP[max(g - 10, 0), j])), 1),
                       sim_ref_cm_g=round(100 * float(np.linalg.norm(t['SP'][g, j] - OP[g, j])), 1),
                       contacts=nc, jaw_mm=jaw, pen_est_mm_g3=(round(g1['width_mm'] - jaw[1], 1) if nc[1] > 0 else None),
                       on_path=x['on_path'], lift=x['lift'], exact_on_path=x['copies'][0]['on_path'])
            out.append(row)
for r in out:
    if not r['G1']:
        print(f'{r["ep"]:>2} {r["object"]:<15} {r["arm"]:<3} no G1 (floor drift {r["floor_drift_cm"]} cm)'); continue
    print(f'{r["ep"]:>2} {r["object"]:<15} {r["arm"]:<3} g{r["g"]:<3} drift {r["floor_drift_cm"]:>5.1f} | sim-ref g-10 {r["sim_ref_cm_g10"]:>4.1f} g {r["sim_ref_cm_g"]:>4.1f} cm | '
          f'w {r["width_mm"]:>4.1f} F {r["F_N"]:>4.0f} up {r["approach_up"]:+.2f} | contacts {r["contacts"]} jaw {r["jaw_mm"]} | pen@g+3 {r["pen_est_mm_g3"]} | '
          f'on {r["on_path"]}/8 lift {r["lift"]}/8')
print('JSON', json.dumps(out))
