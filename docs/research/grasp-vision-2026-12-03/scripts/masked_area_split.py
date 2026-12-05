import sys, json, numpy as np, trimesh
sys.path.insert(0, sys.argv[1]); import masked_fit as mf
M, G, C = sys.argv[2], sys.argv[3], sys.argv[4]
cam = mf.make_cam(C, mf.rectify_R1(C))
tr = {(t['arm'], t['episode']): t for t in json.load(open(f'{G}/maskC/tracks_c.json'))}
for md in ['/home/user/v2d-track3/meshes/library_v2', '/home/user/v2d-track3/meshes/variants_20261204/v5mix']:
    try: m = trimesh.load(f'{md}/blue_cup.glb', force='mesh'); print(md.split('/')[-1], 'blue_cup extents mm', np.round(np.sort(m.extents)*1000,1), 'area cm2', round(m.area*1e4,1))
    except Exception as e: print(md, e)
for ep in (13, 22, 12, 21):
    Z = np.load(f'{M}/ep{ep}/masks.npz'); shp = tuple(Z['shape']); mn = [str(x) for x in Z['names']]
    out = {}
    for arm in ('v2', 'v5mix'):
        t = tr[(arm, ep)]; P = np.load(t['poses']); names = [k[6:] for k in P.files if k.startswith('cam_T_')]
        objs = {n: np.asarray(trimesh.sample.sample_surface(trimesh.load(f"{t['mesh_dir']}/{n}.glb", force='mesh'), 60000, seed=0)[0]) for n in names}
        a = []
        for k in range(0, shp[0], 12):
            Sx = mf.silhouettes(cam, objs, {n: P[f'cam_T_{n}'][k].astype(float) for n in names}, 0.5, shp[2], shp[3])['blue_cup']
            Mk = np.unpackbits(Z['masks'][k, mn.index('blue_cup')], axis=-1, count=shp[3]).astype(bool)
            a.append([Sx.sum(), Mk.sum(), (Sx & Mk).sum(), (Sx & ~Mk).sum(), (Mk & ~Sx).sum()])
        a = np.array(a, float); out[arm] = a
        print(ep, arm, 'render px', int(np.median(a[:,0])), 'mask px', int(np.median(a[:,1])), 'render outside mask', int(np.median(a[:,3])), 'mask uncovered', int(np.median(a[:,4])), 'iou', round(float(np.median(a[:,2]/(a[:,0]+a[:,1]-a[:,2]))),3))
