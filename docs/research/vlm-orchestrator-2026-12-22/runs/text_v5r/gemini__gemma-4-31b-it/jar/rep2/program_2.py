from lib5 import *

def run(r, sk, **options):
    """
    Task: Pour beads from a cup into an open jar, put the cup down, 
    and put the jar's lid on the jar.
    """
    
    # 1. Perception: Identify the cup, jar, and lid
    with step(r, 'perception') as s:
        sc = see(r)
        # Both the small cup and the larger jar are expected to be identified as 'cup'
        cups = sc.all('cup')
        lid = sc.find('lid')
        
        if len(cups) < 2:
            # We need at least two cup-like objects (the source cup and the target jar)
            return s.fail('perception')
        if lid is None:
            return s.fail('perception')
        
        # Distinguish the cup from the jar by their rim size.
        # Cup: 4.2-5.0 cm across (radius ~2.1-2.5 cm)
        # Jar: 7.2-8.2 cm across (radius ~3.6-4.1 cm)
        jar = max(cups, key=lambda c: c.rim.outer)
        cup = min(cups, key=lambda c: c.rim.outer)
        
        s.note(cup=cup.id, jar=jar.id, lid=lid.id)

    # 2. Pour beads from the cup into the jar
    with step(r, 'pour') as s:
        # Plan the pour from the cup into the jar.
        # The library handles the peak tilt and carry height.
        pp = pour_plan(source=cup, target=jar)
        
        # Pick the cup specifically for the pour action.
        held_cup, why = pick_for(r, cup, pp)
        if held_cup is None:
            return s.fail(why)
            
        # Execute the pouring motion.
        # pour_into tilts the cup to pour beads and returns it to an upright position.
        pour_res = pour_into(r, held_cup, pp)
        if pour_res:
            return s.fail(pour_res)
            
        # Put the cup back down upright on the table near its original position.
        cup_dest = place_at(cup.center)
        put_res = put(r, held_cup, cup_dest)
        if put_res:
            return s.fail(put_res)

    # 3. Place the lid on the jar
    with step(r, 'place_lid') as s:
        # Re-see the scene to ensure we have updated positions after the pour.
        sc = see(r)
        jar = sc.get(jar)
        lid = sc.get(lid)
        if jar is None or lid is None:
            return s.fail('perception')
            
        # The lid has a skirt 8 mm deep. 
        # place_on(base, part) puts the part's reference point (lid plate's underside)
        # on the base's top (jar rim). 
        # depth=0.008 accounts for the skirt's height when calculating carry/hover heights.
        lid_dest = place_on(base=jar, part=lid, depth=0.008)
        
        # Pick the lid by its knob for the placement destination.
        held_lid, why = pick_for(r, lid, lid_dest)
        if held_lid is None:
            return s.fail(why)
            
        # Put the lid on the jar. 
        # compliant=True allows the lid's skirt to slide into the jar's opening
        # by giving way sideways during the descent.
        put_res = put(r, held_lid, lid_dest, compliant=True)
        if put_res:
            return s.fail(put_res)

    return None

