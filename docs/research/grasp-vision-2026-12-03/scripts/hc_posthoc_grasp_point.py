"""POST-HOC (after the HC verdicts; no verdict): does the rise of the grasped point (the object's surface sample nearest
Usage: python hc_posthoc_grasp_point.py INPUTS_TEST.json SCORE_HC.json OUT.json
the owner hand at the baseline frame, carried by our track) separate the ep 11 false lift from real pivoting lifts?"""
import json, sys, numpy as np
sys.path.insert(0, '/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts')
import hand_check as hc
from scipy.spatial import cKDTree
I = json.load(open(sys.argv[1])); S_ = json.load(open(sys.argv[2]))
lab = {(t['set'], t['episode'], t['object']): t for t in S_['tracks']}
out = []
for ep, spec in I.items():
    t = np.load(spec['table']); n, d0 = t['plane_n'].astype(float), float(t['plane_d'])
    for st in ('v2', 'v5mix', 'g1'):
        if not spec.get(st): continue
        names, T, O, S, J, M = hc.load(spec[st], spec['hands'], '/home/user/v2d-track3/meshes/library_v2')
        res, _ = hc.run(spec[st], spec['hands'], '/home/user/v2d-track3/meshes/library_v2', spec['table'])
        for o in names:
            tr = lab.get((st, int(ep), o))
            if tr is None or tr['err_median_mm'] > 20 and not (int(ep) == 11 and o == 'blue_cup'): continue
            for ev in res['objects'][o]['rise']:
                for s, r in ev['rises'].items():
                    b, a = r['b'], r['a']
                    palm_b = J[s][b][hc.PALM].mean(0)
                    Sb = hc.apply(O[o][b], S[o]); i = int(cKDTree(Sb).query(palm_b)[1])
                    gp = lambda k: float(hc.apply(O[o][k], S[o][i:i + 1])[0] @ n + d0) * 100
                    out.append({'set': st, 'ep': int(ep), 'object': o, 'k0': ev['k0'], 'hand': s, 'verdict': ev['verdict'],
                                'hand_rise': r['hand_rise_cm'], 'obj_rise': r['obj_rise_cm'], 'grasp_pt_rise': round(gp(a) - gp(b), 2)})
for x in out: print(x)
json.dump(out, open(sys.argv[3], 'w'), indent=1)
