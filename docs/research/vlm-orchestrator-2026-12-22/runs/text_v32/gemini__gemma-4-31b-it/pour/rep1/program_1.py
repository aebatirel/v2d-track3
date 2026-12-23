from lib3 import *

def run(r, sk, **options):
    """
    Task: Pick up a source cup full of beads, pour them into a target cup,
    and place the source cup back upright on the table.
    
    Scene:
    - Source cup: R=21-25mm, H=60-70mm (smaller, holds beads).
    - Target cup: R=33-40mm, H=42-52mm (larger).
    """

    # 1. Perceive the environment
    with step(r, 'perception') as s:
        sc = see(r)
        # Scene.all returns parts of the requested kind, sorted by size (largest first).
        # Target cup (radius 33-40mm) is larger than Source cup (radius 21-25mm).
        cups = sc.all('cup')
        if len(cups) < 2:
            return s.fail('perception')
        
        target = cups[0]
        source = cups[1]
        s.note(source_center=source.center, target_center=target.center)

    # 2. Plan the pour
    # - peak_deg: Default is the largest reachable (up to 100 deg), which is sufficient
    #   to empty the lower third of the source cup.
    # - lip_above: 30mm above the target rim to avoid knocking it.
    # - lip_out: 0.6 * target_radius places the lip inside the rim of the target cup,
    #   ensuring beads fall inside.
    pp = pour_plan(
        source, 
        target, 
        lip_above=0.03, 
        lip_out=0.6,
        T=5.0  # Using 5 seconds for a controlled pour
    )

    # 3. Pick up the source cup
    with step(r, 'pick_source') as s:
        # pick_for plans a grasp suitable for the subsequent pour_into action.
        held, why = pick_for(r, source, pp)
        if held is None:
            return s.fail(why)

    # 4. Execute the pour
    with step(r, 'pour_beads') as s:
        # pour_into lifts, moves to the lip position, tilts, then returns to upright.
        res = pour_into(r, held, pp)
        if res:
            return s.fail(res)

    # 5. Put the source cup back down
    with step(r, 'put_source') as s:
        # Put the cup back at its original location. 
        # place_at(xy, z=0.0) ensures it rests on the table.
        dest = place_at(source.center, z=0.0)
        res = put(r, held, dest)
        if res:
            return s.fail(res)

    return None

