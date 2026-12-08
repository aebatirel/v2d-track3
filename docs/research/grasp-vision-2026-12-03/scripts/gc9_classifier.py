"""GC9 (stepGC8_prereg.md): a grasp-type classifier LEARNED from HOGraspNet's annotated hands (gc9_features.py
cache), tested on held-out subjects, then applied to OUR hands.
  split    train: subject % 5 != 0; test: subject % 5 == 0 (19 subjects), frames with >= 3 vertices within 10 mm
  models   sklearn HistGradientBoostingClassifier (defaults, random_state 0; no tuning), per frame, target = coarse class
           (feix_taxonomy.csv power_class); feature sets 'pose' (28) and 'pose_contact' (48)
  trial    the mean of the frame class probabilities over the trial's frames, argmax
  H-GC9    pose_contact, held-out trials: kappa(coarse) >= 0.40; 95 % CI by cluster bootstrap over sequences (2000, seed 0)
Modes:
  train  FEAT_CACHE FEIX_CSV MODEL_DIR OUT.json   (models are HOGraspNet-derived: scratch only)
  apply  MODEL_DIR MANO_AUX IDMAP GL_SCORE GEM1 OUT.json NAME=DUMP_B,DUMP_D ...   (our hands; GL labels for scoring)"""
import csv
import json
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from gc9_features import hand_feats  # noqa: E402

CL = ('power', 'intermediate', 'precision')


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b)
    cats = sorted(set(a) | set(b)); po = float(np.mean(a == b))
    pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def train(feat, csvf, mdir, out):
    from sklearn.ensemble import HistGradientBoostingClassifier
    tax = {int(r['feix_id']): r for r in csv.DictReader(open(csvf))}
    z = np.load(feat); sel = z['sel']; subj = z['subject']
    co = np.array([tax[int(c)]['power_class'].lower() for c in z['cls']])
    X = {'pose': z['pose'].astype(float), 'pose_contact': np.concatenate([z['pose'], z['contact']], 1).astype(float)}
    tr, te = sel & (subj % 5 != 0), sel & (subj % 5 == 0)
    key = np.array([f'{s}/{t}' for s, t in zip(z['seq'], z['trial'])])
    R = dict(n_train_frames=int(tr.sum()), n_test_frames=int(te.sum()), train_subjects=int(len(np.unique(subj[tr]))),
             test_subjects=sorted(int(s) for s in np.unique(subj[te])), models={})
    Path(mdir).mkdir(parents=True, exist_ok=True)
    for name, x in X.items():
        clf = HistGradientBoostingClassifier(random_state=0).fit(x[tr], co[tr])
        pickle.dump(clf, open(Path(mdir) / f'{name}.pkl', 'wb'))
        pr = clf.predict_proba(x[te]); cls = clf.classes_
        k_te = key[te]; trials = sorted(set(k_te)); lab = {}; pred = {}; seq = {}
        for t in trials:
            i = k_te == t; pred[t] = cls[int(np.argmax(pr[i].mean(0)))]; lab[t] = co[te][i][0]; seq[t] = t.split('/')[0]
        a = [pred[t] for t in trials]; b = [lab[t] for t in trials]
        S = sorted(set(seq.values())); by = defaultdict(list)
        for t in trials:
            by[seq[t]].append(t)
        rng = np.random.default_rng(0); bs = []
        for _ in range(2000):
            T = [t for s in rng.choice(S, len(S)) for t in by[s]]
            k = kappa([pred[t] for t in T], [lab[t] for t in T])
            if k is not None:
                bs.append(k)
        fk = kappa(clf.predict(x[te]), co[te])
        R['models'][name] = dict(trial_kappa=kappa(a, b), ci95=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
                                 trial_accuracy=round(float(np.mean(np.array(a) == np.array(b))), 3), n_trials=len(trials),
                                 n_sequences=len(S), frame_kappa=fk,
                                 power_vs_not_trial_kappa=kappa([x_ == 'power' for x_ in a], [x_ == 'power' for x_ in b]),
                                 confusion={f'{p}|{l}': n for (p, l), n in sorted(Counter(zip(a, b)).items())})
    R['verdict'] = dict(kappa=R['models']['pose_contact']['trial_kappa'],
                        verdict='not falsified' if (R['models']['pose_contact']['trial_kappa'] or 0) >= 0.40 else 'falsified')
    json.dump(R, open(out, 'w'), indent=1)
    print(json.dumps(R, indent=1))


def coarse(l):
    if not l or l.get('view') == 'not_visible' or l.get('contact') != 'prehensile':
        return 'other'
    return l.get('power_class') if l.get('power_class') in CL else 'other'


def apply(mdir, aux, idmf, glf, gemf, out, *sets):
    from gc_classify import vertex_parts
    P = vertex_parts(np.load(aux)); idm = json.load(open(idmf)); gl = json.load(open(glf))['holds']
    gem = {h: coarse(l) for h, l in json.load(open(gemf))['labels'].items()}
    cons = {h: gl[h]['consensus'] for h in gl if gl[h]['consensus'] in CL + ('other',)}
    M = {n: pickle.load(open(Path(mdir) / f'{n}.pkl', 'rb')) for n in ('pose', 'pose_contact')}
    R = {}
    for spec in sets:
        name, dirs = spec.split('='); db, dd = dirs.split(',')
        pred = {n: {} for n in M}
        for hid, h in idm.items():
            z = np.load(Path(db if h['src'] == 'B' else dd) / f"hand_ep{h['ep']}_{h['object']}_{h['hand']}_{h['frames'][0]}.npz")
            pf, cf = hand_feats(z['J'], z['sd'], P, h['hand'])
            for n, clf in M.items():
                x = pf if n == 'pose' else np.concatenate([pf, cf], 1)
                pred[n][hid] = str(clf.classes_[int(np.argmax(clf.predict_proba(x).mean(0)))])
        R[name] = {n: dict(kappa4_vs_gl=kappa([p[h] for h in cons], [cons[h] for h in cons]),
                           power_kappa_vs_gl=kappa([p[h] == 'power' for h in cons], [cons[h] == 'power' for h in cons]),
                           power_kappa_vs_gemini=kappa([p[h] == 'power' for h in idm], [gem[h] == 'power' for h in idm]),
                           pred=dict(Counter(p.values())),
                           confusion_vs_gl={f'{a}|{b}': k for (a, b), k in sorted(Counter((p[h], cons[h]) for h in cons).items())},
                           per_hold=p) for n, p in pred.items()}
    json.dump(R, open(out, 'w'), indent=1)
    print(json.dumps({s: {n: {k: v for k, v in x.items() if k != 'per_hold'} for n, x in r.items()} for s, r in R.items()}, indent=1))


if __name__ == '__main__':
    {'train': train, 'apply': apply}[sys.argv[1]](*sys.argv[2:])
