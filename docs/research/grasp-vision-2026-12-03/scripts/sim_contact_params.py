import os, sys, dataclasses, numpy as np
import warp as wp
from hydra import compose, initialize_config_dir
from flash_chord.configuration import instantiate_typed
from flash_chord.embodiments.base import Embodiment
from flash_chord.envs.rl import RLEnv, RLEnvConfig
from flash_chord.scene.collision import CollisionPolicy
from flash_chord.scene.setup import setup_scene
ref = sys.argv[1]
off = [f'termination.{k}.enabled=false' for k in ('wrist_position', 'object_position', 'object_orientation', 'reference_end')]
with initialize_config_dir(version_base='1.3', config_dir=os.path.abspath('src/flash_chord/configs')):
    cfg = compose(config_name='train_flash_sac', overrides=['experiment=sharpa_flash_sac', f"task.parquet='{ref}'"] + off + ['embodiment=sharpa_hands_mid'])
env_config = dataclasses.replace(instantiate_typed(cfg.env, RLEnvConfig), auto_reset=False, voc_scale=0.0)
emb = instantiate_typed(cfg.embodiment, Embodiment); col = instantiate_typed(cfg.collision, CollisionPolicy)
wp.set_device('cpu')
st = setup_scene(parquet=ref, control_fps=env_config.sim.fps, motion_speed=1.0, embodiment=emb, collision=col, world_count=1, include_support=True, decompose_objects=True)
env = RLEnv(st.scene, st.reference, config=env_config)
def find(o, d=0, seen=set()):
    if id(o) in seen or d > 3: return []
    seen.add(id(o)); out = [o] if hasattr(o, 'mjw_model') else []
    for k in list(getattr(o, '__dict__', {}).keys()):
        v = getattr(o, k, None)
        if v is not None and not isinstance(v, (int, float, str, bool, np.ndarray)) and type(v).__module__.split('.')[0] in ('flash_chord', 'newton'):
            out += find(v, d + 1, seen)
    return out
sv = find(env)[0]; m = sv.mjw_model
print('opt timestep', float(m.opt.timestep.numpy().ravel()[0]) if hasattr(m.opt.timestep, 'numpy') else m.opt.timestep, 'cone', m.opt.cone, 'opt fields', [k for k in dir(m.opt) if not k.startswith('_')][:40])
cd = m.geom_condim.numpy(); fr = m.geom_friction.numpy().reshape(-1, 3); sr = m.geom_solref.numpy().reshape(-1, 2) if m.geom_solref.numpy().ndim <= 2 else m.geom_solref.numpy()[0]
mdl = st.scene.model; lab = list(mdl.shape_label) if hasattr(mdl, 'shape_label') else []
print('n geoms', len(cd), 'condim values', dict(zip(*np.unique(cd, return_counts=True))))
fr2 = fr if fr.shape[0] == len(cd) else fr[-len(cd):]
print('friction (slide, torsion, roll) unique', np.unique(np.round(fr2, 4), axis=0)[:8].tolist())
sr2 = sr if sr.shape[0] == len(cd) else sr[-len(cd):]
print('solref unique', np.unique(np.round(sr2, 4), axis=0)[:6].tolist())
print('shape labels sample', [l for l in lab if 'track3' in l][:4], [l for l in lab if 'index' in l][:3])
# finger joint gains
ke = mdl.joint_target_ke.numpy(); jl = list(mdl.joint_label); 
print('finger kp sample', {jl[i] if i < len(jl) else i: float(ke[i]) for i in range(len(ke)) if ke[i] > 0}.__len__(), sorted(set(np.round(ke[ke > 0], 3).tolist()))[:10])
el = mdl.joint_effort_limit.numpy(); print('effort limits unique', sorted(set(np.round(el, 3).tolist()))[:10])
