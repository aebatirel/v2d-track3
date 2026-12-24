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
        # Pot is an open cylinder without handle, fits the 'cup' definition
        pot = sc.find('cup')
        # Stove is a low, long flat part: usually 'tray' or largest 'block'
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Identify burner (disc on stove top)
        burner = sc.find('disc', near=stove.center)
        if burner is None:
            return s.fail('perception')
            
        # Identify knob and mark among blocks near the stove
        # We exclude the stove itself and any other larger objects
        blocks_near_stove = [p for p in sc.all('block') if p != stove and 
                             np.linalg.norm(np.array(p.center) - np.array(stove.center)) < 0.20]
        
        if len(blocks_near_stove) < 2:
            # If we can't find both, we can't proceed
            return s.fail('perception')
        
        # Knob is tallest (~21mm), Mark is shorter (~4mm)
        sorted_blocks = sorted(blocks_near_stove, key=lambda p: p.top, reverse=True)
        knob = sorted_blocks[0]
        mark = sorted_blocks[1]

        s.note(pot=pot.center, burner=burner.center, knob=knob.center, mark=mark.center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner top is the target height
        dest_pot = place_at(burner.center, z=burner.top)
        
        # Pick pot for the target place
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        # Put pot on burner
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn knob to mark
    with step(r, 'turn_knob') as s:
        knob_c = np.array(knob.center)
        mark_c = np.array(mark.center)
        
        # Target pointer azimuth (from knob axis to mark)
        target_az = math.atan2(mark_c[1] - knob_c[1], mark_c[0] - knob_c[0])
        
        # OFF direction: pointer towards the stove's front edge.
        # The front edge faces the arm base (0,0). 
        # Vector from stove center to base is a good proxy for the 'OFF' direction.
        stove_c = np.array(stove.center)
        off_az = math.atan2(-stove_c[1], -stove_c[0])
        
        # Grasp the grip bar. The pointer is along the bar axis.
        # When pointer is at OFF, bar is along off_az.
        # We grasp at the end opposite the pointer.
        grasp_az = off_az + math.pi
        r_grip = 0.016  # Approximate radius to the grip bar end
        
        grasp_pos = knob_c + r_grip * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Grasp orientation: perpendicular to the bar axis
        # Bar axis is off_az, so tool orientation is off_az + pi/2
        tool_az = off_az + math.pi/2
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.012, top=knob.top, az=tool_az)
        
        # Approach and grab
        r.move_line(grasp_pos + [0, 0, 0.03], topdown_R(tool_az), T=1.0)
        # Use the generic grab primitive
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Calculate rotation needed
        # Start approx at off_az, target at target_az
        delta_theta = math.atan2(math.sin(target_az - off_az), math.cos(target_az - off_az))
        
        # Move the TCP in an arc to the target position
        num_steps = 10
        for i in range(1, num_steps + 1):
            # Current pointer angle
            phi = off_az + (i / num_steps) * delta_theta
            # TCP is always at the end opposite the pointer
            curr_grasp_az = phi + math.pi
            p_curr = knob_c + r_grip * np.array([math.cos(curr_grasp_az), math.sin(curr_grasp_az)])
            # Tool orientation stays perpendicular to the radius
            r.move_line(p_curr, topdown_R(phi + math.pi/2), T=0.4)
            
        # Release and home
        r.open(0.05)
        r.home()

    return None

