from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        # Stove is the largest flat part, likely a tray or block
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Identify other components on the stove
        # We look for parts near the stove that aren't the stove itself or the pot
        all_near_stove = [p for p in sc.parts if p != stove and p != pot and 
                          np.linalg.norm(np.array(p.center) - np.array(stove.center)) < 0.20]
        
        # According to task description:
        # Knob: tallest (base 6mm + grip bar 15mm = 21mm)
        # Mark: 4mm tall
        # Burner: 3mm tall
        if len(all_near_stove) < 3:
            # Fallback: try to find them by kind if they are categorized
            burner = sc.find('disc', near=stove.center)
            knob = sc.find('block', near=stove.center)
            # The mark is very small, might be missed
            if burner is None or knob is None:
                return s.fail('perception')
        else:
            sorted_by_top = sorted(all_near_stove, key=lambda p: p.top, reverse=True)
            knob = sorted_by_top[0]
            # The next two are the mark and burner. Mark is slightly taller (4mm vs 3mm)
            mark = sorted_by_top[1]
            burner = sorted_by_top[2]

        if pot is None or burner is None or knob is None:
            return s.fail('perception')
            
        # If mark wasn't found by height, try to find the smallest block near the knob
        if 'mark' not in locals() or mark is None:
            mark = sc.find('block', near=knob.center, exclude=(knob, stove))
            if mark is None:
                return s.fail('perception')

        s.note(pot=pot.center, burner=burner.center, knob=knob.center, mark=mark.center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner top is the surface height
        dest_pot = place_at(burner.center, z=burner.top)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn knob to mark
    with step(r, 'turn_knob') as s:
        knob_c = np.array(knob.center)
        mark_c = np.array(mark.center)
        
        # Target azimuth (from knob center to mark)
        target_az = math.atan2(mark_c[1] - knob_c[1], mark_c[0] - knob_c[0])
        
        # OFF direction is towards the stove's front edge (nearest the base axis)
        # Stove center relative to base origin (0,0)
        vec_to_stove = np.array(stove.center)
        # The front edge faces the arm base
        off_az = math.atan2(-vec_to_stove[1], -vec_to_stove[0])
        
        # The knob's pointer starts near OFF. 
        # We grasp the grip bar at the opposite end of the pointer.
        # The pointer is at off_az, so we grasp at off_az + pi.
        grasp_az = off_az + math.pi
        R_grasp = 0.014  # Radius from knob axis to the grip bar
        
        grasp_pos = knob_c + R_grasp * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Plan a grasp on the grip bar. 
        # Width is small (bar is 6-8mm), az is perpendicular to the bar's axis.
        # Bar axis is along (off_az), so grasp orientation should be off_az + pi/2.
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.01, top=knob.top, az=off_az + math.pi/2)
        
        # Reach and grab
        r.move_line(grasp_pos + [0, 0, 0.03], topdown_R(off_az + math.pi/2), T=1.0)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Calculate rotation
        # Current pointer is approx at off_az. Target is target_az.
        delta_theta = target_az - off_az
        # Wrap angle to [-pi, pi] for the shortest path
        delta_theta = (delta_theta + math.pi) % (2 * math.pi) - math.pi
        
        # Move the TCP in an arc to the target position
        num_steps = 8
        for i in range(1, num_steps + 1):
            phi = off_az + (i / num_steps) * delta_theta
            # Grasp point moves with the rotation
            curr_grasp_az = phi + math.pi
            p_curr = knob_c + R_grasp * np.array([math.cos(curr_grasp_az), math.sin(curr_grasp_az)])
            # Keep the tool oriented perpendicular to the radius
            r.move_line(p_curr, topdown_R(phi + math.pi/2), T=0.5)
            
        # Release and home
        r.open(0.05)
        r.home()

    return None

