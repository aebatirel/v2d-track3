"""How much room is there between the arm's own links? (geometry only, no task): python3 self_room.py [x y z]
Which pairs of links can meet at all, and for a hand pointing down at x y z (flange, m): the most room any arm position leaves, for each hand direction."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
run.use_robot('panda', 'changed8')
import mujoco, numpy as np
from embodiments import twofinger as T
C = T.C; m = C.arm_spec().compile(); d = mujoco.MjData(m); lo, hi = m.jnt_range[:7].T
G = [g for g in range(m.ngeom) if m.geom_contype[g] | m.geom_conaffinity[g]]
name = lambda g: m.body(int(m.geom_bodyid[g])).name
ok = lambda a, b: m.geom_bodyid[a] != m.geom_bodyid[b] and m.body_weldid[m.body_parentid[m.geom_bodyid[b]]] != m.body_weldid[m.geom_bodyid[a]] and m.body_weldid[m.body_parentid[m.geom_bodyid[a]]] != m.body_weldid[m.geom_bodyid[b]]
P = [(a, b) for i, a in enumerate(G) for b in G[i + 1:] if ok(a, b) and not (name(a)[:4] in ('hand', 'left', 'righ') and name(b)[:4] in ('hand', 'left', 'righ'))]


def room(q, far=0.05, pairs=None):
    d.qpos[:7] = q; mujoco.mj_kinematics(m, d)
    return min((mujoco.mj_geomDistance(m, d, a, b, far, None), name(a) + '-' + name(b)) for a, b in (pairs or P))


if __name__ == '__main__':
    print(len(P), 'pairs', sorted({name(a) + '-' + name(b) for a, b in P}))
    rng = np.random.default_rng(0); N = {}
    for _ in range(3000):
        r, k = room(rng.uniform(lo, hi))
        if r < 0: N[k] = N.get(k, 0) + 1
    print('of 3000 random positions, touching:', N)
