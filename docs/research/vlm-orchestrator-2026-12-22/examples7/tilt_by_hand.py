"""A motion of your own with a grasp that was chosen for all of it: a full cup is tilted over another one and put back."""
from lib7 import *


def run(r, sk):
    with step(r, 'look') as s:
        cups = sorted(see(r).all('cup'), key=lambda c: -c.top)
        if len(cups) < 2:
            return s.fail('perception', cups=len(cups))
        src, dst = cups[:2]
# [doc
    start = src.center - src.radius * radial(src.center)               # xy of the lip while the cup stands: its rim's point nearest the base
    spout = np.r_[dst.center + 0.6 * dst.radius * radial(dst.center), dst.top + 0.025]        # the lip goes here: over the other cup
    phi = np.arctan2(src.center[1], src.center[0])                     # the direction from the base to the cup

    def motion(ref_local, az, peak):
        """u in [0, 1] -> (hand position, hand orientation). ref_local: where the cup's underside is, seen from the hand."""
        side = 1 if wrap(az - phi) > 0 else -1                         # which way the jaws face
        lip = ref_local + [0, side * src.radius, src.top]              # the lip, seen from the hand

        def at(u):
            tilt = peak * min_jerk(min(1.0, u / 0.4, (1 - u) / 0.4))   # up, hold, back: starts and stops softly
            near = min(1.0, tilt / np.radians(45))                     # it arrives tilted by 45 degrees ...
            low = 0.02 + min(1.0, 2 * near) * (dst.top - 0.008)        # ... and its bottom rises over the other cup on the way
            xy, z = start + near * (spout[:2] - start), max(near * spout[2], low + src.top * np.cos(tilt))
            return tilt_pose(np.r_[xy, z], tilt, lip, side)[:2]
        return at

    def find(attempt):
        """The grasp and the free numbers of the motion (its largest tilt) are searched together: the first pair that works."""
        for peak in np.radians([100, 96, 92]):
            for z in (0.5 * src.top, 0.65 * src.top):                  # how high the cup is gripped
                def whole_way(plan):                                   # (is every pose of the motion within reach, cost)
                    at, q, worst = motion(plan.ref_local, plan.az, peak), plan.q_at, 0.0
                    for u in np.linspace(0, 0.5, 12):                  # it goes back the same way
                        q, off, turned = r.ik(*at(u), q, w_rot=0.5)    # joints; m and rad by which they miss the pose
                        worst = max(worst, off + 0.02 * turned)
                    return worst < 0.004, 50 * worst, dict(peak=peak, worst_mm=1000 * worst)
                plan = plan_grasp(r, src.center, 2 * src.radius, src.top, z=z, az=[phi + np.pi / 2, phi - np.pi / 2], check=whole_way)
                r.log('my_plan', ok=plan.ok, reason=plan.reason, peak_deg=np.degrees(peak), **plan.info)
                if plan.ok:
                    return plan
        return plan

    with step(r, 'pick') as s:
        held, why = pick(r, find, retries=1)
        if held is None:
            return s.fail(why)
    with step(r, 'tilt') as s:
        at = motion(held.ref_local, held.plan.az, held.plan.info['peak'])       # with the cup as it really sits in the jaws
        r.move_line(*at(0.0), T=1.0)                                   # to where the motion starts (straight up)
        ok, worst = r.follow(lambda u: at(u)[0], lambda u: at(u)[1], T=8.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
# doc]
    with step(r, 'put back') as s:
        why = put(r, held, place_at(src.center))
        if why:
            return s.fail(why)
    return None
