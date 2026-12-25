from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Open the hinged lid by its knob.
    2. Place the cube inside the chest.
    3. Close the lid.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # p0: the knob's position when the lid is shut
        # lid.knob.center is xy, lid.knob.top is the top of the ball.
        # The reference point for the knob is approximately the center of the ball.
        p0 = np.r_[lid.knob.center, lid.knob.top]
        u = radial(p0[:2])
        s.note(p0=p0, u=u)

    # 2. Open the lid
    # The lid is hinged at the back. We swing it up and back.
    # Since pick_for is very strict about reachability for the entire motion to a 'Place',
    # we will pick the lid using a very small movement and then use move_line.
    with step(r, 'open_lid') as s:
        # Use a target very close to the pick point to ensure pick_for finds a grasp.
        dest_pick = place_at(p0[:2], z=p0[2] + 0.01, hover=p0[2] + 0.03)
        held_lid, why = pick_for(r, lid, dest_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Manually move the knob in an arc (up and back).
        # Knob to hinge distance is roughly 5cm. 
        # A 60-degree lift moves the knob ~4cm up and ~2.5cm back.
        p_open = p0 + 0.025 * np.r_[u, 0] + np.array([0, 0, 0.04])
        
        # Move to the open position
        r.move_line(p_open, held_lid.plan.R, T=2.0)
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # When open, the chest should be seen as a 'tray'.
        tray = sc.find('tray')
        # Ensure we get the original cube.
        cube_now = sc.find('block', near=cube.center)
        
        if tray is None or cube_now is None:
            # Fallback: the chest might be seen as a 'block' if it's small/deep.
            tray = sc.find('block', exclude=(cube_now if cube_now else None))
            if tray is None or cube_now is None:
                return s.fail('perception')
        
        # The chest floor is 4mm thick.
        # If it's a tray, use place_in. If it's a block, use place_at center.
        if tray.kind == 'tray':
            dest_cube = place_in(tray, cube_now, floor=0.004)
        else:
            dest_cube = place_at(tray.center, z=0.005)
        
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the lid (it might be 'lid' or 'block' when open).
        lid_now = sc.get(lid) if lid else None
        if lid_now is None:
            lid_now = sc.find('lid')
        if lid_now is None:
            # The lid is roughly at the same distance as the chest.
            lid_now = sc.find('block', near=p0)
            
        if lid_now is None:
            return s.fail('perception')
        
        # Bring the lid back to the original shut position p0.
        # We use place_at for the target to ensure a clean put.
        dest_close = place_at(p0[:2], z=p0[2], hover=p0[2] + 0.05)
        
        held_lid, why = pick_for(r, lid_now, dest_close)
        if held_lid is None:
            # If pick_for fails, use a simpler pick and a direct move_line.
            held_lid = pick(r, lid_now)
            if held_lid is None:
                return s.fail('grasp_miss')
            r.move_line(p0, held_lid.plan.R, T=2.0)
            let_go(r, held_lid)
        else:
            why = put(r, held_lid, dest_close)
            if why:
                return s.fail(why)

    return None
