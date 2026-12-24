from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove knob to the red mark.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Pot is an open cylinder (cup)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # Burner is a black disc
        burner = sc.find('disc')
        if burner is None:
            return s.fail('perception')
            
        # Stove is the large flat block
        stove = sc.find('block', near=burner)
        if stove is None:
            return s.fail('perception')
            
        # Knob is a block on the stove
        knob = sc.find('block', near=stove, exclude=[stove])
        if knob is None:
            return s.fail('perception')
            
        # Mark is a red dot (block or disc)
        mark = sc.find('block', near=knob, exclude=[stove, knob])
        if mark is None:
            mark = sc.find('disc', near=knob, exclude=[stove, knob])
        if mark is None:
            return s.fail('perception')

    # 1. Place pot on burner
    with step(r, 'place_pot') as s:
        # place_on centers on the burner
        place = place_on(burner, pot, depth=0.0, gap=0.0)
        held, why = pick_for(r, pot, place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, place)
        if why:
            return s.fail(why)

    # 2. Turn the knob
    with step(r, 'turn_knob') as s:
        # Knob geometry
        C = knob.box.center
        M = mark.center
        v_long = knob.box.u
        R_knob = knob.box.size[0] / 2
        
        # Determine which end of the grip bar is the pointer
        # The pointer starts within 25 deg of OFF (pointing to stove front edge)
        # Stove front edge direction is roughly from the stove center to the robot
        v_front = -stove.center / np.linalg.norm(stove.center)
        v_ptr = v_long if np.dot(v_long, v_front) > np.dot(-v_long, v_front) else -v_long
        
        # Target pointer direction (from knob axis to mark)
        target_v = (M - C) / np.linalg.norm(M - C)
        
        # Calculate rotation angle
        current_angle = np.arctan2(v_ptr[1], v_ptr[0])
        target_angle = np.arctan2(target_v[1], target_v[0])
        diff = (target_angle - current_angle + np.pi) % (2 * np.pi) - np.pi
        
        # Plan the grasp on the end of the grip bar
        p_grasp = C + v_ptr * R_knob
        # Grasp width is the short side of the grip bar
        grasp_width = knob.box.size[1]
        
        # Move to grasp position
        # Grasp azimuth should be square to the bar (current_angle + pi/2)
        R_grasp = topdown_R(current_angle + np.pi/2)
        r.move_line(np.r_[p_grasp, knob.top], R_grasp, T=1.0)
        
        # Execute grab
        plan = plan_grasp(r, p_grasp, width=grasp_width, top=knob.top, z=knob.top, az=current_angle + np.pi/2)
        grab(r, plan)
        
        # Move in an arc to rotate the knob
        def p_fn(u):
            theta = diff * u
            # Rotation matrix for 2D
            rot = np.array([[np.cos(theta), -np.sin(theta)], 
                            [np.sin(theta), np.cos(theta)]])
            # Current point on the arc
            pos_xy = C + rot @ (v_ptr * R_knob)
            return np.r_[pos_xy, knob.top]
            
        def R_fn(u):
            # Keep the gripper tangent to the circle
            return topdown_R(current_angle + diff * u + np.pi/2)
            
        # Rotate the knob
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and home
        r.open(0.05)
        r.home()

    return None

