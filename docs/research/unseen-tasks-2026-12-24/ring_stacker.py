"""Ring stacker: put two rings on the peg of a ring-stacker toy, the larger one first and the smaller one on top.

Set-up: a stand (a round base plate with an upright peg in its middle, rounded at the tip) and two flat rings of
clearly different outside diameters, lying flat, stand on the table at random places. The task: thread both rings on
the peg so that the larger ring lies on the base plate and the smaller ring lies on the larger one.

Design choices: rings 48-54 mm and 36-41 mm across, 18-21 mm high, 15-45 g, friction 0.4-0.9; both holes have a
radius 5.5-6.5 mm larger than the peg's; peg 13-16 mm thick, its tip 52-58 mm above the table; base plate 66-76 mm
across, 7-9 mm thick; the stand is a free body (0.3-0.5 kg). All within 13-21 cm of the arm's base axis. The fixed
RGB-D camera of the other tasks, with their calibration error. Only finish() reads the simulator's object state.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, add_ring, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'knocked', 'not_threaded', 'wrong_order',
            'not_seated', 'time_limit')
METRICS = ('n_on', 'big_gap_mm', 'small_gap_mm', 'max_tilt_deg', 'stand_shift_mm', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
STAND_S = 1.0                     # s the arm holds still after the program before scoring
SEAT_TOL = 0.003                  # a ring's underside within this of the surface it should lie on (m)
TILT_MAX_DEG = 5.0                # a seated ring's (and the stand's) largest tilt
SHIFT_MAX = 0.03                  # the stand may not be pushed further than this (m)
N_SEG = 16
FOOT = 0.0004                    # a ring rests on four feet this high (m): few contact points, so it stacks stably


@dataclass
class RingScene:
    big_r: float = 0.0255         # outer radii (m)
    small_r: float = 0.019
    big_h: float = 0.018
    small_h: float = 0.018
    hole_r: float = 0.012         # both holes
    peg_r: float = 0.007
    peg_top: float = 0.055        # tip above the table
    base_r: float = 0.036
    base_t: float = 0.008
    stand_mass: float = 0.4
    big_mass: float = 0.03
    small_mass: float = 0.03
    friction: float = 0.6
    stand_xy: tuple = (0.18, -0.03)
    big_xy: tuple = (0.15, 0.08)
    small_xy: tuple = (0.14, -0.15)
    stand_rgba: tuple = (0.85, 0.72, 0.50, 1)
    big_rgba: tuple = (0.85, 0.2, 0.2, 1)
    small_rgba: tuple = (0.2, 0.45, 0.85, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)


def _polar(rng, r, a):
    rr, aa = rng.uniform(*r), np.radians(rng.uniform(*a))
    return np.array([rr * np.cos(aa), rr * np.sin(aa)])


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    pal = [(0.85, 0.2, 0.2, 1), (0.2, 0.45, 0.85, 1), (0.95, 0.8, 0.2, 1), (0.3, 0.65, 0.35, 1)]
    k = rng.permutation(len(pal))
    peg_r = rng.uniform(0.0065, 0.008)
    s = RingScene(big_r=rng.uniform(0.024, 0.027), small_r=rng.uniform(0.018, 0.0205), big_h=rng.uniform(0.018, 0.021),
                  small_h=rng.uniform(0.018, 0.021), peg_r=peg_r, hole_r=peg_r + rng.uniform(0.0055, 0.0065),
                  peg_top=rng.uniform(0.052, 0.058), base_r=rng.uniform(0.033, 0.038), base_t=rng.uniform(0.007, 0.009),
                  stand_mass=rng.uniform(0.3, 0.5), big_mass=rng.uniform(0.015, 0.045),
                  small_mass=rng.uniform(0.015, 0.045), friction=rng.uniform(0.4, 0.9), big_rgba=pal[k[0]],
                  small_rgba=pal[k[1]], cam_pos=cp, cam_target=ct)
    for _ in range(5000):
        ps = _polar(rng, (0.15, 0.20), (-45, 20))
        pb, pl = _polar(rng, (0.13, 0.21), (-60, 35)), _polar(rng, (0.13, 0.21), (-60, 35))
        gap = lambda a, ra, b, rb: np.linalg.norm(a - b) - ra - rb
        if min(gap(ps, s.base_r, pb, s.big_r), gap(ps, s.base_r, pl, s.small_r),
               gap(pb, s.big_r, pl, s.small_r)) < 0.045:       # room for the jaws
            continue
        s.stand_xy, s.big_xy, s.small_xy = tuple(ps), tuple(pb), tuple(pl)
        return s
    raise RuntimeError('no scene')


def _free_body(wb, name, xy, mass, inertia, com_z):
    b = wb.add_body(name=name, pos=[xy[0], xy[1], 0.0002])
    b.add_freejoint(name=name)
    b.explicitinertial = True
    b.mass, b.ipos, b.inertia = mass, [0, 0, com_z], inertia
    return b


def build(s: RingScene):
    spec = base_spec(center=(0.17, -0.03, 0.04))
    spec.option.noslip_iterations = 5          # as the kit's rack: no creep of a part pinched in the jaws
    wb = spec.worldbody
    kw = dict(solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    M, R = s.stand_mass, s.base_r
    st = _free_body(wb, 'stand', s.stand_xy, M, [M * R ** 2 / 4 + 1e-5] * 2 + [M * R ** 2 / 2], s.base_t)
    g = dict(group=1, condim=4, friction=[0.6, 0.005, 0.0001], rgba=list(s.stand_rgba), **kw)
    st.add_geom(name='stand_base', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[R, s.base_t / 2],
                pos=[0, 0, s.base_t / 2], **g)
    z0, z1 = s.peg_r + 0.0005, s.peg_top - s.peg_r            # a capsule: half-sphere ends (above the table)
    st.add_geom(name='stand_peg', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[s.peg_r, (z1 - z0) / 2],
                pos=[0, 0, (z0 + z1) / 2], **g)
    for name, r, h, m, xy, rgba in (('big', s.big_r, s.big_h, s.big_mass, s.big_xy, s.big_rgba),
                                    ('small', s.small_r, s.small_h, s.small_mass, s.small_xy, s.small_rgba)):
        i = m * (r ** 2 + s.hole_r ** 2)
        b = _free_body(wb, name, xy, m, [i / 4 + m * h ** 2 / 12] * 2 + [i / 2], h / 2)
        r_out = r / np.cos(np.pi / N_SEG)                    # add_ring's outer faces lie on r_out cos(pi/n)
        add_ring(b, name, r_out, h - FOOT, r - s.hole_r, z0=FOOT, n_seg=N_SEG, rgba=rgba, friction=s.friction, bottom=False, group=1,
                 **kw)
        for j in range(4):
            a, rm = np.pi / 2 * j, (r + s.hole_r) / 2
            b.add_geom(name=f'{name}_foot{j}', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.002, 0.002],
                       pos=[rm * np.cos(a), rm * np.sin(a), 0.002], group=1, condim=4, rgba=list(rgba),
                       friction=[s.friction, 0.005, 0.0001], **kw)
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


def finish(rb, d, truth, s, log, result, recorder):
    """Success, STAND_S s after the program returned: both rings are threaded on the peg, the larger ring's underside
    lies on the base plate and the smaller ring's on the larger ring (within 3 mm), both tilted less than 5 deg, the
    stand upright and pushed less than 3 cm. Labels: a label the program returned is kept; else knocked (stand
    tipped or pushed), not_threaded (a ring not around the peg), wrong_order, not_seated (threaded, but not lying
    flat on what is below)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    ps, Rs = truth('stand')
    deg = lambda c: float(np.degrees(np.arccos(np.clip(c, -1, 1))))
    shift = float(np.linalg.norm(ps[:2] - np.asarray(s.stand_xy)))
    st = {}
    for name, h in (('big', s.big_h), ('small', s.small_h)):
        P, R = truth(name)
        c = Rs.T @ (P + R[:, 2] * h / 2 - ps)                # the ring's centre in the stand's frame
        st[name] = dict(z=float(c[2] - h / 2), off=float(np.linalg.norm(c[:2])), tilt=deg(abs(R[:, 2] @ Rs[:, 2])))
        st[name]['on'] = st[name]['off'] < s.hole_r and s.base_t - 0.004 < c[2] < s.peg_top and st[name]['tilt'] < 45
    big, small = st['big'], st['small']
    gb, gs = big['z'] - s.base_t, small['z'] - s.base_t - s.big_h
    tilt = max(big['tilt'], small['tilt'])
    result.update(n_on=int(big['on']) + int(small['on']), big_gap_mm=round(gb * 1000, 1),
                  small_gap_mm=round(gs * 1000, 1), max_tilt_deg=round(tilt, 1), stand_shift_mm=round(shift * 1000, 1), stand_tilt_deg=round(deg(Rs[2, 2]), 1),
                  big_off_mm=round(big['off'] * 1000, 1), small_off_mm=round(small['off'] * 1000, 1))
    if result['failure'] is None:
        if deg(Rs[2, 2]) > TILT_MAX_DEG or shift > SHIFT_MAX:
            result['failure'] = 'knocked'
        elif not (big['on'] and small['on']):
            result['failure'] = 'not_threaded'
        elif small['z'] < big['z']:
            result['failure'] = 'wrong_order'
        elif abs(gb) > SEAT_TOL or abs(gs) > SEAT_TOL or tilt > TILT_MAX_DEG:
            result['failure'] = 'not_seated'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
