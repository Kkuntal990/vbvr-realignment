#!/usr/bin/env python3
"""Package existing O29 candidates for independent review; never activate/call APIs."""
import argparse
from pathlib import Path
import re
import shutil

from run_omni_round10_codex import digest, read, save


def neat(text):
    text = text.replace("1280x720", "1280×720").replace("TOTAL=8", "TOTAL = 8")
    text = re.sub(r"(?<=[A-Za-z])(?=\d)", " ", text)
    text = re.sub(r"(?<=\d)s\b", " s", text)
    text = re.sub(r"(?<=[a-z])\(", " (", text)
    return re.sub(r"(?<=\d),(?=\d)", ", ", text)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--item", type=Path, required=True)
    ap.add_argument("--revision", default="c7")
    args = ap.parse_args()
    item = args.item.resolve()
    candidate = item / f"design/rigid-transfer-candidate-{args.revision}"
    proposal = item / "review/operational-plan-and-motion-proposal-a"
    prompts_path = proposal / "motion-prompts-proposed.json"
    prompts = read(prompts_path)
    provenance_path = candidate / "provenance.json"
    assert prompts["binding_provenance_sha256"] == digest(provenance_path)
    plan_path = proposal / "plan.json"
    assert prompts["proposed_plan_sha256"] == digest(plan_path)
    frames = [f"k{i:02d}.png" for i in range(11)]
    frame_hashes = {frame: digest(candidate / frame) for frame in frames}
    info = read(item / "input.json")
    spec = {
        "frames": frames,
        "steps": [{"prompt": neat(step["prompt"]), "seconds": step["seconds"]}
                  for step in prompts["steps"]],
        "actor": prompts["actor"], "hand_policy": "allowed", "join_fade_s": 0,
        "preserve_theme": True,
        "composition": "Reviewed offline photographic composition candidates; exact independent full-frame and full-trajectory gates required.",
        "task_ball_counts": [step["task_ball_counts"] for step in prompts["steps"]],
        "provenance_sha256": digest(provenance_path),
        "proposed_plan_sha256": digest(plan_path),
        "source_prompt_proposal_sha256": digest(prompts_path),
    }
    states = [
        "Initial A has four red balls and four empty receiving wells; fixed B has four green balls and five empty wells. A:4 and B:4 read correctly; TOTAL=8 unchanged.",
        "Only A has slid, supported on felt, into side contact with fixed B. All eight balls remain in original carriers and seats; A:4 and B:4 unchanged.",
        "A's old digit4 is covered by one attached opaque blank paper; A: remains visible. B:4 and all eight balls unchanged.",
        "B's old digit4 is also covered by one attached opaque blank paper; B: remains visible. All wooden plaques stay at their original angles. A4/B4.",
        "Original leftmost B green ball is seated in A's frontmost receiving well; its B well is empty. A has4red+1green; B has3green.",
        "Original uppermost remaining B green ball is seated in A's lower-middle receiving well; its B well is empty. A has4red+2green; B has2green.",
        "Original frontmost of two remaining B green balls is seated in A's rightmost receiving well; its B well is empty. A has4red+3green; B has1green.",
        "Last original B green ball is seated in A's backmost receiving well. A has4red+4green; B has0balls and its original nine empty wells.",
        "Empty B tray is absent; its separate blank-paper wooden sign, hinges and foot remain standing. A retains4red+4green.",
        "B sign, its wooden foot, hinges and paper have also been removed. Only loaded A remains; its blank paper is still attached. TOTAL=8 unchanged.",
        "One physical preprinted8 adhesive paper covers A's blank count paper. A:8 reads correctly and retains all four original red plus four original green balls. B tray/sign absent; TOTAL=8 unchanged.",
    ]
    checks = [
        "Inspect every actual frame at native resolution; numeric coordinates alone do not establish support or approval.",
        "Exactly eight task balls throughout, persistent four red and four green identities; no replacements or tray/ball remnants.",
        "A has its original eight round wells and separate oblong handhold; B preserves its original nine wells until physical tray removal.",
        "Wooden plaques and hinges never flip. Paper digit patches are physical annotation props introduced and attached in their own actions.",
        "All transferred spheres meet visible receiving-well floors with plausible tight contact shadows and no tray-colored silhouette tabs.",
        "Docked A is rigid and stays fixed thereafter; old A and B footprints have coherent photographic felt with no polygon seams or ghosts.",
        "All eleven hand-free anchors match ten independently executable supported actions; final half-second still hold, zero join fades.",
        "Final4red+4green is the documented group-ownership adaptation, not literal recoloring. Omni full-video trajectory still needs independent scoring.",
    ]
    anchor_plan = {
        "suitable": True, "problems": [], "method": "reviewed_offline_composite",
        "status": "candidate_pending_independent_exact_full_anchor_gate",
        "dispatch_policy": "Do not generate or edit these anchors. Use only the hash-bound existing candidate files after independent approval; no fallback to historical hinge-edit prompts.",
        "actor": prompts["actor"], "objects": [], "removal_prompt": "No image generation requested.",
        "initial_state": neat(states[0]),
        "anchors": [{"method": "reviewed_offline_composite", "ops": [],
                     "frame": frames[i], "frame_sha256": frame_hashes[frames[i]],
                     "source": str(candidate / frames[i]), "state": neat(states[i])}
                    for i in range(1, 11)],
        "steps": spec["steps"], "review_checks": checks,
        "source_sha256": info["source_sha256"], "first_photo_sha256": frame_hashes["k00.png"],
        "proposed_plan_sha256": digest(plan_path), "frame_sha256": frame_hashes,
        "composition_provenance": str(provenance_path), "composition_provenance_sha256": digest(provenance_path),
        "composition_build": str(candidate / "build.py"), "composition_build_sha256": digest(candidate / "build.py"),
        "api_calls_by_composer": 0,
    }
    save(candidate / "steps.json", spec)
    save(candidate / "anchor-plan.json", anchor_plan)
    request_path = item / f"review/transfer-{args.revision}-full-b.request.json"
    request = {
        "item": "O-29/00000", "status": "independent_review_requested_not_installed",
        "input": info, "frames": [str(candidate / frame) for frame in frames],
        "frame_sha256": frame_hashes, "steps": spec["steps"],
        "steps_path": str(candidate / "steps.json"), "steps_sha256": digest(candidate / "steps.json"),
        "plan_path": str(plan_path), "plan_sha256": digest(plan_path),
        "anchor_plan_path": str(candidate / "anchor-plan.json"), "anchor_plan_sha256": digest(candidate / "anchor-plan.json"),
        "source_sha256": info["source_sha256"], "first_photo_sha256": frame_hashes["k00.png"],
        "composition_provenance_path": str(provenance_path), "composition_provenance_sha256": digest(provenance_path),
        "composition_build_sha256": digest(candidate / "build.py"),
        "review_checks": checks, "frame_states": states,
        "verdict_path": str(item / f"review/transfer-{args.revision}-full-b.verdict.json"),
        "activation": "Root owns archive/rebind/install after independent approval. This request grants no API call or frame approval.",
    }
    save(request_path, request)
    shutil.copy2(__file__, candidate / "package.py")
    print(str(request_path))
    print("steps_sha256", request["steps_sha256"])
    print("anchor_plan_sha256", request["anchor_plan_sha256"])


if __name__ == "__main__":
    main()
