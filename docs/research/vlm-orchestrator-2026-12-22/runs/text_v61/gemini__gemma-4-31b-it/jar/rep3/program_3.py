from lib61 import *

def run(r, sk, **options):
    """
    Task: Fill the jar with beads from a cup and then close it with a lid.
    
    The scene contains:
    - A cup (smaller) containing beads.
    - A jar (larger, empty).
    - A lid (with a knob and a skirt).
    """
    
    # Phase 1: Perception
    # We need to identify the cup, the jar, and the lid.
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Both the jar and the cup are open cylinders and will be classified as 'cup'.
        # The jar (7.2-8.2 cm diameter) is larger than the cup (4.2-5.0 cm diameter).
        all_cups = sc.all('cup')
        if len(all_cups) < 2:
            return s.fail('perception')
        
        # Sort by radius in descending order: the largest is the jar, the second largest is the cup.
        all_cups.sort(key=lambda x: x.radius, reverse=True)
        jar = all_cups[0]
        cup = all_cups[1]
        
        # The lid fits the 'lid' description (knob above a plate).
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')

    # Phase 2: Pour beads from the cup into the jar
    with step(r, 'pour') as s:
        # Create a pour plan from the cup (source) to the jar (target).
        # pour_plan returns a PourPlan object which guides the pick_for and pour_into.
        pp = pour_plan(cup, jar)
        
        # Pick the cup for the pour. 
        # pick_for uses the PourPlan to find a grasp that allows the required tilt.
        held, why = pick_for(r, cup, pp)
        if held is None:
            return s.fail(why)
        
        # Execute the pouring motion.
        # pour_into lifts the cup, tilts it to pour the beads, and returns it to upright.
        why = pour_into(r, held, pp)
        if why:
            return s.fail(why)
        
        # Put the cup back on the table. 
        # The cup must stand upright anywhere on the table.
        cup_dest = place_at(cup.center)
        why = put(r, held, cup_dest)
        if why:
            return s.fail(why)

    # Phase 3: Place the lid on the jar
    with step(r, 'close_jar') as s:
        # The lid has a skirt (flange) 8mm deep that fits into the jar's opening.
        # The reference point for a lid is the middle of the plate's underside.
        # we use depth=0.008 to indicate the part's bottom extends 8mm below the reference point.
        # place_on centres the lid on the jar's rim and sets the reference point height to the rim.
        lid_dest = place_on(jar, lid, depth=0.008)
        
        # Pick the lid by its knob for this placement.
        held, why = pick_for(r, lid, lid_dest)
        if held is None:
            return s.fail(why)
        
        # Put the lid on the jar. 
        # compliant=True allows the lid's skirt to slide into the jar's opening 
        # using the lead-in (the inward lean of the skirt walls).
        why = put(r, held, lid_dest, compliant=True)
        if why:
            return s.fail(why)

    return None
