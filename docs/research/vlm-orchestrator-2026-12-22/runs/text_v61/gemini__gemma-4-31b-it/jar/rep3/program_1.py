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
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The jar and cup are both open cylinders, so they both fit the 'cup' kind.
        # The jar (7.2-8.2 cm) is significantly larger than the cup (4.2-5.0 cm).
        all_cups = sc.all('cup')
        if len(all_cups) < 2:
            s.note(f"Found {len(all_cups)} cups, expected 2.")
            return s.fail('perception')
        
        # Sort by radius in descending order: index 0 is the jar, index 1 is the cup.
        all_cups.sort(key=lambda x: x.radius, reverse=True)
        jar = all_cups[0]
        cup = all_cups[1]
        
        # The lid fits the 'lid' description (knob above a plate).
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        s.note(f"Identified jar (radius={jar.radius:.3f}), cup (radius={cup.radius:.3f}), and lid.")

    # Phase 2: Pour beads from the cup into the jar
    with step(r, 'pour') as s:
        # Create a pour plan from the cup (source) to the jar (target).
        pp = pour_plan(cup, jar)
        
        # Pick the cup for the pour.
        held, why = pick_for(r, cup, pp)
        if held is None:
            return s.fail(why)
        
        # Execute the pouring motion.
        why = pour_into(r, held, pp)
        if why:
            return s.fail(why)
        
        # Put the cup back on the table at its original position.
        # place_at creates a Place on the table (z=0).
        cup_dest = place_at(cup.center)
        why = put(r, held, cup_dest)
        if why:
            return s.fail(why)

    # Phase 3: Place the lid on the jar
    with step(r, 'close_jar') as s:
        # The lid has a skirt (flange) 8mm deep that fits into the jar's opening.
        # The reference point for a lid is the middle of the plate's underside.
        # We use depth=0.008 to account for the skirt that goes below the reference point.
        # place_on(base, part) centers the part on the base's rim (for cups).
        lid_dest = place_on(jar, lid, depth=0.008)
        
        # Pick the lid by its knob for this placement.
        held, why = pick_for(r, lid, lid_dest)
        if held is None:
            return s.fail(why)
        
        # Put the lid on the jar. 
        # We use compliant=True to allow the skirt to slide into the jar's opening 
        # given the lead-in and play described.
        why = put(r, held, lid_dest, compliant=True)
        if why:
            return s.fail(why)

    return None

