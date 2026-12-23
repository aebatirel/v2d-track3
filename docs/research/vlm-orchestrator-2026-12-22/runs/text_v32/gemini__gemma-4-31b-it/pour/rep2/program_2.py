from lib3 import *

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    Scene details:
    - Source cup: radius 21-25 mm, height 60-70 mm.
    - Target cup: radius 33-40 mm, height 42-52 mm.
    - Source cup holds beads in the lower third.
    
    The source cup is always smaller in radius than the target cup.
    """
    
    # Phase 1: Perception
    # We distinguish the source and target cups based on their rim radii.
    with step(r, 'perception') as s:
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # The target cup is the larger one, the source is the smaller one.
        target = max(cups, key=lambda c: c.rim.radius)
        source = min(cups, key=lambda c: c.rim.radius)
        s.note(source_center=source.center, target_center=target.center)

    # Phase 2: Pour Planning
    # We use pour_plan to determine the best grasp and movement trajectory.
    # - lip_above=0.03: Ensures the lip is 3cm above the target cup's rim to avoid collision.
    # - lip_out=0.7: Places the lip at 70% of the target cup's radius, ensuring beads fall inside.
    # - T=4.0: A duration of 4 seconds provides a smooth tilt-up, hold, and tilt-back motion.
    with step(r, 'plan') as s:
        pp = pour_plan(
            source, 
            target, 
            lip_above=0.03, 
            lip_out=0.7, 
            T=4.0
        )

    # Phase 3: Pick up the source cup
    # pick_for uses the PourPlan to select a grasp that allows the required peak tilt.
    with step(r, 'pick') as s:
        held, why = pick_for(r, source, pp)
        if held is None:
            return s.fail(why)

    # Phase 4: Execute the pour
    # pour_into performs the tilt motion and returns the cup to an upright position.
    with step(r, 'pour') as s:
        res = pour_into(r, held, pp)
        if res:
            return s.fail(res)

    # Phase 5: Put the source cup back
    # The cup is returned to its original xy position on the table.
    with step(r, 'put') as s:
        dest = place_at(source.center, z=0.0)
        why = put(r, held, dest)
        if why:
            # Return 'dropped_cup' as specified in the failure labels for the source cup.
            return s.fail('dropped_cup')

    return None

