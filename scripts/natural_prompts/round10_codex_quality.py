"""O-37-calibrated physical scene planning; used only by explicitly marked new samples."""
from copy import deepcopy

PROFILE = "o37_physical_v1"


def first_repair_prompt(design, feedback):
    """The initial-image editor must never receive removal/sorting instructions for the END."""
    import json
    initial = [{"id": obj["id"], "identity": obj["real_identity"], "initial_position": obj["start"]}
               for obj in design["instance_map"]]
    return ("Image1 is a photographic INITIAL-frame attempt; Image2 is the authoritative abstract INITIAL layout. "
            "Image3 is only the Blender theme/perspective reference. "
            "Repair Image1 as the scene BEFORE any action begins. Do not perform the task, move or "
            "remove its objects to their final states, or add hands. Preserve the photographic "
            "identities and setting; fix only these initial-frame defects: " + feedback
            + ". Required INITIAL inventory and positions: " + json.dumps(initial)
            + ". Depict every initially present item, including ones that will be removed later. "
            "Use Image2 to resolve initial positions. Keep a continuous full-frame realistic "
            "photograph with no borders, diagram annotations or premature answer cues.")


def design_schema(base):
    schema = deepcopy(base)
    schema["properties"].update({
        "task_contract": {"type": "string"},
        "physical_setup": {"type": "string"},
        "annotation_policy": {"type": "string"},
        "first_photo_prompt": {"type": "string"},
        "instance_map": {"type": "array", "items": {"type": "object",
            "properties": {k: {"type": "string"} for k in
                           ("id", "source_identity", "real_identity", "start", "end", "operation")},
            "required": ["id", "source_identity", "real_identity", "start", "end", "operation"]}},
    })
    schema["required"] += ["task_contract", "physical_setup", "annotation_policy", "first_photo_prompt", "instance_map"]
    return schema


DESIGN = """Design a physically filmable, photographic version of this particular reasoning task.
Image1/2/3: Blender start/middle/end. Image4/5: original abstract start/end.
Image6 is a USER-APPROVED photographic quality reference, not the task to copy.
Video1 is the entire original abstract answer; Video2 is the Blender reference.
TASK: {task}
Blender theme to borrow where appropriate: {theme}
Known rendering errors to correct: {flags}

The abstract clip and task determine the answer. Blender contributes a theme and spatial guidance;
never inherit its wrong answer cues, labels, geometry, or counts. Do not require exact pixel
coordinates, colour shades or an identical camera angle across source and photograph. Preserve
the task's identities, relative positions, sizes when relevant, topology, grid coordinates,
ordering, event sequence and final answer. Separate real task objects from diagram annotations.
Arrows, title panels, parts legends, trajectory lines and question instructions are not extra
scene objects. An incoming part displayed in a legend may begin outside the camera and be brought
in by a hand. Printed grid labels, necessary target marks and sequence digits remain readable.
Omit Blender-only cranes, gantries, robotic grippers and synthetic motion machinery unless the
abstract task itself requires that machinery. Use human hands for ordinary object manipulation.
For a grid, count its actual rows/columns and record every task marker's 1-based (row,column)
in instance_map.start/end, explicitly stating that rows run top to bottom, columns left to right.

Match Image6's realism: recognizable everyday objects, plausible human scale, textured working
surface, coherent contact shadows, natural light and detailed surroundings. Borrow the quality,
not its lamps or composition. Use the Blender theme if it supports the action, otherwise choose
a believable real setting that does. Four to six small peripheral background details are enough;
keep the central work area clear, and never add decor resembling countable task objects.

PLAN THE PHYSICAL ACTION BEFORE CHOOSING OBJECTS. Every moving object must be easy to manipulate.
Never use post-production, VFX, dissolves, opacity animation or magic to execute the task.
Source diagram fades mean actual physical insertion/removal; plan the grasp and exit explicitly.
To transfer a closed frame off a raised object, lift it above the object before moving sideways.
If a visible pen is capped, plan uncapping, retaining the cap, nib-contact drawing, and recapping
when required by the last photograph. Do not draw with a cap or let it disappear.
Preserve an object's actual rigid size between endpoints. Do not convert a removable object into
a painted mark. Outlines that must be removed should be separate physical hoops/frames, whereas
marks that must be drawn must be reachable ink on a real flat writing surface. Outlining an object
uses a pen around its footprint on that surface, not a glowing contour floating on its silhouette.
Connecting numbered dots uses marks on paper/card under a ruler or guided pen, not enormous pins
in a fake lawn. A sliding occluder must sit BETWEEN camera and objects, with physical clearance
throughout its travel; it must not lie behind objects or collide with them. Sorting uses stable
recognizable objects whose size ordering remains unambiguous. Grid navigation can use a real
printed game mat; each marker fits inside exactly its intended cell. Preserve the complete grid.
Insertion/replacement uses a loose incoming item carried into frame. Rotation needs a visible
physical cause, preserves dimensions, and may remain in motion when the recording ends.

Return the requested schema, with the base fields viewpoint, setting and objects. For objects,
use one mapping per individual task object whenever needed to disambiguate identity; count is
spelled out, role is moves/changes/marker/surface/scenery. Real object names must be ordinary
things (book, lamp, biscuit, fruit, toy car, pouch, Lego brick), not abstract geometric proxies.
Omitted renderer-only scenery has count zero. Preserve shape differences only when task-relevant.
task_contract: precise initial state, required operation and correct end state.
physical_setup: the surface, scale, action clearance, contact/force mechanism and hand route.
annotation_policy: distinguish essential task information from diagram-only cues to omit.
instance_map: EACH task object with stable id, original identity, photographic identity, start,
end, and physical operation. Include incoming/outgoing items explicitly, without spawning copies.
first_photo_prompt: a self-contained Nano Banana editing instruction (220-400 words). Its Image1
will be the Blender first frame; it will NOT see Image6 or the videos. Describe the actual initial
inventory and layout, each identity's size/colour/material, a plausible camera, the physical
setup and background, and corrections to Blender. Preserve relative layout and exact task grid
cells, but permit natural real-object silhouettes. Fill the entire 16:9 frame including grey side
bands with continuous photographic surroundings. This is BEFORE any action: no hands and no task
execution or final-state changes in the opening photo. No premature answers, render-only title cards,
arrows, montage panels, blank borders, miniature outdoor dioramas or synthetic floating objects.
"""

ENDPOINT_SCHEMA = {"type": "object", "properties": {
    "first_suitable": {"type": "boolean"}, "problems": {"type": "array", "items": {"type": "string"}},
    "first_repair": {"type": "string"}, "duration_s": {"type": "integer", "minimum": 5, "maximum": 10},
    "physical_actions": {"type": "array", "items": {"type": "string"}},
    "identity_ledger": {"type": "array", "items": {"type": "object", "properties": {
        k: {"type": "string"} for k in ("id", "appearance", "first_location", "last_location", "size_invariant", "operation")},
        "required": ["id", "appearance", "first_location", "last_location", "size_invariant", "operation"]}},
    "last_photo_prompt": {"type": "string"},
}, "required": ["first_suitable", "problems", "first_repair", "duration_s", "physical_actions", "identity_ledger", "last_photo_prompt"]}

ENDPOINT = """Plan a natural last-frame edit from the ACTUAL approved first photograph.
Image1: natural first photo. Image2: Blender last reference. Image3/4: abstract first/last.
Video1: abstract answer. Video2: Blender motion reference.
Task: {task}
Scene plan and correspondence: {design}

Check whether the actual photo contains the correct initial identities and permits physically
plausible task execution. If not, first_suitable=false with concrete first_repair; never disguise
an impossible setup with prompt wording. The abstract answer is authoritative. Read diagram
annotations as instructions, not objects. Do not demand the Blender camera or exact pixel paths.
Identify every individual object in Image1 by a unique photographic description, size and
starting location. State its precise final location relative to STATIC landmarks in Image1.
Preserve rigid dimensions, materials, camera and background; allow only intended task changes.
Fabric pouches, cloth, dough and other flexible materials may fold or bend naturally; their
material amount, pattern and identity must persist. Never demand plastic rigidity from fabric.
Do not introduce renderer-only motion machinery; use the design's real physical cause.
Avoid underspecified 'move where the render shows' instructions. Distinguish similar instances
by original position, size and material. Grid coordinates and target occupancy must be exact.

Choose duration_s from 5 to 10 based on realistic HUMAN action time, not abstract clip length.
Five seconds suits one lamp press. Use 8-10 seconds for several grasps, placements, drawing
segments or a long route. Enumerate all actions and allow time for entering, contact, motion,
release and withdrawal. Do not invent extra removals or rearrangements beyond the task.

last_photo_prompt is the complete image-edit request. Its ONLY source image is the first PHOTO;
the editor will not see the Blender image. Begin 'Edit Image1 into the final moment of this same
photograph.' Name exact changes for each individual object; use the photo's own natural identities.
Specify absolute target relationships, final count, empty old positions, intended illumination
or orientation, and all invariant objects. Preserve the room and every unchanged prop. Rigid
objects must retain physical dimensions, not grow to fill a target. Drawing results must be
plausible thin real ink on the supporting writing surface, with slight natural stroke variation,
never luminous digital overlays on objects. A removal leaves clean surface, not fading ghosts.
No hands in the final photo unless the task requires sustained contact. Give one coherent frame.
"""

FIRST_CHECK = """Review the real initial scene for correct task setup AND physical filmability.
Image1: Blender reference. Image2: candidate photo. Image3: abstract initial frame.
Task: {task}
Mapping: {mapping}
Known Blender errors: {flags}
Physical design: {design}

The abstract initial state and task are authoritative. Require correct counts, identities, size
relations when relevant, ordering, grid coordinates, obstacle topology and available motion space.
Require spatial relationships only when they affect the task or obstacle clearance. For a
majority-color removal task, a modest displacement within the same scattered arrangement is not
a wrong answer; exact color-group counts and stable distinct identities are essential. Count
every visible partially overlapped item before asserting a missing or extra object.
Verify each grid boundary and source coordinate independently before proposing a repair. Give
the observed source and photo (row,column), both 1-based from the upper left, for any wrong cell.
Do not move already-correct items or infer grid size from the prompt alone. Renderer-only cranes,
gantries and robotic grippers must be absent unless required by the abstract task itself.
Changing the source camera slightly or using different natural silhouettes is acceptable when
those relations remain correct. Do NOT demand exact pixel spacing, source camera angle, identical
colour shades, decorative props from Blender, explanatory titles/arrows/legends, or incoming items
in the initial frame when the planned hand will bring them in. Required task labels and targets
must remain meaningful. Renderer-only answer cues must be absent. Distinguish a parts legend from
a physical part already in the scene; a missing diagram arrow is not a missing task object.
The scene must look photographic at coherent real scale, with detailed stable surroundings and
no padding. Peripheral detail is welcome; reject it only if it actually confuses task counting or
obstructs motion. Check the proposed manipulation is physically possible on this surface, including
drawing reach, target fit and occluder clearance. Do not approve cosmetic beauty over a wrong task.
Return same_layout and concrete problems. Empty problems only when all essential checks pass.
"""

LAST_CHECK = """Check the natural endpoint pair object by object.
Image1 is the approved natural FIRST photograph. Image2 is the candidate LAST photograph.
Task: {task}
Authoritative action/identity ledger and desired end: {endpoint}

Require the specified outcome, exact identity/count, preserved rigid dimensions, and consistent
camera/background. Distinguish every similar object by its first-photo identity. Ignore harmless
subpixel/shadow changes. Do not require pixels to match a renderer or natural colours to equal
abstract swatches. Do require correct ordering, target occupancy, grid cell, and task distinctions.
Check a drawing is physically plausible ink on a real surface, not a synthetic contour attached
to an object's silhouette. Reject incompatible anchors that would require morphing, resizing,
vanishing, levitation or swapped identities. Task-authorized removal/insertion is allowed.
Return same_layout and specific problems, phrased as repair instructions relative to Image1.
Flexible materials may fold, drape or rotate naturally while retaining material amount and
identity. Do not mistake fabric folding or perspective foreshortening for rigid-body shrinkage.
"""

PAIR_ADDITION = """
Quality revision: Source consistency means that the proposed PHOTOGRAPHS preserve the abstract
task and its answer. A Blender error is not itself grounds for rejection if the photos correct it.
Do not require explanatory arrows, titles, motion trails or parts legends to be scene objects.
Incoming objects may begin off-camera for a hand to bring in. Camera angle may differ from the
source but must remain consistent between photographs; approximate spacing is allowed while
task topology, grid cells, ordering and target occupancy remain correct. Final drawing marks must
be real ink on a reachable supporting surface, not digital overlays. Evaluate physical feasibility
against the following explicit identity and action ledger: {endpoint}
"""

PLAN_ADDITION = """
The physical action ledger below is binding: {endpoint}
Name every moving object using its actual photographic identity. Give ordered contact, grip,
travel, placement and release, with enough time for each. Do not invent unnecessary extra actions.
Use 180-300 words when needed for multi-step precision. Avoid spending the word budget repeating
background descriptions already fixed by the photographs. No last-instant pose snap or ink redraw.
"""

VIDEO_ADDITION = """
Video3 is the user-approved quality benchmark, a photographic lamp interaction. Compare visual
realism, stable object/background identity, coherent hands and visible causal contact against it.
Do not copy its task or demand lamps/tabletops in other themes. Accept a different task only if
its full physical action is comparably convincing and its own outcome is correct. The original
task determines which movements are necessary; schematic fades become real hand entry/removal.
"""
