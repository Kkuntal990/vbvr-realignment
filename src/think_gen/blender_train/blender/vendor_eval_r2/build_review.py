"""Validate completed previews and build an offline video review gallery."""

from __future__ import annotations

import argparse
import ast
import html
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DETAILS = {
    "A1": "A toy rally car with turning wheels, glazing and headlights on a curved asphalt course.",
    "A2": "A red model locomotive follows rails over blue sleepers and gravel ballast.",
    "A3": "A red glass marble with an internal swirl travels through a wooden puzzle channel.",
    "A4": "A wheeled warehouse carrier transports a secured parcel along a marked floor route.",
    "A5": "A cherry tomato passes along powered rollers in a stainless sorting line.",
    "A6": "A miniature tugboat follows a shallow water channel with blue bed markers.",
    "A7": "An articulated ladybird walks across a continuous leaf route in a garden diorama.",
    "A8": "A red bead moves through a clear laboratory channel with fittings and graduations.",
    "A9": "A carved red knight glides along an inlaid route on a magnetic display table.",
    "A10": "A quadcopter follows rooftop markers at constant altitude beside solar panels.",
    "B1": "Ivory dominoes with pips and a wooden storage case on a timber table.",
    "B2": "Freestanding towers made from colorful studded bricks, with spare bricks nearby.",
    "B3": "Cloth-bound books with printed covers, spines and visible page edges.",
    "B4": "Phones with protective cases, screens and buttons on a device-testing bench.",
    "B5": "Molded chocolate bars with raised squares on parchment beside a gift box.",
    "B6": "Printed cereal cartons tumble beside a breakfast bowl and spoon.",
    "B7": "Wooden picture frames holding landscape illustrations on a gallery worktable.",
    "B8": "Rubber erasers with paper sleeves, a ruler and pencils on a classroom desk.",
    "B9": "Labeled perfume bottles with amber interiors and metal caps on a display tray.",
    "B10": "Alternating wooden and ivory rooks with turned bodies and castellated tops.",
}


def titles() -> dict[str, str]:
    tree = ast.parse(Path(__file__).with_name("render_designs.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "TITLES" for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError("Missing design titles")


def validate(folder: Path, design: str) -> dict:
    meta = json.loads((folder / "render.json").read_text())
    video = cv2.VideoCapture(str(folder / "video.mp4"))
    fps = video.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, frame = video.read()
        if not ok:
            break
        assert frame.shape[:2] == (meta["height"], meta["width"]), design
        frames.append(cv2.resize(frame, (160, 108)))
    video.release()
    assert len(frames) == meta["source_frames"], (design, len(frames))
    assert abs(fps - meta["fps"]) < 0.01, (design, fps)
    difference = float(np.abs(frames[-1].astype(float) - frames[0].astype(float)).mean())
    assert difference > 0.2, (design, "Static or missing animation")
    # Catch the large magenta surfaces Blender emits for missing image textures.
    magenta = []
    for frame in frames:
        b, g, r = cv2.split(frame.astype(float))
        magenta.append(float(((b > 160) & (r > 160) & (g < 0.75 * np.minimum(b, r))).mean()))
    assert max(magenta) < 0.12, (design, "Possible missing textures", max(magenta))
    motion = meta["motion_validation"]
    if design.startswith("B"):
        assert motion["fallen_final"] == [1, 2, 3, 4, 5], design
        assert motion["standing_final"] == [6, 7, 8, 9], design
        assert motion["proxy_intersections"] == 0, design
    else:
        assert motion["smoothing_max_error_source_px"] <= 1.5, design
    return {
        "id": design,
        "decoded_frames": len(frames),
        "fps": fps,
        "duration_s": len(frames) / fps,
        "resolution": [meta["width"], meta["height"]],
        "first_last_mean_difference": difference,
        "max_magenta_fraction": max(magenta),
        "motion_checks": "pass",
        "source_code_sha256": meta["source_code_sha256"],
    }


def contact_sheet(root: Path, ids: list[str], names: dict, family: str) -> None:
    width, height = 960, 640
    sheet = Image.new("RGB", (width, height * 5 // 2 + 40 * 5), "#111820")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 19)
    for i, design in enumerate(ids):
        x, y = i % 2 * 480, i // 2 * 360
        poster = root / "videos" / design / ("middle.png" if family == "O-32" else "last.png")
        im = Image.open(poster).convert("RGB").resize((480, 320), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))
        draw.text((x + 12, y + 329), f"{design} · {names[design]}", fill="white", font=font)
    sheet.save(root / f"{family}-designs.jpg", quality=92)


def make_reel(root: Path, ids: list[str], names: dict, family: str) -> None:
    cache = root / "reel-parts"
    cache.mkdir(exist_ok=True)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 28)
    small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 18)
    for design in ids:
        banner = Image.new("RGB", (960, 72), "#111820")
        draw = ImageDraw.Draw(banner)
        draw.text((24, 10), f"{design}  ·  {names[design]}", font=font, fill="white")
        draw.text((25, 45), f"{family}  /  Blender design preview", font=small, fill="#adc4d5")
        png = cache / f"{design}.png"
        banner.save(png)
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
                str(png),
                "-filter_complex",
                "[0:v]pad=960:712:0:72:black[p];[p][1:v]overlay=0:0",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "19",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                str(cache / f"{design}.mp4"),
            ],
            check=True,
        )
    listing = cache / f"{family}.txt"
    listing.write_text("".join(f"file '{design}.mp4'\n" for design in ids))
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
            str(root / f"{family}-all-10.mp4"),
        ],
        check=True,
    )


def build_html(root: Path, names: dict) -> None:
    sections = []
    for family, prefix, label, rule in [
        (
            "O-32",
            "A",
            "Follow a curved route",
            "One subject follows the same measured S-shaped route.",
        ),
        (
            "O-24",
            "B",
            "A chain interrupted by a gap",
            "Objects 1–5 fall; objects 6–9 remain standing.",
        ),
    ]:
        cards = []
        for design in [f"{prefix}{i}" for i in range(1, 11)]:
            title = html.escape(names[design])
            poster = "middle" if prefix == "A" else "last"
            if not (root / "videos" / design / "complete.json").exists():
                cards.append(f"""<article><div class="queued">Rendering {design}…</div>
<div class="copy"><h3><span>{design}</span> {title}</h3><p>{DETAILS[design]}</p>
</div></article>""")
                continue
            cards.append(f'''<article>
<video controls playsinline preload="none" poster="videos/{design}/{poster}.png"
 aria-label="{design}: {title}" src="videos/{design}/video.mp4"></video>
<div class="copy"><h3><span>{design}</span> {title}</h3><p>{DETAILS[design]}</p>
<a download="{design}.mp4" href="videos/{design}/video.mp4">Download clip ↗</a></div></article>''')
        reel_link = (
            f'<a class="button" href="{family}-all-10.mp4">Watch all 10 in sequence ↗</a>'
            if (root / f"{family}-all-10.mp4").exists()
            else ""
        )
        sections.append(f'''<section id="{family}"><div class="section-head"><div>
<div class="eyebrow">{family} · 10 variants · {"5" if prefix == "A" else "8"} seconds each</div>
<h2>{label}</h2><p>{rule}</p></div>
{reel_link}</div>
<details><summary>Compare with the original abstract clip</summary>
<video class="source" controls preload="none" src="references/{family}.mp4"></video></details>
<div class="grid">{"".join(cards)}</div></section>''')
    (root / "index.html").write_text(
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Motion into objects — 20 design previews</title><style>
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#0c1117;
color:#eaf0f5;font:16px/1.55 system-ui,sans-serif}
main{max-width:1400px;margin:auto;padding:48px 36px}
header{padding:12px 0 36px;border-bottom:1px solid #2b3642}h1{font-size:clamp(32px,4vw,54px);
line-height:1.12;letter-spacing:-.045em;margin:10px 0 20px}header p{max-width:820px;color:#adbdcb}
.eyebrow{font-size:12px;color:#8bafc8;letter-spacing:.12em;text-transform:uppercase}
nav{display:flex;gap:12px;margin-top:26px}a{color:#aacde7;text-decoration:none}
a:hover{text-decoration:underline}
.button,nav a{border:1px solid #415263;border-radius:7px;padding:9px 16px;font-size:14px}
section{padding-top:45px;scroll-margin-top:20px}.section-head{display:flex;justify-content:space-between;
align-items:center;gap:20px}h2{font-size:28px;margin:6px 0}p{margin:8px 0 16px}
.section-head p{color:#adbdcb}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}article{overflow:hidden;
border:1px solid #283543;border-radius:10px;background:#151e28}video{display:block;width:100%;
aspect-ratio:3/2;background:#080b0f}.copy{padding:20px 22px}
.queued{aspect-ratio:3/2;display:grid;place-items:center;background:#101720;color:#748a9c}
h3{font-size:19px;line-height:1.3;margin:0 0 9px}
h3 span{color:#88b9da;margin-right:8px}.copy p{color:#adbdcb;font-size:14px;min-height:44px}
.copy a{font-size:13px}
details{margin:4px 0 24px;padding:12px 16px;border:1px solid #293847;border-radius:6px}
summary{cursor:pointer;color:#b7c9d7;font-size:14px}.source{max-width:640px;margin-top:16px;aspect-ratio:auto}
footer{font-size:13px;color:#93a6b7;padding:35px 0 0;margin-top:35px;border-top:1px solid #293847}
@media(max-width:760px){main{padding:30px 16px}.grid{grid-template-columns:1fr}
.section-head{display:block}.section-head>.button{display:inline-block;margin:0 0 18px}}
</style><main><header><div class="eyebrow">Blender studies / design review / 20 clips</div>
<h1>Motion into objects.</h1><p>Ten worlds for each of two motion families.
Review the object, its movement, the materials and the setting together.
Use the design IDs when choosing what to keep, revise or reject.</p>
<nav><a href="#O-32">A1–A10 · Curved routes</a><a href="#O-24">B1–B10 · Interrupted chains</a></nav>
</header>"""
        + "".join(sections)
        + """<footer>Procedural Blender design previews at 960 × 640.
One original source case per family. The curved route uses measured motion with subpixel smoothing;
the chain keeps the original onset order and stopping gap, with contact-constrained tipping.
These are creative previews, not physics-solver simulations or benchmark-certified replacements.
<a href="validation.json">Validation record</a>.</footer></main>
<script>document.querySelectorAll('video').forEach(v=>v.addEventListener('play',()=>{
document.querySelectorAll('video').forEach(o=>{if(o!==v)o.pause()})}));</script></html>"""
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--skip-reels", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    names = titles()
    results = [validate(root / "videos" / design, design) for design in names]
    (root / "validation.json").write_text(
        json.dumps({"passed": len(results), "clips": results}, indent=2)
    )
    motion = json.loads((root / "motion.json").read_text())
    (root / "references").mkdir(exist_ok=True)
    for family in ("O-32", "O-24"):
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                motion[family]["source"],
                "-map",
                "0:v:0",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(root / "references" / f"{family}.mp4"),
            ],
            check=True,
        )
        ids = [f"{'A' if family == 'O-32' else 'B'}{i}" for i in range(1, 11)]
        contact_sheet(root, ids, names, family)
        if not args.skip_reels:
            make_reel(root, ids, names, family)
    build_html(root, names)
    print(json.dumps({"validated": len(results), "gallery": str(root / "index.html")}))


if __name__ == "__main__":
    main()
