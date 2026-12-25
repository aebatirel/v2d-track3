from lib5 import *

def run(r, sk, **options):
    """
    Task: Fill the jar with beads from a cup and then close it with a lid.
    
    1. Perceive the scene to identify the bead cup, the jar (also a 'cup'), and the lid.
    2. Pour beads from the bead cup into the jar using pour_plan and pour_into.
    3. Place the bead cup back on the table.
    4. Place the lid on top of the jar, ensuring it is seated.
    """
    
    # Step 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        cups = sc.all('cup')
        lid = sc.find('lid')
        
        if len(cups) < 2:
            # The jar is described as an open cylinder, which matches the 'cup' kind.
            # We expect both the bead cup and the jar to be detected as cups.
            return s.fail('perception')
        if lid is None:
            return s.fail('perception')
        
        # Distinguish between the bead cup (source) and the jar (target).
        # Bead cup: 4.2-5.0 cm across (radius 2.1-2.5 cm).
        # Jar: 7.2-8.2 cm across (radius 3.6-4.1 cm).
        # Sort cups by radius to identify them.
        cups.sort(key=lambda c: c.rim.radius)
        source = cups[0]  # Smaller radius
        target = cups[1]  # Larger radius
        
        s.note(source=source.id, target=target.id, lid=lid.id)

    # Step 2: Pouring beads into the jar
    with step(r, 'pour') as s:
        # Create a pour plan from the bead cup to the jar.
        pp = pour_plan(source, target)
        
        # Pick up the bead cup using a grasp suitable for the pour plan.
        held_cup, why = pick_for(r, source, pp)
        if held_cup is None:
            return s.fail(why)
        
        # Execute the pouring motion.
        # pour_into returns the cup held upright at the original carry height.
        pour_into(r, held_cup, pp)
        
        # Put the bead cup back down on the table near its original position.
        put_cup_place = place_at(source.center, z=0.0)
        why = put(r, held_cup, put_cup_place)
        if why:
            return s.fail(why)

    # Step 3: Closing the jar
    with step(r, 'close') as s:
        # The lid is a plate with a skirt (flange) 8mm deep.
        # The lid's reference point is the middle of the plate's underside.
        # place_on puts the reference point at the base's top.
        # depth=0.008 accounts for the skirt reaching below the reference point.
        place_lid = place_on(target, lid, depth=0.008)
        
        # Pick the lid by its knob.
        # pick_for handles the reference point offset for lids (which stand on their skirts).
        held_lid, why = pick_for(r, lid, place_lid)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid on the jar. 
        # compliant=True allows the skirt to slide into the jar's opening 
        # despite small calibration errors, utilizing the lead-in.
        why = put(r, held_lid, place_lid, compliant=True)
        if why:
            return s.fail(why)

    return None

