"""Check native media and scene contracts, producing evidence for final acceptance."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/blender-closure-20261026"


def audit(folder: Path, source: Path) -> dict:
    folder = folder.resolve()
    report = json.loads((folder / "render.json").read_text())
    family, sample = report["family"], report["sample"]
    native = json.loads(next(source.glob(f"blender/*/{family}_*/{sample}/meta.json")).read_text())
    video = folder / "video.mp4"
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    assert digest == report["video_sha256"]
    assert report["source_sha256"] == native["source_sha256"]
    assert report["status"] == "frames_complete"
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        assert frame.shape[:2] == (int(native["height"]), int(native["width"]))
        assert frame.max() > 8
        frames.append(frame)
    cap.release()
    assert len(frames) == int(native["frames"]) and abs(fps - float(native["fps"])) < 1e-6
    checks = [
        "complete decode",
        "native frame count, frame rate and dimensions",
        "video and source hashes",
    ]
    if family == "G-167":
        hsv = cv2.cvtColor(frames[-1], cv2.COLOR_BGR2HSV)
        red = (
            ((hsv[:, :, 0] < 10) | (hsv[:, :, 0] > 170))
            & (hsv[:, :, 1] > 150)
            & (hsv[:, :, 2] > 60)
        )
        assert int(red.sum()) > 200
        checks += ["saturated red marker in decoded final frame"]
    elif family == "G-217":
        x, y, _ = report["closure_projected_center"]
        assert abs(x - 0.5) < 1e-5 and abs(y - 0.5) < 1e-5
        checks += ["selected button projects to exact image center"]
    elif family == "G-222":
        balls = report["balls"]
        pair = set(report["tangent_pair"])
        gaps = []
        for i, a in enumerate(balls):
            for j, c in enumerate(balls[i + 1 :], i + 1):
                gap = math.dist(a["center"], c["center"]) - a["radius_px"] - c["radius_px"]
                if {i, j} == pair:
                    assert abs(gap) < 1e-5
                else:
                    assert gap > 20
                gaps.append(gap)
        checks += ["exactly one tangent pair; other surface gaps exceed 20 source pixels"]
    elif family == "G-240":
        objects = report["notebooks"]
        assert len(objects) == 4
        assert sum(o["has_border"] for o in objects) == 2
        assert all(o["final_progress"] >= 0.99 for o in objects)
        checks += ["all four pieces present; exactly two new borders; both finish"]
    elif family == "G-3":
        assert len(report["closure_removed_answer_guides"]) == 6
        assert report["collision_plan"]["minimum_clearance"] >= 0.01
        assert len(report["baking_dishes"]) == 6
        checks += ["six destination guides removed; six dishes retained; positive swept clearance"]
    elif family == "O-23":
        assert report["closure_start_label"][2] > report["collision_dimensions"][2]
        checks += [
            "START placard above phone silhouettes; source cascade outcome validated in renderer"
        ]
    elif family == "O-24":
        assert report["closure_endpoint_highlight"] == {"domino": 4, "first_frame": 84}
        assert report["fallen_final"] == [1, 2, 3, 4] and report["standing_final"] == [5, 6, 7, 8]
        checks += [
            "correct four fallen and four standing; endpoint highlight at native frame index 83"
        ]
    elif family == "O-25":
        assert report["closure_destination_guide_height"] > 0.7
        assert report["closure_full_animation_framing"]["frames_checked"] == len(frames)
        checks += ["placement cue above upper brick surface; all-frame geometry framing"]
    elif family == "O-29":
        assert report["closure_color_validation"]["frames_checked"] == len(frames)
        counts = report["motion"]["counts"]
        assert counts[-1] == len(report["balls"])
        assert report["motion"]["minimum_clearance"] >= -1e-7
        checks += [
            "every ball material checked every frame; contact-only absorption and exact counts"
        ]
    elif family == "O-30":
        ordered = report["closure_left_to_right_insertions"]
        assert [p[1] for p in ordered] == sorted(p[1] for p in ordered)
        checks += ["each successive insertion has increasing destination x"]
    elif family == "O-65":
        assert report["framing"]["closure_full_animation_framing"]["frames_checked"] == len(frames)
        checks += [
            "every biscuit silhouette in frame through entire animation; unsolved plain baseline"
        ]
    else:
        raise ValueError(f"Unexpected repair family {family}")
    preview = RUN / "blender-closure-probe-r4/probe" / f"{family}-S1" / sample / "contact.jpg"
    reference = cv2.imread(str(preview))
    differences = []
    for col, index in enumerate([0, round(len(frames) * 0.45) - 1, len(frames) - 1]):
        actual = cv2.resize(frames[index], (384, 384), interpolation=cv2.INTER_AREA)
        panel = reference[28:412, col * 384 : (col + 1) * 384]
        differences.append(
            round(float(np.abs(actual.astype(float) - panel.astype(float)).mean()), 4)
        )
    # Evenly spaced frames, plus exact event boundaries for temporal tasks.
    selected = set(np.linspace(0, len(frames) - 1, 7, dtype=int).tolist())
    if family == "O-29":
        for event in report["motion"]["events"]:
            selected.update([event["frame"] - 1, event["frame"]])
    if family == "O-30":
        selected.update(int(x[0]) for x in report["closure_left_to_right_insertions"])
    if family == "O-24":
        selected.update([82, 83])
    selected = sorted(i for i in selected if 0 <= i < len(frames))
    columns = 4
    width = 384
    height = 410
    sheet = Image.new(
        "RGB", (columns * width, math.ceil(len(selected) / columns) * height), "white"
    )
    draw = ImageDraw.Draw(sheet)
    for index, f in enumerate(selected):
        x = index % columns * width
        y = index // columns * height
        image = Image.fromarray(cv2.cvtColor(frames[f], cv2.COLOR_BGR2RGB)).resize((width, width))
        sheet.paste(image, (x, y + 26))
        draw.text((x + 5, y + 5), f"{family}/{sample} frame {f}", fill="black")
    sheet_path = RUN / "full-review" / family / sample / "sheet.jpg"
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(sheet_path, quality=92)
    return dict(
        family=family,
        sample=sample,
        video_sha256=digest,
        bundle_sha256=report["bundle_sha256"],
        preview_pixel_mae_first_middle_last=differences,
        frames=len(frames),
        fps=fps,
        checks=checks,
        verdict="pending_visual_acceptance",
        render_directory=str(folder.relative_to(ROOT)),
        evidence=str(sheet_path.relative_to(ROOT)),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--renders", type=Path, required=True)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    records = []
    for folder in sorted(args.renders.glob("*/*")):
        if not (folder / "complete.json").exists():
            continue
        records.append(audit(folder, ROOT / "outputs/vbvr-domain-transfer"))
    assert len(records) == 33 or args.allow_partial, len(records)
    (RUN / "media-audit.json").write_text(json.dumps({"items": records}, indent=2) + "\n")
    print(
        f"Passed media and scene contracts for {len(records)} videos; "
        "visual acceptance remains separate."
    )


if __name__ == "__main__":
    main()
