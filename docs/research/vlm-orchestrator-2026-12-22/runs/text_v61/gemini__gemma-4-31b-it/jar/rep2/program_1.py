from lib61 import *

def run(r, sk, **options):
    """
    Task: Fill the jar with beads from a cup and then close the jar with its lid.
    """
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # The jar and cup are both 'cup' kinds. The jar is larger.
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Sort cups by radius to distinguish jar from cup
        cups_sorted = sorted(cups, key=lambda c: c.rim.radius, reverse=True)
        jar = cups_sorted[0]
        cup = cups_sorted[1]
        
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        s.note(jar=jar.id, cup=cup.id, lid=lid.id)

    # 2. Pour the beads from the cup into the jar
    with step(r, 'pour') as s:
        # Create a pour plan: source is cup, target is jar
        pp = pour_plan(source=cup, target=jar)
        
        # Pick the cup for the pour plan
        held, why = pick_for(r, cup, pp)
        if held is None:
            return s.fail(why)
        
        # Perform the pour
        # pour_into returns None when done, and the cup is held upright
        res = pour_into(r, held, pp)
        if res is not None:
            return s.fail(res)
            
        # Put the cup back on the table near its original position
        # We use place_at with the cup's original center
        cup_dest = place_at(cup.center)
        why = put(r, held, cup_dest)
        if why:
            return s.fail(why)

    # 3. Put the lid on the jar
    with step(r, 'close_jar') as s:
        # The lid is placed on top of the jar.
        # Reference point of lid is the middle of the plate's underside.
        # The skirt is 8mm deep, so depth=0.008 ensures it sits on the rim.
        lid_dest = place_on(jar, lid, depth=0.008)
        
        # The lid stands on its 8mm skirt on the table, so ref_z is 0.008
        held, why = pick_for(r, lid, lid_dest, ref_z=0.008)
        if held is None:
            return s.fail(why)
        
        # Put the lid on the jar
        why = put(r, held, lid_dest)
        if why:
            return s.fail(why)

    return None

