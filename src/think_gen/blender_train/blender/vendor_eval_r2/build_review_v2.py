"""Decode and validate the sixteen clips; build their offline gallery and reels."""
# ruff: noqa: E501

from __future__ import annotations

import argparse
import ast
import html
import json
import math
import shutil
import subprocess
import zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

GROUPS = [
    ("D", "Dominoes", "Layering, glazing, transparency and timber"),
    ("C", "Chocolate", "Moulded tablets, wafers, inclusions and pralines"),
    ("P", "Phones", "Keypads, modern glass, transparent backs and rugged cases"),
    ("R", "Curved routes", "Four mechanisms following the same measured route"),
]


def mappings():
    tree = ast.parse(Path(__file__).with_name("v2_assets.py").read_text())
    result = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ("TITLES", "DETAILS"):
                    result[target.id] = ast.literal_eval(node.value)
    return result["TITLES"], result["DETAILS"]


def font(size):
    return ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", size)


def validate(folder):
    meta = json.loads((folder / "render.json").read_text())
    completion = json.loads((folder / "complete.json").read_text())
    assert completion["mode"] == "full"
    assert completion["rendered_in_namespace"] == "svcl-self-improve"
    cap = cv2.VideoCapture(str(folder / "video.mp4"))
    fps = cap.get(cv2.CAP_PROP_FPS)
    decoded = []
    max_magenta = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        assert frame.shape[:2] == (meta["height"], meta["width"]), meta["id"]
        frame = cv2.resize(frame, (160, 100))
        decoded.append(frame)
        blue, green, red = cv2.split(frame.astype(float))
        max_magenta = max(
            max_magenta,
            float(((blue > 170) & (red > 170) & (green < 0.65 * np.minimum(blue, red))).mean()),
        )
    cap.release()
    assert len(decoded) == meta["source_frames"], meta["id"]
    assert abs(fps - meta["fps"]) < 0.01, meta["id"]
    difference = float(np.abs(decoded[-1].astype(float) - decoded[0]).mean())
    assert difference > 0.15, (meta["id"], difference)
    assert max_magenta < 0.1, (meta["id"], max_magenta)
    motion = meta["motion_validation"]
    if meta["family"] == "O-24":
        assert motion["fallen_final"] == [1, 2, 3, 4, 5]
        assert motion["standing_final"] == [6, 7, 8, 9]
        assert motion["minimum_envelope_z"] > motion["ground_z"] - 0.015
        assert all(
            motion["simulated_onsets_frame"][i] < motion["simulated_onsets_frame"][i + 1]
            for i in range(4)
        )
    else:
        assert motion["smoothing_max_error_source_px"] <= 1.5
        if meta["id"] in {"R1", "R3", "R4"}:
            assert motion["minimum_end_support_clearance_world"] > 0.05
    for poster in ["first", "middle", "last", "detail"]:
        with Image.open(folder / f"{poster}.png") as im:
            assert im.size == (meta["width"], meta["height"])
    return {
        "id": meta["id"],
        "decoded_frames": len(decoded),
        "fps": fps,
        "resolution": [meta["width"], meta["height"]],
        "duration_s": len(decoded) / fps,
        "first_last_difference": difference,
        "max_magenta_fraction": max_magenta,
        "motion_checks": "pass",
        "source_code_sha256": meta["source_code_sha256"],
        "rendered_in_namespace": completion["rendered_in_namespace"],
    }


def contact_sheet(root, titles, detail=False):
    w, h = 400, 250
    canvas = Image.new("RGB", (w * 4, (h + 58) * math.ceil(len(titles) / 4)), "#131c22")
    draw = ImageDraw.Draw(canvas)
    for i, (design, title) in enumerate(titles.items()):
        x = i % 4 * w
        y = i // 4 * (h + 58)
        im = Image.open(
            root / "videos" / design / ("detail.png" if detail else "first.png")
        ).convert("RGB")
        canvas.paste(im.resize((w, h), Image.Resampling.LANCZOS), (x, y))
        draw.text((x + 12, y + h + 9), design, font=font(17), fill="#b3d5c9")
        # Wrap titles at a predictable width.
        words = title.split()
        line = ""
        lines = []
        for word in words:
            if len(line + word) > 30:
                lines.append(line.strip())
                line = ""
            line += word + " "
        lines.append(line.strip())
        for k, line in enumerate(lines):
            draw.text((x + 48, y + h + 8 + k * 19), line, font=font(16), fill="white")
    canvas.save(root / ("details.jpg" if detail else "first-frames.jpg"), quality=94)


def reel(root, prefix, titles):
    cache = root / "reel-parts"
    cache.mkdir(exist_ok=True)
    ids = [design for design in titles if design.startswith(prefix)]
    for design in ids:
        meta = json.loads((root / "videos" / design / "render.json").read_text())
        w, h = meta["width"], meta["height"]
        banner = Image.new("RGB", (w, 74), "#131c22")
        draw = ImageDraw.Draw(banner)
        draw.text((26, 12), f"{design}  /  {titles[design]}", font=font(27), fill="white")
        draw.text(
            (27, 46), "Design studies · second edition · Blender", font=font(16), fill="#acc3ba"
        )
        banner.save(cache / f"{design}.png")
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(root / "videos" / design / "video.mp4"),
                "-i",
                str(cache / f"{design}.png"),
                "-filter_complex",
                f"[0:v]pad={w}:{h + 74}:0:74:black[p];[p][1:v]overlay=0:0",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "18",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                str(cache / f"{design}.mp4"),
            ],
            check=True,
        )
    listing = cache / f"{prefix}.txt"
    listing.write_text("".join(f"file '{design}.mp4'\n" for design in ids))
    dest = root / f"{prefix}-all-4.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(dest),
        ],
        check=True,
    )
    cap = cv2.VideoCapture(str(dest))
    count = 0
    while cap.read()[0]:
        count += 1
    cap.release()
    expected = sum(
        json.loads((root / "videos" / design / "render.json").read_text())["source_frames"]
        for design in ids
    )
    assert count == expected, (prefix, count, expected)
    return {"reel": dest.name, "decoded_frames": count}


def gallery(root, titles, descriptions):
    sections = []
    for prefix, label, subtitle in GROUPS:
        cards = []
        for design in [f"{prefix}{i}" for i in range(1, 5)]:
            title = html.escape(titles[design])
            description = html.escape(descriptions[design])
            complete = (root / "videos" / design / "complete.json").exists()
            media = (
                f'<video controls playsinline preload="none" poster="videos/{design}/first.png" src="videos/{design}/video.mp4" aria-label="{design}: {title}"></video>'
                if complete
                else f'<div class="pending">{design} · Rendering</div>'
            )
            links = (
                f'<a href="videos/{design}/detail.png" target="_blank">Inspect object detail ↗</a><a href="videos/{design}/video.mp4" download="{design}.mp4">Download video ↓</a>'
                if complete
                else ""
            )
            cards.append(
                f'<article>{media}<div class="copy"><h3><span>{design}</span>{title}</h3><p>{description}</p><div class="links">{links}</div></div></article>'
            )
        reel_link = (
            f'<a class="button" href="{prefix}-all-4.mp4">Play all four ↗</a>'
            if (root / f"{prefix}-all-4.mp4").exists()
            else ""
        )
        sections.append(
            f'<section id="{prefix}"><div class="section-head"><div><div class="eyebrow">{prefix}1–{prefix}4 · {"O-32" if prefix == "R" else "O-24"}</div><h2>{label}</h2><p>{subtitle}</p></div>{reel_link}</div><div class="grid">{"".join(cards)}</div></section>'
        )
    (root / "index.html").write_text(
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Objects with character · 16 new motion studies</title><style>
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#0d1519;color:#eff0e8;font:16px/1.55 system-ui,sans-serif}main{max-width:1440px;margin:auto;padding:48px 36px}header{padding:18px 0 32px;border-bottom:1px solid #30403f}.eyebrow{color:#a6c5b8;font-size:12px;letter-spacing:.15em;text-transform:uppercase}h1{font:500 clamp(40px,5vw,72px)/1.03 Georgia,serif;letter-spacing:-.035em;margin:20px 0}header p{max-width:830px;color:#b2c1bd;font-size:18px}nav{display:flex;gap:10px;flex-wrap:wrap;margin-top:28px}a{color:#c1dece;text-decoration:none}a:hover{text-decoration:underline}.button,nav a{border:1px solid #405951;border-radius:5px;padding:9px 15px;font-size:14px}section{padding-top:44px;scroll-margin-top:20px}.section-head{display:flex;justify-content:space-between;align-items:center;gap:20px;margin-bottom:24px}h2{font:500 36px/1.15 Georgia,serif;margin:8px 0}.section-head p{color:#a6bab2;margin:8px 0 0}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:26px}article{border:1px solid #2c3b37;background:#16211f;border-radius:9px;overflow:hidden}video,.pending{display:block;width:100%;aspect-ratio:8/5;background:#0a100e}.pending{display:grid;place-items:center;color:#879f94}.copy{padding:21px 22px}h3{font-size:18px;margin:0 0 10px}h3 span{color:#94baa6;margin-right:12px}.copy p{color:#acbeb5;font-size:14px;min-height:44px;margin:0 0 18px}.links{display:flex;justify-content:space-between;gap:16px;font-size:13px}footer{margin-top:50px;padding-top:25px;border-top:1px solid #30403f;color:#9eafa7;font-size:13px}.compare{margin:30px 0;padding:18px;border:1px solid #30403f;border-radius:7px}.compare summary{cursor:pointer}.compare .grid{margin-top:20px}.compare video{aspect-ratio:3/2}footer p{max-width:1000px}@media(max-width:760px){main{padding:24px 16px}.grid{grid-template-columns:1fr}.section-head{display:block}.section-head .button{display:inline-block;margin-top:16px}.links{flex-wrap:wrap}}
</style><main><header><div class="eyebrow">Design studies / Second edition / 16 new videos</div><h1>Objects with character.</h1><p>Twelve rebuilt chain reactions and four new journeys. Inspect the materials, construction details and motion together. Every design also includes a close-up still.</p><nav><a href="#D">Dominoes</a><a href="#C">Chocolate</a><a href="#P">Phones</a><a href="#R">Curved routes</a><a href="design-previews-v2-16.zip" download>Download all 16 ↓</a></nav></header>"""
        + "".join(sections)
        + """
<details class="compare"><summary>Compare with the three previous designs</summary><div class="grid">"""
        + "".join(
            f'<article><video controls preload="none" src="references/{old}.mp4"></video><div class="copy">Original {name}</div></article>'
            for old, name in [("B1", "dominoes"), ("B5", "chocolate"), ("B4", "phones")]
        )
        + """</div></details><footer><p>Rendered in Blender 4.3.2 with Cycles. The twelve cascades use rigid-body collision envelopes and retain nine objects, with 1–5 falling and 6–9 standing. Their contact timing is simulated rather than copied from the abstract source. Four route clips follow measured source centres with subpixel smoothing. These are design studies, not benchmark-certified replacements.</p><p><a href="first-frames.jpg">All first frames</a> · <a href="details.jpg">All detail views</a> · <a href="validation.json">Validation record</a> · <a href="design-brief.md">Design brief and references</a></p></footer></main><script>document.querySelectorAll('video').forEach(v=>v.addEventListener('play',()=>document.querySelectorAll('video').forEach(o=>{if(o!==v)o.pause()})));</script></html>"""
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--skip-reels", action="store_true")
    args = ap.parse_args()
    root = args.root.resolve()
    titles, descriptions = mappings()
    if args.partial:
        gallery(root, titles, descriptions)
        return
    results = [validate(root / "videos" / design) for design in titles]
    revisions = json.loads((root / "source" / "source-revisions.json").read_text())
    assert all(result["source_code_sha256"] in revisions for result in results)
    records = {"passed": len(results), "clips": results}
    if not args.skip_reels:
        records["reels"] = [reel(root, prefix, titles) for prefix, _, _ in GROUPS]
    (root / "validation.json").write_text(json.dumps(records, indent=2))
    for detail in (False, True):
        contact_sheet(root, titles, detail)
    (root / "references").mkdir(exist_ok=True)
    for design in ("B1", "B4", "B5"):
        shutil.copy2(
            Path("outputs/design-previews-20260916/videos") / design / "video.mp4",
            root / "references" / f"{design}.mp4",
        )
    shutil.copy2("docs/design-preview-v2-ideas.md", root / "design-brief.md")
    gallery(root, titles, descriptions)
    archive = root / "design-previews-v2-16.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name in (
            "index.html",
            "first-frames.jpg",
            "details.jpg",
            "validation.json",
            "motion.json",
            "design-brief.md",
        ):
            z.write(root / name, name)
        for file in sorted((root / "videos").rglob("*")):
            if file.is_file():
                z.write(file, file.relative_to(root))
        for folder in ("references", "source"):
            for file in sorted((root / folder).rglob("*")):
                if file.is_file() and not file.name.endswith(".tar.gz"):
                    z.write(file, file.relative_to(root))
        for file in root.glob("?-all-4.mp4"):
            z.write(file, file.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
    print(
        json.dumps(
            {
                "passed": len(results),
                "gallery": str(root / "index.html"),
                "archive_bytes": archive.stat().st_size,
            }
        )
    )


if __name__ == "__main__":
    main()
