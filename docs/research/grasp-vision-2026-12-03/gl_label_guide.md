# Grasp label guide (GL, 2026-12-07)

This guide is given, unchanged, to every labeller (the blinded model passes and the owner). Frozen with
`stepGL_prereg.md`.

## What you see
- One image sheet per hold, `Hxx.jpg`. A hold is a stretch of time in which one hand of one person handles one named
  object. `holds.json` gives, per hold: the **object** and the **hand** (the person's own left or right), and the hold's
  length in seconds.
- The camera is on the person's head, looking forward and down. The person's left hand usually enters from the lower
  left of the image, the right hand from the lower right. Small grey balls on objects are motion-capture markers;
  ignore them.
- Top row: three close-ups around that hand at 20 %, 50 % and 80 % of the hold. Bottom: the whole middle frame, with
  the close-up area boxed in yellow. The other hand and other objects may also be in view: label **only the named
  hand on the named object**.

## What to label (per hold)
| Field | Values | Meaning |
|---|---|---|
| `view` | `clear`, `partial`, `not_visible` | Can you see how the named hand touches the named object? |
| `contact` | `prehensile`, `non_prehensile_palm`, `non_prehensile_fingers`, `hook`, `no_contact` | See below |
| `power_class` | `power`, `intermediate`, `precision`, or `null` | Only for `prehensile` (Feix class of the type you choose); `null` otherwise |
| `opposition` | `palm`, `pad`, `side`, or `null` | What the fingers press the object against: the palm, the thumb pad, or the side of a finger |
| `thumb` | `abducted`, `adducted`, `not_in_contact`, `not_visible` | Abducted: the thumb opposes the fingers across the object. Adducted: the thumb lies along the side of the index or along the object |
| `feix` | 1–33, or `null` | The closest type in the table below; `null` if not prehensile |
| `confidence` | `high`, `medium`, `low` | Your confidence in `contact` and `power_class` together |
| `note` | at most 20 words | What the hand is doing |

**Contact types:**
- `prehensile`: the hand alone holds the object; fingers, thumb or palm press it from opposite sides, so it would stay
  in the hand at any hand orientation.
- `non_prehensile_palm`: a flat or open palm pushes, presses, slides or supports the object, with nothing pressing
  from the other side (for example, the object rests on the table or on the open hand).
- `non_prehensile_fingers`: fingers or fingertips push, press or slide the object, without an opposing thumb or palm.
- `hook`: the object hangs from curled fingers (through a handle, a slot or a hole, or over an edge), with no thumb or
  palm pressing from the other side; gravity keeps it in the hand.
- `no_contact`: the named hand does not touch the named object.

**Rules:**
- Judge from the images only. Do not infer the grasp from the object's name; if you cannot see the hand on the object,
  say `not_visible` and use `null` where a field cannot be judged.
- If the three frames differ, label the grasp shown in most of them, preferring the middle one, and say so in `note`.
- Known hard distinctions, also hard for trained human raters: the number of fingers in prismatic grasps (#6 / #7 / #8);
  tripod vs lateral (#14 / #16); medium wrap vs light tool (#3 / #5); power sphere vs precision disk (#11 / #12). Use
  `confidence` for these rather than guessing silently.

## The 33 grasp types (Feix et al. 2016, "The GRASP Taxonomy of Human Grasp Types")
Power: the object is held against the palm or by the whole hand. Precision: held between the thumb and the finger
pads or tips, palm free. Intermediate: thumb against the side of a finger, or the object between fingers.

| # | Name | Class | Opposition | Thumb | Opposing fingers (VF2) |
|---|---|---|---|---|---|
| 1 | Large Diameter | Power | Palm | Abducted | 2-5 |
| 2 | Small Diameter | Power | Palm | Abducted | 2-5 |
| 3 | Medium Wrap | Power | Palm | Abducted | 2-5 |
| 4 | Adducted Thumb | Power | Palm | Adducted | 2-5 |
| 5 | Light Tool | Power | Palm | Adducted | 2-5 |
| 6 | Prismatic 4 Finger | Precision | Pad | Abducted | 2-5 |
| 7 | Prismatic 3 Finger | Precision | Pad | Abducted | 2-4 |
| 8 | Prismatic 2 Finger | Precision | Pad | Abducted | 2-3 |
| 9 | Palmar Pinch | Precision | Pad | Abducted | 2 |
| 10 | Power Disk | Power | Palm | Abducted | 2-5 |
| 11 | Power Sphere | Power | Palm | Abducted | 2-5 |
| 12 | Precision Disk | Precision | Pad | Abducted | 2-5 |
| 13 | Precision Sphere | Precision | Pad | Abducted | 2-5 |
| 14 | Tripod | Precision | Pad | Abducted | 2-3 |
| 15 | Fixed Hook | Power | Palm | Adducted | 2-5 |
| 16 | Lateral | Intermediate | Side | Adducted | 2 |
| 17 | Index Finger Extension | Power | Palm | Adducted | 3-5 |
| 18 | Extension Type | Power | Pad | Abducted | 2-4 |
| 19 | Distal Type | Power | Pad | Abducted | 2-5 |
| 20 | Writing Tripod | Precision | Side | Abducted | 3 |
| 21 | Tripod Variation | Intermediate | Side | Abducted | 3-4 |
| 22 | Parallel Extension | Precision | Pad | Adducted | 2-5 |
| 23 | Adduction Grip | Intermediate | Side | Abducted (thumb not in contact) | 2 |
| 24 | Tip Pinch | Precision | Pad | Abducted | 2 |
| 25 | Lateral Tripod | Intermediate | Side | Adducted | 3 |
| 26 | Sphere 4 Finger | Power | Pad | Abducted | 2-4 |
| 27 | Quadpod | Precision | Pad | Abducted | 2-4 |
| 28 | Sphere 3 Finger | Power | Pad | Abducted | 2-3 |
| 29 | Stick | Intermediate | Side | Adducted | 2 |
| 30 | Palmar | Power | Palm | Adducted | 2-5 |
| 31 | Ring | Power | Pad | Abducted | 2 |
| 32 | Ventral | Intermediate | Side | Adducted | 2 |
| 33 | Inferior Pincer | Precision | Pad | Abducted | 2 |

Fingers: 1 thumb, 2 index, 3 middle, 4 ring, 5 little. Feix #15 Fixed Hook is a prehensile hook with the palm
involved; a load that only hangs from curled fingers is `contact: hook` instead.

## Output
One JSON object per hold, keyed by hold id, with exactly the fields above, for example:
`{"H07": {"view": "clear", "contact": "prehensile", "power_class": "power", "opposition": "palm", "thumb": "abducted",
"feix": 3, "confidence": "medium", "note": "..."}}`
