from lib7x import *
import numpy as np

def find_cube(sc):
    """Find the cube among blocks. The cube is the smallest block."""
    blocks = sc.all('block')
    if not blocks:
        return None
    # The cube is 2.0-2.4 cm, the chest is 8.0-9.2 cm wide.
    # We sort by the smallest dimension (width) of the top face box.
    def get_size(b):
        return b.box.size[1] if b.box else 100.0
    return min(blocks, key=get_size)

def run(r, sk, **options):
    # 1. Locate the chest and its lid
    with step(r, 'perception_init') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        lid = knob.on
        if lid is None:
            return s.fail('perception')
            
        # Determine the hinge position
        # The chest is rectangular, lid is a flat plate.
        # The knob is on the middle line, 1 cm from the front edge.
        # Hinge is at the back edge.
        v = lid.box.v if lid.box else lid.normal
        depth = lid.box.size[1] if lid.box else lid.width
        
        # Ensure v points from front to back (away from the base)
        # The chest's front faces the base, so the back is further from (0,0).
        v_back = v * np.sign(v @ lid.center)
        
        # Knob is 1 cm from front, so it's (depth - 0.01) from the hinge.
        hinge_pos = np.r_[knob.center + (depth - 0.01) * v_back, lid.top]
        s.note(hinge_pos=hinge_pos)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # We use place_at(knob.center) just to plan a suitable grasp for the knob
        dest_knob = place_at(knob.center)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)
        
        # Swing lid open by pitching the wrist about the hinge.
        # angle > 0 turns top towards base. We want it to swing back (away from base).
        # 110 degrees is the end stop.
        res = reorient(r, held_knob, angle=-np.radians(100), pivot=hinge_pos)
        if res:
            return s.fail(res)
        
        why = put(r, held_knob, dest_knob)
        if why:
            return s.fail(why)

    # 3. Put the cube into the chest
    with step(r, 'put_cube') as s:
        sc = see(r)
        cube = find_cube(sc)
        chest = sc.find('tray') # Once lid is open, the chest should be seen as a tray
        
        if cube is None or chest is None:
            # Fallback: if tray is not found, look for the larger block
            if cube is None: return s.fail('perception')
            blocks = sc.all('block')
            others = [b for b in blocks if b != cube]
            if not others: return s.fail('perception')
            chest = max(others, key=lambda b: b.box.size[0] if b.box else 0)
            
        # Chest floor is 4mm thick.
        dest_cube = place_in(chest, cube, floor=0.004)
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        dest_knob = place_at(knob.center)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)
            
        # Swing lid back to 0 degrees (shut).
        res = reorient(r, held_knob, angle=0, pivot=hinge_pos)
        if res:
            return s.fail(res)
            
        why = put(r, held_knob, dest_knob)
        if why:
            return s.fail(why)

    return None
