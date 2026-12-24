"""Bridge on library v5. Task decisions: the plank is the longest part; one pillar stays, the other goes beside it
(best square to the arm's reach, clear of the plank and of the hand that will pick it) at a spacing midway between the narrowest passage and the plank's length; then the plank
goes on top, along the line between the pillars as seen after the move."""
from lib5 import *

PASSAGE = 0.045        # m: free width needed between the pillars (task description)


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        parts = sorted(sc.parts, key=lambda p: -p.length)
        if len(parts) != 3:
            return s.fail('perception', parts=len(parts))
        plank, pillars = parts[0], parts[1:]
    w = np.mean([p.width for p in pillars])
    d = 0.5 * ((PASSAGE + w) + (plank.length - w))             # pillar spacing, centre to centre
    why = 'unreachable'
    with step(r, 'move a pillar') as s:
        options = []
        for stay, move in (pillars, pillars[::-1]):
            turned = stay.box.yaw if stay.box is not None else 0.0
            for a in turned + np.radians(np.arange(0, 360, 15)):
                skew = abs(np.sin(2 * (a - turned)))           # 0: the line runs square to the staying pillar's faces
                xy = stay.center + d * np.r_[np.cos(a), np.sin(a)]
                mid = (xy + stay.center) / 2
                reach, az = np.linalg.norm(xy), np.degrees(np.arctan2(xy[1], xy[0]))
                room = np.linalg.norm(plank.P[:, :2] - xy, axis=1).min()       # free of the plank as it lies now
                hand = np.linalg.norm(plank.center - xy)                       # and of the hand that will pick it
                if not (0.105 < reach < 0.235 and -75 < az < 55 and room > 0.045 and hand > 0.065
                        and 0.10 < np.linalg.norm(mid) < 0.23):
                    continue
                cost = abs(np.cos(a) * mid[0] + np.sin(a) * mid[1]) / np.linalg.norm(mid) + \
                    0.4 * skew + 10 * max(0, 0.10 - hand) + 10 * max(0, 0.07 - room) + np.linalg.norm(xy - move.center)
                options.append((cost, len(options), xy, stay, move))
        options.sort(key=lambda o: o[:2])
        for _, _, xy, stay, move in options:
            line = xy - stay.center
            dest = place_at(xy, hover=stay.top + 0.015, clear=[(stay.center, 0.024, stay.top)],
                            orient=('faces', float(np.arctan2(line[1], line[0]))),
                            open_to=move.width + 0.008)         # the other pillar is near: open little
            held, why = pick_for(r, move, dest)
            if held is not None or why != 'unreachable':
                break
        else:
            return s.fail('unreachable', options=len(options))
        if held is None:
            return s.fail(why, detail=why.detail)
        why = put(r, held, dest)
        if why:
            return s.fail(why)
    with step(r, 'plank') as s:
        sc = see(r)
        a, b, pl = sc.get(stay), sc.get(move), sc.get(plank)
        if a is None or b is None or pl is None:
            return s.fail('perception', stay=a is not None, moved=b is not None, plank=pl is not None)
        line = b.center - a.center
        top = max(a.top, b.top)
        dest = place_at((a.center + b.center) / 2, z=top, hover=top + 0.02,
                        clear=[(a.center, 0.02, a.top), (b.center, 0.02, b.top)],
                        orient=('axis', float(np.arctan2(line[1], line[0]))))
        held, why = pick_for(r, pl, dest)
        if held is None:
            return s.fail(why, detail=why.detail)
        why = put(r, held, dest)
        if why:
            return s.fail(why)
    return None
