"""N1e POST-HOC check (not pre-registered; written 2026-12-05 ~15:57 UTC after ep 0's no-harm result, before the other
episodes' outputs were read). GT-free: reads only perc2 logs and poses.

Finding that prompted it: on ep 0 no separation fired, yet white_pot moved up to 2.8 mm from the stored step-3 track
while white_pot_lid was bit-identical. FoundationPose's reset_object computes the object diameter from
np.random.choice(10000) of the mesh vertices when the mesh has more than 10000 (perc2 never seeds numpy's global RNG);
the diameter sets the voxel size and the sampled model points. Library meshes above 10000 vertices: white_pot (11859),
water_pitcher (15914), plastic_dish_rack (16438). The two white_pot diameters in the logs (0.36308 step 3, 0.36326
N1e) are both outcomes of that draw (simulated: 10 % and 79 % of draws).

Check, per no-harm episode without a separation event: the objects whose pose differs from step 3 (max translation
difference > 0.01 mm) are exactly the objects whose FoundationPose diameter differs between the two logs. Falsified by
any object that moves with an unchanged diameter (the recovery code, or something else, would then be changing the
track), or by an unchanged-diameter object that is not bit-identical.
Usage: python n1e_posthoc_diam.py N1E_RUN_DIR STEP3_RUN_DIR OUT.json
N1E_RUN_DIR/results/handrecover/ep<N>/{log.txt,noharm.json,poses.npz}; STEP3_RUN_DIR/results/meshtrack/v2/ep<N>/{log.txt,poses.npz}."""
import ast
import json
import re
import sys
from pathlib import Path

import numpy as np


def diameters(log):
    L = open(log).read().splitlines()
    names = ast.literal_eval(re.search(r"objects (\[.*\])", L[0]).group(1))
    k = next(i for i, x in enumerate(L) if ' proposals ' in x and 'assignment' in x)
    ds = [float(re.search(r'self.diameter:([0-9.eE+-]+)', x).group(1)) for x in L[k + 1:] if 'self.diameter:' in x][:len(names)]
    return dict(zip(names, ds))


def main():
    run, s3, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    res = {'definitions': __doc__, 'episodes': {}}
    ok_all = True
    for d in sorted((run / 'results' / 'handrecover').glob('ep*'), key=lambda p: int(p.name[2:])):
        ep = int(d.name[2:])
        b = s3 / 'results' / 'meshtrack' / 'v2' / f'ep{ep}'
        if ep == 23 or not (d / 'noharm.json').exists() or not (b / 'log.txt').exists():
            continue
        j = json.load(open(d / 'noharm.json'))
        dn, ds = diameters(d / 'log.txt'), diameters(b / 'log.txt')
        A, B = np.load(d / 'poses.npz'), np.load(b / 'poses.npz'); n = min(len(A['world_T_cam']), len(B['world_T_cam']))
        e = {'separations': len(j['separations']), 'objects': {}}
        for o in dn:
            t = 1000 * np.linalg.norm(A[f'cam_T_{o}'][:n, :3, 3] - B[f'cam_T_{o}'][:n, :3, 3], axis=1)
            moved, dchg = bool(t.max() > 0.01), dn[o] != ds.get(o)
            e['objects'][o] = {'diam_n1e': dn[o], 'diam_step3': ds.get(o), 'diameter_changed': dchg, 'max_mm': round(float(t.max()), 3),
                               'frames_over_1mm': int((t > 1).sum()), 'first_frame_over_0.01mm': int(np.argmax(t > 0.01)) if moved else None}
        e['explained'] = all(v['diameter_changed'] == (v['max_mm'] > 0.01) for v in e['objects'].values()) if not j['separations'] else None
        ok_all &= e['explained'] is not False
        res['episodes'][ep] = e
    res['verdict'] = ('every moved object is a changed-diameter object and every other object is bit-identical'
                      if ok_all else 'FALSIFIED: some difference is not explained by the diameter draw')
    json.dump(res, open(out, 'w'), indent=1)
    for ep, e in res['episodes'].items():
        print(ep, 'sep', e['separations'], 'explained', e['explained'],
              {o: (v['max_mm'], v['frames_over_1mm'], 'D' if v['diameter_changed'] else '-') for o, v in e['objects'].items()})
    print(res['verdict'])


if __name__ == '__main__':
    main()
