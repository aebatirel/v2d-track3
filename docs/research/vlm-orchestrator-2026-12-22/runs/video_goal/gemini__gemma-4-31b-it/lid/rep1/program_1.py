from lib3 import *

def run(r, sk, **options):
    """
    Task: Follow the person's actions in the video.
    1. Remove the lid from the pot and place it aside on the table.
    2. Lift the pot and put it back down in the same spot.
    3. Pick up the lid and put it back on the pot.
    """

    # Step 1: Remove the lid from the pot.
    # At the start, a pot with its lid is identified as a 'lid' by the library.
    with step(r, 'perceive_start') as s:
        sc = see(r)
        lid_assembly = sc.find('lid')
        if lid_assembly is None:
            return s.fail('perception_lid_assembly')

    # Plan to place the lid aside.
    # dist=0.15m is a reasonable distance to avoid colliding with the pot.
    lid_place_aside = place_aside(r, lid_assembly, dist=0.15)
    if lid_place_aside is None:
        return 'unreachable'

    with step(r, 'remove_lid') as s:
        # pick_for will target the knob of the lid.
        held_lid, why = pick_for(r, lid_assembly, lid_place_aside)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid on the table.
        why = put(r, held_lid, lid_place_aside)
        if why:
            return s.fail(why)

    # Required checkpoint: the lid is set down and will be picked up later.
    r.checkpoint('aside', target=lid_place_aside.xy)

    # Step 2: Lift the pot and put it back down.
    # After removing the lid, the pot is now identified as a 'cup'.
    with step(r, 'perceive_pot') as s:
        sc = see(r)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception_pot')

    # To lift and put back, we define a place at its current location.
    pot_place = place_at(pot.center, z=0.0)
    
    with step(r, 'lift_pot') as s:
        # pick_for with 'auto' or 'mid' will grasp the pot's walls.
        held_pot, why = pick_for(r, pot, pot_place, at='mid')
        if held_pot is None:
            return s.fail(why)
        
        # Put it back in the same position.
        why = put(r, held_pot, pot_place)
        if why:
            return s.fail(why)

    # Step 3: Replace the lid on the pot.
    with step(r, 'perceive_final') as s:
        sc = see(r)
        lid = sc.find('lid')
        pot = sc.find('cup')
        if lid is None or pot is None:
            return s.fail('perception_final')

    # Plan to place the lid back on the pot.
    # The lid has a skirt of 8mm depth, so we specify that for proper clearance.
    lid_place_on = place_on(pot, lid, depth=0.008)
    
    with step(r, 'replace_lid') as s:
        held_lid, why = pick_for(r, lid, lid_place_on)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid back onto the pot.
        # We use compliant=True to allow the skirt to slide into the pot's rim.
        why = put(r, held_lid, lid_place_on, compliant=True)
        if why:
            return s.fail(why)

    return None
