from lib7x import *
import numpy as np

def run(r, sk, **options):
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The cube is the other block
        cube = sc.find('block', exclude=lid)
        if cube is None:
            return s.fail('perception')

        # Hinge is at the back top edge.
        # lid.box.v is the unit vector along the depth (short axis).
        # v_back should point away from the robot base.
        v = lid.box.v if lid.box else lid.normal
        v_back = v * np.sign(v @ lid.center)
        hinge_xy = lid.center + (lid.width / 2) * v_back
        hinge_pos = np.r_[hinge_xy, lid.top]
        s.note(hinge_pos=hinge_pos)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # The knob is part of the lid. We use plan_grasp to target it.
        # Knob ball is ~15-18mm, radius ~7-9mm.
        # Use lid.knob record for measurements.
        plan = plan_grasp(
            r, 
            lid.knob.center, 
            lid.knob.radius * 2, 
            lid.knob.top, 
            z=lid.knob.top, 
            floor=lid.top
        )
        
        held_knob, why = pick(r, lambda attempt: plan, retries=1)
        if held_knob is None:
            return s.fail(why)
        
        # Swing lid open by pitching the wrist about the hinge.
        # Angle < 0 turns the part away from the base.
        # End stop is 110 degrees. We'll go to 100 degrees.
        res = reorient(r, held_knob, angle=-np.radians(100), pivot=hinge_pos)
        if res:
            return s.fail(res)
        
        # Let go of the knob and move the arm away.
        let_go(r, held_knob)
        r.home()

    # 3. Put the cube into the chest
    with step(r, 'put_cube') as s:
        sc = see(r)
        # After opening, the chest should be seen as a tray.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: the chest base is a block.
            chest = sc.find('block', exclude=[cube])
            if chest is None:
                return s.fail('perception')
        
        # Chest floor is 4mm thick.
        # If it's a tray, place_in handles the centering.
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube, floor=0.004)
        else:
            # If seen as a block, we target its center and height.
            dest_cube = place_at(chest.center, z=chest.top + 0.004)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Grasp the knob in its current (open) position.
        plan = plan_grasp(
            r, 
            lid.knob.center, 
            lid.knob.radius * 2, 
            lid.knob.top, 
            z=lid.knob.top, 
            floor=lid.top
        )
        
        held_knob, why = pick(r, lambda attempt: plan, retries=1)
        if held_knob is None:
            return s.fail(why)
        
        # Swing lid back to 0 degrees (shut).
        # Since the lid is open, rotating it back towards the base is angle > 0.
        res = reorient(r, held_knob, angle=np.radians(100), pivot=hinge_pos)
        if res:
            return s.fail(res)
        
        let_go(r, held_knob)
        r.home()

    return None
