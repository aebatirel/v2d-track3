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
        # The jar is larger (7.2-8.2 cm across) than the cup (4.2-5.0 cm across).
        cups = sc.all(kind='cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Sort by radius to distinguish the jar (larger) from the cup (smaller).
        # Cup radius: ~2.1-2.5 cm; Jar radius: ~3.6-4.1 cm.
        sorted_cups = sorted(cups, key=lambda c: c.radius)
        cup = sorted_cups[0]   # Smallest radius (the source cup)
        jar = sorted_cups[-1]  # Largest radius (the target jar)
        
        # Identify the lid.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        s.note(cup=cup.id, jar=jar.id, lid=lid.id)

    # Phase 2: Pour beads from cup into jar
    with step(r, 'pour') as s:
        # Create a pour plan. source and target must be 'cup' kinds.
        # This plans the reach, tilt, and path to pour from the cup into the jar.
        pp = pour_plan(source=cup, target=jar)
        
        # Pick up the source cup for the pour plan.
        # pick_for will select a grasp compatible with the pour trajectory.
        held, why = pick_for(r, cup, pp)
        if held is None:
            return s.fail(why)
        
        # Execute the pouring motion.
        # pour_into tilts the cup, pours the beads, and returns it to an upright position.
        why = pour_into(r, held, pp)
        if why:
            return s.fail(why)
        
        # Put the cup back down on the table at its original location.
        # place_at(xy) creates a Place on the table (z=0).
        # The cup is already upright at the carry height from pour_into.
        why = put(r, held, place_at(cup.center))
        if why:
            return s.fail(why)

    # Phase 3: Put the lid on the jar
    with step(r, 'lid') as s:
        # The lid has a round skirt (flange) 8mm deep that fits inside the jar.
        # Reference point for a lid is the middle of the plate's underside.
        # place_on puts that reference point on the base's top (the jar's rim).
        # depth=0.008 accounts for the skirt, ensuring it clears the rim during carry.
        pl = place_on(base=jar, part=lid, depth=0.008)
        
        # Pick up the lid. For 'lid' parts, pick_for prioritizes grasping the knob.
        held, why = pick_for(r, lid, pl)
        if held is None:
            return s.fail(why)
        
        # Place the lid on the jar.
        # compliant=True allows the lid to slide slightly if the skirt meets 
        # the jar's rim, leveraging the lead-in and play (3mm) described in the task.
        why = put(r, held, pl, compliant=True)
        if why:
            return s.fail(why)

    return None
