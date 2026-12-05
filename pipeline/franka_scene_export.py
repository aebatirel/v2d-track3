"""Export the simulator's own object and support geometry (FlashCHORD scene for one reference) for the standalone
MuJoCo Franka-gripper test (stepF1). Run with the FlashCHORD venv from the FlashCHORD directory (FC set). GT-free: it
builds the scene from OUR reference parquet; object poses are not read here.
Usage: franka_scene_export.py REF.parquet OUT.npz
Writes per object: mass, COM, inertia (body frame), and its collision hulls (vertices in the body frame, after the
shape's local transform and scale) with friction; the support shapes (type, world pose, size); the ground plane; and the
simulator options (fps, solver settings)."""
import dataclasses, json, os, sys
import numpy as np
import warp as wp
from hydra import compose, initialize_config_dir
from flash_chord.configuration import instantiate_typed
from flash_chord.embodiments.base import Embodiment
from flash_chord.envs.rl import RLEnvConfig
from flash_chord.scene.collision import CollisionPolicy
from flash_chord.scene.setup import setup_scene
import newton
from scipy.spatial.transform import Rotation as R

ref, out = sys.argv[1], sys.argv[2]
with initialize_config_dir(version_base='1.3', config_dir=os.path.abspath('src/flash_chord/configs')):
    cfg = compose(config_name='train_flash_sac', overrides=['experiment=sharpa_flash_sac', f"task.parquet='{ref}'", 'embodiment=sharpa_hands_mid'])
env_config = dataclasses.replace(instantiate_typed(cfg.env, RLEnvConfig), auto_reset=False, voc_scale=0.0)
emb = instantiate_typed(cfg.embodiment, Embodiment); col = instantiate_typed(cfg.collision, CollisionPolicy)
wp.set_device('cpu')
st = setup_scene(parquet=ref, control_fps=env_config.sim.fps, motion_speed=1.0, embodiment=emb, collision=col, world_count=1,
                 include_support=True, decompose_objects=True)
m = st.scene.model
bl = list(m.body_label); sl = list(m.shape_label); sb = m.shape_body.numpy(); stype = m.shape_type.numpy()
tf = m.shape_transform.numpy(); sc = m.shape_scale.numpy(); mu = m.shape_material_mu.numpy()
mut = m.shape_material_mu_torsional.numpy(); mur = m.shape_material_mu_rolling.numpy(); src = list(m.shape_source); flags = m.shape_flags.numpy(); COLLIDE = int(newton.ShapeFlags.COLLIDE_SHAPES)
names = {}
for k in dir(newton.GeoType):
    if k.isupper():
        try: names[int(getattr(newton.GeoType, k))] = k
        except Exception: pass
res = dict(sim=json.dumps(dataclasses.asdict(env_config.sim)), geotypes=json.dumps(names))
objs = [b for b in bl if b.startswith('track3_')]
bq = m.body_q.numpy(); com = m.body_com.numpy(); mass = m.body_mass.numpy(); inert = m.body_inertia.numpy()
for b in objs + ['support']:
    i = bl.index(b); key = b.split('/')[0].replace('track3_', '') if b != 'support' else 'support'
    res[f'{key}__mass'] = mass[i]; res[f'{key}__com'] = com[i]; res[f'{key}__inertia'] = inert[i]; res[f'{key}__body_q0'] = bq[i]
    k = 0
    for s in np.where((sb == i) & ((flags & COLLIDE) != 0))[0]:   # collision shapes only (the visual mesh is not)
        t = tf[s]; p, q = t[:3], t[3:7]  # xyzw
        res[f'{key}__shape{k}_type'] = names.get(int(stype[s]), str(stype[s])); res[f'{key}__shape{k}_pos'] = p; res[f'{key}__shape{k}_quat_xyzw'] = q
        res[f'{key}__shape{k}_scale'] = sc[s]; res[f'{key}__shape{k}_mu'] = np.array([mu[s], mut[s], mur[s]])
        if src[s] is not None and hasattr(src[s], 'vertices'):
            v = np.asarray(src[s].vertices, float) * sc[s]; res[f'{key}__shape{k}_verts_local'] = v
            res[f'{key}__shape{k}_verts_body'] = R.from_quat(q).apply(v) + p
        k += 1
    res[f'{key}__nshapes'] = k
gp = [s for s in range(len(sl)) if sb[s] < 0 and (flags[s] & COLLIDE)]
for j, s in enumerate(gp):
    res[f'ground{j}_type'] = names.get(int(stype[s]), str(stype[s])); res[f'ground{j}_pos'] = tf[s][:3]; res[f'ground{j}_quat_xyzw'] = tf[s][3:7]
    res[f'ground{j}_scale'] = sc[s]; res[f'ground{j}_mu'] = np.array([mu[s], mut[s], mur[s]])
res['objects'] = np.array([o.split('/')[0].replace('track3_', '') for o in objs])
np.savez(out, **res)
print('objects', res['objects'].tolist(), {o: int(res[f'{o}__nshapes']) for o in res['objects'].tolist() + ['support']},
      'support types', [res[f'support__shape{k}_type'] for k in range(int(res['support__nshapes']))], 'ground', [res[f'ground{j}_type'] for j in range(len(gp))])
for o in res['objects'].tolist():
    print(o, 'mass', res[f'{o}__mass'], 'com', np.round(res[f'{o}__com'], 4), 'q0', np.round(res[f'{o}__body_q0'], 4), 'mu', res[f'{o}__shape0_mu'], 'type0', res[f'{o}__shape0_type'])
print('support', {k_: (np.round(res[k_], 4).tolist() if hasattr(res[k_], 'shape') else res[k_]) for k_ in res if k_.startswith('support__shape0')})
print('sim', res['sim'])
