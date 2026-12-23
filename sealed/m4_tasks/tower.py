"""Tower: stack three square blocks into one tower, the widest at the bottom and the narrowest at the top
(milestone 4, sealed task 1; written for the study, not learned from a video: SKILL is empty).

Set-up: three wooden toy blocks with square top faces of three clearly different widths lie on the table, each at
a random place and turned by a random angle about the vertical. The task: put the middle-sized block on the widest
one and the narrowest on the middle one, each roughly centred on the block below, so that the tower stands on its
own.

Design choices (labelled): block widths 4.2-4.6 / 3.3-3.7 / 2.4-2.8 cm (at least 5 mm apart, so the sizes can be
told apart with the depth camera), heights 0.55-0.75 of the width (the finished tower is at most 8 cm tall: the
SO-101 holds its gripper vertical only up to a TCP height of about 10 cm), 12-60 g, friction 0.4-0.9; all within
13-21 cm of the base axis at azimuths -50 to +25 deg, at least 4.5 cm of free table between two blocks so the jaws
fit. The fixed RGB-D camera of the other tasks, with their calibration error.

The physical test: after the program returns the arm holds still for STAND_S more seconds; then finish() reads the
blocks' poses (the only place that reads the simulator's object state).
"""
from dataclasses import dataclass, field

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'not_stacked', 'wrong_order', 'off_centre',
            'toppled', 'time_limit')
METRICS = ('levels', 'off_mid_mm', 'off_top_mm', 'max_tilt_deg', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
WIDTHS = ((0.042, 0.046), (0.033, 0.037), (0.024, 0.028))     # widest, middle, narrowest (m)
H_OVER_W = (0.55, 0.75)
STAND_S = 1.0                     # s the arm holds still after the program before the blocks are scored
REST_TOL = 0.004                  # a block rests on another: its bottom within this of the other's top (m)
TILT_MAX_DEG = 10.0               # standing: a block's top face within this of horizontal
CENTRE_TOL = 0.010                # centred: within this of the centre of the block below (horizontal, m)
MOVED = 0.02                      # a block more than this from where it started has been moved (m)
COLOURS = ((0.80, 0.30, 0.25, 1), (0.25, 0.55, 0.80, 1), (0.95, 0.80, 0.25, 1), (0.35, 0.70, 0.40, 1),
           (0.85, 0.55, 0.20, 1), (0.60, 0.40, 0.75, 1))


@dataclass
class Block:
    w: float = 0.04               # width of the square top face (m)
    h: float = 0.025              # height (m)
    xy: tuple = (0.18, 0.0)       # bottom centre on the table
    yaw: float = 0.0              # rad about the vertical
    mass: float = 0.03
    friction: float = 0.6
    rank: int = 0                 # 0 = widest, 1 = middle, 2 = narrowest
    rgba: tuple = COLOURS[0]


@dataclass
class TowerScene:
    blocks: list = field(default_factory=list)     # body block<i> is blocks[i] (ranks in random order)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    order = rng.permutation(3)                     # which body holds which size
    cols = rng.permutation(len(COLOURS))[:3]
    for _ in range(1000):
        blocks = []
        for i in range(3):
            rank = int(order[i])
            w = rng.uniform(*WIDTHS[rank])
            r, a = rng.uniform(0.13, 0.21), np.radians(rng.uniform(-50, 25))
            blocks.append(Block(w=float(w), h=float(w * rng.uniform(*H_OVER_W)),
                                xy=(float(r * np.cos(a)), float(r * np.sin(a))), yaw=float(rng.uniform(0, np.pi / 2)),
                                mass=float(rng.uniform(0.012, 0.06)), friction=float(rng.uniform(0.4, 0.9)),
                                rank=rank, rgba=tuple(COLOURS[cols[i]])))
        ok = True
        for i in range(3):
            for j in range(i + 1, 3):
                bi, bj = blocks[i], blocks[j]
                need = (bi.w + bj.w) / np.sqrt(2) + 0.045
                if np.linalg.norm(np.subtract(bi.xy, bj.xy)) < need:
                    ok = False
        if ok:
            return TowerScene(blocks=blocks, cam_pos=cp, cam_target=ct)
    raise RuntimeError('no scene')


def build(s: TowerScene):
    spec = base_spec(center=(0.17, -0.03, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    for i, b in enumerate(s.blocks):
        body = wb.add_body(name=f'block{i}', pos=[b.xy[0], b.xy[1], 0.0002],
                           quat=[np.cos(b.yaw / 2), 0, 0, np.sin(b.yaw / 2)])
        body.add_freejoint(name=f'block{i}')
        body.explicitinertial = True
        body.mass = b.mass
        body.ipos = [0, 0, b.h / 2]
        body.inertia = [b.mass * (b.w ** 2 + b.h ** 2) / 12] * 2 + [b.mass * b.w ** 2 / 6]
        body.add_geom(name=f'block{i}', type=mujoco.mjtGeom.mjGEOM_BOX, size=[b.w / 2, b.w / 2, b.h / 2],
                      pos=[0, 0, b.h / 2], rgba=list(b.rgba), group=1, condim=4,
                      friction=[b.friction, 0.005, 0.0001], solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def block_state(b, P, R):
    """For a block whose body (bottom centre) is at P with rotation R: tilt (deg of its square faces from
    horizontal; a block upside down counts as flat), the centre of its upper square face, of its lower one, and its
    centre."""
    up = R[:, 2] if R[2, 2] >= 0 else -R[:, 2]          # a block upside down lies just as flat
    tilt = float(np.degrees(np.arccos(np.clip(up[2], -1, 1))))
    centre = P + R[:, 2] * b.h / 2
    return dict(tilt=tilt, top=centre + up * b.h / 2, bottom=centre - up * b.h / 2, centre=centre,
                flipped=bool(R[2, 2] < 0))


def rests_on(upper, lower, su, sl):
    """Upper block su resting on lower block sl: its bottom at sl's top (REST_TOL), its centre over sl's top face."""
    dz = su['bottom'][2] - sl['top'][2]
    off = float(np.linalg.norm(su['centre'][:2] - sl['top'][:2]))
    return abs(dz) < REST_TOL and off < lower.w / 2, off


def finish(rb, d, truth, s, log, result, recorder):
    """Success: the middle block rests on the widest, the narrowest on the middle one (bottom within 4 mm of the
    top below, centre over that top face), each centre within 10 mm of the centre of the block below, every block's
    top face within 10 deg of horizontal (upside down counts as horizontal), STAND_S s after the program returned.
    Failure labels: a label the program returned is kept; else toppled (a block tilted more than 10 deg), wrong_order
    (a block rests on a narrower one), off_centre (in order but a centre more than 10 mm off), toppled (a moved block
    ended upside down: it fell over), dropped (a moved block lies on the table, on no other block), not_stacked
    (otherwise: the tower is not complete)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)                           # the arm holds still: does the tower stand on its own?
    by_rank = {b.rank: i for i, b in enumerate(s.blocks)}
    st = {}
    for i, b in enumerate(s.blocks):
        P, R = truth(f'block{i}')
        st[i] = block_state(b, P, R)
    on = {}                                    # on[i] = j: block i rests on block j
    offs = {}
    for i, bi in enumerate(s.blocks):
        for j, bj in enumerate(s.blocks):
            if i != j:
                ok, off = rests_on(bi, bj, st[i], st[j])
                if ok:
                    on[i], offs[i] = j, off
    w0, w1, w2 = by_rank[0], by_rank[1], by_rank[2]
    levels = 1
    for i in range(3):                         # the tallest stack (blocks resting on blocks)
        n, k = 1, i
        while k in on and n < 4:
            k, n = on[k], n + 1
        levels = max(levels, n)
    max_tilt = max(v['tilt'] for v in st.values())
    off_mid = offs.get(w1) if on.get(w1) == w0 else None
    off_top = offs.get(w2) if on.get(w2) == w1 else None
    result.update(levels=levels, off_mid_mm=None if off_mid is None else round(off_mid * 1000, 1),
                  off_top_mm=None if off_top is None else round(off_top * 1000, 1),
                  max_tilt_deg=round(max_tilt, 1),
                  final=[dict(rank=b.rank, centre=np.round(st[i]['centre'], 4).tolist(), tilt=round(st[i]['tilt'], 1),
                              flipped=st[i]['flipped'], on=None if i not in on else s.blocks[on[i]].rank)
                         for i, b in enumerate(s.blocks)])
    if result['failure'] is None:
        moved = [i for i, b in enumerate(s.blocks)
                 if np.linalg.norm(st[i]['bottom'][:2] - np.asarray(b.xy)) > MOVED]
        wrong = any(s.blocks[j].rank > s.blocks[i].rank for i, j in on.items())
        in_order = on.get(w1) == w0 and on.get(w2) == w1
        if max_tilt > TILT_MAX_DEG:
            result['failure'] = 'toppled'
        elif wrong:
            result['failure'] = 'wrong_order'
        elif in_order and max(off_mid, off_top) > CENTRE_TOL:
            result['failure'] = 'off_centre'
        elif in_order:
            result['success'] = True
        elif any(st[i]['flipped'] for i in moved):     # fell over (it can only get upside down by falling)
            result['failure'] = 'toppled'
        elif any(i not in on and not any(on.get(k) == i for k in on) and st[i]['bottom'][2] < REST_TOL
                 for i in moved):
            result['failure'] = 'dropped'
        else:
            result['failure'] = 'not_stacked'
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
