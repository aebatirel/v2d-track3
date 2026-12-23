"""Pour on library v3.2: the gate program (PLAN.md, milestone 3). Task decisions only: which cup pours (the taller
one holds the beads), the tilt's shape and duration from the video, and putting the cup back where it stood."""
from lib3 import *


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception', n_cups=len(cups))
        src, dst = sorted(cups, key=lambda c: c.top, reverse=True)[:2]
    prof = sk['tilt_profile']
    pp = pour_plan(src, dst, profile=(prof['s'], prof['tilt_over_peak']),
                   T=video_seconds(sk, sk['frame_tilt_start'], sk['frame_tilt_end']))
    with step(r, 'pick') as s:
        held, why = pick_for(r, src, pp)
        if held is None:
            return s.fail(why)
    with step(r, 'pour'):
        pour_into(r, held, pp)
    with step(r, 'put back') as s:
        why = put(r, held, place_at(src.center))
        if why:
            return s.fail(why)
    return None
