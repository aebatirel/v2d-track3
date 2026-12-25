from lib5 import *

def run(r, sk, **options):
    """
    Task: Pour beads from a cup into an open jar, put the cup down, 
    and then put the jar's lid on the jar.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Both the cup and the jar are likely identified as 'cup' because of their round rims.
        # The jar is significantly wider (7.2-8.2 cm) than the cup (4.2-5.0 cm).
        cups = sc.all('cup')
        if len(cups) < 2:
            # We need at least two 'cup' objects: the source cup and the target jar.
            return s.fail('perception')
        
        # Distinguish jar (largest rim) from cup (smallest rim)
        jar = max(cups, key=lambda c: c.rim.radius)
        cup = min(cups, key=lambda c: c.rim.radius)
        
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        s.note(cup_id=cup.id, jar_id=jar.id, lid_id=lid.id)

    # Phase 2: Pouring
    with step(r, 'pour') as s:
        # Create a pour plan from the cup to the jar.
        # peak_deg will default to the largest reachable tilt (typically 90-100 deg).
        pp = pour_plan(cup, jar)
        
        # Pick the cup for the pour plan.
        held_cup, why = pick_for(r, cup, pp)
        if held_cup is None:
            return s.fail(why)
        
        # Execute the pour. This lifts, tilts, and then returns the cup to upright.
        why = pour_into(r, held_cup, pp)
        if why:
            return s.fail(why)
        
        # Put the cup back on the table.
        # We use place_at with the cup's original center.
        dest_cup = place_at(cup.center, z=0.0)
        why = put(r, held_cup, dest_cup)
        if why:
            return s.fail(why)

    # Phase 3: Closing the Jar
    with step(r, 'close_jar') as s:
        # Look again to get updated positions in case the jar shifted during pouring.
        sc2 = see(r)
        # Find the jar and lid again, using the original objects as hints.
        jar2 = sc2.find('cup', near=jar.center)
        lid2 = sc2.find('lid', near=lid.center)
        
        if jar2 is None or lid2 is None:
            return s.fail('perception')
        
        # The lid has a skirt 8mm deep that goes into the jar.
        # The lid's reference point is the underside of the plate.
        # place_on will put the reference point at the rim (jar2.top).
        # depth=0.008 tells pick_for/put that the part extends 8mm below the reference point,
        # which ensures the carry hover is high enough to clear the rim.
        dest_lid = place_on(jar2, lid2, depth=0.008)
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid2, dest_lid)
        if held_lid is None:
            return s.fail(why)
        
        # Place the lid on the jar.
        why = put(r, held_lid, dest_lid)
        if why:
            return s.fail(why)

    return None
