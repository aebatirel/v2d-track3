from lib3 import *

def run(r, sk, **options):
    """
    Task: Pour beads from a source cup into a target cup.
    
    The source cup is smaller in radius (21-25mm) than the target cup (33-40mm).
    The beads fill the lower third of the source cup.
    """
    
    # Phase 1: Perception
    # We identify the source and target cups by their rim radii.
    with step(r, 'perception') as s:
        sc = see(r)
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # The target cup is the one with the larger radius.
        target = max(cups, key=lambda c: c.rim.radius)
        # The source cup is the one with the smaller radius.
        source = min(cups, key=lambda c: c.rim.radius)
        s.note(source=source.center, target=target.center)

    # Phase 2: Pour Planning
    # We plan a pour from source to target.
    # Based on the task:
    # - lip_above: we use 0.03m to ensure we don't knock the target cup.
    # - lip_out: 0.6-0.8 target radii is usually safe to ensure the lip is inside the target rim.
    # - T: a duration of 4-5s allows for a controlled, smooth pour to minimize spilling.
    with step(r, 'plan') as s:
        pp = pour_plan(
            source, 
            target, 
            lip_above=0.03, 
            lip_out=0.7, 
            T=4.0
        )

    # Phase 3: Pick up the source cup
    # pick_for uses the PourPlan to determine the best grasp for the pouring motion.
    with step(r, 'pick') as s:
        held, why = pick_for(r, source, pp)
        if held is None:
            return s.fail(why)

    # Phase 4: Execute the pour
    # pour_into performs the tilting motion defined in the PourPlan.
    with step(r, 'pour') as s:
        res = pour_into(r, held, pp)
        if res:
            return s.fail(res)

    # Phase 5: Put the source cup back
    # We place the cup back at its original center on the table.
    # place_at uses the reference point (underside center) for placement.
    with step(r, 'put') as s:
        dest = place_at(source.center, z=0.0)
        why = put(r, held, dest)
        if why:
            return s.fail('dropped_cup')

    return None

