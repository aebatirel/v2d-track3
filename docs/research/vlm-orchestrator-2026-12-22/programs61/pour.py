"""Pour on library v4: the gate program (PLAN.md, milestone 4), written on reorient, not pour_into. Task decisions:
which cup pours (the taller one holds the beads), where its lip goes (over the target, near its rim), the tilt's
shape and duration from the video, and putting the cup back where it stood. pour_plan is used only to choose a
grasp for which the whole pour is reachable (held.plan.info['peak'] is the largest tilt it found)."""
from lib61 import *

LIFT = 0.025                       # the cup's bottom this far above the table before the pour
LIP_ABOVE, LIP_OUT = 0.025, 0.6    # the lip over the target: above its rim, from its axis (target radii)


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception', n_cups=len(cups))
        src, dst = sorted(cups, key=lambda c: c.top, reverse=True)[:2]
    prof = sk['tilt_profile']
    T = video_seconds(sk, sk['frame_tilt_start'], sk['frame_tilt_end'])
    pp = pour_plan(src, dst, profile=(prof['s'], prof['tilt_over_peak']), T=T)
    with step(r, 'pick') as s:
        held, why = pick_for(r, src, pp)
        if held is None:
            return s.fail(why)
    with step(r, 'pour') as s:
        move_object(r, held, np.r_[held.where(r)[:2], LIFT], T=0.8)
        peak = held.plan.info['peak']
        lip_to = np.r_[dst.center + LIP_OUT * dst.radius * radial(dst.center), dst.top + LIP_ABOVE]
        why = reorient(r, held, peak, pivot='lip', to=lip_to, profile=(prof['s'], prof['tilt_over_peak']), T=T,
                       arrive=np.radians(40) / peak, clear=[(dst.center, dst.radius, dst.top)])
        if why:
            return s.fail(why)
    with step(r, 'put back') as s:
        why = put(r, held, place_at(src.center))
        if why:
            return s.fail(why)
    return None
