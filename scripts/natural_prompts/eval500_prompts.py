"""Photographic evaluation-set planning contracts. Source semantics outrank render timing."""

def obj(**properties):
    return {'type':'object','properties':properties,'required':list(properties)}
def arr(items): return {'type':'array','items':items}
S={'type':'string'}
I={'type':'integer'}
B={'type':'boolean'}
BOX=arr(I)

PLAN_SCHEMA=obj(
    task_contract=S, category=S, source_observations=arr(S), family_theme=S, setting=S,
    physical_setup=S, annotation_policy=S, required_initial_count=I,
    instance_map=arr(obj(id=S,source_identity=S,real_identity=S,start=S,end=S,operation=S)),
    first_photo_prompt=S,
    actions=arr(obj(action=S,required_before=S,required_after=S,physical_cause=S,seconds={'type':'number'})),
    invariants=arr(S), review_checks=arr(S), source_ambiguities=arr(S))

PLAN_PROMPT='''Design the natural photographic counterpart of this EXACT benchmark item.
Video1 is the authoritative complete abstract VBVR answer. Video2 is a Blender theme/layout
reference, potentially inaccurate. Image1 is the abstract first frame, Image2 the Blender first.
An optional Image3 is an already accepted photographic example from the SAME FAMILY, not this
sample: borrow its theme and realism, never its inventory, answer, labels or locations.
Task: {task}
Existing theme / natural-render metadata: {theme}
Family constraints: {policy}

Watch the source from beginning to end. Record concrete source observations and identify all
task objects individually. Preserve counts, topology, relative sizes if relevant, identities,
ordering, protected labels and the required action sequence. Exact abstract pixels, color shades,
camera angle need not match pixels. The final video MUST match the source duration. Abstract motion and task determine correctness;
the Blender reference supplies the natural setting, never overrides the abstract answer.
The theme must stay consistent with accepted photographic examples from this family. Otherwise
use the existing detailed natural render's theme, correcting its synthetic or physically wrong
elements. Use recognizable everyday objects in a real, dressed setting with at least four
specific peripheral background details, varied realistic materials, wear, depth, natural light,
and coherent contact shadows. No miniature dioramas, empty monochrome stages or blank sidebars.
Keep countable scenery distinct from task items. All task information must remain legible.

Keep task props simple: no whole adult, facial identity, complicated counting plaques,
hinged labels or unnecessary trays/wells. For manipulation pin ONE right hand and bare forearm,
short clean nails, no jewellery or sleeve; keep the rest of the person outside the frame.
Retain the richly detailed peripheral environment. Return category=discrete_rigid for independent
supported manipulations, continuous_physics for coupled physical events (including rigid falling
objects), or continuous_camera_state for camera motion/timed mechanisms. Do not classify by
object material alone. The FIRST video is always one continuous take. Stepwise is a later repair,
only for discrete/rigid failures and at most floor(source_seconds/1.2), minimum one step.
Plan physical actions BEFORE choosing objects. Ordinary manipulation requires a visible grasp,
supported travel, release and complete withdrawal. Never use fades, morphs, spontaneous spawning,
unexplained recoloring or resizing to solve a task. If the task itself requires a color,
size, optical, illumination or shape change, plan and review its real physical mechanism
(for example deformation, unfolding or controlled projection); do not enforce rigid invariance
on a task-required state change. Preserve real physics for rolling, falling,
collision, rotation, occlusion and causal chains. Do not replace autonomous dynamics with hands
dragging objects along trajectories. Do not subdivide one coupled physical event into unrelated
actions. A discrete sorting/deletion sequence may be split into one supported action per clip.
The first take uses the measured source duration (rounded up for the provider, minimum3s,
maximum10s); the final export is trimmed/fitted back to source length. Sources above10s must
be reported unsupported, never compressed into a false clock. Later discrete repairs use3s
clips: move finished around1s, hand completely outside by1.4s, then a still hold until3s.
Never retime continuous physics or clock ticks to hide an error. If a source annotation merely selects a target, a
real marking hoop can replace it; if the task explicitly requires drawing, actual growing ink
at a contacting nib is required. Carry hoops above object height before lowering them. For
addition/removal use a real object crossing the image boundary, never a fade. Pen caps must be
accounted for; preferably use an already uncapped suitable pen. Occluders need physical support
and clearance between camera and the objects. Rotating objects keep rigid dimensions.

Return a precise task contract, instance correspondence and ordered physical actions. An
incoming object begins outside the frame, not as an unexplained extra task object. Explicitly
state intermediate counts and target relationships. Each grid marker needs exact 1-based row
and column coordinates, rows top-to-bottom and columns left-to-right. first_photo_prompt must
be a self-contained 220–400-word instruction for Nano Banana seeing Image1=Blender first,
Image2=abstract first, and optional Image3=accepted family photo. It must depict ONLY the initial
state before any action. Do not include final-state task execution in that image prompt.
Describe each initial object, layout, background, real materials, camera and corrections.
Fill a continuous 16:9 photograph. No hands unless the initial state physically requires support,
no premature answer, no diagram-only arrows or renderer title cards. Do not silently resolve
ambiguous source evidence; list it in source_ambiguities for the independent reviewer.
'''

OP_SCHEMA=obj(op=S,object=S,dx=I,dy=I,angle=I)
OP_SCHEMA['properties'].update(scale={'type':'number'},ground_pivot=arr({'type':'number'}),projection_evidence=S)
ANCHOR_SCHEMA=obj(
    suitable=B,problems=arr(S),actor=S,hand_policy=S,
    coordinate_space={'type':'string','enum':['normalized_yx_1000','native_xy_pixels']},
    objects=arr(obj(id=S,description=S,box=BOX)),
    removal_prompt=S,
    anchors=arr(obj(method=S,ops=arr(OP_SCHEMA),edit_prompt=S,patch_boxes=arr(BOX),state=S)),
    steps=arr(obj(prompt=S,seconds=I)),review_checks=arr(S))

ANCHOR_PROMPT='''Plan COMPOSED controls for the APPROVED initial photograph and a single-take baseline.
Image1 is the actual1280x720 first photo. Video1 is the authoritative abstract answer.
Image2 is its final frame. Task, measured timing and plan: {plan}
Return EXACTLY ONE cumulative final anchor and ONE self-contained prompt covering the whole
source task in a continuous shot. No per-step baseline. Use the supplied requested_seconds.
Set hand_policy='allowed' for manipulation or a source-required initial push; set 'forbid'
for autonomous dynamics, clocks and camera tasks with no human trigger. For ordinary manipulation use only the same right hand and bare forearm, light tan skin,
short clean nails, no jewellery or sleeve. No whole person. Autonomous physical tasks use
no person except an explicitly necessary initial push. Do not replace physics with a hand.

EVERY anchor has method='compose', edit_prompt='', patch_boxes=[]. Start from Image1 every
time, never an earlier generated endpoint. Explicitly set coordinate_space='normalized_yx_1000'.
List all mutable source objects with stable IDs and tight boxes including shadows, expressed as
[ymin,xmin,ymax,xmax] on the normalized0–1000 image axes. dx is horizontal displacement on
the normalized0–1000 width axis; dy is vertical displacement on the normalized0–1000 height
axis. Any ground_pivot is [x,y] in the same normalized axes. The runner converts these ONCE
to the actual1280x720 pixels; never mix native pixels and normalized units. Alternatively,
declare native_xy_pixels and use [xmin,ymin,xmax,ymax], native dx/dy and [x,y] pivot throughout.
removal_prompt describes a background-only clean
plate with these objects/shadows removed; that plate is an inpainting asset, never a keyframe.
Ops are cumulative source-relative move/copy/remove, dx/dy in the declared units, CCW angle. Preserve rigid
size. Any true perspective scale requires explicit geometric evidence and a ground pivot.
No generative keyframe edits, imported endpoint patches, camera/light redraws or hidden surfaces
invented by an image model. A copy must correspond to a real separately accounted-for task
instance; never increase counts to make an action easier. If the endpoint cannot be composed
faithfully from the first photo, return suitable=false with the exact unsupported operation.
Keep these unsupported cases in coverage; do not change their task or silently select easier ones.

Single-take prompt: describe the real setting, exact initial inventory, intended hand contact,
all ordered source actions and their causal mechanisms, correct final relationships, invariant
props/background, and a clean final settle with the hand out. Rich surroundings, simple task
objects. No captions, cuts, teleportation, morphing, duplication or unplanned scale/camera change.
Use all actions in the one prompt without splitting continuous dynamics or countdowns.
The independent reviewer checks both photos AND the prompt before Omni receives them.
'''

FRAME_REVIEW_SCHEMA=obj(approve=B,score=I,task_pass=B,identity_pass=B,physical_pass=B,
    photographic_pass=B,evidence=arr(S),problems=arr(S),correction=S)
FRAME_REVIEW_PROMPT='''Independently inspect these candidate photographic task frames.
The abstract video and task are authoritative. Plans describe intentions, not proof.
Task and correspondence: {plan}
Check exact initial/final/intermediate counts, identities, relevant relative sizes, grid/route
topology, action order, physical support, plausible clearance, and no premature answer.
Require detailed natural backgrounds, photographic real objects, consistent lighting, clean
cutouts/contact shadows, constant rigid dimensions, readable essential labels, and unchanged
static scenery. Reject wrong object substitutions, halo remnants, duplicate counts and copied
background artifacts. Coordinate/pixel/color exactness to the abstract is unnecessary unless
the semantic predicate requires it. Give concrete evidence and minimal corrective instructions.
At least4/5 and all passes are needed. This model review is advisory: an independent agent
must also approve exact hashes before any Omni call.
'''
