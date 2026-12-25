from lib5 import *

def run(r, sk, **options):
    """
    Task: Pour beads from a cup into an open jar, put the cup down, 
    and put the jar's lid on the jar.
    """
    
    # 1. Perception: Identify the cup, jar, and lid
    with step(r, 'perception') as s:
        sc = see(r)
        cups = sc.all('cup')
        lid = sc.find('lid')
        
        if len(cups) < 2:
            # We expect both the cup and the jar to be detected as 'cup'
            return s.fail('perception')
        if lid is None:
            return s.fail('perception')
        
        # Distinguish the cup from the jar by size
        # Cup: 4.2-5.0 cm across; Jar: 7.2-8.2 cm across
        # Use the outer radius of the rim for comparison
        jar = max(cups, key=lambda c: c.rim.outer)
        cup = min(cups, key=lambda c: c.rim.outer)
        
        s.note(cup=cup.id, jar=jar.id, lid=lid.id)

    # 2. Pour beads from the cup into the jar
    with step(r, 'pour') as s:
        # Plan the pour. Default parameters for peak_deg and profile are usually sufficient.
        # lip_above and lip_out are defaults that typically work for standard cups.
        pp = pour_plan(source=cup, target=jar)
        
        # Pick the cup for the pour
        held_cup, why = pick_for(r, cup, pp)
        if held_cup is None:
            return s.fail(why)
            
        # Perform the pouring action
        # pour_into returns the cup held upright at the return carry height.
        pour_res = pour_into(r, held_cup, pp)
        if pour_res:
            return s.fail(pour_res)
            
        # Put the cup back down upright on the table
        # place_at(cup.center) provides a simple target for the underside of the cup.
        cup_dest = place_at(cup.center)
        put_res = put(r, held_cup, cup_dest)
        if put_res:
            return s.fail(put_res)

    # 3. Place the lid on the jar
    with step(r, 'place_lid') as s:
        # Re-see the scene to get updated positions after moving the cup
        sc = see(r)
        jar = sc.get(jar)
        lid = sc.get(lid)
        if jar is None or lid is None:
            return s.fail('perception')
            
        # The lid has a skirt 8 mm deep. Use depth=0.008 so the plate's underside
        # (the reference point for a lid) rests on the jar's rim.
        lid_dest = place_on(base=jar, part=lid, depth=0.008)
        
        # Pick the lid by its knob for the specific destination
        held_lid, why = pick_for(r, lid, lid_dest)
        if held_lid is None:
            return s.fail(why)
            
        # Put the lid on the jar. 
        # Using compliant=True helps if there's a slight misalignment with the skirt.
        put_res = put(r, held_lid, lid_dest, compliant=True)
        if put_res:
            return s.fail(put_res)

    return None

