"""Jar: pour the beads from a cup into a jar and close the jar with its lid (milestone 8, sealed task 1, near;
written for the study, not learned from a video: SKILL is empty).

Set-up: a small cup full of beads, an empty open jar and the jar's lid (flat, with a round knob) stand separately
on the table. The task: pour the beads into the jar, put the cup down upright, and put the lid on the jar.

Physical steps, both of existing kinds: pouring by tilting (sim/pour.py) and covering with a lid held by its knob
(sim/lid.py). New: the goal (the filled jar must end closed), the lid that starts on the table, and the order (the
lid cannot go on first).

Design choices (labelled): cup 2.1-2.5 cm in radius, 6-7 cm tall, 30-45 beads of 7 mm (frictionless, a liquid-like
stand-in, as in sim/pour.py); jar 3.6-4.1 cm in radius, 4.0-4.6 cm tall, 150-250 g; the lid's plate overhangs the
jar by 3 mm, a tapered skirt below it centres it (sim/lid.py's design); knob 9-12 mm in radius. The jar stands where
the arm can both tilt a cup over it and hold a knob above it. The fixed RGB-D camera of the other tasks, with their
calibration error. Only finish() reads the simulator's object state, after the program has returned.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .lid import LID_T, OVERHANG, SKIRT_GAP, SKIRT_H, SKIRT_TAPER
from .pour import BEAD_R, WALL, bead_grid
from .scene import add_cameras, add_ring, base_spec, ring_mesh
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'knocked_jar', 'dropped_cup', 'spilled', 'not_poured',
            'lid_off', 'not_seated', 'time_limit')
METRICS = ('poured_frac', 'spilled_frac', 'left_frac', 'lid_off_mm', 'lid_dz_mm', 'lid_tilt_deg', 'jar_shift_mm',
           'sim_time_s')
SETTLE = 0.6                     # s: the beads settle in the cup
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
JAR_WALL = 0.003
STAND_S = 0.5                    # s the arm holds still after the program before scoring
SEAT_DZ = 0.002                  # lid seated: its plate's underside within this of the rim (m)
SEAT_OFF = SKIRT_GAP + 0.0015    # ... and centred within this (the skirt's play + 1.5 mm)
SEAT_TILT = 3.0                  # ... and level within this (deg)
JAR_TILT, JAR_SHIFT = 10.0, 0.02
CUP_TILT, CUP_Z = 15.0, 0.01
POURED_MIN, SPILLED_MAX = 0.9, 0.1


@dataclass
class JarScene:
    cup_r: float = 0.023
    cup_h: float = 0.065
    cup_xy: tuple = (0.14, 0.09)
    cup_mass: float = 0.045
    n_beads: int = 40
    bead_mass: float = 0.0004
    jar_r: float = 0.038
    jar_h: float = 0.043
    jar_xy: tuple = (0.19, -0.03)
    jar_mass: float = 0.2
    lid_xy: tuple = (0.12, -0.12)
    lid_mass: float = 0.06
    knob_r: float = 0.010
    knob_h: float = 0.018
    friction: float = 0.8            # cup and knob friction
    cup_rgba: tuple = (0.85, 0.85, 0.82, 1)
    jar_rgba: tuple = (0.2, 0.4, 0.8, 1)
    lid_rgba: tuple = (0.85, 0.85, 0.83, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    @property
    def lid_r(self):
        return self.jar_r + OVERHANG


def _in_view(xy, margin):
    return ROI[0] + margin < xy[0] < ROI[1] - margin and ROI[2] + margin < xy[1] < ROI[3] - margin


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    cups = [(0.85, 0.85, 0.82, 1), (0.80, 0.25, 0.20, 1), (0.25, 0.60, 0.35, 1)]
    jars = [(0.20, 0.40, 0.80, 1), (0.92, 0.92, 0.90, 1), (0.75, 0.62, 0.45, 1), (0.60, 0.62, 0.65, 1)]
    lids = [(0.85, 0.85, 0.83, 1), (0.75, 0.20, 0.15, 1), (0.30, 0.45, 0.35, 1)]
    for _ in range(5000):
        rj, aj = rng.uniform(0.190, 0.212), np.radians(rng.uniform(-25, 5))
        side = float(rng.choice([-1.0, 1.0]))                      # the cup on this side of the jar, the lid opposite
        rc, ac = rng.uniform(0.14, 0.18), aj + side * rng.uniform(0.6, 0.85)
        rl, al = rng.uniform(0.13, 0.19), aj - side * rng.uniform(0.6, 0.9)
        s = JarScene(cup_r=rng.uniform(0.021, 0.025), cup_h=rng.uniform(0.060, 0.070),
                     cup_xy=(rc * np.cos(ac), rc * np.sin(ac)), n_beads=int(rng.integers(30, 46)),
                     bead_mass=rng.uniform(0.0003, 0.0006), jar_r=rng.uniform(0.036, 0.041),
                     jar_h=rng.uniform(0.040, 0.046), jar_xy=(rj * np.cos(aj), rj * np.sin(aj)),
                     jar_mass=rng.uniform(0.15, 0.25), lid_xy=(rl * np.cos(al), rl * np.sin(al)),
                     lid_mass=rng.uniform(0.04, 0.09), knob_r=rng.uniform(0.009, 0.012),
                     knob_h=rng.uniform(0.016, 0.020), friction=rng.uniform(0.6, 1.0),
                     cup_rgba=cups[int(rng.integers(len(cups)))], jar_rgba=jars[int(rng.integers(len(jars)))],
                     lid_rgba=lids[int(rng.integers(len(lids)))], cam_pos=cp, cam_target=ct)
        c, j, l = np.asarray(s.cup_xy), np.asarray(s.jar_xy), np.asarray(s.lid_xy)
        if not (_in_view(c, 0.04) and _in_view(j, s.lid_r + 0.01) and _in_view(l, s.lid_r + 0.005)):
            continue
        if np.linalg.norm(c - j) < s.cup_r + s.jar_r + 0.035 or np.linalg.norm(l - j) < s.lid_r + s.jar_r + 0.025:
            continue
        if np.linalg.norm(c - l) < s.cup_r + s.lid_r + 0.035 or np.linalg.norm(l) - s.lid_r < 0.075:
            continue
        return s
    raise RuntimeError('no scene')


def build(s: JarScene):
    spec = base_spec(center=(0.17, 0.0, 0.05))
    wb = spec.worldbody
    for name, r, h, xy, rgba, mass, wall, mu in (
            ('cup', s.cup_r, s.cup_h, s.cup_xy, s.cup_rgba, s.cup_mass, WALL, s.friction),
            ('jar', s.jar_r, s.jar_h, s.jar_xy, s.jar_rgba, s.jar_mass, JAR_WALL, 0.7)):
        b = wb.add_body(name=name, pos=[xy[0], xy[1], 0])
        b.add_freejoint(name=name)
        b.explicitinertial = True
        b.mass = mass
        b.ipos = [0, 0, 0.4 * h]
        ixx = mass * (3 * r ** 2 + h ** 2) / 12
        b.inertia = [ixx, ixx, mass * r ** 2 / 2]
        v, f = ring_mesh(r, h, wall)
        spec.add_mesh(name=f'{name}_vis', uservert=v.ravel().tolist(), userface=f.ravel().tolist())
        b.add_geom(name=f'{name}_vis', type=mujoco.mjtGeom.mjGEOM_MESH, meshname=f'{name}_vis', contype=0,
                   conaffinity=0, group=1, rgba=list(rgba), density=0)
        add_ring(b, name, r, h, wall, n_seg=28, friction=mu)

    # the lid: plate, tapered skirt below it, knob on top (body origin: the plate's underside centre), on the table
    lid = wb.add_body(name='lid', pos=[s.lid_xy[0], s.lid_xy[1], SKIRT_H + 0.0003])
    lid.add_freejoint(name='lid')
    lid.explicitinertial = True
    lid.mass = s.lid_mass
    lid.ipos = [0, 0, LID_T]
    lid.inertia = [s.lid_mass * s.lid_r ** 2 / 4] * 2 + [s.lid_mass * s.lid_r ** 2 / 2]
    lid.add_geom(name='lid_plate', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[s.lid_r, LID_T / 2, 0],
                 pos=[0, 0, LID_T / 2], rgba=list(s.lid_rgba), group=1, friction=[0.6, 0.005, 0.0001], condim=4)
    add_ring(lid, 'skirt', s.jar_r - JAR_WALL - SKIRT_GAP, SKIRT_H, 0.002, z0=-SKIRT_H, n_seg=24, bottom=False,
             friction=0.5, taper=SKIRT_TAPER)
    lid.add_geom(name='knob', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[s.knob_r, s.knob_h / 2, 0],
                 pos=[0, 0, LID_T + s.knob_h / 2], rgba=[0.2, 0.2, 0.22, 1], group=1, condim=4,
                 friction=[s.friction, 0.005, 0.0001])

    for i, p in enumerate(bead_grid(s.cup_r - WALL, s.n_beads)):
        b = wb.add_body(name=f'bead{i}', pos=[s.cup_xy[0] + p[0], s.cup_xy[1] + p[1], p[2]])
        b.add_freejoint()
        b.explicitinertial = True
        b.ipos = [0, 0, 0]
        b.mass = s.bead_mass
        b.inertia = [0.4 * s.bead_mass * BEAD_R ** 2] * 3
        # as sim/pour.py: frictionless (condim 1, and priority so that the bead's contact model wins)
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[BEAD_R, 0, 0], rgba=[0.95, 0.6, 0.1, 1], group=1,
                   condim=1, priority=1, solref=[0.006, 1])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.30), view_target=(0.15, -0.01, 0.05))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def _tilt(R):
    return float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))))


def finish(rb, d, truth, s, log, result, recorder):
    """Success: at least 90 % of the beads are in the jar and at most 10 % are outside both vessels, the cup stands
    upright on the table, and the lid sits on the jar (its plate's underside within 2 mm of the rim, centred within
    4.5 mm, level within 3 deg), the jar upright and within 2 cm of where it stood. Failure labels: a label the
    program returned is kept; else, in this order, knocked_jar, spilled (more than 10 % outside both), dropped_cup
    (the cup is not standing upright on the table), not_poured (less than 90 % in the jar), lid_off (the lid is not
    over the jar), not_seated (the lid is over the jar but does not sit on it)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pc, Rc = truth('cup')
    pj, Rj = truth('jar')
    pl, Rl = truth('lid')

    def inside(p, c, R, r, h, wall):
        loc = R.T @ (p - c)
        return np.linalg.norm(loc[:2]) < r - wall and -0.002 < loc[2] < h + 0.004

    B = [truth(f'bead{i}')[0] for i in range(s.n_beads)]
    n = len(B)
    nj = sum(bool(inside(p, pj, Rj, s.jar_r, s.jar_h, JAR_WALL)) for p in B)
    nc = sum(bool(inside(p, pc, Rc, s.cup_r, s.cup_h, WALL)) for p in B)
    shift = float(np.linalg.norm(pj[:2] - np.asarray(s.jar_xy)))
    off = float(np.linalg.norm(pl[:2] - pj[:2]))
    dz = float(pl[2] - (pj[2] + s.jar_h))
    result.update(poured_frac=round(nj / n, 3), left_frac=round(nc / n, 3), spilled_frac=round((n - nj - nc) / n, 3),
                  n_beads=n, lid_off_mm=round(off * 1000, 1), lid_dz_mm=round(dz * 1000, 1),
                  lid_tilt_deg=round(_tilt(Rl), 1), jar_shift_mm=round(shift * 1000, 1),
                  jar_tilt_deg=round(_tilt(Rj), 1), cup_tilt_deg=round(_tilt(Rc), 1))
    if result['failure'] is None:
        if _tilt(Rj) > JAR_TILT or shift > JAR_SHIFT:
            result['failure'] = 'knocked_jar'
        elif (n - nj - nc) / n > SPILLED_MAX:
            result['failure'] = 'spilled'
        elif _tilt(Rc) > CUP_TILT or pc[2] > CUP_Z:
            result['failure'] = 'dropped_cup'
        elif nj / n < POURED_MIN:
            result['failure'] = 'not_poured'
        elif off > s.jar_r:
            result['failure'] = 'lid_off'
        elif not (abs(dz) < SEAT_DZ and off < SEAT_OFF and _tilt(Rl) < SEAT_TILT):
            result['failure'] = 'not_seated'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
