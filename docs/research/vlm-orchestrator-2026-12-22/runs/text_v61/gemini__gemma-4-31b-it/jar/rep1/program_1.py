from lib61 import *

def run(r, sk, **options):
    """
    Task: Fill the jar with beads from a cup and close it with a lid.
    
    Steps:
    1. Identify the cup, the jar, and the lid.
    2. Pour the beads from the cup into the jar using a pour plan.
    3. Place the cup back on the table.
    4. Place the lid onto the jar.
    """
    
    # Phase 1: Perceive the scene
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify cups: the jar and the source cup are both 'cup' kinds.
        # The jar is larger (7.2-8.2 cm) than the cup (4.2-5.0 cm).
        cups = sc.all(kind='cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Sort by radius to distinguish the jar (larger) from the cup (smaller).
        sorted_cups = sorted(cups, key=lambda c: c.radius)
        cup = sorted_cups[0]   # Smallest radius
        jar = sorted_cups[-1]  # Largest radius
        
        # Identify the lid.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        s.note(cup=cup.id, jar=jar.id, lid=lid.id)

    # Phase 2: Pour beads from cup into jar
    with step(r, 'pour') as s:
        # Create a pour plan. source and target must be 'cup' kinds.
        pp = pour_plan(source=cup, target=jar)
        
        # Pick up the source cup for the pour plan.
        held, why = pick_for(r, cup, pp)
        if held is None:
            return s.fail(why)
        
        # Execute the pouring motion.
        why = pour_into(r, held, pp)
        if why:
            return s.fail(why)
        
        # Put the cup back down on the table at its original location.
        # Using place_at(cup.center) ensures it stands upright.
        why = put(r, held, place_at(cup.center))
        if why:
            return s.fail(why)

    # Phase 3: Put the lid on the jar
    with step(r, 'lid') as s:
        # The lid has a skirt (flange) 8mm deep.
        # place_on will put the plate's underside (ref point) on the jar's rim.
        # depth=0.008 tells the robot that the lowest point is 8mm below the ref point.
        pl = place_on(base=jar, part=lid, depth=0.008)
        
        # Pick up the lid. pick_for will prioritize the knob for 'lid' kinds.
        held, why = pick_for(r, lid, pl)
        if held is None:
            return s.fail(why)
        
        # Place the lid on the jar.
        # The library handles the descent and release.
        why = put(r, held, pl)
        if why:
            return s.fail(why)

    return None
