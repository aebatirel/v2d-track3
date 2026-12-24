from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # The stove, burner, knob, and mark are all 'block's.
        # We distinguish them by size:
        # Stove: largest (slab)
        # Burner: 2nd largest (disc 3-3.5cm radius)
        # Knob: 3rd largest (base 2.8-3.4cm diameter)
        # Mark: smallest (6mm diameter)
        all_blocks = sc.all('block')
        if len(all_blocks) < 4:
            # Fallback: try to find them by proximity to the stove
            # Stove is almost certainly the largest block
            if not all_blocks:
                return s.fail('perception')
            stove = max(all_blocks, key=lambda b: b.length * b.width)
            others = [b for b in all_blocks if b != stove]
            if len(others) < 3:
                return s.fail('perception')
            # Sort others by size (area of top face)
            others.sort(key=lambda b: b.length * b.width, reverse=True)
            burner = others[0]
            knob = others[1]
            mark = others[2]
        else:
            # Sort by size
            all_blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            stove = all_blocks[0]
            burner = all_blocks[1]
            knob = all_blocks[2]
            mark = all_blocks[3]
            
        s.note(stove=stove.id, burner=burner.id, knob=knob.id, mark=mark.id)

    # Phase 2: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Burner top height is the target z
        dest_pot = place_at(burner.center, z=burner.top, hover=burner.top + 0.05)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Phase 3: Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # The knob is a block. Use protrusions to find the pointer nose.
        prots = protrusions(knob)
        if not prots:
            return s.fail('perception')
        
        # The pointer is the protrusion.
        pointer = prots[0]
        v_pointer = pointer.center - knob.center
        v_pointer /= np.linalg.norm(v_pointer)
        
        curr_angle = math.atan2(v_pointer[1], v_pointer[0])
        
        # Target is the direction from knob center to mark center.
        v_target = mark.center - knob.center
        v_target /= np.linalg.norm(v_target)
        targ_angle = math.atan2(v_target[1], v_target[0])
        
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob by the grip bar. 
        # The grip bar is along the same axis as the pointer.
        # The jaws should close across the bar (perpendicular to the pointer).
        grasp_az = curr_angle + math.pi / 2.0
        
        # Plan a grasp at the center of the knob.
        # Using plan_grasp + grab for a rotation task to avoid unnecessary lift.
        plan = plan_grasp(r, knob.center, width=knob.width, top=knob.top, az=grasp_az)
        
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Determine the radius for the rotation path.
        # Grasp width is usually half the distance from center.
        dist_to_grasp = knob.width / 2.0
        start_theta = curr_angle + math.pi / 2.0 # The azimuth of the TCP
        
        def p_fn(u):
            theta = start_theta + u * turn_angle
            return knob.center + dist_to_grasp * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u):
            theta = start_theta + u * turn_angle
            # Keep jaws tangential to the knob axis.
            return topdown_R(theta + math.pi / 2.0)
            
        # Perform the rotation.
        r.follow(p_fn, R_fn, T=4.0)
        
        # Release and home.
        r.open(0.05)
        r.home()

    return None

