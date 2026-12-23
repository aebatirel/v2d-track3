"""Shape sorter: drop a cube and a cylinder into a toy shape-sorter box, each through the hole of its own shape
(milestone 4, sealed task 3; written for the study, not learned from a video: SKILL is empty).

Set-up: a shape-sorter box (a closed box whose lid has a round hole and a square hole, side by side along the
box) stands on the table. A cube and a cylinder (standing on its end) lie beside it, each turned by a random angle.
The task: put both pieces into the box. Each piece fits only through its own hole, and the cube only when it is
turned to line up with the square hole: the holes leave 2 mm per side, with a 2 mm 45-degree bevel around the top
edge of each hole.

Why each piece fits only its own hole (geometry, checked in sample_scene): the cylinder is 2 mm wider than the
square hole; the cube's face diagonal is at least 2.4 mm wider than the round hole (a cube's smallest cross-section
is a face, so tilting it does not help).

Design choices (labelled): cube 30-34 mm; cylinder 6 mm wider than the cube, 26-32 mm tall; holes 4 mm wider than
their piece; lid 5 mm thick, its top 44-47 mm above the table (a cube standing inside fits under the lid); each
hole in a square cell 34 mm wider than the cube; which end of the box has the round hole is random; the box is a
free body (0.3-0.5 kg) that the arm can shove. Pieces 15-45 g, friction 0.5-0.9. The holes are 13-21.5 cm from the
arm's base axis, the pieces 12-21 cm, at least 6 cm from the box and 9 cm apart. The fixed RGB-D camera of the
other tasks, with their calibration error. Only finish() reads the simulator's object state, after the program
has returned.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'not_inserted', 'stuck', 'knocked', 'time_limit')
METRICS = ('n_in', 'cube_in', 'cyl_in', 'box_shift_mm', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
CLEAR = 0.002                     # hole minus piece, per side (m)
LID_T = 0.005                     # lid thickness
BEVEL = 0.002                     # 45-degree bevel at the top edge of each hole
WALL = 0.005
FLOOR_T = 0.004
RIM = 0.012                       # lid between the round hole and its cell's edge
N_SEG = 20                        # the round hole: a regular 20-gon (apothem = the hole's radius)
STAND_S = 0.5
KNOCK_DEG = 20.0                  # the box tipped more than this = knocked


@dataclass
class SorterScene:
    cube: float = 0.032           # cube edge
    cyl_d: float = 0.038          # cylinder diameter (cube + 6 mm)
    cyl_h: float = 0.028
    box_h: float = 0.045          # lid top above the table
    round_first: bool = True      # the round hole is at the box's -x end
    box_xy: tuple = (0.19, -0.05) # box centre
    box_yaw: float = 1.5          # azimuth of the box's long axis
    box_mass: float = 0.4
    cube_xy: tuple = (0.15, 0.08)
    cube_yaw: float = 0.3
    cyl_xy: tuple = (0.14, -0.16)
    cube_mass: float = 0.03
    cyl_mass: float = 0.03
    friction: float = 0.7
    box_rgba: tuple = (0.9, 0.75, 0.2, 1)
    cube_rgba: tuple = (0.85, 0.2, 0.2, 1)
    cyl_rgba: tuple = (0.2, 0.45, 0.85, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    # --- derived geometry (box frame: origin at the bottom centre, x along the long axis)
    @property
    def sq_hole(self):
        return self.cube + 2 * CLEAR

    @property
    def round_r(self):
        return self.cyl_d / 2 + CLEAR

    @property
    def cell(self):
        return 2 * self.round_r + 2 * RIM

    def hole_centres(self):
        """Box-frame x of the round and the square hole's centres."""
        c = self.cell / 2
        return (-c, c) if self.round_first else (c, -c)

    def outer(self):
        return 2 * self.cell + 2 * WALL, self.cell + 2 * WALL

    def to_world(self, p):
        a = self.box_yaw
        R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        return np.asarray(self.box_xy) + R @ np.asarray(p, float)[:2]

    def corners(self):
        L, W = self.outer()
        return np.array([self.to_world((x, y)) for x in (-L / 2, L / 2) for y in (-W / 2, W / 2)])


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    pal = [(0.9, 0.75, 0.2, 1), (0.3, 0.6, 0.85, 1), (0.85, 0.35, 0.3, 1), (0.4, 0.7, 0.4, 1)]
    for _ in range(5000):
        cube = rng.uniform(0.030, 0.034)
        s = SorterScene(cube=cube, cyl_d=cube + 0.006, cyl_h=rng.uniform(0.026, 0.032), box_h=rng.uniform(0.044, 0.047),
                        round_first=bool(rng.integers(2)), box_mass=rng.uniform(0.3, 0.5),
                        cube_yaw=float(rng.uniform(0, np.pi / 2)), cube_mass=rng.uniform(0.015, 0.045),
                        cyl_mass=rng.uniform(0.015, 0.045), friction=rng.uniform(0.5, 0.9),
                        cam_pos=cp, cam_target=ct)
        assert s.cyl_d > s.sq_hole + 0.0019 and s.cube * np.sqrt(2) > 2 * s.round_r + 0.0023
        rb, ab = rng.uniform(0.17, 0.20), np.radians(rng.uniform(-40, 10))
        s.box_xy = (rb * np.cos(ab), rb * np.sin(ab))
        s.box_yaw = float(ab + np.pi / 2 + np.radians(rng.uniform(-30, 30)))
        holes = [s.to_world((x, 0)) for x in s.hole_centres()]
        if not all(0.13 < np.linalg.norm(h) < 0.215 for h in holes):
            continue
        cs = s.corners()
        if not (cs[:, 0].min() > ROI[0] + 0.02 and cs[:, 0].max() < ROI[1] - 0.01
                and cs[:, 1].min() > ROI[2] + 0.01 and cs[:, 1].max() < ROI[3] - 0.01):
            continue
        if np.linalg.norm(cs, axis=1).min() < 0.08:
            continue
        L, W = s.outer()
        ok, pts = True, []
        for _k in range(2):
            rp, ap = rng.uniform(0.12, 0.21), np.radians(rng.uniform(-70, 40))
            p = rp * np.array([np.cos(ap), np.sin(ap)])
            loc = np.array([[np.cos(s.box_yaw), np.sin(s.box_yaw)], [-np.sin(s.box_yaw), np.cos(s.box_yaw)]]) @ \
                (p - np.asarray(s.box_xy))
            gap = np.hypot(max(abs(loc[0]) - L / 2, 0), max(abs(loc[1]) - W / 2, 0))
            if gap < 0.06 or not (ROI[0] + 0.04 < p[0] < ROI[1] - 0.04 and ROI[2] + 0.04 < p[1] < ROI[3] - 0.04):
                ok = False
            pts.append(p)
        if not ok or np.linalg.norm(pts[0] - pts[1]) < 0.09:
            continue
        s.cube_xy, s.cyl_xy = tuple(pts[0]), tuple(pts[1])
        k = rng.permutation(len(pal))
        s.box_rgba, s.cube_rgba, s.cyl_rgba = pal[k[0]], pal[k[1]], pal[k[2]]
        return s
    raise RuntimeError('no scene')


# ---------------------------------------------------------------- the box
def _q_zy(yaw, pitch):
    """Quaternion: rotate by pitch about y, then by yaw about z."""
    qz = np.array([np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
    qy = np.array([np.cos(pitch / 2), 0, np.sin(pitch / 2), 0])
    q = np.zeros(4)
    mujoco.mju_mulQuat(q, qz, qy)
    return q


def _edge(body, name, cx, cy, a, r_in, r_out, half_w, top, rgba, kw, half_w_bev=None):
    """One straight piece of a hole's edge in the lid: the material from r_in to r_out along direction a (from the
    hole centre (cx, cy)), half_w wide, with the 45-degree bevel at its inner top edge."""
    e = np.array([np.cos(a), np.sin(a)])
    for k, (r0, z0, z1) in enumerate(((r_in, top - LID_T, top - BEVEL), (r_in + BEVEL, top - BEVEL, top))):
        if r_out - r0 < 1e-4:
            continue
        mid = np.array([cx, cy]) + e * (r0 + r_out) / 2
        body.add_geom(name=f'{name}_l{k}', type=mujoco.mjtGeom.mjGEOM_BOX, size=[(r_out - r0) / 2, half_w, (z1 - z0) / 2],
                      pos=[mid[0], mid[1], (z0 + z1) / 2], quat=_q_zy(a, 0.0).tolist(), rgba=list(rgba), **kw)
    tb = 0.0015                                   # the bevel: a thin box whose face runs at 45 degrees
    p1, p2 = np.array([r_in, top - BEVEL]), np.array([r_in + BEVEL, top])
    n_in = np.array([1.0, -1.0]) / np.sqrt(2)     # into the material (outwards, down)
    c = (p1 + p2) / 2 + n_in * tb / 2
    xy = np.array([cx, cy]) + e * c[0]
    body.add_geom(name=f'{name}_bev', type=mujoco.mjtGeom.mjGEOM_BOX,
                  size=[BEVEL * np.sqrt(2) / 2, half_w if half_w_bev is None else half_w_bev, tb / 2],
                  pos=[xy[0], xy[1], c[1]], quat=_q_zy(a, -np.pi / 4).tolist(), rgba=list(rgba), **kw)


def add_sorter(spec, s):
    wb = spec.worldbody
    L, W = s.outer()
    C, H = s.cell, s.box_h
    b = wb.add_body(name='sorter', pos=[s.box_xy[0], s.box_xy[1], 0.0],
                    quat=[np.cos(s.box_yaw / 2), 0, 0, np.sin(s.box_yaw / 2)])
    b.add_freejoint(name='sorter')
    b.explicitinertial = True
    b.mass = s.box_mass
    b.ipos = [0, 0, H * 0.4]
    b.inertia = [s.box_mass * (W ** 2 + H ** 2) / 12, s.box_mass * (L ** 2 + H ** 2) / 12, s.box_mass * (L ** 2 + W ** 2) / 12]
    kw = dict(group=1, condim=4, friction=[0.7, 0.005, 0.0001], solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    box = lambda name, size, pos: b.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, size=list(size), pos=list(pos),
                                             rgba=list(s.box_rgba), **kw)
    box('floor', (L / 2, W / 2, FLOOR_T / 2), (0, 0, FLOOR_T / 2))
    for k, sg in enumerate((-1, 1)):
        box(f'wall_x{k}', (WALL / 2, W / 2, H / 2), (sg * (L / 2 - WALL / 2), 0, H / 2))
        box(f'wall_y{k}', (L / 2 - WALL, WALL / 2, H / 2), (0, sg * (W / 2 - WALL / 2), H / 2))
    xr, xs = s.hole_centres()
    lid = tuple(np.clip(np.array(s.box_rgba) * [1.05, 1.05, 1.05, 1], 0, 1))
    # the square hole: four edges, each running the cell's width (x edges) or the hole's side (y edges)
    hs = s.sq_hole / 2
    for k, a in enumerate((0.0, np.pi / 2, np.pi, -np.pi / 2)):
        half_w = C / 2 if k % 2 == 0 else hs + BEVEL
        _edge(b, f'sq{k}', xs, 0.0, a, hs, C / 2, half_w, H, lid, kw)
    # the round hole: N_SEG edges, each out to the cell's square edge
    for k in range(N_SEG):
        a = 2 * np.pi * k / N_SEG
        r_out = (C / 2) / max(abs(np.cos(a)), abs(np.sin(a)))
        half_w = r_out * np.tan(np.pi / N_SEG) + 0.0005
        _edge(b, f'rd{k}', xr, 0.0, a, s.round_r, r_out, half_w, H, lid, kw,
              half_w_bev=(s.round_r + BEVEL) * np.tan(np.pi / N_SEG) + 0.0005)
    return b


def add_piece(wb, name, kind, size, h, xy, yaw, mass, friction, rgba):
    b = wb.add_body(name=name, pos=[xy[0], xy[1], 0.0002], quat=[np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
    b.add_freejoint(name=name)
    b.explicitinertial = True
    b.mass = mass
    b.ipos = [0, 0, h / 2]
    kw = dict(rgba=list(rgba), group=1, condim=4, friction=[friction, 0.005, 0.0001], solref=[0.004, 1],
              solimp=[0.95, 0.99, 0.001, 0.5, 2])
    if kind == 'cube':
        b.inertia = [mass * (size ** 2 + h ** 2) / 12] * 2 + [mass * size ** 2 / 6]
        b.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, size=[size / 2, size / 2, h / 2], pos=[0, 0, h / 2], **kw)
    else:
        r = size / 2
        b.inertia = [mass * (3 * r ** 2 + h ** 2) / 12] * 2 + [mass * r ** 2 / 2]
        b.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[r, h / 2], pos=[0, 0, h / 2], **kw)


def build(s: SorterScene):
    spec = base_spec(center=(0.17, -0.03, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    add_sorter(spec, s)
    wb = spec.worldbody
    add_piece(wb, 'cube', 'cube', s.cube, s.cube, s.cube_xy, s.cube_yaw, s.cube_mass, s.friction, s.cube_rgba)
    add_piece(wb, 'cyl', 'cyl', s.cyl_d, s.cyl_h, s.cyl_xy, 0.0, s.cyl_mass, s.friction, s.cyl_rgba)
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def piece_state(s, P, R, h, pb, Rb):
    """A piece (body at its bottom centre P, rotation R, height h) in the box's frame (box body at pb, Rb)."""
    c = P + R[:, 2] * h / 2
    loc = Rb.T @ (c - pb)
    C = s.cell
    inside = abs(loc[0]) < C - 0.002 and abs(loc[1]) < C / 2 - 0.002 and loc[2] < s.box_h - LID_T
    over = abs(loc[0]) < C + WALL and abs(loc[1]) < C / 2 + WALL
    return dict(inside=bool(inside), over=bool(over), loc=loc, centre=c)


def finish(rb, d, truth, s, log, result, recorder):
    """Success: the cube and the cylinder are both inside the box (centre inside its walls, below the lid's
    underside). Failure labels: a label the program returned is kept; else knocked (the box tipped more than 20
    deg), stuck (a piece over the box but not inside it: on the lid or caught in a hole), dropped (a piece on the
    table away from the box, more than 2 cm from where it was), not_inserted (a piece still where it was)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pb, Rb = truth('sorter')
    tilt = float(np.degrees(np.arccos(np.clip(Rb[2, 2], -1, 1))))
    st = {}
    for name, h, xy in (('cube', s.cube, s.cube_xy), ('cyl', s.cyl_h, s.cyl_xy)):
        P, R = truth(name)
        st[name] = piece_state(s, P, R, h, pb, Rb)
        st[name]['moved'] = float(np.linalg.norm(P[:2] - np.asarray(xy)))
    result.update(n_in=int(st['cube']['inside']) + int(st['cyl']['inside']), cube_in=st['cube']['inside'],
                  cyl_in=st['cyl']['inside'], box_shift_mm=round(float(np.linalg.norm(pb[:2] - np.asarray(s.box_xy))) * 1000, 1),
                  box_tilt_deg=round(tilt, 1),
                  pieces=[dict(name=k, loc_mm=np.round(v['loc'] * 1000, 1).tolist(), moved_mm=round(v['moved'] * 1000, 1))
                          for k, v in st.items()])
    if result['failure'] is None:
        if tilt > KNOCK_DEG:
            result['failure'] = 'knocked'
        elif all(v['inside'] for v in st.values()):
            result['success'] = True
        elif any(v['over'] and not v['inside'] for v in st.values()):
            result['failure'] = 'stuck'
        elif any(not v['over'] and v['moved'] > 0.02 for v in st.values()):
            result['failure'] = 'dropped'
        else:
            result['failure'] = 'not_inserted'
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
