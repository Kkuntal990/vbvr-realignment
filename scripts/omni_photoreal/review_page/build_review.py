"""Build media + data for the Omni photoreal review page (smoke, G-3, G-5)."""

import json, os, re, subprocess
from pathlib import Path

RUNS = [
    Path(
        "/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/omni-photoreal/runs/smoke-20260925"
    ),
    Path(
        "/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/omni-photoreal/runs/family-G-3"
    ),
]
ROOT = Path("/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/omni-photoreal/runs")
# G-5 rounds (2026-09-28): one folder per round; family-G-5-r3 is 00003 re-run on a fixed band
# under the round-2 prompt. Tags keep slugs unique, since attempt numbers restart per folder.
ROUNDS = {
    "family-G-5": ("R1", "g5r1"),
    "family-G-5-r2": ("R2", "g5r2"),
    "family-G-5-r3": ("R2", "g5r2b"),
    "family-G-5-r4": ("R3", "g5r3"),
    "family-G-5-r5": ("R4", "g5r4"),
    "family-G-5-r6": ("R5", "g5r5"),
    "family-G-5-d1": ("R6", "g5r6"),
    "family-G-5-d2": ("R7", "g5r7"),
    "family-G-5-d3": ("R8", "g5r8"),
    "family-G-5-d4": ("R9", "g5r9"),
}
RUNS += [ROOT / name for name in ROUNDS]
# Round 10 (2026-09-29): five families with real everyday objects gets its own page
# (REVIEW_SCOPE=r10), since the main page is near the artifact's 512-file cap.
SCOPE = os.environ.get("REVIEW_SCOPE", "all")
ROUNDS["real5-r10"] = ("R10", "r10")
if SCOPE == "r10":
    RUNS = [ROOT / "real5-r10"]
# The artifact holds at most 512 files (465 at v13), so every G-5 round ships without posters.
NO_POSTER = {tag for _, tag in ROUNDS.values()}
OUT = Path(
    "/private/tmp/claude-501/-Users-kuntalkokate-svcl-projects-vbvr-realignment/213fcf9e-32d3-4120-8406-cf013ddf375a/scratchpad/review"
    + ("-r10" if SCOPE == "r10" else "")
)
MEDIA = OUT / "media"
MEDIA.mkdir(parents=True, exist_ok=True)

ARMS = {
    "faithful": "Keep-everything prompt, no reference image",
    "camera": '"Film it for real" prompt, no reference image',
    "camera+plate": '"Film it for real" + photographic opening frame as reference',
    "camera+plate+still": 'as above + "nothing moves after the last movement"',
    "camera+plate+trim": "photo reference + still tail cut from the guide",
    "camera+plate+trim+still": "photo reference + tail cut + stillness clause",
    "camera+bgplate+still": "room-only photo reference (objects removed) + stillness clause",
    "camera+plates2+still": "photographic first AND last frames as references + stillness clause",
    "camera+frames+still": "photographic first/last frames as frame roles + stillness clause",
    "camera2+still": '"Film it for real" (no tripod wording) + stillness clause, no reference image',
    "transfer:transfer": "NEW: natural first frame split into a room plate + object cut-outs, sent as references; Omni edits the Blender motion",
    "R1 transfer:transfer": "G-5 round 1: room plate + object cut-outs (first natural frame not yet held to the overhead view)",
    "R1 transfer:text": "G-5 round 1: the same natural design in words only",
    "R2 transfer:transfer": "G-5 round 2: overhead natural frame, clear matching colours; room plate + cut-outs",
    "R3 transfer:transfer": "G-5 round 3: as round 2 + exact star count + objects keep their guide size",
    "R3 transfer:transfer+slide-hands": "G-5 round 3 + a person's hands slide each item to its star",
    "R4 transfer:composite": "G-5 round 4: the natural photo's own objects moved along the Blender paths (composite), Omni turns it into footage",
    "R6 detail:gen": "G-5 round 6 (owner plan, option 1): natural first frame + a detailed prompt written from the VBVR and Blender clips (every object, position, path and timecode)",
    "R6 detail:gen+refblender": "Option 1 + the Blender clip as a video reference",
    "R6 detail:gen+refvbvr": "Option 1 + the abstract VBVR clip as a video reference",
    "R6 detail:edit-blender": "Option 2: edit of the Blender clip with the detailed prompt",
    "R6 detail:edit-vbvr": "Option 2: edit of the abstract VBVR clip with the detailed prompt",
    "R6 detail:gen+turn": "Option 1, then one correction turn (previous_interaction_id)",
    "R6 detail:gen+refblender+turn": "Option 1 + Blender reference, then one correction turn",
    "R6 detail:gen+refvbvr+turn": "Option 1 + VBVR reference, then one correction turn",
    "R6 detail:edit-blender+turn": "Option 2 (Blender source), then one correction turn",
    "R6 detail:edit-vbvr+turn": "Option 2 (VBVR source), then one correction turn",
    "R10 detail:gen-plan+end": "Round 10 experiment: the same planned prompt + a detailed end-state paragraph (where every moved object rests, what is empty, counts); first frame only",
    "R10 detail:gen-plan+end+last": "Round 10 experiment: detailed end-state paragraph AND the natural last frame",
    "R10 detail:gen-plan+last": "Round 10 + a natural LAST frame too (the first photo with each moved object placed where the Blender last frame has it, layout-checked): Omni image-to-video from first + last photo and the same planned prompt",
    "R10 detail:gen-plan": "Round 10 (WorldReasonBench way): a natural first frame with real everyday objects and a detailed background, a prompt planned by Gemini 3.1 Pro from the VBVR task and clip, then Omni image-to-video from the first frame and prompt only",
    "R9 detail:edit-blender+short": "G-5 round 9 (Google's edit guidance): Blender clip edited with a SHORT prompt (one line per move, a source-lock block, exact counts), no image",
    "R9 detail:edit-blender+img": "G-5 round 9: Blender clip edit, short prompt + the natural first frame as an image reference (Image1)",
    "R9 detail:edit-blender+objs": "G-5 round 9: as +img, plus a cut-out of each moving object as a named reference (Image2, Image3, ...)",
    "R9 detail:edit-vbvr+img": "G-5 round 9: abstract VBVR clip edit, short prompt + the natural first frame as an image reference",
    "R9 detail:edit-vbvr+objs": "G-5 round 9: as above, plus a cut-out of each moving object as a named reference",
    "R8 detail:edit-blender": "G-5 round 8, option 2: Blender clip edited with the detailed prompt + a 'real camera footage, not a rendering' opening",
    "R8 detail:edit-vbvr": "G-5 round 8, option 2: abstract VBVR clip (plain white side bands) edited with the detailed prompt",
    "R7 detail:edit-blender": "G-5 round 7, option 2: Blender clip edited with the detailed prompt (no 'computer rendering' intro, which trips Omni's input filter)",
    "R7 detail:edit-vbvr": "G-5 round 7, option 2: abstract VBVR clip edited with the detailed prompt (shapes named as real objects)",
    "R6 detail:edit-blender (probe: scene + motion, no intro)": "Filter probe: Blender clip edit with scene + motion text only",
    "R6 detail:edit-blender (probe: intro + object list, no scene)": "Filter probe: Blender clip edit with the intro and object list only",
    "R5 transfer:i2v": "G-5 round 5: image-to-video from the natural first frame only (as VIPE and WorldReasonBench), prompt spells out each move",
    "R5 transfer:i2vend": "G-5 round 5: image-to-video from the natural first frame to a pinned last frame (the composite's end state)",
    "R4 transfer:composite+slide-hands": "G-5 round 4 composite + a person's hands slide each item to its star",
    "transfer:text": "NEW: the same natural design described in words only (no images)",
    "transfer:firstframe": "NEW: the whole natural first frame declared as the first frame of the edit (undocumented form)",
    "transfer:transfer+persist": "NEW + clause: every object stays in view and moves only when carried",
    "transfer:objects+persist": "NEW: object cut-outs only (no room plate) + persistence clause",
    "transfer:transferset": "NEW: room plate + cut-outs showing each kind as a full set (count-accurate)",
    "transfer:text+clean": "NEW: natural design in words, on the guide with the answer outlines removed",
    "camera3+clean+still": 'Replacement-free "remake as real footage" prompt, on the cleaned guide',
    "transfer:text+clean+hands": "NEW: a baker's hands replace the gantry (words only, cleaned guide)",
}
G3 = {
    "attempt-01": "Extra bowl and extra tin appear; row order wrong.",
    "attempt-02": "Bowls end in the right order, but extra bowls sit in front of the row and the tins are out of order.",
    "attempt-03": "Final row is right, but the small bowl vanishes after about 2.5 s and a large bowl vanishes at the end; the opening is re-staged and zoomed.",
    "attempt-04": "Frame 0 already has five bowls and four tins.",
    "attempt-06": "Extra dishes at frame 0; camera zoomed in.",
    "attempt-08": "Best so far: real pick-and-place robot, final row right. But the small bowl pops in at about 2 s, the tins change size to make a neat progression, and the Blender answer outlines stay on the table.",
    "attempt-09": "Final row has only two bowls and two tins, in the wrong order.",
    "attempt-10": "Frame 0 has about five bowls and four tins.",
    "attempt-11": "A fourth tin at the start; one tin is still stranded below the row at the end.",
    "attempt-22": "Hands: very natural close-up footage, but extra tins and no final row.",
    "attempt-23": "Hands: natural; ends with bowls and tins side by side but not one sorted row.",
    "attempt-24": "Hands, overhead view: about four bowls and six tins; ends clustered.",
    "attempt-25": "Hands, side view: three bowls in a row at the end, tins scattered and one extra.",
}

NOTES = {  # verified by eye in this session
    "O-24/00000/attempt-01": "Near-identical to the Blender render. Around 4–5 s two standing dominoes in the middle twist into each other and settle back.",
    "O-24/00000/attempt-02": 'The grey void became a real room. A tripod appears under the table (from the word "tripod"). A third domino falls; the chain should stop after two.',
    "O-24/00000/attempt-03": "Most camera-like O-24 draw. Near the end a ninth domino stands at the start of the chain.",
    "O-24/00000/attempt-05": "No movement after the cascade, but the extra domino at the start of the chain is back in the last frame.",
    "O-24/00000/attempt-09": "The opening layout is wrong: three dominoes, gap, five (should be two, gap, six), copied from the reference image's ghost patches.",
    "O-62/00000/attempt-01": "Looks like real footage. The flight matches; at the end the ball lands and rolls away, while the Blender ball vanishes into the ground (the original task lets it fall through).",
    "G-21/00000/attempt-01": "The blue backdrop became a second red curtain, and at the end the curtain valance is back at the top. The three objects end the same.",
    "O-39/00000/attempt-01": "From the contact sheet: the maze holds, but most of the path markers never appear.",
    "O-24/00000/attempt-16": "A real parlor (green banker's lamp, bookshelf, leather chair). The whole chain falls: the gap does not stop it.",
    "O-24/00000/attempt-17": "Same look as draw 16; the whole chain falls again.",
    "O-15/00000/attempt-06": "Real billiard parlor. The ball follows the guide's position frame by frame, with no second ball.",
    "O-62/00000/attempt-06": "Foggy concrete lot, forest, real mast. The flight matches the guide; at the end the ball lands and rolls (the Blender ball vanishes).",
    "O-39/00000/attempt-06": "Farm-field corn maze from above. Corn markers appear along part of the route.",
    "O-39/00000/attempt-07": "The walker crosses the maze to the exit tyre; one frame may show a second person (check); few markers appear.",
    "G-21/00000/attempt-06": "Attic puppet theatre. The curtain drops and rises; the three objects are unchanged; it ends raised rather than gone.",
    "G-21/00000/attempt-07": "As draw 6; the objects show through the half-lowered curtain.",
}
BEST: set[str] = set()  # filled below with by-eye verdicts
# G-5 by-eye verdicts (2026-09-28, 12-moment strips): does every item slide to the star of its own
# colour and end centred on it, with nothing added, lost or duplicated, and does it look filmed?
G5 = {
    "family-G-5/G-5/00000/attempt-01": (
        "best",
        "All three items end on their own stars. Flaws: an extra red star and a stray yellow sticker (from the first natural frame); items slide on their own; the upright shelves in the side bands read oddly for a view from above.",
    ),
    "family-G-5/G-5/00001/attempt-01": (
        "",
        "Top-down real table; the moves follow the guide. Small sparkle stickers.",
    ),
    "family-G-5/G-5/00002/attempt-01": (
        "",
        "Omni zoomed in about 2x and enlarged the objects; the gift box stops beside the red star, not on it.",
    ),
    "family-G-5/G-5/00003/attempt-01": (
        "",
        "Kept the rendered wallpaper look and a curved backdrop in the side bands.",
    ),
    "family-G-5/G-5/00004/attempt-01": (
        "",
        "Extra stars; the sketchbook tilts and ends off its star.",
    ),
    "family-G-5/G-5/00000/attempt-02": (
        "",
        "Words only: switches to a three-quarter room view (very real), but scatters many star stickers.",
    ),
    "family-G-5/G-5/00002/attempt-02": (
        "",
        "Words only: three-quarter room view; the sketchbook never moves.",
    ),
    "family-G-5/G-5/00004/attempt-02": (
        "",
        "Words only: three-quarter view, confetti of stars; the sketchbook stays put.",
    ),
    "family-G-5-r2/G-5/00000/attempt-01": (
        "",
        "The ball rolls on past its star (physical, but the wrong ending); gold sparkle stickers added.",
    ),
    "family-G-5-r2/G-5/00001/attempt-01": (
        "best",
        "Right: triangle, ball and gift box each end centred on their own star, straight view from above. Flaws: one extra yellow star, a stray grey triangle; items slide on their own.",
    ),
    "family-G-5-r2/G-5/00001/attempt-02": (
        "",
        "The ball leaves its star and rolls down to the triangle.",
    ),
    "family-G-5-r2/G-5/00002/attempt-01": (
        "",
        "Both items reach their stars, but the table turned flat kraft-paper and two extra stars appeared.",
    ),
    "family-G-5-r2/G-5/00002/attempt-02": (
        "",
        "The sketchbook is enlarged and slides out of the picture.",
    ),
    "family-G-5-r2/G-5/00004/attempt-01": (
        "",
        "The gift box overshoots its star; the sketchbook is enlarged and misses.",
    ),
    "family-G-5-r2/G-5/00004/attempt-02": (
        "",
        "Box and sketchbook right; the ball ends at the top edge, well off its star.",
    ),
    "family-G-5-r3/G-5/00003/attempt-01": (
        "",
        "Kept the rendered look; the notebook tumbles and ends upright off its star.",
    ),
    "family-G-5-r4/G-5/00000/attempt-01": (
        "best",
        "Right: all three items end on their own stars. Flaws: faint gold sparkle decals; items slide on their own.",
    ),
    "family-G-5-r4/G-5/00000/attempt-02": (
        "best",
        "Best so far: real forearms reach in and slide the ball, sketchbook and triangle; each ends on its own star, and the hands leave. The sketchbook turns upright.",
    ),
    "family-G-5-r4/G-5/00000/attempt-03": (
        "best",
        "Right: all three items end on their own stars; plainer table.",
    ),
    "family-G-5-r4/G-5/00001/attempt-01": (
        "best",
        "Right: every item ends on its own star. Flaws: an extra yellow star and a stray grey triangle.",
    ),
    "family-G-5-r4/G-5/00001/attempt-02": (
        "",
        "Hands: very real, but a second pink gift box appears.",
    ),
    "family-G-5-r4/G-5/00001/attempt-03": ("", "The gift box vanishes and the ball is duplicated."),
    "family-G-5-r4/G-5/00002/attempt-01": (
        "",
        "A second, smaller sketchbook splits off the first.",
    ),
    "family-G-5-r4/G-5/00003/attempt-01": (
        "",
        "Barely restyled: the rendered wallpaper look stays.",
    ),
    "family-G-5-r4/G-5/00003/attempt-02": (
        "",
        "Hands: a second pink notebook appears; the table keeps the rendered look.",
    ),
    "family-G-5-r4/G-5/00003/attempt-03": (
        "",
        "Real sunlit table, but the enlarged notebook stops above its star and an extra orange star appears.",
    ),
    "family-G-5-r4/G-5/00003/attempt-04": (
        "",
        "Hands slide both items; several extra pink stickers appear.",
    ),
    "family-G-5-r4/G-5/00004/attempt-01": (
        "",
        "A star turns the wrong colour, two orange stars are added, and the sketchbook never moves.",
    ),
    "family-G-5-r4/G-5/00004/attempt-02": ("", "Hands: a second red gift box appears."),
    "family-G-5-r5/G-5/00000/attempt-01": (
        "best",
        "Composite: ball, sketchbook and triangle each end centred on their own star; real worn table; nothing added. Items still slide on their own.",
    ),
    "family-G-5-r5/G-5/00003/attempt-01": (
        "best",
        "Composite: notebook and triangle reach their stars on a real oak table; the triangle sits a few pixels off its star (the star peeks out).",
    ),
    "family-G-5-r5/G-5/00000/attempt-02": (
        "",
        "Composite + hands: the most real-looking draw (hands slide all three items, endings match) but Omni dropped every star sticker, so the targets are gone.",
    ),
    "family-G-5-r5/G-5/00000/attempt-03": (
        "",
        "Composite: ball and triangle right, but Omni enlarged the small sketchbook about 3x and spun it while sliding.",
    ),
    "family-G-5-r5/G-5/00001/attempt-02": (
        "",
        "Composite + hands: four to six hands, a second red triangle and an extra red star.",
    ),
    "family-G-5-r5/G-5/00001/attempt-04": (
        "",
        "Composite + hands: the ending is right, but a second red triangle splits off mid-clip and a hand carries it away.",
    ),
    "family-G-5-r5/G-5/00001/attempt-03": (
        "best",
        "Composite: ball, triangle and gift box each end centred on their own star. A small stray pink sticker from the first natural frame stays in place.",
    ),
    "family-G-5-r5/G-5/00002/attempt-02": (
        "",
        "Composite + hands: book and box enlarged; the book never reaches its star.",
    ),
    "family-G-5-r5/G-5/00004/attempt-04": (
        "",
        "Composite + hands: the orange ball turns into a large orange star and the sketchbook is enlarged.",
    ),
    "family-G-5-r6/G-5/00000/attempt-01": (
        "",
        "First + last frame: ends exactly right on a real table, nothing added; but the sketchbook swings in a curve and the triangle rotates instead of sliding straight.",
    ),
    "family-G-5-r6/G-5/00001/attempt-01": (
        "",
        "First + last frame: ends right, but the ball wanders down and back up before reaching its star, and the triangle spins.",
    ),
    "family-G-5-r6/G-5/00000/attempt-02": (
        "",
        "First frame only: items wander the wrong way, the triangle spins, and new blue and white stars appear.",
    ),
    "family-G-5-r6/G-5/00001/attempt-02": (
        "",
        "First frame only: the triangle duplicates, Omni invents two big new stars in the middle and moves items onto them.",
    ),
    "family-G-5-r6/G-5/00001/attempt-03": (
        "",
        "First + last frame: box and triangle right; the ball again rolls down to the middle and back up before settling on its star.",
    ),
    "family-G-5-r6/G-5/00002/attempt-03": (
        "",
        "First + last frame: the sketchbook grows into a large spinning notebook and ends beside its green star; Omni did not hold the pinned last frame.",
    ),
    "family-G-5-r6/G-5/00002/attempt-04": (
        "",
        "First frame only: the sketchbook grows, spins and slides left, away from its star; neither item reaches its star.",
    ),
    "family-G-5-r6/G-5/00004/attempt-04": (
        "",
        "First frame only: the gift box heads for its star and slides back, the ball rises and falls back, the sketchbook drifts; nothing ends on its star.",
    ),
    "family-G-5-r6/G-5/00003/attempt-01": (
        "best",
        "First + last frame: notebook and triangle slide roughly straight onto their stars on a real oak table; ends exactly right.",
    ),
    "family-G-5-d1/G-5/00000/attempt-01": (
        "",
        "Option 1: the items turn into star shapes at about 3 s.",
    ),
    "family-G-5-d1/G-5/00000/attempt-02": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level). The triangle is duplicated.",
    ),
    "family-G-5-d1/G-5/00000/attempt-03": (
        "",
        "Option 1 + Blender clip reference: Omni re-staged the opening (items moved, enlarged); ends in a row, not on the stars.",
    ),
    "family-G-5-d1/G-5/00000/attempt-04": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00000/attempt-05": (
        "",
        "Option 1 + VBVR clip reference: sketchbook and ball end together in the middle.",
    ),
    "family-G-5-d1/G-5/00000/attempt-06": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00001/attempt-01": (
        "",
        "Option 1: a large brown notebook and scissors appear; the triangle ends under the ball.",
    ),
    "family-G-5-d1/G-5/00001/attempt-02": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00001/attempt-03": (
        "",
        "Option 1 + Blender reference: a brown notebook appears; the triangle ends beside the ball.",
    ),
    "family-G-5-d1/G-5/00001/attempt-04": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00002/attempt-01": (
        "",
        "Option 1: the sketchbook swells to about three times its size.",
    ),
    "family-G-5-d1/G-5/00002/attempt-02": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00002/attempt-03": (
        "",
        "Option 1 + Blender reference: ends near the right layout, but the gift box swings far right and back, and the sketchbook doubles in size.",
    ),
    "family-G-5-d1/G-5/00002/attempt-04": (
        "",
        "Correction turn: replaced the real scene with the Blender render's look.",
    ),
    "family-G-5-d1/G-5/00002/attempt-05": (
        "",
        "Option 1 + VBVR reference: Omni re-staged the opening; the box ends on top of the notebook.",
    ),
    "family-G-5-d1/G-5/00002/attempt-06": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00002/attempt-08": (
        "best",
        "Option 2, VBVR clip edited with the detailed prompt: a real desk Omni built itself; the gift box ends on its red star and the notebook covers its green star. Items slide on their own; the notebook is bigger than the abstract rectangle.",
    ),
    "family-G-5-d1/G-5/00002/attempt-09": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level). The correction writer wrongly said the notebook never moves.",
    ),
    "family-G-5-d1/G-5/00003/attempt-01": (
        "",
        "Option 1: the notebook ends in the middle; its pink star stays uncovered.",
    ),
    "family-G-5-d1/G-5/00003/attempt-02": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00003/attempt-03": (
        "",
        "Option 1 + Blender reference: the notebook merges with a pink star shape; the triangle flips.",
    ),
    "family-G-5-d1/G-5/00003/attempt-04": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00004/attempt-01": (
        "",
        "Option 1: the ball goes up-right instead of up-left; box and sketchbook stop short.",
    ),
    "family-G-5-d1/G-5/00004/attempt-02": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00004/attempt-04": (
        "",
        "Option 1 + VBVR reference: the ball ends in the middle, not on its star.",
    ),
    "family-G-5-d1/G-5/00004/attempt-05": (
        "",
        "Correction turn: returned essentially the same video (frame difference at re-encoding level).",
    ),
    "family-G-5-d1/G-5/00004/attempt-08": (
        "best",
        "Option 2 probe, Blender clip edited with scene + motion text (no 'computer rendering' intro): ball, gift box and sketchbook end where the guide ends them; real objects, but the table keeps some of the render's pattern.",
    ),
    "family-G-5-d1/G-5/00004/attempt-09": (
        "",
        "Option 2 probe, intro + object list without the scene: the gift box grows about four times.",
    ),
    "family-G-5-d2/G-5/00000/attempt-01": (
        "",
        "Barely restyled: Omni returned the Blender render almost unchanged (no restyle instruction in this wording).",
    ),
    "family-G-5-d2/G-5/00000/attempt-02": (
        "",
        "Barely restyled: Omni returned the Blender render almost unchanged (no restyle instruction in this wording).",
    ),
    "family-G-5-d2/G-5/00001/attempt-01": (
        "",
        "Blender-clip edit: a second red triangle appears and two notebooks are added; render look kept.",
    ),
    "family-G-5-d2/G-5/00001/attempt-02": (
        "",
        "Barely restyled: Omni returned the Blender render almost unchanged (no restyle instruction in this wording).",
    ),
    "family-G-5-d2/G-5/00001/attempt-03": (
        "",
        "VBVR-clip edit: real wooden table; ball and triangle end on their stars, but Omni put the pink star too far right, so the gift box stops beside it (the mirrored side band had a pink blur there).",
    ),
    "family-G-5-d2/G-5/00002/attempt-01": (
        "",
        "Barely restyled: Omni returned the Blender render almost unchanged (no restyle instruction in this wording).",
    ),
    "family-G-5-d2/G-5/00002/attempt-02": (
        "",
        "Barely restyled: Omni returned the Blender render almost unchanged (no restyle instruction in this wording).",
    ),
    "family-G-5-d2/G-5/00002/attempt-03": (
        "",
        "VBVR-clip edit: real desk, but a second red gift box appears at the bottom right, from a red blur in the mirrored side band.",
    ),
    "family-G-5-d2/G-5/00002/attempt-04": (
        "",
        "VBVR-clip edit: a second red gift box again (side-band blur).",
    ),
    "family-G-5-d2/G-5/00003/attempt-01": (
        "best",
        "Blender-clip edit: a very real paint-splattered art desk; notebook and triangle end on their stars. One extra pink star sticker is added.",
    ),
    "family-G-5-d2/G-5/00003/attempt-02": (
        "",
        "Barely restyled: Omni returned the Blender render almost unchanged (no restyle instruction in this wording).",
    ),
    "family-G-5-d2/G-5/00004/attempt-01": (
        "best",
        "Blender-clip edit: real ball, gift box and notebook end where the guide ends them; the table keeps the render's patterned surface.",
    ),
    "family-G-5-d2/G-5/00004/attempt-02": (
        "",
        "Barely restyled: Omni returned the Blender render almost unchanged (no restyle instruction in this wording).",
    ),
    "family-G-5-d2/G-5/00004/attempt-03": (
        "best",
        "VBVR-clip edit: a real pine table Omni built itself; the orange ball, red gift box and green notebook each end exactly on their stars. Best draw of the day.",
    ),
    "family-G-5-d2/G-5/00004/attempt-04": (
        "",
        "VBVR-clip edit: all three reach their stars, but an extra big green notebook and an orange star appear at the right edge (side-band blurs).",
    ),
    "family-G-5-d3/G-5/00000/attempt-01": (
        "",
        "VBVR-clip edit: Omni scattered about ten star stickers; the sketchbook ends off its star.",
    ),
    "family-G-5-d3/G-5/00000/attempt-02": (
        "",
        "VBVR-clip edit: star confetti again; the sketchbook ends tilted, off its star.",
    ),
    "family-G-5-d3/G-5/00000/attempt-03": (
        "",
        "Blender-clip edit: barely restyled despite the 'real camera footage' opening.",
    ),
    "family-G-5-d3/G-5/00000/attempt-04": (
        "best",
        "Blender-clip edit: ball, sketchbook and triangle end where the guide ends them; real objects, but the table keeps some of the render's pattern.",
    ),
    "family-G-5-d3/G-5/00001/attempt-01": (
        "best",
        "VBVR-clip edit: a very real desk; ball, gift box and triangle each end exactly on their own stars. Flaw: two extra stickers (yellow, pink) that stay put.",
    ),
    "family-G-5-d3/G-5/00001/attempt-02": (
        "",
        "VBVR-clip edit: endings right, but three or four extra star stickers.",
    ),
    "family-G-5-d3/G-5/00001/attempt-03": (
        "",
        "Blender-clip edit: a very real art desk with window light, but a second red triangle sits at the top.",
    ),
    "family-G-5-d3/G-5/00001/attempt-04": (
        "best",
        "Blender-clip edit: a real desk; ball, gift box and triangle end where the guide ends them; nothing added.",
    ),
    "family-G-5-d3/G-5/00002/attempt-01": (
        "best",
        "VBVR-clip edit: a real wooden desk; gift box and notebook each end on their stars; exactly one star of each colour.",
    ),
    "family-G-5-d3/G-5/00002/attempt-02": (
        "",
        "VBVR-clip edit: a second red gift box is left at the moving box's start.",
    ),
    "family-G-5-d3/G-5/00002/attempt-03": (
        "",
        "Blender-clip edit: positions right, but an extra green notebook sits under the gift box's start.",
    ),
    "family-G-5-d3/G-5/00002/attempt-04": (
        "best",
        "Blender-clip edit: a real walnut table; gift box and notebook end where the guide ends them; nothing added.",
    ),
    "family-G-5-d3/G-5/00003/attempt-01": (
        "",
        "VBVR-clip edit: triangle ends on its star, but an extra orange star appears and the pink star is placed off the clip's spot.",
    ),
    "family-G-5-d3/G-5/00003/attempt-02": (
        "",
        "VBVR-clip edit: both stars placed off the clip's spots; the notebook and triangle end beside them.",
    ),
    "family-G-5-d3/G-5/00003/attempt-03": (
        "",
        "Blender-clip edit: a real art desk, but the pink notebook never moves.",
    ),
    "family-G-5-d3/G-5/00003/attempt-04": (
        "",
        "Blender-clip edit: motion right, but extra orange stars and a wooden triangle prop are added; the notebook stops short of its star.",
    ),
    "family-G-5-d3/G-5/00004/attempt-01": (
        "",
        "VBVR-clip edit: the ball ends on the notebook instead of its star; an extra red star.",
    ),
    "family-G-5-d3/G-5/00004/attempt-02": (
        "",
        "VBVR-clip edit: all three end on their stars, but a second green star and a red star that appears mid-clip.",
    ),
    "family-G-5-d3/G-5/00004/attempt-03": (
        "best",
        "Blender-clip edit with the restyle opening: a real wooden table; ball, gift box and notebook end where the guide ends them.",
    ),
    "family-G-5-d3/G-5/00004/attempt-04": (
        "best",
        "Blender-clip edit: real wooden table; all three end where the guide ends them.",
    ),
    "family-G-5-r5/G-5/00004/attempt-01": (
        "best",
        "Composite: ball, gift box and sketchbook each reach their own star; Omni cleaned the composite's seams. The ball sits a little off its star.",
    ),
}
for key, (tag, note) in G5.items():
    NOTES[key] = note
    if tag == "best":
        BEST.add(key)
# Round 10 verdicts, same format, all five families.
R10_NOTES = Path(__file__).parent / "r10_notes.json"
for key, (_arm, right, note) in (
    json.loads(R10_NOTES.read_text()).items() if R10_NOTES.exists() else []
):
    NOTES[f"real5-r10/{key}"] = note
    if right:
        BEST.add(f"real5-r10/{key}")
# Round 9 verdicts (2026-09-29), judged by eye on the sheets: {item/attempt: [arm, right, note]}.
G5R9 = json.loads((Path(__file__).parent / "g5r9_notes.json").read_text())
for key, (_arm, right, note) in G5R9.items():
    NOTES[f"family-G-5-d4/{key}"] = note
    if right:
        BEST.add(f"family-G-5-d4/{key}")
IMPORTANT_ROLES = ("moves", "changes", "marker")
NOTES["G-3/00001/attempt-07"] = "Hands: natural, but extra triangles; no single row at the end."
NOTES["G-3/00001/attempt-08"] = "Hands, overhead: extra triangles and squares; partial row."
for a, note in G3.items():
    NOTES[f"G-3/00000/{a}"] = note
PLATES = {
    "+plate": ["plate"],
    "+bgplate": ["plate-background"],
    "+plates2": ["plate", "plate-last"],
    "+frames": ["plate", "plate-last"],
}


def sh(cmd):
    subprocess.run(cmd, check=True)


draws, blocked, plates_done = [], [], set()
for result_path in sorted(p for RUN in RUNS for p in RUN.glob("*/*/attempt-*/result.json")):
    a = result_path.parent
    item_dir = a.parent
    r = json.loads(result_path.read_text())
    run_name = item_dir.parent.parent.name
    round_label, run_tag = ROUNDS.get(run_name, ("", ""))
    key = f"{run_name}/{r['item']}/{a.name}" if run_tag else f"{r['item']}/{a.name}"
    if r.get("status") == "not_sent":
        continue
    if r.get("status") != "ok":
        blocked.append(
            {
                "key": key,
                "item": r["item"],
                "attempt": a.name,
                "arm": r.get("arm", ""),
                "error": r.get("error", "")[:160],
            }
        )
        continue
    slug = (f"{run_tag}_" if run_tag else "") + f"{r['item'].replace('/', '_')}_{a.name}"
    guide = item_dir / (
        r.get("blender_guide")
        or (r["guide"] if isinstance(r.get("guide"), str) else "guide/guide.mp4")
    )
    clip = MEDIA / f"{slug}.mp4"
    if not clip.exists():
        sh(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                str(guide),
                "-i",
                str(a / "omni.mp4"),
                "-filter_complex",
                "[0:v]scale=640:360,setsar=1[g];[1:v]scale=640:360,setsar=1[d];[g][d]vstack=inputs=2[v]",
                "-map",
                "[v]",
                "-map",
                "1:a?",
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "27",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "64k",
                "-movflags",
                "+faststart",
                "-shortest",
                str(clip),
            ]
        )
    poster = MEDIA / f"{slug}.jpg"
    if not poster.exists():
        dur = float(
            subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "csv=p=0",
                    str(clip),
                ],
                capture_output=True,
                text=True,
            ).stdout
        )
        sh(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-ss",
                f"{dur * 0.55:.2f}",
                "-i",
                str(clip),
                "-frames:v",
                "1",
                "-q:v",
                "5",
                str(poster),
            ]
        )
    arm = r.get("arm", "faithful")
    refs = []
    design_path = item_dir / "design" / "design.json"
    design = json.loads(design_path.read_text()) if design_path.exists() else None
    if arm.startswith(("transfer:", "detail:")):
        wanted = []
        if arm.startswith("transfer:transfer"):
            wanted = (
                [("natural_first.png", "Natural first frame (made first; not sent)")]
                * bool(run_tag)
                + [("environment.png", "Room plate (objects removed)")]
                + [
                    (p.name, "Object cut-out")
                    for p in sorted((item_dir / "design").glob("object-*.png"))
                ]
            )
        elif arm.startswith("detail:gen"):
            wanted = [("natural_first.png", "First frame (sent)")]
            if arm.endswith("+last"):
                wanted.append(("natural_last.png", "Last frame (sent)"))
        elif arm.startswith("detail:edit") and r.get("references"):  # round 9 image references
            wanted = [
                (
                    Path(ref).name,
                    "First frame as reference (Image1)" if i == 0 else "Object cut-out (sent)",
                )
                for i, ref in enumerate(r["references"])
            ]
        elif arm in ("transfer:i2v", "transfer:i2vend"):
            wanted = [("natural_first.png", "First frame (sent)")] + (
                [("../composite/last.png", "Last frame (sent)")] if arm == "transfer:i2vend" else []
            )
        elif arm.startswith("transfer:composite"):
            wanted = [
                ("natural_first.png", "Natural first frame"),
                ("../composite/guide_first.png", "Composite guide, first frame (sent)"),
            ]
        elif arm == "transfer:firstframe":
            wanted = [("natural_first.png", "Natural first frame")]
        for fname, label in wanted:
            name = (f"{run_tag}_" if run_tag else "") + (
                f"{r['item'].replace('/', '_')}_design_"
                f"{fname.replace('../', '').replace('/', '-').replace('.png', '')}.jpg"
            )
            if name not in plates_done:
                sh(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-y",
                        "-i",
                        str(item_dir / "design" / fname),
                        "-vf",
                        "scale=480:-2",
                        "-q:v",
                        "4",
                        str(MEDIA / name),
                    ]
                )
                plates_done.add(name)
            refs.append({"file": f"media/{name}", "label": label})
    for tag, folders in ({} if arm.startswith(("transfer:", "detail:")) else PLATES).items():
        if arm.split("+still")[0].endswith(tag) or f"{tag}+" in arm + "+":
            for f in folders:
                src = item_dir / f / "plate.png"
                name = f"{r['item'].replace('/', '_')}_{f}.jpg"
                if src.exists():
                    if name not in plates_done:
                        sh(
                            [
                                "ffmpeg",
                                "-v",
                                "error",
                                "-y",
                                "-i",
                                str(src),
                                "-vf",
                                "scale=480:-2",
                                "-q:v",
                                "4",
                                str(MEDIA / name),
                            ]
                        )
                        plates_done.add(name)
                    refs.append(
                        {
                            "file": f"media/{name}",
                            "label": {
                                "plate": "Opening frame",
                                "plate-background": "Room only",
                                "plate-last": "Final frame",
                            }[f],
                        }
                    )
            break
    gates = json.loads((a / "gates.json").read_text()) if (a / "gates.json").exists() else {}
    review = json.loads((a / "review.json").read_text()) if (a / "review.json").exists() else {}
    scene_file = item_dir / "scene.json"  # round 10 has no scene sentence; its design setting
    scene = (
        json.loads(scene_file.read_text())
        if scene_file.exists()
        else {"scene": json.loads((item_dir / "design" / "design.json").read_text())["setting"]}
    )
    review_counts = review.get("count_mismatch") or []
    if design and arm.startswith(("transfer:", "detail:")):
        keep = [o["real_object"].lower() for o in design["objects"] if o["role"] in IMPORTANT_ROLES]
        review_counts = [c for c in review_counts if any(k in c.lower() for k in keep)]
        review = dict(review, count_mismatch=review_counts)
    draws.append(
        {
            "key": key,
            "slug": slug,
            "item": r["item"],
            "family": r["item"].split("/")[0],
            "attempt": a.name,
            "round": round_label,
            "best": key in BEST,
            "group": "new" if arm.startswith(("transfer:", "detail:")) else "earlier",
            "design_setting": design["setting"]
            if design and arm.startswith(("transfer:", "detail:"))
            else "",
            "arm": f"{round_label} {arm}" if round_label else arm,
            "arm_text": ARMS.get(f"{round_label} {arm}" if round_label else arm, arm),
            "clip": f"media/{slug}.mp4",
            # The artifact holds at most 512 files, so later rounds ship without posters.
            "poster": "" if run_tag in NO_POSTER else f"media/{slug}.jpg",
            "refs": refs,
            "scene": scene["scene"],
            "prompt": r["prompt"],
            "seconds": r.get("elapsed_s"),
            "gate_flags": [f for f in gates.get("flags", []) if f != "barely_restyled"],
            "hard_flags": [f for f in gates.get("flags", []) if f in ("cut", "camera_reframed")],
            "barely_restyled": "barely_restyled" in gates.get("flags", []),
            "gate_numbers": {
                k: gates.get(k)
                for k in (
                    "outside_window_share",
                    "outcome_extra",
                    "outcome_missing",
                    "motion_iou",
                    "camera_drift_px",
                )
            },
            "review": {
                k: review.get(k)
                for k in (
                    "count_mismatch",
                    "added_in_draw",
                    "missing_in_draw",
                    "same_ending",
                    "ending_difference",
                    "realism",
                    "realism_problems",
                    "version",
                    "added_or_duplicated",
                    "missing",
                    "motion_similar",
                    "motion_notes",
                    "physically_plausible",
                    "physics_notes",
                    "same_outcome",
                    "outcome_notes",
                    "flags",
                )
            },
            "auto_pass": (
                None
                if review.get("version") != 2
                else (
                    not [f for f in gates.get("flags", []) if f in ("cut", "camera_reframed")]
                    and not review.get("flags")
                )
            ),
            "note": NOTES.get(key, ""),
        }
    )
data = {
    "run": "omni-photoreal",
    "draws": draws,
    "blocked": blocked,
    "default_family": "All" if SCOPE == "r10" else "G-5",
    "default_group": "all" if SCOPE == "r10" else "last",
    "last_rounds": ["R8", "R9"],  # the owner's "only the last 2" view (2026-09-29)
}
(OUT / "review-data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
total = sum(p.stat().st_size for p in MEDIA.iterdir())
print(
    len(draws),
    "draws,",
    len(blocked),
    "blocked,",
    len(list(MEDIA.iterdir())),
    "media files,",
    f"{total / 1e6:.1f} MB",
)
print("largest", max((p.stat().st_size, p.name) for p in MEDIA.iterdir()))

G5_FINDING = (
    "<strong>Round 9</strong> (Google's edit guidance, 42 draws): a SHORT edit prompt (one line "
    "per move + a source-lock block + exact counts) with the natural first frame attached as an "
    "image reference. Every Blender-clip edit now keeps the source layout and every path (round 8 "
    "re-composed the scene); the photo carries the look. Blender edit + photo: 5 of 7 right. "
    "VBVR-clip edit + photo: 12 of 20 right and the most photographic scenes, but Omni still "
    "redraws star stickers off-place or adds copies, and with per-object cut-outs it drops the "
    "peripheral items. Per-object cut-outs on Blender edits hurt (pasted in as extra props, or "
    "rescaled). Every sample, including 00003, now has right option-2 draws. Not adopted after "
    "the research: 1080p (an upscale), extra turns (drift; attach references on turn 1), seed. "
    "Earlier: round 8 long-prompt edits 5/10 and 2/10; option 1 (first image + prompt) 0/17; "
    "composite guide 4/5."
)
template = (Path(__file__).parent / "template.html").read_text()
page = template.replace("__G5__", G5_FINDING).replace(
    "__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
)
if SCOPE == "r10":
    page = page.replace("<title>Omni Photoreal Review</title>", "<title>Omni Real Objects</title>")
    page = page.replace("<h1>Omni Photoreal Review</h1>", "<h1>Omni Real Objects</h1>")
    page = page.replace(
        "smoke, G-3, G-5 · gemini-omni-1.1-flash",
        "round 10 · five families · gemini-omni-1.1-flash",
    )
    page = re.sub(
        r'<p class="lede">.*?</p>',
        lambda _: (
            '<p class="lede">' + (Path(__file__).parent / "r10_lede.html").read_text() + "</p>"
        ),
        page,
        count=1,
        flags=re.S,
    )
    page = re.sub(
        r'(<div class="label">What we know so far</div>\s*<ul>).*?(</ul>)',
        lambda m: (
            m.group(1) + (Path(__file__).parent / "r10_findings.html").read_text() + m.group(2)
        ),
        page,
        count=1,
        flags=re.S,
    )
(OUT / "index.html").write_text(page)
print("page", OUT / "index.html", f"{len(page) / 1e3:.0f} kB")
