"""When a held part starts to slip: python3 drop_trace.py panda <task or path.py> <seed> [program]. Diagnosis only (reads true poses).
Prints each time the part moves > 1 mm or 2 deg in the hand per 0.1 s, with commanded joint speed / acceleration as share of limit and pad force."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, task, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
prog = sys.argv[4] if len(sys.argv) > 4 else os.path.join(run.PARENT, 'programs5', task + '.py')
run.CFG.update(robot=robot, lib=os.environ.get('LIB', 'changed2'), task=task, program=prog, time_limit=60)
run.use_robot(robot, run.CFG['lib']); run.use_robot = lambda *a: None
import mujoco, numpy as np
from embodiments import twofinger as T
C = T.C
if os.environ.get('PF'):                                         # test: pad friction
    base = harness_spec = __import__('sim.scene').scene.base_spec
    import embodiments.panda as PP
    PP_spec = PP._spec
    def _spec():
        s = PP_spec()
        for f in ('left_finger', 'right_finger'):
            for g in s.body(f).geoms:
                if g.type == mujoco.mjtGeom.mjGEOM_BOX: g.friction[0] = float(os.environ['PF'])
        return s
    PP._spec = _spec
if os.environ.get('SQ'):                                         # test: squeeze (m)
    C.SQUEEZE = float(os.environ['SQ']); sys.modules['actions2.watch'].SQUEEZE = C.SQUEEZE
st = dict(prev=None, A=[], n=0)


def hook(a):
    m, d = a.m, a.d; st['n'] += 1; st['A'].append(a.a_des.copy()); st['A'] = st['A'][-12:]
    if st['n'] % 10: return
    s = m.site('attachment_site').id; Rh, ph = d.site_xmat[s].reshape(3, 3), d.site_xpos[s]
    fb = {m.body(b).id for b in range(m.nbody) if m.body(b).name in ('left_finger', 'right_finger')}
    N, held, side = 0.0, {}, {}
    f = np.zeros(6)
    for i in range(d.ncon):
        c = d.contact[i]; b = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
        o = [x for x in b if x not in fb]
        if len(o) == 1 and o[0] != 0:
            mujoco.mj_contactForce(m, d, i, f); r = m.body_rootid[o[0]]; held[r] = held.get(r, 0) + f[0]; side.setdefault(r, set()).add([x for x in b if x in fb][0])
    held = {k: v for k, v in held.items() if len(side[k]) == 2}
    if not held: st['prev'] = None; return
    k = max(held, key=held.get); R, p = Rh.T @ d.xmat[k].reshape(3, 3), Rh.T @ (d.xpos[k] - ph)
    if st.get('ref', (None,))[0] != k: st['ref'] = (k, R, p, a.t)
    if st['n'] % 50 == 0 and os.environ.get('ALL'):
        q = st['ref']; print('t %.1f in hand since %.1f: %.1f mm %.1f deg | grip %.0f N | hand tilt %.0f part tilt %.0f' % (a.t, q[3], 1000 * np.linalg.norm(p - q[2]), np.degrees(np.arccos(np.clip((np.trace(q[1].T @ R) - 1) / 2, -1, 1))), held[k] / 2, np.degrees(np.arccos(np.clip(-Rh[2, 2], -1, 1))), np.degrees(np.arccos(np.clip(d.xmat[k][8], -1, 1)))))
    if st['prev'] and st['prev'][0] == k:
        dp, dr = np.linalg.norm(p - st['prev'][2]) * 1000, np.degrees(np.arccos(np.clip((np.trace(st['prev'][1].T @ R) - 1) / 2, -1, 1)))
        if dp > 1 or dr > 2:
            A = np.array(st['A']); v = np.diff(A, axis=0) * 100; acc = np.diff(v, axis=0) * 100
            print('t %.2f %s slips %.1f mm %.1f deg | grip %.0f N | speed %.2f acc %.1f of limit | mass %.0f g | tilt %.0f' % (a.t, m.body(k).name, dp, dr, held[k] / 2,
                  (np.abs(v).max(0) / C.DQ_MAX).max(), (np.abs(acc).max(0) / C.DDQ_MAX).max(), 1000 * m.body_subtreemass[k], np.degrees(np.arccos(np.clip(-Rh[2, 2], -1, 1)))))
    st['prev'] = (k, R, p)


import harness4, programs.harness as K
B = harness4.Robot


def robot_(*a, **kw):
    r = B(*a, **kw); r._arm.hooks.append(hook); return r


harness4.Robot = K.Robot = robot_
r = run.one(seed); print(seed, r['success'], r.get('failure'), r.get('error', ''))
