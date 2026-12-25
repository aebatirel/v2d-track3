from lib5 import *

def run(r, sk, **options):
    """
    Task: Pour beads from a cup into an open jar, put the cup down, 
    and then put the jar's lid on the jar.
    
    The strategy is to distinguish the jar from the cup by their rim radii,
    execute a pour using the library's pour_plan, and then seat the lid
    onto the jar using a compliant descent to account for the skirt's lead-in.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Both the cup and the jar are likely identified as 'cup' because they have round rims.
        # The jar is significantly wider (7.2-8.2 cm) than the cup (4.2-5.0 cm).
        cups = sc.all('cup')
        if len(cups) < 2:
            # We need at least two 'cup' objects: the source cup and the target jar.
            # In some cases, the jar might be seen as a block if the rim is not clear, 
            # but given the task description, 'cup' is the expected kind.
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
        # pour_plan handles the geometry of the tilt and the lip position.
        pp = pour_plan(cup, jar)
        
        # Pick the cup using a grasp that allows for the tilt required by the pour plan.
        held_cup, why = pick_for(r, cup, pp)
        if held_cup is None:
            return s.fail(why)
        
        # Execute the pour motion: lift, tilt, pour, and return to upright.
        why = pour_into(r, held_cup, pp)
        if why:
            return s.fail(why)
        
        # Put the cup back on the table near its original position.
        # z=0.0 because the cup's reference point is the middle of its underside.
        dest_cup = place_at(cup.center, z=0.0)
        why = put(r, held_cup, dest_cup)
        if why:
            return s.fail(why)

    # Phase 3: Closing the Jar
    with step(r, 'close_jar') as s:
        # Look again to ensure we have current positions for the jar and lid.
        sc2 = see(r)
        # Use the original identities to find the parts again.
        jar2 = sc2.get(jar)
        lid2 = sc2.get(lid)
        
        # Fallback: if for some reason identities were lost, search by location.
        if jar2 is None:
            jar2 = sc2.find('cup', near=jar.center)
        if lid2 is None:
            lid2 = sc2.find('lid', near=lid.center)
        
        if jar2 is None or lid2 is None:
            return s.fail('perception')
        
        # The lid's reference point is the middle of the plate's underside.
        # place_on puts that reference point at the top (rim) of the jar.
        # depth=0.008 specifies the skirt depth, ensuring the carry height
        # clears the jar's rim.
        dest_lid = place_on(jar2, lid2, depth=0.008)
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid2, dest_lid)
        if held_lid is None:
            return s.fail(why)
        
        # Place the lid on the jar.
        # compliant=True allows the lid to shift slightly sideways to align 
        # with the jar's rim, utilizing the skirt's lead-in.
        why = put(r, held_lid, dest_lid, compliant=True)
        if why:
            return s.fail(why)

    return None

