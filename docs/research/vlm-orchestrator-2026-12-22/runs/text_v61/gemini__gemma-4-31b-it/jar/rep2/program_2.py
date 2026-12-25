from lib61 import *

def run(r, sk, **options):
    """
    Task: Fill the jar with beads from a cup and then close the jar with its lid.
    
    The strategy:
    1. Identify the jar, the cup (containing beads), and the lid.
    2. Use a pour plan to move beads from the cup to the jar.
    3. Place the cup back on the table near its original position.
    4. Pick up the lid and place it onto the jar.
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Both the jar and the cup are classified as 'cup'.
        # According to the scene description, the jar is significantly larger (7.2-8.2 cm)
        # than the cup (4.2-5.0 cm).
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        # Sort by radius to distinguish the jar (larger) from the cup (smaller).
        cups_sorted = sorted(cups, key=lambda c: c.rim.radius, reverse=True)
        jar = cups_sorted[0]
        cup = cups_sorted[1]
        
        # The lid is a separate kind.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        s.note(jar=jar.id, cup=cup.id, lid=lid.id)

    # 2. Pour the beads from the cup into the jar
    with step(r, 'pour') as s:
        # Use the library's pour_plan helper.
        # source: the cup with beads; target: the open jar.
        pp = pour_plan(source=cup, target=jar)
        
        # pick_for finds a grasp for the cup that allows the pour motion to be reachable.
        held, why = pick_for(r, cup, pp)
        if held is None:
            return s.fail(why)
        
        # pour_into executes the tilt and pour motion.
        # It returns None upon completion and leaves the cup held upright.
        res = pour_into(r, held, pp)
        if res is not None:
            return s.fail(res)
            
        # Put the cup back on the table upright at its original position.
        cup_dest = place_at(cup.center)
        why = put(r, held, cup_dest)
        if why:
            return s.fail(why)

    # 3. Put the lid on the jar
    with step(r, 'close_jar') as s:
        # The lid's reference point is the middle of the plate's underside.
        # The jar's rim is at jar.top.
        # depth=0.008 accounts for the 8mm deep skirt of the lid.
        # gap=0.0 means the plate's underside is placed exactly on the rim.
        lid_dest = place_on(jar, lid, depth=0.008, gap=0.0)
        
        # The lid is standing on its 8mm skirt on the table.
        # Therefore, its reference point (plate underside) is at z = 0.008m.
        held, why = pick_for(r, lid, lid_dest, ref_z=0.008)
        if held is None:
            return s.fail(why)
        
        # Place the lid onto the jar.
        why = put(r, held, lid_dest)
        if why:
            return s.fail(why)

    return None
