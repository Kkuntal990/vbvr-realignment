#!/usr/bin/env python3
"""Build a review gallery and verify matched-state invariants for real theme renders."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


FAMILY_VARIANTS = {
    "G-12": ["warehouse_robot", "orchard_rover", "grocery_picker"],
    "O-15": ["billiards_table", "air_hockey_table", "marble_tray"],
    "O-17": ["artist_paint", "printing_ink", "pigment_swatches"],
    "O-18": ["glass_slab", "acrylic_block", "water_tank"],
    "O-39": ["hedge_maze", "warehouse_aisles", "city_blocks"],
}

LABELS = {
    "abstract": "Abstract control",
    "warehouse_robot": "Warehouse robot",
    "orchard_rover": "Orchard rover",
    "grocery_picker": "Grocery picker",
    "billiards_table": "Billiards table",
    "air_hockey_table": "Air-hockey table",
    "marble_tray": "Wooden marble tray",
    "artist_paint": "Artist paint",
    "printing_ink": "Printing ink",
    "pigment_swatches": "Pigment swatches",
    "glass_slab": "Optical glass slab",
    "acrylic_block": "Acrylic block",
    "water_tank": "Water tank",
    "hedge_maze": "Hedge maze",
    "warehouse_aisles": "Warehouse aisles",
    "city_blocks": "City blocks",
}

FAMILY_TASKS = {
    "G-12": "Collect rewards in order, then reach the destination.",
    "O-15": "Track a moving object's reflected path through the bounded scene.",
    "O-17": "Predict the position and color produced by combining two objects.",
    "O-18": "Predict the refracted ray across a material interface.",
    "O-39": "Follow the valid path through a maze topology.",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--num-samples", type=int, default=20)
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def video_stream(path: Path) -> dict:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise FileNotFoundError("ffprobe was not found")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,nb_frames",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)["streams"][0]


def copy_controls(control_root: Path, output_root: Path, count: int) -> None:
    for family in FAMILY_VARIANTS:
        for sample in range(count):
            source = control_root / family / f"{sample:02d}" / "abstract"
            destination = output_root / family / f"{sample:02d}" / "abstract"
            if not source.is_dir():
                raise FileNotFoundError(source)
            shutil.copytree(source, destination, dirs_exist_ok=True)


def verify(output_root: Path, count: int) -> dict:
    failures: list[str] = []
    manifests: list[dict] = []
    video_count = 0
    frame_count_pairs_checked = 0
    for family, variants in FAMILY_VARIANTS.items():
        for sample in range(count):
            control = output_root / family / f"{sample:02d}" / "abstract"
            control_metadata = control / "metadata.json"
            control_bytes = control_metadata.read_bytes()
            control_stream = video_stream(control / "ground_truth.mp4")
            control_frames = int(control_stream["nb_frames"])
            video_count += int((control / "ground_truth.mp4").is_file())
            for variant in variants:
                folder = output_root / family / f"{sample:02d}" / "variants" / variant
                required = [
                    folder / "ground_truth.mp4",
                    folder / "first_frame.png",
                    folder / "final_frame.png",
                    folder / "metadata.json",
                    folder / "render_manifest.json",
                ]
                missing = [str(path) for path in required if not path.is_file()]
                if missing:
                    failures.extend(f"missing: {path}" for path in missing)
                    continue
                video_count += 1
                if (folder / "metadata.json").read_bytes() != control_bytes:
                    failures.append(f"metadata mismatch: {family}/{sample:02d}/{variant}")
                manifest = json.loads((folder / "render_manifest.json").read_text())
                manifests.append(manifest)
                rendered_stream = video_stream(folder / "ground_truth.mp4")
                frame_count_pairs_checked += 1
                rendered_frames = int(rendered_stream["nb_frames"])
                if (
                    rendered_frames != control_frames
                    or rendered_frames != manifest["renderer"]["frame_count"]
                ):
                    failures.append(
                        f"frame-count mismatch: {family}/{sample:02d}/{variant} "
                        f"control={control_frames} rendered={rendered_frames} manifest={manifest['renderer']['frame_count']}"
                    )
                if (
                    rendered_stream.get("codec_name") != "h264"
                    or int(rendered_stream.get("width", 0)) != 512
                    or int(rendered_stream.get("height", 0)) != 512
                ):
                    failures.append(
                        f"encoding mismatch: {family}/{sample:02d}/{variant}: {rendered_stream}"
                    )
                if manifest["source_metadata_sha256"] != sha256(control_metadata):
                    failures.append(f"manifest hash mismatch: {family}/{sample:02d}/{variant}")
                verification = manifest.get("verification", {})
                exact_flags = [
                    value for key, value in verification.items() if key.endswith("_exact")
                ]
                if exact_flags and not all(exact_flags):
                    failures.append(f"state verification failed: {family}/{sample:02d}/{variant}")
    return {
        "failures": failures,
        "all_checks_pass": not failures,
        "videos_found": video_count,
        "render_manifests_found": len(manifests),
        "frame_count_pairs_checked": frame_count_pairs_checked,
        "render_engines": sorted({item["renderer"]["engine"] for item in manifests}),
        "requested_devices": sorted({item["renderer"]["requested_device"] for item in manifests}),
        "enabled_devices": sorted(
            {device for item in manifests for device in item["renderer"]["enabled_devices"]}
        ),
    }


def fit_image(path: Path, size: tuple[int, int]) -> Image.Image:
    image = Image.open(path).convert("RGB")
    image.thumbnail(size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", size, (19, 23, 27))
    canvas.paste(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
    return canvas


def build_contact_sheets(output_root: Path, count: int) -> None:
    font = ImageFont.load_default()
    cell = (256, 256)
    label_height = 28
    for family, variants in FAMILY_VARIANTS.items():
        for variant in variants:
            for first in range(0, count, 10):
                indexes = list(range(first, min(first + 10, count)))
                sheet = Image.new(
                    "RGB", (cell[0] * 2, (cell[1] + label_height) * len(indexes)), (238, 241, 244)
                )
                draw = ImageDraw.Draw(sheet)
                for row, sample in enumerate(indexes):
                    y = row * (cell[1] + label_height)
                    sample_root = output_root / family / f"{sample:02d}"
                    images = [
                        sample_root / "abstract" / "final_frame.png",
                        sample_root / "variants" / variant / "final_frame.png",
                    ]
                    for col, path in enumerate(images):
                        sheet.paste(fit_image(path, cell), (col * cell[0], y + label_height))
                    draw.text((8, y + 8), f"{sample:02d} control", fill=(28, 35, 42), font=font)
                    draw.text(
                        (cell[0] + 8, y + 8),
                        f"{sample:02d} {LABELS[variant]}",
                        fill=(28, 35, 42),
                        font=font,
                    )
                target = (
                    output_root
                    / family
                    / f"contact_sheet_{variant}_{first:02d}_{indexes[-1]:02d}.jpg"
                )
                sheet.save(target, quality=90, optimize=True)


def figure(label: str, path: str, media: str = "img") -> str:
    safe_label = html.escape(label)
    safe_path = html.escape(path, quote=True)
    if media == "video":
        content = f'<video controls preload="metadata" src="{safe_path}"></video>'
    else:
        content = f'<img loading="lazy" src="{safe_path}">'
    return f"<figure><figcaption>{safe_label}</figcaption>{content}</figure>"


def build_html(output_root: Path, count: int) -> None:
    sections: list[str] = []
    for family, variants in FAMILY_VARIANTS.items():
        links = []
        for variant in variants:
            ranges = []
            for first in range(0, count, 10):
                last = min(first + 9, count - 1)
                path = f"{family}/contact_sheet_{variant}_{first:02d}_{last:02d}.jpg"
                ranges.append(f'<a href="{path}">{first:02d}–{last:02d}</a>')
            links.append(f"<li><code>{variant}</code>: {' · '.join(ranges)}</li>")
        samples: list[str] = []
        for sample in range(count):
            root = f"{family}/{sample:02d}"
            views = [figure("Abstract — first", f"{root}/abstract/first_frame.png")]
            views.extend(
                figure(f"{LABELS[variant]} — first", f"{root}/variants/{variant}/first_frame.png")
                for variant in variants
            )
            views.append(figure("Abstract — final", f"{root}/abstract/final_frame.png"))
            views.extend(
                figure(f"{LABELS[variant]} — final", f"{root}/variants/{variant}/final_frame.png")
                for variant in variants
            )
            videos = [figure("Abstract video", f"{root}/abstract/ground_truth.mp4", "video")]
            videos.extend(
                figure(
                    f"{LABELS[variant]} video",
                    f"{root}/variants/{variant}/ground_truth.mp4",
                    "video",
                )
                for variant in variants
            )
            samples.append(
                f'<article class="sample"><h3>Sample {sample:02d}</h3>'
                f'<div class="frames">{"".join(views)}</div>'
                f'<details><summary>Play all four matched videos</summary><div class="videos">{"".join(videos)}</div></details>'
                "</article>"
            )
        sections.append(
            f'<section id="{family}"><h2>{family}</h2><p>{FAMILY_TASKS[family]}</p>'
            f"<p>The same latent state is rendered as an abstract control and three genuinely different object/scene domains.</p>"
            f"<ul>{''.join(links)}</ul>{''.join(samples)}</section>"
        )

    nav = " · ".join(f'<a href="#{family}">{family}</a>' for family in FAMILY_VARIANTS)
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VBVR real semantic variants — v3</title>
<style>
:root {{ color-scheme: light; font-family: ui-sans-serif,system-ui,sans-serif; }}
body {{ margin:0 auto; max-width:1600px; padding:24px; background:#edf0f3; color:#17202a; }}
h1 {{ margin-bottom:6px; }} h2 {{ margin-top:58px; }} nav {{ position:sticky;top:0;padding:12px;background:#edf0f3ee;z-index:4; }}
.lead {{ max-width:1000px; }} .sample {{ margin:24px 0;padding:18px;border-radius:12px;background:white;box-shadow:0 2px 12px #17202a18; }}
.frames,.videos {{ display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px; }} .videos {{ margin-top:14px; }}
figure {{ margin:0; }} figcaption {{ min-height:2.2em;margin-bottom:5px;font-size:13px;font-weight:650;color:#47535e; }}
img,video {{ display:block;width:100%;aspect-ratio:1;object-fit:contain;background:#101214;border-radius:7px; }}
details {{ margin-top:14px; }} summary {{ cursor:pointer;font-weight:650; }} code {{ background:#e1e6eb;padding:2px 5px;border-radius:4px; }}
@media(max-width:900px) {{ .frames,.videos {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} }}
</style></head><body>
<h1>VBVR real semantic variants — v3</h1>
<p class="lead">Five reasoning families, 20 matched seeds per family, and three semantic renders per seed. These are rebuilt scenes with domain-specific objects, materials, and affordances—not recolors. Motion is generated analytically from the original metadata; blur and trajectory overlays are disabled.</p>
<p><a href="summary.json">Verification summary</a></p><nav>{nav}</nav>{"".join(sections)}
</body></html>"""
    (output_root / "index.html").write_text(page)


def main() -> None:
    args = parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    copy_controls(args.control_root, args.output_root, args.num_samples)
    verification = verify(args.output_root, args.num_samples)
    summary = {
        "families": list(FAMILY_VARIANTS),
        "variants": FAMILY_VARIANTS,
        "num_samples_per_family": args.num_samples,
        "total_latent_items": len(FAMILY_VARIANTS) * args.num_samples,
        "natural_variants_per_item": 3,
        "expected_natural_videos": len(FAMILY_VARIANTS) * args.num_samples * 3,
        "expected_videos_with_abstract_controls": len(FAMILY_VARIANTS) * args.num_samples * 4,
        "render_policy": "Metadata-driven 3D scene reconstruction with photographic material backplates; no recoloring, blur, or trajectory overlay.",
        "verification": verification,
    }
    (args.output_root / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    if not verification["all_checks_pass"]:
        raise SystemExit("Verification failed; see summary.json")
    build_contact_sheets(args.output_root, args.num_samples)
    build_html(args.output_root, args.num_samples)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
