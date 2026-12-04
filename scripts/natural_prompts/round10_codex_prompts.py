"""Independent review instructions for the first/last-frame Omni campaign."""

FIRST_REVIEW = """Review a photographic opening frame against the actual task.
Image1 is the Blender reference. Image2 is the candidate photograph. Image3 is the original
abstract opening frame. The abstract task and Image3 determine which objects/markings are required;
Image1 supplies the projected arrangement and viewpoint for the photograph.
Task: {task}
Proposed object correspondence: {mapping}
Known Blender errors to REMOVE, not reproduce: {flags}

First distinguish task objects from render-only annotations, props, and motion machinery.
An outline/target added only by Blender is NOT a required target. Its absence is correct.
Never report an omitted rendering error as a missing task object. Task-required targets/labels
visible in Image3 must still be represented clearly and correctly in the photograph.
Check count, relative arrangement, ordering, task-relevant size/identity/colour differences,
and physical fit. Do not require pixel-accurate placement or unchanged photographic silhouettes.
Do require recognisable real objects, a coherent viewpoint, natural materials/contact shadows,
and detailed realistic surroundings. Background details must not look like extra task objects.
The photograph must fill the complete 16:9 frame: reject flat grey padding, empty side strips,
letterboxing and miniature-looking synthetic scenes. A tabletop's surroundings must feel real.
No added answer cues, explanatory captions or exposed final destinations absent from the task.
Return problems describing actual defects only, and same_layout=true only if no defects remain.
"""

SIZE_SCHEMA = {
    "type": "object",
    "properties": {
        "approve": {"type": "boolean"},
        "objects": {"type": "array", "items": {"type": "object", "properties": {
            "identity": {"type": "string"}, "first_extent": {"type": "string"},
            "last_extent": {"type": "string"}, "perspective_reasoning": {"type": "string"},
            "same_physical_size": {"type": "boolean"}},
            "required": ["identity", "first_extent", "last_extent", "perspective_reasoning", "same_physical_size"]}},
        "problems": {"type": "array", "items": {"type": "string"}},
        "repair": {"type": "string"},
    },
    "required": ["approve", "objects", "problems", "repair"],
}

SIZE_REVIEW = """Independently check ONLY the physical size/shape continuity between these two
photographs, before any video is generated. Image1 is the start; Image2 is the intended end.
Task: {task}
Correspondence: {mapping}

For EVERY task object visible in both images, identify it individually (e.g. smallest blue bowl,
medium blue bowl, largest blue bowl). Estimate its image width/height as fractions of the full
image, and compare its size to nearby static details. Explain whether a change in projected size
is physically explained by depth, orientation, or an intended task change. A farther object on
the same table should become smaller, not larger. A simple sideways translation does not enlarge
an object. A rotation can change its bounding box but cannot grow its material dimensions.
Do not confuse preserving the ordering 'small, medium, large' with preserving each object's size.
Do not let the attractive appearance or correct ending influence this check. Growth/shrinkage of
roughly a quarter or more without a geometric explanation is a clear failure; flag smaller but
unambiguous changes too. A glow around a lamp is not part of its rigid housing. Task-authorized
additions/removals do not need a matched pair. No video can fix a physically incompatible pair of
endpoints. Approve only if every shared task object is consistent. Give specific repair advice
that preserves Image1's object dimensions and the intended arrangement of Image2.
Report actual estimated width and height for each extent, not just a location description.
Separate measured change from uncertainty; account for foreshortening before requesting repair.
Fabric, cloth and other flexible objects may fold or drape without a change in material amount.
Do not demand rigid plastic behavior from a cloth pouch, or compare its flat width to folded width.
"""

PAIR_SCHEMA = {
    "type": "object",
    "properties": {
        "approve": {"type": "boolean"},
        "first_pass": {"type": "boolean"},
        "last_pass": {"type": "boolean"},
        "source_consistent": {"type": "boolean"},
        "redo": {"type": "string", "enum": ["none", "first", "last", "both", "source"]},
        "first_note": {"type": "string"},
        "last_note": {"type": "string"},
        "problems": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
    },
    "required": ["approve", "first_pass", "last_pass", "source_consistent", "redo",
                 "first_note", "last_note", "problems", "summary"],
}

PAIR_REVIEW = """You are an independent, strict reviewer of a proposed natural video.
Image1: Blender first frame. Image2: proposed photographic first frame.
Image3: Blender last frame. Image4: proposed photographic last frame.
Image5: original abstract first frame. Image6: original abstract last frame.
Video1: complete abstract answer. Video2: complete Blender motion reference.
The task is: {task}
Proposed correspondence (check it against the images, do not assume it is correct): {mapping}
Known Blender issues (these must not be inherited): {flags}

Check both photographs before any video generation. The abstract task/clip determine the answer.
If the Blender endpoint conflicts with the abstract answer, reject with redo=source. Do not
approve a wrong endpoint just because it resembles Blender. Do not solve a different instance.
The first photo must contain every task object/target at the right relative position, count and
size. Preserve task-required labels, colours and ordering. Approximate paths and pixel positions
are acceptable; changed topology, order, physical fit or task-relevant identity are not.
Recognisable everyday objects must replace abstract shapes, including realistic targets. A
matching object must physically fit its target. Inspect small and partially occluded objects.
The last photograph must preserve the camera, room, background, lighting, individual objects,
materials and dimensions of the first. Only the specified movements/state changes are allowed.
For insertion, deletion and replacement tasks, the authorized count/identity change must occur;
do not reject the intended addition/removal. Diagram arrows, motion trails and interface panels
are explanatory marks, not extra physical objects. Preserve any marking needed to identify the
task, but do not require drawing a simulated trajectory on the photographic scene.
Covered targets may be hidden; an uncovered target must not disappear. Count all objects.
Both photographs must show a detailed real setting with viewpoint-consistent surroundings,
usable space for hands/motion, real materials and natural contact shadows. No empty studio
backdrop, synthetic geometric proxies, incorrect text or physically unexplained size changes.
No premature answer cues in the FIRST photo. Task-required final totals, answers and insertion
indices ARE allowed in the LAST photo, physically displayed as specified by the task. The task
overrides a contradictory Blender defect flag that calls a required final answer an extra cue.
Flexible materials may fold/drape naturally while retaining their material amount and identity.
Reject flat grey/black padding or letterboxing: the photograph must fill the 16:9 frame.

Return the JSON verdict. Approve only if every check passes. Describe concrete evidence and
precise repair instructions. A source conflict cannot be repaired by polishing the photograph.
"""

VIDEO_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "minimum": 1, "maximum": 5},
        **{k: {"type": "boolean"} for k in
           ["task_pass", "physics_pass", "identity_pass", "appearance_pass"]},
        "action": {"type": "string", "enum": ["accept", "correct", "regenerate"]},
        "issues": {"type": "array", "items": {
            "type": "object", "properties": {
                "type": {"type": "string"}, "time": {"type": "string"},
                "detail": {"type": "string"}}, "required": ["type", "time", "detail"]}},
        "correction": {"type": "string"},
        "revised_prompt": {"type": "string"},
        "summary": {"type": "string"},
    },
    "required": ["score", "task_pass", "physics_pass", "identity_pass", "appearance_pass",
                 "action", "issues", "correction", "revised_prompt", "summary"],
}

VIDEO_REVIEW = """Independently review this generated video for actual use in a natural dataset.
Image1 and Image2 are the approved photographic first and last frames. Video1 is the generated
video, Video2 the abstract answer. The subsequent images are consecutive, uniformly spaced
samples from Video1, each labelled with its time; inspect every supplied image and the video.
Task: {task}
Proposed mapping: {mapping}
Prompt sent: {prompt}
Attempts remaining after this clip: {remaining}

Evaluate the entire process, not just the ending. Frame zero must match Image1 and the last
frame must match Image2 and the abstract task. One continuous shot, no cuts or restaging.
Trace each object individually from start to finish. No temporary duplicates, disappearance,
growth/shrinkage, morphing, recolouring, teleportation, sudden path jumps or changing targets.
An authorized addition, removal or replacement must happen through visible physical entry/exit
or manipulation, not spontaneous materialization or fading. Its count change is required, not a
defect. Diagram fades/trails are visualization aids; judge the equivalent physical operation.
Hands must grasp/contact before moving an object, support it throughout lifting, and release it
onto a real surface. Require sensible trajectories and event order. Gravity, contact, occlusion,
rotation and collisions must be plausible. Bodies remain rigid unless physically deformable.
Use the photographed material: cloth pouches can fold, sag and bend under a hand's grip; their
pattern, seams and material amount remain coherent. This is not morphing. Verify visible fingers
and support before alleging levitation. Identify the actual physical impossibility at its time.
For drawing, ink grows only at nib contact and persists. For lights, changes have the required
timing. For rotation, check direction and angular progress, not merely a plausible final pose.
The background stays detailed, natural and stable; hands and objects look like real footage.
Approximate paths, pacing and colours are acceptable unless they encode the answer. Do not
demand pixel alignment with the abstract clip, but never excuse a wrong count/order/outcome.

Score 5 = correct task, clean process and convincing real footage; 4 = same with minor cosmetic
flaws only; 3 = right ending but any clear process/identity defect, or a slightly wrong ending;
2 = wrong outcome or broken process; 1 = unusable. Do not average away a task/physics failure.
Accept only score >=4 and all four pass fields true. Otherwise prefer regenerate for multiple
or structural defects. Use correct only for one small, clearly local defect: specify its time,
object and required repair in 1-2 sentences ending 'Keep everything else the same.'
Several symptoms of that single local defect may share one correction. Independent defects need
regeneration. Put blocking defects in issues; put harmless cosmetic observations in summary.
An accept response must have an empty issues list and all checks passed.
For regenerate, optionally provide a complete revised prompt under 230 words, describing one
continuous shot, timed physical actions, counts and invariants, ending 'Use Image1 as the first
frame and Image2 as the last frame.' Preserve the approved photographs and the original task.
Return timestamped issues and an honest verdict even when no attempts remain. Never claim an
uncertain event passed. An ambiguous or unobservable essential event fails its relevant check.
"""

PLAN_ADDITIONS = """
Additional physical and correspondence rules for this campaign:
- The abstract clip/task determines the answer; do not inherit a Blender error.
- Describe task objects by their photographic identities, not their old geometric names.
- Hands must enter, grasp/touch, move along a physically possible route, then release and exit.
  Use hands for manipulation; let gravity, momentum or an explicit mechanism drive other motion.
- Preserve any task-required digits, labels, material differences and markings. Add no captions,
  subtitles or answer-revealing markings. The 'no numbers' rule above does not remove task labels.
- The photographed starting arrangement and approved final photograph must be achievable in the
  allotted time. Do not force an instantaneous stop for a moving ball or spinning object; end
  the recording at the desired state while physically natural motion can continue.
- No additional task objects or unplanned people. Planned hands/forearms are allowed.
- Keep the detailed environment established by the photo stable. Add no background distractions
  that resemble or could be counted as task objects. No extra end-state paragraph is needed.
- For insertion/deletion/replacement, list the initial and final counts separately and account
  for every incoming/outgoing object. A hand brings an incoming object from outside the frame,
  or lifts/removes the specified object out of frame. Do not implement diagram fades literally.
  Move temporary obstructions aside physically, if needed, and restore the required arrangement.
- Diagram arrows, trails and instruction panels explain motion; do not turn them into unexplained
  scene objects. Required labels and drawing-task marks remain real, physically produced marks.
- Specify the actual ordered movement path, not just the task name. For outlining, name the
  starting corner, direction, and each edge in traversal order, assigning time to the segments.
  For a circle, specify the continuous sweep around the target and return to the start. For
  connecting dots, name each numbered pair in order. Ink persists exactly where the tip deposits
  it; the final mark cannot be replaced or corrected by a dissolve. Avoid generic 'carefully
  outline the object' instructions that leave the hand trajectory unspecified.
- For sorting, name each individual mover, its grip/lift or slide, destination and order. For
  navigation, specify each turn and waypoint; do not simply say 'take the shortest path'. Prefer
  these concrete action details over repeating scene-description boilerplate.
"""


def motion_instruction(template):
    """Remove contradictory inherited negatives before adding task-specific physical rules."""
    template = template.replace(
        "Both videos show exactly what must happen: which objects move or change, their paths, order and timing, and the final arrangement. They are the answer: follow them, not your own guess.",
        "Video1 determines the task and answer; Video2 helps locate corresponding objects. Follow the task's event order and outcome, using a physically achievable equivalent for schematic effects.")
    template = template.replace(
        "the final arrangement is reached by about {reach} s and then held still to the end.",
        "stationary arrangements are reached by about {reach} s and held to the end; naturally moving bodies may remain in motion when recording ends.")
    template = template.replace(
        "each object appears exactly once (no copies, nothing new appears); objects that do not move stay exactly where they are;",
        "each object has continuous identity with no copies; only task-authorized objects enter or leave the frame through physical manipulation; count these changes explicitly; objects that do not move stay exactly where they are;")
    template = template.replace("no text or numbers drawn on anything", "no added text except existing task labels and task-required physical marks")
    template = template.replace("no new objects or people", "no unplanned objects or people; planned hands are allowed")
    return template
